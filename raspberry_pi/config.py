from pathlib import Path
from urllib.parse import quote
import os


def _ws_url_with_token(url: str, token):
    """Append ?token= / &token= for backends that expect PI_AUTH_TOKEN as query param."""
    if not token or "token=" in url:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}token={quote(token, safe='')}"

# Base paths
BASE_DIR = Path(__file__).resolve().parent
SESSION_DIR = BASE_DIR / "sessions"
MODEL_PATH = BASE_DIR / "models" / "drowsiness_model.tflite"
LOG_PATH = BASE_DIR / "logs" / "dms_pi.log"

# Camera
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))
CAMERA_WIDTH = int(os.getenv("CAMERA_WIDTH", "640"))
CAMERA_HEIGHT = int(os.getenv("CAMERA_HEIGHT", "480"))
FPS = int(os.getenv("FPS", "30"))

# Video / encoding
FRAME_COMPRESSION_QUALITY = int(os.getenv("FRAME_COMPRESSION_QUALITY", "80"))
SHOW_DISPLAY = os.getenv("SHOW_DISPLAY", "False").lower() == "true"
SKIP_FRAMES = int(os.getenv("SKIP_FRAMES", "0"))
FRAME_BUFFER_SIZE = int(os.getenv("FRAME_BUFFER_SIZE", "150"))
FRAME_SEND_RATE_HZ = float(os.getenv("FRAME_SEND_RATE_HZ", "20"))  # Dashboard frame rate

# Hardware GPIO (BCM numbering)
BUZZER_PIN = int(os.getenv("BUZZER_PIN", "18"))  # GPIO18 = Physical Pin 12
MQ3_PIN = int(os.getenv("MQ3_PIN", "27"))
BUZZER_ENABLED = os.getenv("BUZZER_ENABLED", "True").lower() == "true"  # Buzzer disabled
BUZZER_DURATION = float(os.getenv("BUZZER_DURATION", "0.5"))
MQ3_ENABLED = os.getenv("MQ3_ENABLED", "True").lower() == "true"  # Alcohol detection enabled
BUZZER_ON_SEVERE = os.getenv("BUZZER_ON_SEVERE", "True").lower() == "true"
BUZZER_ON_MODERATE = os.getenv("BUZZER_ON_MODERATE", "True").lower() == "true"
BUZZER_ON_MILD = os.getenv("BUZZER_ON_MILD", "False").lower() == "true"
BUZZER_ON_DISTRACTION = os.getenv("BUZZER_ON_DISTRACTION", "True").lower() == "true"
# --- Pi → PC (backend PI_INBOUND=true): Pi opens ws://PC_IP:port/ws/stream ---
# Alternative: set full SERVER_URL. Optional secret: AUTH_TOKEN or PI_AUTH_TOKEN
# (matches PC env PI_AUTH_TOKEN); sent as ?token=... and Authorization: Bearer.
# Legacy PC → Pi (8765) uses the backend without PI_INBOUND; this client targets Pi → PC.
PC_IP = os.getenv("PC_IP") or os.getenv("DMS_SERVER_HOST", "192.168.0.177")
BACKEND_PORT = os.getenv("DMS_SERVER_PORT", os.getenv("BACKEND_PORT", "8000"))
_stream = (os.getenv("STREAM_PATH", "/ws/stream") or "/ws/stream").strip()
STREAM_PATH = _stream if _stream.startswith("/") else f"/{_stream}"
AUTH_TOKEN = os.getenv("AUTH_TOKEN") or os.getenv("PI_AUTH_TOKEN")

_server_url = (os.getenv("SERVER_URL") or "").strip()
if _server_url:
    SERVER_URL = _ws_url_with_token(_server_url, AUTH_TOKEN)
else:
    SERVER_URL = _ws_url_with_token(
        f"ws://{PC_IP}:{BACKEND_PORT}{STREAM_PATH}",
        AUTH_TOKEN,
    )

_api_url = (os.getenv("API_URL") or "").strip()
API_URL = _api_url or f"http://{PC_IP}:{BACKEND_PORT}/api"
WS_RECONNECT_DELAY = int(os.getenv("WS_RECONNECT_DELAY", "5"))
WS_MAX_RETRIES = int(os.getenv("WS_MAX_RETRIES", "10"))
WS_TIMEOUT = int(os.getenv("WS_TIMEOUT", "30"))
SEND_VIDEO_FRAMES = os.getenv("SEND_VIDEO_FRAMES", "True").lower() == "true"
SEND_METRICS_ONLY = os.getenv("SEND_METRICS_ONLY", "False").lower() == "true"

# Detection thresholds
EAR_THRESHOLD = float(os.getenv("EAR_THRESHOLD", "0.18"))  # Lower for your eye shape
MAR_THRESHOLD = float(os.getenv("MAR_THRESHOLD", "0.60"))  # Proper yawning threshold (0.60-0.90)
PERCLOS_WINDOW = int(os.getenv("PERCLOS_WINDOW", "30"))  # frames
PERCLOS_THRESHOLD = float(os.getenv("PERCLOS_THRESHOLD", "0.80"))  # Much higher to avoid constant alerts
DISTRACTION_THRESHOLD = float(os.getenv("DISTRACTION_THRESHOLD", "1.5"))
EYE_AR_THRESH = float(os.getenv("EYE_AR_THRESH", str(EAR_THRESHOLD)))
EYE_AR_CONSEC_FRAMES = int(os.getenv("EYE_AR_CONSEC_FRAMES", "48"))
YAWN_CONSEC_FRAMES = int(os.getenv("YAWN_CONSEC_FRAMES", "18"))  # ~0.9 sec at 20fps (15-20 frames)
ALCOHOL_CONSEC_FRAMES = int(os.getenv("ALCOHOL_CONSEC_FRAMES", "60"))  # 3 seconds to prevent false positives
YAWN_THRESH = float(os.getenv("YAWN_THRESH", str(MAR_THRESHOLD)))
HEAD_YAW_THRESHOLD = float(os.getenv("HEAD_YAW_THRESHOLD", "30"))
HEAD_PITCH_THRESHOLD = float(os.getenv("HEAD_PITCH_THRESHOLD", "20"))
HEAD_ROLL_THRESHOLD = float(os.getenv("HEAD_ROLL_THRESHOLD", "15"))
GAZE_DISTRACTION_FRAMES = int(os.getenv("GAZE_DISTRACTION_FRAMES", "90"))
ATTENTION_THRESHOLD = float(os.getenv("ATTENTION_THRESHOLD", "0.5"))

# Alerting
ALERT_BUZZER_DURATION = float(os.getenv("ALERT_BUZZER_DURATION", "4.0"))  # 4 seconds for yawn/drowsy alerts
ALERT_PRIORITIES = {
    'DROWSINESS_SEVERE': 1,
    'EYES_CLOSED': 2,
    'ALCOHOL_DETECTED': 2,
    'DROWSINESS_MODERATE': 3,
    'DISTRACTION': 4,
    'HEAD_POSE_ALERT': 4,
    'DROWSINESS_MILD': 5,
    'YAWN': 5,
    'FACE_NOT_DETECTED': 6,
}
EVENT_COOLDOWN = int(os.getenv("EVENT_COOLDOWN", "5"))

# Misc
SESSION_PREFIX = os.getenv("SESSION_PREFIX", "DRIVER")
HEARTBEAT_SECONDS = int(os.getenv("HEARTBEAT_SECONDS", "15"))
DEFAULT_DRIVER_ID = os.getenv("DEFAULT_DRIVER_ID", "DRIVER_001")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_EVENTS = os.getenv("LOG_EVENTS", "True").lower() == "true"
LOG_DIRECTORY = os.getenv("LOG_DIRECTORY", "logs")
VIDEO_DIRECTORY = os.getenv("VIDEO_DIRECTORY", "event_videos")
MAX_SEND_RETRIES = int(os.getenv("MAX_SEND_RETRIES", "3"))
SEND_TIMEOUT = int(os.getenv("SEND_TIMEOUT", "5"))

# Ensure directories exist at import time
SESSION_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

# Event types for reference
EVENT_TYPES = {
    'DROWSINESS_MILD': 'Mild drowsiness detected',
    'DROWSINESS_MODERATE': 'Moderate drowsiness detected',
    'DROWSINESS_SEVERE': 'Severe drowsiness detected',
    'DISTRACTION': 'Driver distraction detected',
    'YAWN': 'Yawn detected',
    'EYES_CLOSED': 'Eyes closed for extended period',
    'HEAD_POSE_ALERT': 'Head pose indicates inattention',
    'ALCOHOL_DETECTED': 'Alcohol presence detected',
    'FACE_NOT_DETECTED': 'Driver face not detected',
}


def validate_config() -> bool:
    errors = []
    if EYE_AR_THRESH <= 0 or EYE_AR_THRESH >= 1:
        errors.append("EYE_AR_THRESH must be between 0 and 1.")
    if CAMERA_INDEX < 0:
        errors.append("CAMERA_INDEX must be >= 0.")
    return len(errors) == 0

