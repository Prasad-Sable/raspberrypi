"""
Minimal Raspberry Pi streaming client.
 - Captures frames from a USB camera
 - Sends frames over WebSocket to backend
 - Provides basic metrics placeholder
"""
import base64
import json
import time
import cv2
from loguru import logger
import websocket
from config import (
    SERVER_URL,
    DEVICE_ID,
    CAMERA_INDEX,
    CAMERA_WIDTH,
    CAMERA_HEIGHT,
    FPS,
    JPEG_QUALITY,
)


def encode_frame(frame):
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
    if not ok:
        return None
    return base64.b64encode(buf).decode("utf-8")


def connect_ws(on_open, on_message, on_error, on_close):
    ws = websocket.WebSocketApp(
        SERVER_URL,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close,
    )
    return ws


def main():
    logger.remove()
    logger.add(lambda msg: print(msg, end=""))

    logger.info("Starting Pi client")
    logger.info(f"Connecting to {SERVER_URL}")

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, FPS)

    if not cap.isOpened():
        logger.error(f"Cannot open camera index {CAMERA_INDEX}")
        return

    def on_open(ws):
        logger.info("WebSocket connected")
        ws.send(json.dumps({"type": "handshake", "device": DEVICE_ID}))

    def on_message(ws, message):
        # Optional: handle messages from server
        logger.debug(f"Server message: {message}")

    def on_error(ws, error):
        logger.error(f"WebSocket error: {error}")

    def on_close(ws, code, msg):
        logger.warning(f"WebSocket closed: {code} {msg}")

    ws = connect_ws(on_open, on_message, on_error, on_close)

    # Run WS in background thread
    ws_thread = websocket.threading.Thread(target=ws.run_forever, daemon=True)
    ws_thread.start()

    # Wait briefly for connection
    time.sleep(1)

    frame_count = 0
    start = time.time()
    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                logger.warning("Failed to read frame")
                time.sleep(0.1)
                continue

            frame_count += 1
            encoded = encode_frame(frame)
            if not encoded:
                logger.warning("Failed to encode frame")
                continue

            payload = {
                "type": "frame",
                "frame": encoded,
                "metrics": {
                    "driver_id": DEVICE_ID,
                    "timestamp": time.time(),
                    "face_detected": False,  # placeholder
                },
            }

            try:
                ws.send(json.dumps(payload))
            except Exception as e:
                logger.error(f"Send failed: {e}")
                time.sleep(1)

            # Log FPS every ~10s
            if frame_count % 100 == 0:
                elapsed = time.time() - start
                fps = frame_count / elapsed if elapsed else 0
                logger.info(f"Frames sent: {frame_count}, approx FPS: {fps:.1f}")

            # Small sleep to avoid saturating CPU
            time.sleep(0.02)

    except KeyboardInterrupt:
        logger.info("Interrupted, exiting...")
    finally:
        cap.release()
        ws.close()


if __name__ == "__main__":
    main()

