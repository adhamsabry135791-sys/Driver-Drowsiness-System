import cv2
import numpy as np
import math
import os

# --- Physical Vehicle Settings ---
# Enter wheel radius in meters (e.g., 3.25 cm = 0.0325 m)
WHEEL_RADIUS_M = 0.0325
MAX_SAFE_RPM = 160.0  # Must match the value in your main.py


def calculate_velocity(rpm):
    """Convert RPM to meters/second (m/s)"""
    if rpm == 0:
        return 0.0
    # V = (RPM * 2 * pi * r) / 60
    velocity = (rpm * 2 * math.pi * WHEEL_RADIUS_M) / 60.0
    return round(velocity, 2)


def update_display(robot_state, pressed_keys):
    """
    Creates and updates a professional OpenCV dashboard window.
    """
    board = np.zeros((450, 650, 3), dtype=np.uint8)

    # --- استخراج حالة الذكاء الاصطناعي والطوارئ ---
    is_locked = robot_state.get("alarm_locked", False)
    is_drowsy = robot_state.get("is_drowsy", False)

    # =========================================================================
    # 🔴 شاشة الطوارئ (تظهر فقط عندما ينام السائق ويتم قفل النظام)
    # =========================================================================
    if is_locked:
        board[:] = (0, 0, 180)  # خلفية حمراء داكنة للتحذير (BGR)

        # عنوان الطوارئ
        cv2.putText(board, "EMERGENCY: SYSTEM LOCKED!", (50, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
        cv2.putText(board, "DROWSINESS DETECTED. AUTO-BRAKING ENGAGED.", (55, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 255), 2)

        # صندوق التعليمات
        cv2.rectangle(board, (80, 180), (570, 320), (0, 0, 100), -1)
        cv2.rectangle(board, (80, 180), (570, 320), (255, 255, 255), 2)

        cv2.putText(board, "TO UNLOCK VEHICLE:", (100, 220), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.putText(board, "1. WAKE UP (Open Your Eyes)", (100, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(board, "2. PRESS 'SPACEBAR'", (100, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        # حالة العين المباشرة (عشان يعرف ليه الـ Space مش راضي يشتغل لو عينه لسه مقفولة)
        eye_text = "EYES CLOSED (Cannot Unlock)" if is_drowsy else "EYES OPEN (Ready to Unlock!)"
        eye_color = (0, 100, 255) if is_drowsy else (0, 255, 0)
        cv2.putText(board, f"Live AI Status: {eye_text}", (100, 370), cv2.FONT_HERSHEY_SIMPLEX, 0.7, eye_color, 2)

    # =========================================================================
    # 🟢 الداشبورد الطبيعي (يظهر في وضع القيادة الطبيعي)
    # =========================================================================
    else:
        board[:] = (25, 25, 25)  # Background color (BGR)

        connected = robot_state.get("connected", False)
        rpm = robot_state.get("rpm", 0.0)
        velocity = calculate_velocity(rpm)

        is_safe_mode = robot_state.get("safe_mode", False)
        is_speeding = is_safe_mode and (rpm > MAX_SAFE_RPM)

        # --- 1. Top Header ---
        cv2.rectangle(board, (0, 0), (650, 60), (40, 30, 20), -1)  # Header background
        cv2.putText(board, "ROVER TELEMETRY SYS v2.0", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 200, 100), 2)

        # Connection indicator light
        status_text = "ONLINE" if connected else "OFFLINE"
        status_color = (0, 255, 0) if connected else (0, 0, 255)
        cv2.circle(board, (530, 30), 10, status_color, -1)
        cv2.putText(board, status_text, (550, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.6, status_color, 2)

        # --- 2. Velocity Card ---
        cv2.rectangle(board, (20, 80), (310, 200), (40, 40, 40), -1)  # Card background
        cv2.rectangle(board, (20, 80), (310, 200), (100, 100, 100), 1)  # Card border
        cv2.putText(board, "VELOCITY", (35, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)

        vel_color = (0, 0, 255) if is_speeding else (0, 255, 255)
        cv2.putText(board, f"{velocity} m/s", (35, 160), cv2.FONT_HERSHEY_SIMPLEX, 1.2, vel_color, 3)
        cv2.putText(board, f"Engine RPM: {rpm}", (35, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        # --- 3. Safe Mode Card ---
        cv2.rectangle(board, (330, 80), (630, 200), (40, 40, 40), -1)
        cv2.rectangle(board, (330, 80), (630, 200), (100, 100, 100), 1)
        cv2.putText(board, "SYSTEM STATE", (345, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)

        if is_safe_mode:
            if is_speeding:
                cv2.putText(board, "AUTO-BRAKING!", (345, 160), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                cv2.putText(board, "WARNING: HIGH SPEED DETECTED", (345, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 140, 255), 1)
            else:
                cv2.putText(board, "SAFE MODE: ON", (345, 160), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.putText(board, "Speed Restricted", (345, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1)
        else:
            cv2.putText(board, "NORMAL DRIVE", (345, 160), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
            cv2.putText(board, "Full Power Available", (345, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)

        # --- 4. Inputs Card ---
        cv2.rectangle(board, (20, 220), (450, 320), (40, 40, 40), -1)
        cv2.rectangle(board, (20, 220), (450, 320), (100, 100, 100), 1)
        cv2.putText(board, "ACTIVE CONTROLS", (35, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)

        keys_str = " + ".join([k.upper() for k in pressed_keys]) if pressed_keys else "IDLE"
        cv2.putText(board, f"[ {keys_str} ]", (35, 295), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 150, 255), 2)

        # --- مؤشر حالة الذكاء الاصطناعي أثناء القيادة ---
        ai_status = "DRIVER SLEEPING!" if is_drowsy else "Driver Awake"
        ai_color = (0, 165, 255) if is_drowsy else (0, 200, 0)
        cv2.putText(board, f"AI: {ai_status}", (260, 310), cv2.FONT_HERSHEY_SIMPLEX, 0.5, ai_color, 1)

        # --- 5. Image Overlay ---
        img_path = "car.png"
        if os.path.exists(img_path):
            try:
                car_img = cv2.imread(img_path)
                car_img = cv2.resize(car_img, (150, 150))
                board[250:400, 480:630] = car_img
            except Exception as e:
                cv2.putText(board, "IMG ERROR", (480, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        else:
            cv2.rectangle(board, (480, 250), (630, 400), (50, 50, 50), -1)
            cv2.putText(board, "No car.png", (505, 330), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
            # --- 6. Emergency Rescue Panel ---
            h_status = robot_state.get("hospital_status", "IDLE")
            if h_status != "IDLE":
                cv2.rectangle(board, (20, 330), (450, 410), (30, 30, 40), -1)
                cv2.rectangle(board, (20, 330), (450, 410), (0, 100, 255), 1)
                cv2.putText(board, "EMERGENCY RESCUE SYS", (35, 355), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 150, 255), 1)

                if h_status == "SEARCHING...":
                    cv2.putText(board, "Locating Nearest Hospital...", (35, 385), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                                (0, 255, 255), 2)
                elif h_status == "FOUND":
                    h_name = robot_state.get("hospital_name", "")
                    cv2.putText(board, "ROUTE FOUND:", (35, 380), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
                    cv2.putText(board, h_name, (35, 400), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                elif h_status.startswith("ERROR"):
                    cv2.putText(board, h_status, (35, 385), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        # Bottom Tooltips
                # Bottom Tooltips
                cv2.putText(board, "Press 'Q' Exit | 'Space' Unlock | 'E' Hospital SOS", (20, 430),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (100, 100, 100), 1)
    # Display the dashboard
    cv2.imshow("Dashboard", board)
