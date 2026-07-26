/*
  Cold Storage Monitoring System - ESP32 Wokwi Simulator Sketch
  Academic Practical Assessment (SIH 2026)
  
  This sketch simulates an IoT node in a cold storage chamber.
  It reads:
    - Temperature & Humidity from a DHT22 sensor.
    - Door State from a Slide Switch (simulating magnet switch).
  It controls:
    - Green LED: Safe operation indicator.
    - Red LED: Alarm state indicator.
    - Active Buzzer: Sounds during alarm events.
  It outputs:
    - JSON-formatted telemetry on Serial for data collection.
*/

#include "DHT.h"

// Hardware Pin Definitions
#define DHTPIN 15          // DHT22 data pin
#define DHTTYPE DHT22      // DHT 22 (AM2302)
#define LED_GREEN 2        // GPIO 2 for Green LED (Safe)
#define LED_RED 4          // GPIO 4 for Red LED (Alarm)
#define BUZZER_PIN 5       // GPIO 5 for Piezo Buzzer
#define DOOR_SWITCH_PIN 18 // GPIO 18 for Slide Switch (Door Sensor)

DHT dht(DHTPIN, DHTTYPE);

// Configuration Constants
const float TEMP_MIN_SAFE = 0.0;
const float TEMP_MAX_SAFE = 5.0;
const float TEMP_MIN_VALID = -20.0;
const float TEMP_MAX_VALID = 20.0;

unsigned long lastReadTime = 0;
const unsigned long readInterval = 2000; // 2 seconds between updates

void setup() {
  Serial.begin(115200);
  Serial.println("Initializing Cold Storage IoT Chamber Node...");

  // Initialize Sensors & Outputs
  dht.begin();
  
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(DOOR_SWITCH_PIN, INPUT_PULLUP); // LOW = Door Closed, HIGH = Door Open

  // Initial State: Show indicator check
  digitalWrite(LED_GREEN, HIGH);
  digitalWrite(LED_RED, HIGH);
  delay(500);
  digitalWrite(LED_GREEN, LOW);
  digitalWrite(LED_RED, LOW);
}

void loop() {
  unsigned long currentMillis = millis();

  // Run tasks every 2 seconds (non-blocking)
  if (currentMillis - lastReadTime >= readInterval) {
    lastReadTime = currentMillis;

    // Read Sensors
    float temperature = dht.readTemperature();
    float humidity = dht.readHumidity();
    int switchState = digitalRead(DOOR_SWITCH_PIN);
    
    // Switch state LOW means contact closed (CLOSED), HIGH means OPEN
    String doorState = (switchState == LOW) ? "CLOSED" : "OPEN";

    // Validate sensor read
    bool isSensorValid = !isnan(temperature);
    bool isTempValid = isSensorValid && (temperature >= TEMP_MIN_VALID) && (temperature <= TEMP_MAX_VALID);

    int alarmFlag = 0;
    String alarmReason = "NONE";

    if (!isTempValid) {
      // Sensor failure or impossible temperature
      alarmFlag = 1;
      alarmReason = "SENSOR_FAILURE";
      
      // Visual feedback: Flash Red LED to show sensor trouble, turn green off
      digitalWrite(LED_GREEN, LOW);
      for (int i = 0; i < 3; i++) {
        digitalWrite(LED_RED, HIGH);
        delay(100);
        digitalWrite(LED_RED, LOW);
        delay(100);
      }
      noTone(BUZZER_PIN);
    } 
    else {
      // Temperature check & Door state check
      bool temperatureViolation = (temperature < TEMP_MIN_SAFE) || (temperature > TEMP_MAX_SAFE);
      bool doorOpenViolation = (doorState == "OPEN");

      if (temperatureViolation || doorOpenViolation) {
        alarmFlag = 1;
        alarmReason = temperatureViolation ? "TEMP_OUT_OF_BOUNDS" : "DOOR_LEFT_OPEN";
        
        // Trigger visual and audio alarms
        digitalWrite(LED_RED, HIGH);
        digitalWrite(LED_GREEN, LOW);
        
        // Pulse tone for the buzzer (800 Hz)
        tone(BUZZER_PIN, 800, 100); 
      } 
      else {
        alarmFlag = 0;
        alarmReason = "NORMAL";
        
        // Normal Safe state
        digitalWrite(LED_GREEN, HIGH);
        digitalWrite(LED_RED, LOW);
        noTone(BUZZER_PIN);
      }
    }

    // Print JSON output for ingest / simulation log
    Serial.print("{");
    Serial.print("\"chamber_id\":\"CH-01\"");
    if (isSensorValid) {
      Serial.print(",\"temperature_c\":");
      Serial.print(temperature, 2);
      Serial.print(",\"humidity_pct\":");
      Serial.print(humidity, 2);
    } else {
      Serial.print(",\"temperature_c\":null");
      Serial.print(",\"humidity_pct\":null");
    }
    Serial.print(",\"door_state\":\"");
    Serial.print(doorState);
    Serial.print("\",\"alarm_flag\":");
    Serial.print(alarmFlag);
    Serial.print(",\"alarm_reason\":\"");
    Serial.print(alarmReason);
    Serial.println("\"}");
  }
}
