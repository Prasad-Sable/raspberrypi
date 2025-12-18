# Minimal Pi Client (Camera Stream)

This is a fresh, minimal client to stream camera frames to the backend.

## Files
- `config.py` — set `SERVER_URL`, `DEVICE_ID`, `CAMERA_INDEX`
- `requirements_pi.txt` — deps: opencv, numpy, websocket-client, loguru
- `test_camera.py` — quick camera detection test
- `main.py` — capture frames and send over WebSocket

## Setup (on Raspberry Pi)
```bash
cd ~/Downloads/pi_client        # or wherever you copy this folder
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements_pi.txt
```

## Configure
Edit `config.py`:
- `SERVER_URL = "ws://<your-backend-ip>:8000/ws/stream"`
- `DEVICE_ID` any string, e.g. `"raspberry_pi_new"`
- `CAMERA_INDEX` (from test_camera)

## Test Camera
```bash
source venv/bin/activate
python test_camera.py
```

## Run the Streamer
```bash
source venv/bin/activate
python main.py
```

On the backend dashboard, you should see the live feed after a few seconds.

