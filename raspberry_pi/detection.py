import os
# Must be set before importing mediapipe to reduce stderr noise
os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("ABSL_MIN_LOG_LEVEL", "2")

from collections import deque
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

import cv2
import numpy as np
from loguru import logger
import mediapipe as mp

# Face mesh landmark indices for eye/mouth metrics
LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [263, 387, 385, 362, 380, 373]
MOUTH = [61, 81, 311, 291, 13, 14]  # left, left_inner, right, right_inner, upper, lower

# 3D model points for head pose estimation (canonical face)
MODEL_POINTS_3D = np.array([
    (0.0, 0.0, 0.0),         # Nose tip (30)
    (0.0, -330.0, -65.0),    # Chin (152)
    (-225.0, 170.0, -135.0), # Left eye left corner (33)
    (225.0, 170.0, -135.0),  # Right eye right corner (263)
    (-150.0, -150.0, -125.0),# Left mouth corner (61)
    (150.0, -150.0, -125.0)  # Right mouth corner (291)
], dtype=np.float64)

# Corresponding landmark indices
POSE_LANDMARK_INDICES = [30, 152, 33, 263, 61, 291]


def _euclidean(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return float(np.linalg.norm(np.subtract(p1, p2)))


def compute_ear(landmarks: Dict[int, Tuple[float, float]]) -> float:
    """Eye Aspect Ratio - lower means more closed."""
    left = landmarks[LEFT_EYE[0]]
    right = landmarks[LEFT_EYE[3]]
    vert1 = _euclidean(landmarks[LEFT_EYE[1]], landmarks[LEFT_EYE[5]])
    vert2 = _euclidean(landmarks[LEFT_EYE[2]], landmarks[LEFT_EYE[4]])
    horiz = _euclidean(left, right)
    return (vert1 + vert2) / (2.0 * horiz + 1e-6)


def compute_mar(landmarks: Dict[int, Tuple[float, float]]) -> float:
    """Mouth Aspect Ratio - higher means wider mouth (yawn)."""
    left = landmarks[MOUTH[0]]
    right = landmarks[MOUTH[2]]
    top = landmarks[MOUTH[4]]
    bottom = landmarks[MOUTH[5]]
    horiz = _euclidean(left, right)
    vert = _euclidean(top, bottom)
    return vert / (horiz + 1e-6)


def compute_head_pose(landmarks: Dict[int, Tuple[float, float]], img_width: int, img_height: int) -> Dict[str, float]:
    """
    Compute head pose angles (yaw, pitch, roll) from facial landmarks.
    Returns dict with yaw, pitch, roll in degrees and gaze direction.
    """
    # Extract 2D image points
    image_points = np.array([
        landmarks[idx] for idx in POSE_LANDMARK_INDICES
    ], dtype=np.float64)
    
    # Camera internals (approximation for generic camera)
    focal_length = img_width
    center = (img_width / 2, img_height / 2)
    camera_matrix = np.array([
        [focal_length, 0, center[0]],
        [0, focal_length, center[1]],
        [0, 0, 1]
    ], dtype=np.float64)
    
    # Assume no lens distortion
    dist_coeffs = np.zeros((4, 1))
    
    # Solve PnP (Perspective-n-Point)
    success, rotation_vec, translation_vec = cv2.solvePnP(
        MODEL_POINTS_3D,
        image_points,
        camera_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE
    )
    
    if not success:
        return {"yaw": 0.0, "pitch": 0.0, "roll": 0.0, "gaze": "center"}
    
    # Convert rotation vector to rotation matrix
    rotation_mat, _ = cv2.Rodrigues(rotation_vec)
    
    # Decompose rotation matrix to Euler angles
    # Using the same convention as OpenCV: pitch, yaw, roll
    proj_matrix = np.hstack((rotation_mat, translation_vec))
    _, _, _, _, _, _, euler_angles = cv2.decomposeProjectionMatrix(proj_matrix)
    
    pitch = float(euler_angles[0, 0])
    yaw = float(euler_angles[1, 0])
    roll = float(euler_angles[2, 0])
    
    # Determine gaze direction based on yaw and pitch
    gaze = _determine_gaze(yaw, pitch)
    
    return {
        "yaw": yaw,
        "pitch": pitch,
        "roll": roll,
        "gaze": gaze
    }


def _determine_gaze(yaw: float, pitch: float) -> str:
    """Determine gaze direction from yaw and pitch angles."""
    # Thresholds for gaze direction (in degrees)
    YAW_THRESHOLD = 15.0
    PITCH_THRESHOLD = 15.0
    
    if abs(yaw) < YAW_THRESHOLD and abs(pitch) < PITCH_THRESHOLD:
        return "center"
    elif yaw > YAW_THRESHOLD:
        return "left"  # Head turned left (driver looking left)
    elif yaw < -YAW_THRESHOLD:
        return "right"  # Head turned right (driver looking right)
    elif pitch > PITCH_THRESHOLD:
        return "down"  # Looking down
    elif pitch < -PITCH_THRESHOLD:
        return "up"  # Looking up
    else:
        return "center"


def _load_interpreter(model_path: Path):
    if not model_path.exists():
        logger.warning("TFLite model not found at {}; falling back to heuristic scores.", model_path)
        return None

    try:
        from tflite_runtime.interpreter import Interpreter  # type: ignore
    except ImportError:
        try:
            from tensorflow.lite.python.interpreter import Interpreter  # type: ignore
        except Exception as exc:  # pragma: no cover - import path variance
            logger.error("Could not load tflite interpreter: %s", exc)
            return None

    interpreter = Interpreter(model_path=str(model_path))
    interpreter.allocate_tensors()
    logger.info("Loaded TFLite model: {}", model_path)
    return interpreter


class DrowsinessDetector:
    def __init__(
        self,
        model_path: Path,
        ear_threshold: float,
        mar_threshold: float,
        perclos_threshold: float,
        perclos_window: int = 30,
        yawn_consec_frames: int = 120,
    ):
        self.face_mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.interpreter = _load_interpreter(model_path)
        self.ear_threshold = ear_threshold
        self.mar_threshold = mar_threshold
        self.perclos_threshold = perclos_threshold
        self.perclos_window = max(1, perclos_window)
        self.perclos_history: Deque[int] = deque(maxlen=self.perclos_window)
        self.yawn_consec_frames = yawn_consec_frames
        self.yawn_frame_counter = 0

        if self.interpreter:
            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
        else:
            self.input_details = []
            self.output_details = []

    def _landmark_dict(self, face_landmarks, width: int, height: int) -> Dict[int, Tuple[float, float]]:
        coords = {}
        for idx, lm in enumerate(face_landmarks.landmark):
            coords[idx] = (lm.x * width, lm.y * height)
        return coords

    def _run_tflite(self, features: np.ndarray) -> Optional[float]:
        if self.interpreter is None:
            return None

        tensor_index = self.input_details[0]["index"]
        self.interpreter.set_tensor(tensor_index, features.astype(np.float32))
        self.interpreter.invoke()
        output_index = self.output_details[0]["index"]
        result = self.interpreter.get_tensor(output_index)
        return float(result.squeeze())

    def process_frame(self, frame) -> Tuple[Dict, Optional[np.ndarray]]:
        """Returns metrics dict and annotated frame."""
        h, w = frame.shape[:2]
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(frame_rgb)

        metrics = {
            "ear": None,
            "mar": None,
            "perclos": None,
            "drowsy_score": None,
            "drowsy": False,
            "yawn": False,
            "blink": False,
            "yaw": None,
            "pitch": None,
            "roll": None,
            "gaze": None,
        }

        if not results.multi_face_landmarks:
            return metrics, frame

        face_landmarks = results.multi_face_landmarks[0]
        coords = self._landmark_dict(face_landmarks, w, h)

        ear = compute_ear(coords)
        mar = compute_mar(coords)
        blink = ear < self.ear_threshold
        
        # Compute head pose (yaw, pitch, roll, gaze)
        head_pose = compute_head_pose(coords, w, h)

        self.perclos_history.append(1 if blink else 0)
        perclos = sum(self.perclos_history) / len(self.perclos_history)

        features = np.array([[ear, mar, perclos]], dtype=np.float32)
        model_score = self._run_tflite(features)
        # Heuristic fallback when no model
        drowsy_score = model_score if model_score is not None else float(
            max(perclos, 0) * 0.5 + (1.0 if perclos > self.perclos_threshold else 0.0)
        )

        # Only mark drowsy if BOTH conditions: high drowsy_score AND high perclos
        drowsy = (drowsy_score is not None and drowsy_score >= 0.6) and perclos > self.perclos_threshold
        
        # Yawn detection with consecutive frame counting (sustained yawn)
        yawn_detected = mar > self.mar_threshold
        if yawn_detected:
            self.yawn_frame_counter += 1
        else:
            self.yawn_frame_counter = 0
        
        # Only trigger yawn alert after sustained yawning
        yawn = self.yawn_frame_counter >= self.yawn_consec_frames
        
        # Debug logging for yawn detection
        from loguru import logger
        # Log MAR periodically to monitor
        if not hasattr(self, '_frame_counter'):
            self._frame_counter = 0
        self._frame_counter += 1
        
        # Log every 30 frames (~1 second) or when yawn detected
        if self._frame_counter % 30 == 0 or yawn_detected:
            logger.info("MAR Value: {:.4f} (threshold: {:.2f}) | Yawn: {} | Counter: {}/{}",
                       mar, self.mar_threshold, yawn_detected, self.yawn_frame_counter, self.yawn_consec_frames)
        
        if yawn_detected:
            logger.warning("🥱 YAWN ACTIVE: MAR={:.4f} | Frames: {}/{} | SUSTAINED={}",
                          mar, self.yawn_frame_counter, self.yawn_consec_frames, yawn)

        metrics.update(
            {
                "ear": ear,
                "mar": mar,
                "perclos": perclos,
                "drowsy_score": drowsy_score,
                "drowsy": drowsy,
                "yawn": yawn,
                "blink": blink,
                "yaw": head_pose["yaw"],
                "pitch": head_pose["pitch"],
                "roll": head_pose["roll"],
                "gaze": head_pose["gaze"],
            }
        )

        annotated = self._annotate(frame.copy(), face_landmarks)
        self._draw_overlay(annotated, metrics)

        return metrics, annotated

    def _annotate(self, frame, face_landmarks):
        h, w = frame.shape[:2]
        for lm in face_landmarks.landmark:
            cx, cy = int(lm.x * w), int(lm.y * h)
            cv2.circle(frame, (cx, cy), 1, (0, 255, 0), -1)
        return frame

    def _draw_overlay(self, frame, metrics: Dict) -> None:
        y0 = 24
        dy = 22
        texts = [
            f"EAR: {metrics['ear']:.3f}" if metrics["ear"] is not None else "EAR: --",
            f"MAR: {metrics['mar']:.3f}" if metrics["mar"] is not None else "MAR: --",
            f"PERCLOS: {metrics['perclos']:.2f}" if metrics["perclos"] is not None else "PERCLOS: --",
            f"DROWSY: {metrics['drowsy']}",
            f"YAWN: {metrics['yawn']}",
            f"GAZE: {metrics['gaze']}" if metrics["gaze"] else "GAZE: --",
            f"YAW: {metrics['yaw']:.1f}" if metrics["yaw"] is not None else "YAW: --",
            f"PITCH: {metrics['pitch']:.1f}" if metrics["pitch"] is not None else "PITCH: --",
            f"ROLL: {metrics['roll']:.1f}" if metrics["roll"] is not None else "ROLL: --",
        ]
        for i, text in enumerate(texts):
            cv2.putText(frame, text, (10, y0 + i * dy), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1, cv2.LINE_AA)

