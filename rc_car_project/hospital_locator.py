import threading
import requests
import time
from flask import Flask, render_template_string, request
import logging

# Mute Flask so it doesn't spam your terminal every 3 seconds
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

app = Flask(__name__)

# --- GLOBAL VARIABLES ---
current_lat = None
current_lon = None
last_gps_time = 0

# --- MOBILE GPS TRACKER PAGE ---
HTML_MOBILE = """
<!DOCTYPE html>
<html>
<head><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="font-family: Arial; text-align: center; margin-top: 50px; background: #222; color: white;">
    <h2>🚨 Rover Rescue Link</h2>
    <h3 id="status" style="color: yellow;">Waiting for GPS...</h3>
    <p>Leave this page open on your phone.</p>
    <script>
        let lastLat = 0.0;
        let lastLon = 0.0;
        let isConnected = false;

        function sendGPS(lat, lon) {
            fetch('/update_gps', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({latitude: lat, longitude: lon})
            }).catch(err => console.log("Network error"));
        }

        if (navigator.geolocation) {
            navigator.geolocation.watchPosition(
                function(position) {
                    lastLat = position.coords.latitude;
                    lastLon = position.coords.longitude;
                    isConnected = true;
                    document.getElementById('status').innerText = "✅ GPS Linked to Rover!";
                    document.getElementById('status').style.color = "#00ff00";
                },
                function(error) { 
                    document.getElementById('status').innerText = "❌ Error: Allow Location!"; 
                    document.getElementById('status').style.color = "red";
                },
                { enableHighAccuracy: true, maximumAge: 0 }
            );
        }

        setInterval(function() {
            if (isConnected) sendGPS(lastLat, lastLon);
        }, 3000);
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    return render_template_string(HTML_MOBILE)


@app.route('/update_gps', methods=['POST'])
def update_gps():
    global current_lat, current_lon, last_gps_time
    data = request.json
    current_lat = data.get('latitude')
    current_lon = data.get('longitude')
    last_gps_time = time.time()
    return "OK", 200


def start_gps_server():
    """Starts the Flask server for the phone to connect to"""
    print("📱 [GPS SERVER] Started! Connect phone to: http://<YOUR_LAPTOP_IP>:5000")
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)


## --- HOSPITAL SEARCH LOGIC ---
# --- HOSPITAL SEARCH LOGIC ---
def _search_thread(robot_state):
    global current_lat, current_lon, last_gps_time

    if time.time() - last_gps_time > 15 or current_lat is None:
        robot_state["hospital_status"] = "ERROR: Phone Not Connected"
        print("❌ [HOSPITAL] Search failed: No active GPS data from phone.")
        return

    robot_state["hospital_status"] = "SEARCHING..."
    print(f"\n🏥 [HOSPITAL] Emergency requested! Searching near Lat:{current_lat}, Lon:{current_lon}...")

    overpass_url = "http://overpass-api.de/api/interpreter"
    current_radius = 4000
    max_radius = 20000
    retry_count = 0

    # --- NEW: The "ID Card" so the server doesn't block us with a 406 Error ---
    headers = {
        'User-Agent': 'RoverEmergencySystem/1.0 (Student Graduation Project)'
    }

    while current_radius <= max_radius:
        query = f'[out:json][timeout:10];node["amenity"="hospital"](around:{current_radius},{current_lat},{current_lon});out;'
        try:
            # --- NEW: Pass the headers into the request ---
            response = requests.get(overpass_url, params={'data': query}, headers=headers, timeout=15)

            if response.status_code == 200:
                data = response.json()
                if 'elements' in data and len(data['elements']) > 0:
                    h_info = data['elements'][0]
                    h_name = h_info.get('tags', {}).get('name', 'Unknown Hospital')
                    if h_name == 'Unknown Hospital' and 'name:ar' in h_info.get('tags', {}):
                        h_name = h_info['tags']['name:ar']

                    robot_state["hospital_status"] = "FOUND"

                    # --- NEW: OpenCV Arabic Fix ---
                    # Check if the name has non-English characters
                    if not h_name.isascii():
                        # Send a clean English string to the OpenCV dashboard
                        robot_state["hospital_name"] = "Hospital (Check Terminal)"
                    else:
                        # If it's English, send the normal name
                        robot_state["hospital_name"] = h_name
                    # ------------------------------

                    print(f"✅ [HOSPITAL] Found: {h_name} at {current_radius}m radius!")

                    link = f"https://www.google.com/maps/dir/{current_lat},{current_lon}/{h_info['lat']},{h_info['lon']}"
                    print(f"📍 Route Link: {link}")
                    return
                else:
                    print(f"🔄 [HOSPITAL] No hospital at {current_radius}m. Expanding search...")
                    current_radius += 2000
                    retry_count = 0

            elif response.status_code == 429:
                retry_count += 1
                print(f"⚠️ [HOSPITAL] Map server is busy. Retrying... ({retry_count}/3)")
                time.sleep(2)
                if retry_count >= 3:
                    break  # Break out of the loop and trigger the Failsafe
            else:
                print(f"❌ [HOSPITAL] API Error {response.status_code}")
                break  # Break out of the loop and trigger the Failsafe

        except Exception as e:
            print(f"❌ [HOSPITAL] Connection failed: {e}")
            break  # Break out of the loop and trigger the Failsafe

    # =========================================================================
    # THE CREATIVE FAILSAFE: If the API fails or finds nothing, do this instead!
    # =========================================================================
    robot_state["hospital_status"] = "MAPS FALLBACK"
    robot_state["hospital_name"] = "Check Terminal Link"

    # This magic link forces Google Maps to search for the nearest hospital
    # relative to the car's current coordinates without needing an API!
    fallback_link = f"https://www.google.com/maps/search/hospital/@{current_lat},{current_lon},14z"

    print("\n⚠️ [HOSPITAL] Server failed or no hospitals in 20km radius.")
    print("🚑 [FAILSAFE] Generated a direct Google Maps Area Search:")
    print(f"📍 Click Here: {fallback_link}\n")


def trigger_emergency_search(robot_state):
    """Spawns a background thread so the car doesn't freeze during the search"""
    if robot_state.get("hospital_status") == "SEARCHING...":
        return  # Prevent duplicate searches if user spams 'E'

    t = threading.Thread(target=_search_thread, args=(robot_state,), daemon=True)
    t.start()