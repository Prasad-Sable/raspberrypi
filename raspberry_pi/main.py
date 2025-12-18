import os
# Must be set before importing mediapipe/tflite to reduce stderr noise
os.environ.setdefault("GLOG_minloglevel", "2")  # 0=INFO,1=WARNING,2=ERROR
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("ABSL_MIN_LOG_LEVEL", "2")

import signal
import sys
import time
from typing import Optional

import cv2
from loguru import logger

import config
from detection import DrowsinessDetector
from hardware_controller import HardwareController
from session_manager import SessionManager
from ws_client import WSClient


def _configure_logging() -> None:
    logger.remove()
    logger.add(config.LOG_PATH, rotation="5 MB", level=config.LOG_LEVEL)
    logger.info("Logging initialized at {}", config.LOG_PATH)


class DMSRaspberryPi:
    def __init__(self):
        _configure_logging()
        self.hardware = HardwareController(config.BUZZER_PIN, config.MQ3_PIN)
        self.session_manager = SessionManager()
        self.alcohol_frame_counter = 0  # For sustained alcohol detection
        self.detector = DrowsinessDetector(
            model_path=config.MODEL_PATH,
            ear_threshold=config.EAR_THRESHOLD,
            mar_threshold=config.MAR_THRESHOLD,
            perclos_threshold=config.PERCLOS_THRESHOLD,
            perclos_window=config.PERCLOS_WINDOW,
            yawn_consec_frames=config.YAWN_CONSEC_FRAMES,
        )
        self.ws = WSClient(
            config.SERVER_URL,
            auth_token=config.AUTH_TOKEN,
            heartbeat_seconds=config.HEARTBEAT_SECONDS,
            on_message=self._handle_message,
        )
        self.active_session: Optional[str] = None
        self._last_payload_sent = 0.0
        self._stop = False

    # Integration hooks -------------------------------------------------
    def _handle_message(self, msg):
        msg_type = msg.get("type")
        data = msg.get("data", {})
        if msg_type == "start_session":
            driver_id = data.get("driver_id", config.DEFAULT_DRIVER_ID)
            self.start_session(driver_id)
        elif msg_type == "stop_session":
            self.stop_session()
        logger.info("Message handled: {}", msg_type)

    def start_session(self, driver_id: str) -> None:
        self.active_session = self.session_manager.start(driver_id)
        # Send in a flat schema (backend/frontend usually key off these)
        self.ws.send_json({"type": "session_started", "session_id": self.active_session, "driver_id": driver_id})

    def stop_session(self) -> None:
        self.session_manager.end()
        self.ws.send_json({"type": "session_stopped", "session_id": self.active_session})
        self.active_session = None

    # Runtime -----------------------------------------------------------
    def run(self, driver_id: str = "DRIVER_001") -> None:
        if not config.validate_config():
            logger.error("Configuration validation failed.")
            return

        self.ws.connect()
        self.start_session(driver_id)
        cap = self._open_camera_forever()

        def _signal_handler(sig, frame):
            logger.info("Signal received, stopping...")
            self._stop = True

        signal.signal(signal.SIGINT, _signal_handler)

        try:
            while not self._stop:
                # Re-open camera if it was dropped
                if cap is None or not cap.isOpened():
                    cap = self._open_camera_forever()
                    continue

                ret, frame = cap.read()
                if not ret or frame is None:
                    logger.warning("Camera read failed; attempting to re-open camera...")
                    try:
                        cap.release()
                    except Exception:
                        pass
                    cap = None
                    continue

                metrics, annotated = self.detector.process_frame(frame)
                
                # Alcohol detection with consecutive frame counting (prevents false positives)
                alcohol_raw = self.hardware.read_mq3()
                if alcohol_raw:
                    self.alcohol_frame_counter += 1
                else:
                    self.alcohol_frame_counter = 0
                
                # Only trigger after sustained detection
                alcohol_sustained = self.alcohol_frame_counter >= config.ALCOHOL_CONSEC_FRAMES
                metrics["alcohol_detected"] = alcohol_sustained
                
                # Log MQ3 status periodically
                if not hasattr(self, '_mq3_log_counter'):
                    self._mq3_log_counter = 0
                self._mq3_log_counter += 1
                if self._mq3_log_counter % 60 == 0:  # Every 60 frames (~3 sec)
                    if alcohol_raw and not alcohol_sustained:
                        logger.info("🧪 MQ3: Detecting... {}/{} frames", self.alcohol_frame_counter, config.ALCOHOL_CONSEC_FRAMES)
                    elif alcohol_sustained:
                        logger.warning("🧪 MQ3: SUSTAINED ALCOHOL DETECTION")
                    else:
                        logger.info("🧪 MQ3 Sensor: Clean")

                # Alert when drowsy=True OR yawn=True OR alcohol=True
                if metrics.get("alcohol_detected"):
                    logger.warning("🍺 ALCOHOL DETECTED!")
                    self._handle_alert(metrics)
                elif metrics.get("yawn"):
                    logger.info("🚨 YAWN ALERT TRIGGERED!")
                    self._handle_alert(metrics)
                elif metrics.get("drowsy"):
                    logger.info("🚨 DROWSY ALERT TRIGGERED!")
                    self._handle_alert(metrics)

                # Send telemetry + frame
                self._maybe_send(frame=annotated, metrics=metrics
                                 )

                if config.SHOW_DISPLAY:
                    cv2.imshow("DMS - Driver Monitoring", annotated)
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        logger.info("Quit signal received")
                        break
        finally:
            if cap is not None:
                cap.release()
            self.hardware.cleanup()
            self.ws.close()
            if config.SHOW_DISPLAY:
                cv2.destroyAllWindows()
            logger.info("Shutdown complete.")

    def _init_camera(self):
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
        if not cap.isOpened():
            logger.error("Could not open camera index {}", config.CAMERA_INDEX)
            return None
        # Lower latency / reduce buffering if supported by backend
        try:
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        except Exception:
            pass
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, config.FPS)
        # Enable auto-exposure and set brightness back to default
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 3)  # Auto mode
        cap.set(cv2.CAP_PROP_BRIGHTNESS, 128)   # Default value
        logger.info("Camera initialized: {}x{} @ {}fps", config.CAMERA_WIDTH, config.CAMERA_HEIGHT, config.FPS)
        return cap

    def _open_camera_forever(self):
        """Keep trying to open the camera until it succeeds or app is stopping."""
        backoff_s = 1.0
        attempt = 0
        while not self._stop:
            attempt += 1
            cap = self._init_camera()
            if cap is not None:
                return cap
            logger.warning("Camera open failed (attempt {}); retrying in {:.1f}s", attempt, backoff_s)
            time.sleep(backoff_s)
            backoff_s = min(backoff_s * 1.5, 10.0)
        return None

    def _handle_alert(self, metrics):
        logger.warning("⚠️  ALERT TRIGGERED: drowsy={}, yawn={}, alcohol={}", 
                      metrics.get("drowsy"), metrics.get("yawn"), metrics.get("alcohol_detected"))
        self.session_manager.log_event("alert", metrics)
        self.ws.send_json({"type": "alert", "session_id": self.active_session, "metrics": metrics})
        if config.BUZZER_ENABLED:
            self.hardware.beep(config.ALERT_BUZZER_DURATION)
        else:
            logger.info("Buzzer disabled in config")

    def _maybe_send(self, frame, metrics):
        now = time.time()
        min_interval = 1.0 / config.FRAME_SEND_RATE_HZ if config.FRAME_SEND_RATE_HZ > 0 else 1.0
        if now - self._last_payload_sent < min_interval:
            return

        # Map metrics to a richer frontend-friendly schema
        mapped_metrics = {
            "driver_id": self.active_session and self.active_session.split("_")[0] or config.DEFAULT_DRIVER_ID,
            "timestamp": time.time(),
            "face_detected": metrics.get("ear") is not None,
            "avg_eye_ar": float(metrics.get("ear") or 0.0),
            "perclos": float(metrics.get("perclos") or 0.0),
            "yawn_detected": bool(metrics.get("yawn")),
            "drowsy": bool(metrics.get("drowsy")),
            "drowsy_score": metrics.get("drowsy_score"),
            "alcohol_detected": bool(metrics.get("alcohol_detected")),
            # Head pose & gaze tracking
            "yaw": float(metrics.get("yaw") or 0.0),
            "pitch": float(metrics.get("pitch") or 0.0),
            "roll": float(metrics.get("roll") or 0.0),
            "gaze": str(metrics.get("gaze") or "center"),
        }

        # Determine drowsiness level similar to legacy main1 dashboard
        perclos = mapped_metrics["perclos"]
        if perclos > 0.4:
            level = "SEVERE"
        elif perclos > 0.25:
            level = "MODERATE"
        elif perclos > config.PERCLOS_THRESHOLD:
            level = "MILD"
        else:
            level = "NONE"
        mapped_metrics["drowsiness_level"] = level

        # Telemetry message
        self.ws.send_json(
            {
                "type": "telemetry",
                "session_id": self.active_session,
                "metrics": mapped_metrics,
                "status": self.session_manager.status(),
            }
        )

        # Frame message (base64 jpeg) - throttled by SKIP_FRAMES
        try:
            import base64
            import numpy as np
            if config.SEND_VIDEO_FRAMES and (config.SKIP_FRAMES <= 0 or (int(now * 1000) // 33) % (config.SKIP_FRAMES + 1) == 0):
                ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), config.FRAME_COMPRESSION_QUALITY])
                if ok:
                    b64 = base64.b64encode(buf.tobytes()).decode("utf-8")
                    self.ws.send_json(
                        {
                            "type": "frame",
                            "session_id": self.active_session,
                            "frame": b64,
                            "metrics": mapped_metrics,
                        }
                    )
        except Exception as exc:
            logger.debug("Frame send skipped: {}", exc)

        self._last_payload_sent = now


if __name__ == "__main__":
    driver = sys.argv[1] if len(sys.argv) > 1 else config.DEFAULT_DRIVER_ID
    app = DMSRaspberryPi()
    app.run(driver_id=driver)

