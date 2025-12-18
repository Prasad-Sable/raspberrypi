# 🍓 Raspberry Pi - Next Steps After File Transfer

## 📍 Where You Are Now

You've successfully:
- ✅ Connected to Pi via SSH in Cursor
- ✅ Transferred `raspberry_pi` files to `~/Downloads/dms_project/`
- ❌ Got error when trying: `pip3 install -r ../requirements_pi.txt`

**Error:** `externally-managed-environment`

---

## 🔧 Fix the Pip Installation Issue

### Problem:
Raspberry Pi OS (Debian Bookworm) prevents system-wide pip installations to avoid conflicts.

### Solution: Use Virtual Environment

---

## 🚀 Step-by-Step Commands

### Step 1: Navigate to Project Directory
```bash
cd ~/Downloads/dms_project/raspberry_pi
```

---

### Step 2: Install Python Virtual Environment Tool
```bash
sudo apt update
sudo apt install python3-venv -y
```

---

### Step 3: Create Virtual Environment
```bash
python3 -m venv venv
```

This creates a `venv` folder in your raspberry_pi directory.

---

### Step 4: Activate Virtual Environment
```bash
source venv/bin/activate
```

Your prompt should now show `(venv)` at the start:
```
(venv) pi@raspberrypi:~/Downloads/dms_project/raspberry_pi $
```

---

### Step 5: Upgrade Pip (Inside venv)
```bash
pip install --upgrade pip
```

---

### Step 6: Install Requirements
```bash
pip install -r ../requirements_pi.txt
```

This will install all Python packages inside the virtual environment (safe!).

---

### Step 7: Test Hardware Controller
```bash
python hardware_controller.py
```

Should output:
```
Testing Hardware Controller...
[SIMULATION] Buzzer would sound for 0.5s
Testing MQ3 sensor...
Alcohol detected: False
...
```

---

### Step 8: Test Session Manager
```bash
python session_manager.py
```

Should output:
```
Testing Session Manager...
Session started: 20241213_143022
Session status: {'active': True, ...}
...
```

---

### Step 9: Test Main Application
```bash
python main.py
```

Should start the DMS application and begin monitoring!

---

## 📋 Complete Command List (Copy-Paste)

```bash
# Navigate to project
cd ~/Downloads/dms_project/raspberry_pi

# Install venv tool
sudo apt update && sudo apt install python3-venv -y

# Create and activate venv
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r ../requirements_pi.txt

# Test components
python session_manager.py
python hardware_controller.py

# Run main application
python main.py
```

---

## 🔍 What Each Package Does

From `requirements_pi.txt`:

**Core:**
- `opencv-python-headless` - Computer vision (no GUI)
- `mediapipe` - Face mesh detection
- `numpy` - Array operations
- `loguru` - Beautiful logging

**Hardware:**
- `RPi.GPIO` - Raspberry Pi GPIO control
- `picamera2` - Camera module support (if using Pi Camera)

**Communication:**
- `websocket-client` - WebSocket connection to server
- `requests` - HTTP requests

**Utilities:**
- `python-dotenv` - Environment variables
- `scipy` - Scientific computing

---

## 🎯 After Installation Complete

### Test Camera
```bash
# Check if camera is detected
libcamera-hello --list-cameras

# Test camera capture
libcamera-still -o test.jpg
```

---

### Configure Backend URL

Edit `config.py` to point to your server:
```python
# If server is on same network:
SERVER_URL = "ws://192.168.1.100:8000/ws/stream"
API_URL = "http://192.168.1.100:8000/api"

# Replace 192.168.1.100 with your server's IP
```

**Find server IP:**
On your Windows machine:
```powershell
ipconfig
```
Look for "IPv4 Address" (e.g., 192.168.1.100)

---

### Connect Hardware

**Buzzer:**
```
GPIO 17 (Pin 11) → Buzzer (+)
GND (Pin 6)      → Buzzer (-)
```

**MQ3 Sensor:**
```
GPIO 27 (Pin 13) → MQ3 Digital Out
5V (Pin 2)       → MQ3 VCC
GND (Pin 14)     → MQ3 GND
```

**USB Camera:**
- Plug into any USB port
- Should be detected as `/dev/video0`

---

### Run DMS Application

```bash
# Activate venv (if not already)
source venv/bin/activate

# Run main application
python main.py
```

**Expected Output:**
```
[INFO] Initializing DMS Raspberry Pi...
[INFO] Hardware initialized - Buzzer: GPIO17, MQ3: GPIO27
[INFO] Face mesh detector initialized
[INFO] Session Manager initialized
[INFO] Camera initialized: 640x480 @ 30fps
[INFO] Connecting to WebSocket: ws://192.168.1.100:8000/ws/stream
[INFO] WebSocket connected
[INFO] Starting main loop...
[INFO] Processing frames...
```

---

## 🐛 Troubleshooting

### Issue 1: Camera Not Found
```
Error: Could not open camera
```

**Solution:**
```bash
# Check camera
v4l2-ctl --list-devices

# USB camera should show as /dev/video0
# Update CAMERA_INDEX in config.py if different
```

---

### Issue 2: GPIO Permission Denied
```
RuntimeError: No access to /dev/mem
```

**Solution:**
```bash
# Add user to gpio group
sudo usermod -a -G gpio $USER
sudo reboot
```

---

### Issue 3: WebSocket Connection Failed
```
WebSocket connection failed
```

**Solution:**
1. Check server is running
2. Verify SERVER_URL in config.py
3. Check firewall on server
4. Ping server: `ping 192.168.1.100`

---

### Issue 4: Module Not Found
```
ModuleNotFoundError: No module named 'cv2'
```

**Solution:**
```bash
# Make sure venv is activated
source venv/bin/activate

# Reinstall requirements
pip install -r ../requirements_pi.txt
```

---

## 📊 System Architecture

```
┌─────────────────────────────────────┐
│        Raspberry Pi                 │
│                                     │
│  ┌──────────┐    ┌───────────┐    │
│  │  Camera  │───▶│    DMS    │    │
│  └──────────┘    │   main.py │    │
│                  │           │    │
│  ┌──────────┐    │  Session  │    │
│  │  Buzzer  │◀───│  Manager  │    │
│  └──────────┘    │           │    │
│                  │  Hardware │    │
│  ┌──────────┐    │Controller │    │
│  │   MQ3    │───▶│           │    │
│  └──────────┘    └─────┬─────┘    │
│                        │           │
└────────────────────────┼───────────┘
                         │ WebSocket
                         │
┌────────────────────────┼───────────┐
│        Server          │           │
│                        ▼           │
│  ┌─────────────────────────────┐  │
│  │  FastAPI Backend            │  │
│  │  - Sessions API             │  │
│  │  - Events API               │  │
│  │  - WebSocket Handler        │  │
│  └──────────────┬──────────────┘  │
│                 │                  │
│  ┌──────────────▼──────────────┐  │
│  │  MongoDB Database           │  │
│  │  - sessions collection      │  │
│  │  - events collection        │  │
│  └─────────────────────────────┘  │
│                                    │
└────────────────────────────────────┘
```

---

## ✅ Verification Checklist

Before starting DMS:

- [ ] Virtual environment created and activated
- [ ] All requirements installed successfully
- [ ] Camera detected (USB or Pi Camera)
- [ ] GPIO pins configured (if using hardware)
- [ ] Server URL configured in config.py
- [ ] Server backend is running
- [ ] Network connection to server works

---

## 🎯 Session Management Integration

Once DMS is running on Pi:

### 1. Start from Dashboard
- Open: http://localhost:3000
- Click "Start Session"
- Pi receives command via WebSocket
- Pi starts tracking

### 2. Or Start from Pi
```bash
# In Python console or script
from main import DMSRaspberryPi
dms = DMSRaspberryPi()
dms.start_session("DRIVER_001")
dms.start()  # Start monitoring
```

### 3. Session Data Flow
```
Pi (session_manager.py)
  ↓
Saves to: raspberry_pi/sessions/session_*.json
  ↓
Sends to Backend via WebSocket
  ↓
Backend stores in MongoDB
  ↓
Frontend displays in "Sessions" tab
```

---

## 📝 Configuration Files

### config.py - Main Settings
```python
# Camera
CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
FPS = 30

# Hardware
BUZZER_PIN = 17
MQ3_PIN = 27

# Server
SERVER_URL = "ws://192.168.1.100:8000/ws/stream"
API_URL = "http://192.168.1.100:8000/api"

# Detection
EAR_THRESHOLD = 0.25
MAR_THRESHOLD = 0.6
PERCLOS_THRESHOLD = 0.15
DISTRACTION_THRESHOLD = 1.5
```

---

## 🚀 Running in Background

### Option 1: Screen Session
```bash
# Start screen session
screen -S dms

# Activate venv and run
source venv/bin/activate
python main.py

# Detach: Ctrl+A, then D
# Reattach: screen -r dms
```

---

### Option 2: Systemd Service
Create `/etc/systemd/system/dms.service`:
```ini
[Unit]
Description=Driver Monitoring System
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/Downloads/dms_project/raspberry_pi
ExecStart=/home/pi/Downloads/dms_project/raspberry_pi/venv/bin/python main.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable:
```bash
sudo systemctl enable dms.service
sudo systemctl start dms.service
sudo systemctl status dms.service
```

---

## 🎉 Summary

**Current Status:**
- ✅ Files transferred to Pi
- ⏳ Need to set up virtual environment
- ⏳ Need to install dependencies
- ⏳ Need to test and run

**Next Commands:**
```bash
cd ~/Downloads/dms_project/raspberry_pi
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r ../requirements_pi.txt
python main.py
```

**Expected Result:**
- DMS application starts
- Camera feed begins
- Drowsiness detection active
- Sessions can be tracked
- Events logged and sent to server

---

## 📚 Additional Resources

- **SESSION_FEATURE_SUMMARY.md** - Session feature overview
- **SESSION_FEATURE_GUIDE.md** - Complete session documentation
- **COMPLETE_SETUP_GUIDE.md** - Full setup guide
- **QUICKSTART.md** - Quick start instructions

---

**You're almost there! Just need to set up the virtual environment and install packages.** 🚀

Ready to proceed? Run the commands above!










