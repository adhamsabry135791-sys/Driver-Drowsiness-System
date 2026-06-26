#include <WiFi.h>
#include <WebServer.h>

const char* ssid = "Smart_car";       
const char* password = "12345678";   

#define MOTOR_PIN 3 

WebServer server(80);

void setup() {
  Serial.begin(115200);
  pinMode(MOTOR_PIN, OUTPUT);
  digitalWrite(MOTOR_PIN, LOW); 

  Serial.println("\n--- Smart Bracelet Server ---");
  Serial.print("Connecting to WiFi: ");
  Serial.println(ssid);
  
  WiFi.mode(WIFI_STA);
  WiFi.setTxPower(WIFI_POWER_8_5dBm);
  WiFi.begin(ssid, password);
  
  
  while (WiFi.status() != WL_CONNECTED) { 
    delay(500); 
    Serial.print("."); 
  }

  Serial.println("\nWiFi Connected Successfully!");
  Serial.print(">>> BRACELET IP ADDRESS: ");
  Serial.println(WiFi.localIP()); // 

  server.on("/on", []() {
    digitalWrite(MOTOR_PIN, HIGH);
    Serial.println("Command Received: MOTORS ON 📳");
    server.send(200, "text/plain", "Vibration Started");
  });

 
  server.on("/off", []() {
    digitalWrite(MOTOR_PIN, LOW);
    Serial.println("Command Received: MOTORS OFF 🛑");
    server.send(200, "text/plain", "Vibration Stopped");
  });

  server.begin();
  Serial.println("Server is listening...");
}

void loop() {

  server.handleClient(); 
}