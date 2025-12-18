"""
Minimal Pi client configuration.
Edit SERVER_URL to point to your backend.
"""

# Backend URLs
SERVER_URL = "ws://192.168.0.177:8000/ws/stream"  # Replace with your backend IP

# Device identity
DEVICE_ID = "raspberry_pi_new"

# Camera settings
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
FPS = 30

# JPEG quality (1-100)
JPEG_QUALITY = 80

