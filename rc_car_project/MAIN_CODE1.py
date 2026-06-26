import cv2
import websocket
import threading
import json
import time
import urllib.request
from pynput import keyboard
from detector import DrowsinessDetector
import dashboard
import hospital_locator

# ==========================================
# SYSTEM TOGGLE: Set to False to test without ESP32
HARDWARE_CONNECTED =True
BRACELET_CONNECTED = True
BRACELET_IP = "192.168.137.153"  # ⚠️ حط آي بي الأسورة هناااااااا


# ==========================================


def set_bracelet(state):
    if not BRACELET_CONNECTED:
        return

    def send_req():
        try:
            urllib.request.urlopen(f"http://{BRACELET_IP}/{state}", timeout=1)
        except Exception:
            pass

    threading.Thread(target=send_req, daemon=True).start()


def send_heartbeat():
    while True:
        if robot_state["connected"] and ws_app is not None:
            try:
                ws_app.send("P")
            except Exception:
                pass
        time.sleep(0.5)


# --- CONFIGURATION ---
ESP_WEBSOCKET_URL = "ws://192.168.137.62:81"  #   العربيةةةة
MAX_SAFE_RPM = 160.0
TARGET_SAFE_RPM = 85.0

robot_state = {
    "connected": False,
    "rpm": 0.0,
    "distance": 0,
    "safe_mode": False,
    "is_drowsy": False,
    "alarm_locked": False,
    "hospital_status": "IDLE",
    "hospital_name": ""
}

pressed_keys = set()
ws_app = None
forward_speed = 170
speed_step = 10


# --- WEBSOCKET EVENT HANDLERS ---
def on_message(ws, message):
    global forward_speed
    if message.startswith("RPM:"):
        try:
            rpm_str = message.split(":")[1]
            robot_state["rpm"] = float(rpm_str)

            if robot_state.get("safe_mode", False) and 'w' in pressed_keys and not robot_state["alarm_locked"]:
                if robot_state["rpm"] > MAX_SAFE_RPM:
                    forward_speed = max(130, forward_speed - 5)
                    safe_ws_send(f"V{forward_speed}")
                    print(f"🛡️ [SAFE GOVERNOR] Reducing PWM to: {forward_speed}")
        except ValueError:
            pass


def on_error(ws, error):
    print(f"⚠️ [NETWORK ERROR]: {error}")


def on_close(ws, close_status_code, close_msg):
    robot_state["connected"] = False


def on_open(ws):
    robot_state["connected"] = True


def run_websocket():
    global ws_app
    while True:
        try:
            print("🌐 [NETWORK] Connecting to Main Robot...")
            ws_app = websocket.WebSocketApp(ESP_WEBSOCKET_URL,
                                            on_open=on_open,
                                            on_message=on_message,
                                            on_error=on_error,
                                            on_close=on_close)
            ws_app.run_forever(ping_interval=10, ping_timeout=5)
        except Exception:
            pass

        robot_state["connected"] = False
        time.sleep(3)


def safe_ws_send(command):
    if HARDWARE_CONNECTED:
        if robot_state["connected"] and ws_app is not None:
            try:
                ws_app.send(command)
            except Exception:
                pass


# --- KEYBOARD STATE ---
last_sent_char = 'S'


def evaluate_and_send_command():
    global last_sent_char
    if HARDWARE_CONNECTED and (not robot_state["connected"] or ws_app is None):
        return

    if robot_state["alarm_locked"]:
        return

    char_to_send = 'S'

    if 'w' in pressed_keys and 'd' in pressed_keys:
        char_to_send = 'Q'
    elif 'w' in pressed_keys and 'a' in pressed_keys:
        char_to_send = 'E'
    elif 's' in pressed_keys and 'd' in pressed_keys:
        char_to_send = 'C'
    elif 's' in pressed_keys and 'a' in pressed_keys:
        char_to_send = 'Z'
    elif 'w' in pressed_keys:
        char_to_send = 'F'
    elif 's' in pressed_keys:
        char_to_send = 'B'
    elif 'a' in pressed_keys:
        char_to_send = 'L'
    elif 'd' in pressed_keys:
        char_to_send = 'R'

    if char_to_send != last_sent_char:
        safe_ws_send(char_to_send)
        last_sent_char = char_to_send


# --- KEYBOARD EVENT HANDLERS ---
def on_press(key):
    global forward_speed

    if HARDWARE_CONNECTED and (not robot_state["connected"] or ws_app is None):
        pass

        # زرار الإفاقة وإلغاء الخطر
    if key == keyboard.Key.space:
        if robot_state["alarm_locked"]:
            if not robot_state["is_drowsy"]:
                robot_state["alarm_locked"] = False
                forward_speed = 170
                ai_detector.reset_perclos()
                print("✅ [SYSTEM] Awake confirmed. System Unlocked!")
                set_bracelet("off")  # إيقاف الأسورة
                safe_ws_send("M")
                safe_ws_send(f"V{forward_speed}")
            else:
                print("⚠️ [SYSTEM] Cannot unlock! AI still detects eyes closed.")
        return

    try:
        char = key.char.lower()

        # تجربة الأسورة يدوياً بحرف الـ G
        if char == 'g':
            if 'g' not in pressed_keys:
                pressed_keys.add('g')
                print("📳 [TEST] Bracelet Vibration ON!")
                set_bracelet("on")

        if robot_state["alarm_locked"]:
            return

        if char == 'h':
            forward_speed = min(255, forward_speed + speed_step)
            safe_ws_send(f"V{forward_speed}")

        elif char == 'l':
            forward_speed = max(180, forward_speed - speed_step)
            safe_ws_send(f"V{forward_speed}")

        elif char == 'z':
            if 'z' not in pressed_keys:
                pressed_keys.add('z')
                robot_state["safe_mode"] = not robot_state["safe_mode"]

        elif char == 'e':
            if 'e' not in pressed_keys:
                pressed_keys.add('e')
                hospital_locator.trigger_emergency_search(robot_state)

        elif char == 'p':
            if 'p' not in pressed_keys:
                pressed_keys.add('p')
                safe_ws_send("H")

        elif char in ['w', 'a', 's', 'd']:
            if char not in pressed_keys:
                pressed_keys.add(char)
                evaluate_and_send_command()

    except AttributeError:
        pass


def on_release(key):
    try:
        char = key.char.lower()

        # إيقاف الأسورة لما تشيل إيدك من الـ G
        if char == 'g':
            if 'g' in pressed_keys:
                pressed_keys.remove('g')
                print("🛑 [TEST] Bracelet Vibration OFF!")
                set_bracelet("off")

        if char in ['w', 'a', 's', 'd']:
            if char in pressed_keys:
                pressed_keys.remove(char)
                evaluate_and_send_command()
        if char == 'p':
            if 'p' in pressed_keys:
                pressed_keys.remove('p')
                safe_ws_send("M")
        if char == 'z':
            if 'z' in pressed_keys:
                pressed_keys.remove('z')
        if char == 'e':
            if 'e' in pressed_keys:
                pressed_keys.remove('e')
    except AttributeError:
        pass


# --- MAIN EXECUTION ---
if __name__ == "__main__":
    gps_thread = threading.Thread(target=hospital_locator.start_gps_server, daemon=True)
    gps_thread.start()

    if HARDWARE_CONNECTED:
        heartbeat_thread = threading.Thread(target=send_heartbeat, daemon=True)
        heartbeat_thread.start()

        ws_thread = threading.Thread(target=run_websocket, daemon=True)
        ws_thread.start()

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

    ai_detector = DrowsinessDetector()
    cap = cv2.VideoCapture(0)

    print("System Running.")
    print("Press 'g' (and hold) to test Bracelet Vibration manually.")
    print("Press 'ESC' to exit the system.")

    frame_counter = 0
    last_alarm_time = 0
    while True:
        ret, frame = cap.read()
        if not ret: break

        frame_counter += 1

        if frame_counter % 2 == 0:
            frame, is_drowsy = ai_detector.process_frame(frame)
            robot_state["is_drowsy"] = is_drowsy

            # --- هنا بيحصل التشغيل الأوتوماتيكي للأسورة ---
            if robot_state["safe_mode"] and is_drowsy and not robot_state["alarm_locked"]:
                robot_state["alarm_locked"] = True
                print("🚨 [CRITICAL] DROWSINESS DETECTED! SYSTEM LOCKED.")
                print("📳 [ALARM] Activating Bracelet Vibration!")
                set_bracelet("on")  # تشغيل الأسورة وقت الخطر
                hospital_locator.trigger_emergency_search(robot_state)

            cv2.imshow("Live Camera Feed", frame)

            try:
                dashboard.update_display(robot_state, pressed_keys)
            except Exception:
                pass

        current_time = time.time()
        if robot_state["alarm_locked"] and (current_time - last_alarm_time > 0.1):
            if robot_state.get("connected", False) or not HARDWARE_CONNECTED:
                safe_ws_send("H")
                if forward_speed > 130:
                    forward_speed -= 20
                    safe_ws_send(f"V{int(forward_speed)}")
                else:
                    if last_sent_char != 'S':
                        safe_ws_send("S")
                        last_sent_char = 'S'
            last_alarm_time = current_time

        # الخروج من البرنامج بزرار ESC
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cap.release()
    cv2.destroyAllWindows()
    if ws_app: ws_app.close()