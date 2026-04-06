
import cv2
import mediapipe as mp
import numpy as np
import serial
import serial.tools.list_ports
import time
import sys


EAR_THRESHOLD       = 0.25   
CLOSED_FRAME_LIMIT  = 30  
BAUD_RATE = 9600    
ARDUINO_PORT        = None   


LEFT_EYE  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE = [33,  160, 158, 133, 153, 144]

def eye_aspect_ratio(landmarks, eye_indices, frame_w, frame_h):
   
    pts = []
    for idx in eye_indices:
        lm = landmarks[idx]
        pts.append(np.array([lm.x * frame_w, lm.y * frame_h]))


    A = np.linalg.norm(pts[1] - pts[5])
    B = np.linalg.norm(pts[2] - pts[4])

    C = np.linalg.norm(pts[0] - pts[3])

    ear = (A + B) / (2.0 * C)
    return ear


def find_arduino_port():

    ports = serial.tools.list_ports.comports()
    for port in ports:
        desc = port.description.lower()
        if "arduino" in desc or "usb serial" in desc or "ch340" in desc or "cp210" in desc:
            print(f"[INFO] Auto-detected Arduino on port: {port.device}")
            return port.device


    if ports:
        print(f"[WARN] No Arduino found by name. Using first available port: {ports[0].device}")
        return ports[0].device

    return None


def connect_arduino(port, baud):

    if port is None:
        port = find_arduino_port()
    if port is None:
        print("[WARN] No serial port found. Running in NO-HARDWARE mode (alerts will be on-screen only).")
        return None
    try:
        ser = serial.Serial(port, baud, timeout=1)
        time.sleep(2)  # Wait for Arduino to reset after connection
        print(f"[INFO] Connected to Arduino on {port} at {baud} baud.")
        return ser
    except serial.SerialException as e:
        print(f"[WARN] Could not connect to Arduino: {e}")
        print("[WARN] Running in NO-HARDWARE mode.")
        return None


def send_signal(ser, signal: str):

    if ser and ser.is_open:
        try:
            ser.write(signal.encode())
        except serial.SerialException as e:
            print(f"[ERROR] Serial write failed: {e}")


def draw_eye_landmarks(frame, landmarks, eye_indices, frame_w, frame_h, color):

    for idx in eye_indices:
        lm = landmarks[idx]
        x = int(lm.x * frame_w)
        y = int(lm.y * frame_h)
        cv2.circle(frame, (x, y), 2, color, -1)


def draw_overlay(frame, ear, closed_frames, alert_active, no_hardware):
 
    h, w = frame.shape[:2]


    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 90), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

    if alert_active:
        status_color = (0, 0, 255)     
        status_text  = "DROWSY! WAKE UP!"
    elif closed_frames > CLOSED_FRAME_LIMIT // 2:
        status_color = (0, 165, 255)   
        status_text  = "Eyes Closing..."
    else:
        status_color = (0, 255, 100)   
        status_text  = "Awake"

    # EAR value
    cv2.putText(frame, f"EAR: {ear:.3f}  |  Closed Frames: {closed_frames}/{CLOSED_FRAME_LIMIT}",
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

    # Status
    cv2.putText(frame, f"Status: {status_text}",
                (10, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.75, status_color, 2)

    # Hardware mode indicator
    hw_label = "NO-HARDWARE MODE" if no_hardware else "Arduino Connected"
    hw_color  = (100, 100, 255) if no_hardware else (0, 255, 150)
    cv2.putText(frame, hw_label, (w - 230, 25),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, hw_color, 1)

    # Alert flash overlay
    if alert_active:
        alert_overlay = frame.copy()
        cv2.rectangle(alert_overlay, (0, 0), (w, h), (0, 0, 255), -1)
        cv2.addWeighted(alert_overlay, 0.15, frame, 0.85, 0, frame)

    return frame


def main():
    print("=" * 50)
    print("  DrowsyGuard — Student Drowsiness Detector")
    print("=" * 50)

    
    arduino = connect_arduino(ARDUINO_PORT, BAUD_RATE)
    no_hardware = arduino is None

   
    mp_face_mesh = mp.solutions.face_mesh
    face_mesh = mp_face_mesh.FaceMesh(
        max_num_faces=1,
        refine_landmarks=True,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.6
    )


    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[ERROR] Could not open webcam. Check that it's connected.")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    closed_frames = 0
    alert_active  = False
    prev_alert    = False

    print("[INFO] Starting detection. Press 'Q' to quit.\n")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("[ERROR] Failed to read from webcam.")
                break

            frame = cv2.flip(frame, 1)  # Mirror
            h, w  = frame.shape[:2]
            rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            results = face_mesh.process(rgb)

            if results.multi_face_landmarks:
                landmarks = results.multi_face_landmarks[0].landmark

                
                left_ear  = eye_aspect_ratio(landmarks, LEFT_EYE,  w, h)
                right_ear = eye_aspect_ratio(landmarks, RIGHT_EYE, w, h)
                avg_ear   = (left_ear + right_ear) / 2.0

                
                draw_eye_landmarks(frame, landmarks, LEFT_EYE,  w, h, (0, 255, 200))
                draw_eye_landmarks(frame, landmarks, RIGHT_EYE, w, h, (0, 255, 200))

         
                if avg_ear < EAR_THRESHOLD:
                    closed_frames += 1
                else:
                    closed_frames = 0
                    alert_active  = False

                if closed_frames >= CLOSED_FRAME_LIMIT:
                    alert_active = True


                if alert_active != prev_alert:
                    send_signal(arduino, "1" if alert_active else "0")
                    if alert_active:
                        print(f"[ALERT] Drowsiness detected! EAR={avg_ear:.3f}")
                    else:
                        print(f"[INFO]  Alert cleared. EAR={avg_ear:.3f}")
                prev_alert = alert_active

                frame = draw_overlay(frame, avg_ear, closed_frames, alert_active, no_hardware)

            else:
             
                cv2.putText(frame, "No face detected — move into frame",
                            (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)

            cv2.imshow("DrowsyGuard", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                print("[INFO] Quitting...")
                break

    finally:
        
        send_signal(arduino, "0")
        cap.release()
        cv2.destroyAllWindows()
        face_mesh.close()
        if arduino and arduino.is_open:
            arduino.close()
            print("[INFO] Serial connection closed.")
        print("[INFO] DrowsyGuard stopped.")


if __name__ == "__main__":
    main()
