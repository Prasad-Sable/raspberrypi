"""
Quick camera test for the Pi client.
"""
import cv2

print("=" * 50)
print("Camera Detection Test")
print("=" * 50)

# Test indices 0-4
found = []
for i in range(5):
    cap = cv2.VideoCapture(i)
    if cap.isOpened():
        ret, frame = cap.read()
        if ret and frame is not None:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = cap.get(cv2.CAP_PROP_FPS)
            found.append(i)
            print(f"✅ Camera {i}: {w}x{h} @ {fps:.1f}fps")
        cap.release()
    else:
        print(f"❌ Camera {i}: not available")

if not found:
    print("\nNo cameras detected.")
    print("Check USB connection, permissions, and try a different port.")
else:
    print(f"\nRecommended CAMERA_INDEX: {found[0]}")

print("=" * 50)

