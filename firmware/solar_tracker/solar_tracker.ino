/*
  Dual-Axis Solar Tracker
  -----------------------
  Four LDRs behind a cross-shaped shade wall tell which way the sun is.
  The pan servo turns the yoke, the tilt servo leans the panel, until all four
  LDRs see the same light. At night the panel parks flat and waits for sunrise.

  Board  : Arduino Nano or Uno
  Servos : 2 x MG996R (pan + tilt), powered from a separate 5-6 V supply
  Sensors: 4 x LDR (GL5528) with 10 kOhm pull-down resistors
           panel voltage on A6 through a 10k / 10k divider (optional)
  Library: Servo (built into the Arduino IDE)

  Serial Monitor (115200 baud) prints the light readings, angles and panel voltage.
*/

#include <Servo.h>
#include "tracker.h"

// ---------- Pins ----------
#define LDR_TL A0
#define LDR_TR A1
#define LDR_BL A2
#define LDR_BR A3
#define PANEL_V A6          // Nano only (Uno: use A4 and move I2C elsewhere)
#define PAN_PIN 9
#define TILT_PIN 10
#define LED_PIN 13          // on = tracking, slow blink = night

// ---------- Settings ----------
#define UPDATE_MS 60        // time between tracker updates (servo speed)
#define SAMPLES 8           // ADC readings averaged per LDR (noise filter)
#define DIVIDER_RATIO 2.0   // 10k / 10k divider on the panel voltage
#define REPORT_MS 1000

// Per-LDR calibration (multiply by 100). Cover all four with the same paper,
// read the Serial Monitor, then raise the weak ones so they read the same.
const int CAL[4] = {100, 100, 100, 100};

Servo panServo, tiltServo;
Tracker tracker;
unsigned long lastUpdate = 0, lastReport = 0;

int readLdr(uint8_t pin, uint8_t index) {
  long sum = 0;
  for (uint8_t i = 0; i < SAMPLES; i++) sum += analogRead(pin);
  return (int)(sum / SAMPLES * CAL[index] / 100);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  panServo.attach(PAN_PIN);
  tiltServo.attach(TILT_PIN);
  panServo.write(tracker.panAngle());
  tiltServo.write(tracker.tiltAngle());
  delay(1000);
  Serial.println(F("Solar tracker ready"));
}

void loop() {
  unsigned long now = millis();
  if (now - lastUpdate < UPDATE_MS) return;
  lastUpdate = now;

  int tl = readLdr(LDR_TL, 0), tr = readLdr(LDR_TR, 1);
  int bl = readLdr(LDR_BL, 2), br = readLdr(LDR_BR, 3);

  if (tracker.update(tl, tr, bl, br)) {
    panServo.write(tracker.panAngle());
    tiltServo.write(tracker.tiltAngle());
  }
  digitalWrite(LED_PIN, tracker.isNight() ? (now / 1000) % 2 : HIGH);

  if (now - lastReport >= REPORT_MS) {
    lastReport = now;
    float volts = analogRead(PANEL_V) * 5.0 / 1023.0 * DIVIDER_RATIO;
    Serial.print(F("TL ")); Serial.print(tl);
    Serial.print(F(" TR ")); Serial.print(tr);
    Serial.print(F(" BL ")); Serial.print(bl);
    Serial.print(F(" BR ")); Serial.print(br);
    Serial.print(F(" | pan ")); Serial.print(tracker.panAngle());
    Serial.print(F(" tilt ")); Serial.print(tracker.tiltAngle());
    Serial.print(F(" | panel ")); Serial.print(volts, 2); Serial.print(F(" V"));
    Serial.println(tracker.isNight() ? F(" | NIGHT") : F(""));
  }
}
