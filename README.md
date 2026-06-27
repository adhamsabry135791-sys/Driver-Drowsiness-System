# 🚗 Drowsiness-Controlled Robot Car & Smart Bracelet System

An advanced IoT and Computer Vision project designed to detect driver drowsiness and trigger a multi-layered autonomous emergency system. The system consists of a WiFi-controlled robot car, a wearable smart bracelet for haptic feedback, and a Python-based control center.

## 🛠️ Hardware Setup

The hardware configuration is designed to be plug-and-play. You only need two microcontrollers:

1. **The Robot Car (ESP32):** * Open the `esp_code` folder.
   * Upload the code to your ESP32 board mounted on the car.
2. **The Smart Bracelet (ESP32-C3):**
   * Open the `bracelet` folder.
   * Upload the code to your ESP32-C3 Super Mini board.

*Note: Ensure both ESP boards and your computer are connected to the same WiFi network.*

---

## 🧠 Software Architecture (The Python Brain)

The Python control center is the core of this project. It handles real-time video processing, network communication, and asynchronous hardware control. 

### Key Python Components:

* **Computer Vision (`detector.py` & OpenCV):** Captures live webcam feed and uses AI to analyze facial landmarks (PERCLOS). It continuously evaluates if the driver's eyes are closed for a dangerous duration.
* **WebSocket Protocol (`ws://`):** Maintains a persistent, full-duplex, zero-latency connection with the main Robot Car. This allows instant transmission of motor PWM signals (W, A, S, D) and continuous reception of telemetry data (RPM, Distance).
* **Asynchronous HTTP Requests:** Communicates with the Smart Bracelet. When the AI detects sleep, a background thread sends an HTTP GET request (`/on`) to the bracelet's IP, triggering the vibration motors without interrupting or lagging the camera feed.
* **GPS Server (`hospital_locator.py`):** Runs a local Flask server in a separate thread. If a critical drowsiness event occurs, it triggers an automatic search for the nearest hospitals.
* **Multi-threading:** The script runs several parallel threads (WebSockets, GPS server, Heartbeat, and HTTP requests) to ensure the video feed processing remains smooth and the UI does not freeze.

### ⚙️ Configuration
Before running the Python script, you must update the IP addresses printed by your ESP boards into the Python code:
```python
ESP_WEBSOCKET_URL = "ws://YOUR_CAR_IP:81"
BRACELET_IP = "YOUR_BRACELET_IP"
