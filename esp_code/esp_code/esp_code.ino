#include <WiFi.h>
#include <WebServer.h>
#include <NewPing.h>

// ==========================================
// 1. تعريف الأطراف (Pinout)
// ==========================================
// المحركات
#define ENA 33 
#define IN1 25
#define IN2 32
#define ENB 4 
#define IN3 16
#define IN4 17

// حساسات الألتراسونيك
#define TRIG_FR 13
#define ECHO_FR 19
#define TRIG_R  14
#define ECHO_R  18
#define TRIG_FL 26
#define ECHO_FL 23
#define TRIG_L  27
#define ECHO_L  22

// البازر (تم النقل لطرف 5 لحل مشكلة التعليق)
#define BUZZER_PIN 5

// ==========================================
// 2. إعدادات النظام والواي فاي
// ==========================================
#define MAX_DIST 400
#define SAFE_DIST 25 // مسافة الخطر 25 سم

NewPing sonarFR(TRIG_FR, ECHO_FR, MAX_DIST);
NewPing sonarR(TRIG_R, ECHO_R, MAX_DIST);
NewPing sonarFL(TRIG_FL, ECHO_FL, MAX_DIST);
NewPing sonarL(TRIG_L, ECHO_L, MAX_DIST);

const char* ssid = "RoboCar_WiFi";
const char* password = "password123";
WebServer server(80);

int currentSpeed = 200; // السرعة الافتراضية

// ==========================================
// 3. واجهة المستخدم (HTML & CSS & JS)
// ==========================================
const char* HTML_PAGE = R"=====(
<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
  <title>Smart RoboCar</title>
  <style>
    body { font-family: Arial; text-align: center; background-color: #1e1e1e; color: #fff; margin: 0; padding: 20px; touch-action: manipulation; }
    h2 { color: #00e676; }
    .grid { display: grid; grid-template-columns: 80px 80px 80px; justify-content: center; gap: 15px; margin: 30px 0; }
    .btn { background-color: #333; color: white; border: 2px solid #555; border-radius: 15px; width: 80px; height: 80px; font-size: 30px; cursor: pointer; user-select: none; -webkit-tap-highlight-color: transparent; }
    .btn:active { background-color: #00e676; transform: scale(0.95); }
    .slider-container { margin: 20px auto; width: 80%; max-width: 300px; }
    input[type=range] { width: 100%; }
    .buzzer-btn { background-color: #ff3b30; color: white; border: none; border-radius: 10px; padding: 15px 40px; font-size: 20px; font-weight: bold; margin-top: 10px; width: 80%; max-width: 300px;}
    .buzzer-btn:active { background-color: #cc0000; }
  </style>
</head>
<body>
  <h2>🚗 Smart RoboCar</h2>
  
  <div class="slider-container">
    <label>⚡ Speed: <span id="speedVal">200</span></label><br>
    <input type="range" id="speed" min="100" max="255" value="200" oninput="changeSpeed(this.value)">
  </div>

  <div class="grid">
    <div></div>
    <button class="btn" onmousedown="sendCmd('F')" onmouseup="sendCmd('S')" ontouchstart="sendCmd('F')" ontouchend="sendCmd('S')">▲</button>
    <div></div>
    <button class="btn" onmousedown="sendCmd('L')" onmouseup="sendCmd('S')" ontouchstart="sendCmd('L')" ontouchend="sendCmd('S')">◄</button>
    <button class="btn" onmousedown="sendCmd('B')" onmouseup="sendCmd('S')" ontouchstart="sendCmd('B')" ontouchend="sendCmd('S')">▼</button>
    <button class="btn" onmousedown="sendCmd('R')" onmouseup="sendCmd('S')" ontouchstart="sendCmd('R')" ontouchend="sendCmd('S')">►</button>
  </div>

  <button class="buzzer-btn" onmousedown="buzz(1)" onmouseup="buzz(0)" ontouchstart="buzz(1)" ontouchend="buzz(0)">🚨 HORN (Buzzer)</button>

  <script>
    function sendCmd(cmd) { fetch('/cmd?dir=' + cmd); }
    function changeSpeed(val) { document.getElementById('speedVal').innerText = val; fetch('/speed?v=' + val); }
    function buzz(state) { fetch('/buzzer?s=' + state); }
  </script>
</body>
</html>
)=====";

// ==========================================
// 4. الإعدادات الأولية (Setup)
// ==========================================
void setup() {
  Serial.begin(115200);

  // إعداد الأطراف
  pinMode(ENA, OUTPUT); pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT); pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);
  
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW); // ضمان إغلاق البازر
  
  stopMotors();

  // تشغيل الواي فاي
  WiFi.softAP(ssid, password);
  Serial.print("\nAP IP address: ");
  Serial.println(WiFi.softAPIP());

  // إعداد مسارات السيرفر
  server.on("/", []() { server.send(200, "text/html", HTML_PAGE); });
  
  server.on("/cmd", []() { 
    char dir = server.arg("dir")[0];
    handleMovement(dir);
    server.send(200, "text/plain", "OK"); 
  });
  
  server.on("/speed", []() { 
    currentSpeed = server.arg("v").toInt(); 
    server.send(200, "text/plain", "OK"); 
  });

  server.on("/buzzer", []() { 
    int state = server.arg("s").toInt(); 
    digitalWrite(BUZZER_PIN, state);
    server.send(200, "text/plain", "OK"); 
  });

  server.begin();
}

void loop() {
  server.handleClient();
}

// ==========================================
// 5. منطق الحركة وتفادي العقبات (Core Logic)
// ==========================================
void handleMovement(char dir) {
  if (dir == 'S') { stopMotors(); return; }
  
  if (dir == 'F') { // للأمام: التحقق من الحساسين الأماميين
    int dFL = sonarFL.ping_cm(); delay(30);
    int dFR = sonarFR.ping_cm();
    if(dFL == 0) dFL = MAX_DIST; // 0 تعني مسافة آمنة أو خارج النطاق
    if(dFR == 0) dFR = MAX_DIST;

    if (dFL < SAFE_DIST || dFR < SAFE_DIST) {
      Serial.println("Obstacle Front! Stop.");
      stopMotors(); return;
    }
    moveForward();
  }
  else if (dir == 'L') { // لليسار: التحقق من حساس اليسار
    int dL = sonarL.ping_cm();
    if(dL == 0) dL = MAX_DIST;

    if (dL < SAFE_DIST) {
      Serial.println("Obstacle Left! Stop.");
      stopMotors(); return;
    }
    turnLeft();
  }
  else if (dir == 'R') { // لليمين: التحقق من حساس اليمين
    int dR = sonarR.ping_cm();
    if(dR == 0) dR = MAX_DIST;

    if (dR < SAFE_DIST) {
      Serial.println("Obstacle Right! Stop.");
      stopMotors(); return;
    }
    turnRight();
  }
  else if (dir == 'B') { // للخلف: بدون حساسات
    moveBackward();
  }
}

// دوال التحكم الفيزيائي في المحركات
void moveForward() {
   digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW); 
  digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH); 
  analogWrite(ENA, currentSpeed); analogWrite(ENB, currentSpeed);

}
void moveBackward() {
   digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH); 
  digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW); 
  analogWrite(ENA, currentSpeed); analogWrite(ENB, currentSpeed);
  
}
void turnRight() {
 

  digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH);
  digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH);
  analogWrite(ENA, currentSpeed); analogWrite(ENB, currentSpeed);
}
void turnLeft() {
 
  digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW);
  digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW);
  analogWrite(ENA, currentSpeed); analogWrite(ENB, currentSpeed);
}
void stopMotors() {
  digitalWrite(IN1, LOW); digitalWrite(IN2, LOW);
  digitalWrite(IN3, LOW); digitalWrite(IN4, LOW);
  analogWrite(ENA, 0); analogWrite(ENB, 0);
}