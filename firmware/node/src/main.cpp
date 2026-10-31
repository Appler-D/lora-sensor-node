#include <Arduino.h>
#include <esp_attr.h>
#include <esp_sleep.h>
#include <math.h>

#include "config.h"

#ifndef NODE_ID
#define NODE_ID 1
#endif
#ifndef SLEEP_SECONDS
#define SLEEP_SECONDS 60
#endif

constexpr uint8_t SYNC0 = 0xAA;
constexpr uint8_t SYNC1 = 0x55;
constexpr uint8_t VERSION = 1;
constexpr uint8_t TYPE_DATA = 1;
constexpr uint8_t TYPE_ACK = 2;

RTC_DATA_ATTR uint16_t g_seq = 0;

uint16_t crc16_ccitt(const uint8_t *data, size_t length) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < length; ++i) {
    crc ^= static_cast<uint16_t>(data[i]) << 8;
    for (int bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x8000) ? static_cast<uint16_t>((crc << 1) ^ 0x1021)
                           : static_cast<uint16_t>(crc << 1);
    }
  }
  return crc;
}

void putU16(uint8_t *buffer, uint16_t value) {
  buffer[0] = static_cast<uint8_t>(value & 0xFF);
  buffer[1] = static_cast<uint8_t>((value >> 8) & 0xFF);
}

uint16_t getU16(const uint8_t *buffer) {
  return static_cast<uint16_t>(buffer[0]) |
         static_cast<uint16_t>(buffer[1] << 8);
}

size_t buildDataFrame(
    uint8_t *buffer,
    uint16_t seq,
    float temperature,
    float humidity,
    float soil,
    uint16_t battery_mv) {
  buffer[0] = SYNC0;
  buffer[1] = SYNC1;
  buffer[2] = VERSION;
  buffer[3] = TYPE_DATA;
  buffer[4] = static_cast<uint8_t>(NODE_ID);
  putU16(buffer + 5, seq);
  buffer[7] = 0;
  putU16(buffer + 8, static_cast<uint16_t>(static_cast<int16_t>(lround(temperature * 100.0f))));
  putU16(buffer + 10, static_cast<uint16_t>(lround(humidity * 100.0f)));
  putU16(buffer + 12, static_cast<uint16_t>(lround(soil * 100.0f)));
  putU16(buffer + 14, battery_mv);
  putU16(buffer + 16, crc16_ccitt(buffer + 2, 14));
  return DATA_LEN;
}

bool waitForAck(uint16_t seq) {
  uint8_t buffer[ACK_LEN];
  size_t length = 0;
  unsigned long started = millis();
  while (millis() - started < ACK_TIMEOUT_MS) {
    while (Serial2.available() > 0 && length < ACK_LEN) {
      buffer[length++] = static_cast<uint8_t>(Serial2.read());
    }
    if (length == ACK_LEN) {
      if (buffer[0] != SYNC0 || buffer[1] != SYNC1 || buffer[2] != VERSION ||
          buffer[3] != TYPE_ACK || buffer[4] != NODE_ID || getU16(buffer + 5) != seq) {
        return false;
      }
      uint16_t expected = getU16(buffer + 8);
      if (crc16_ccitt(buffer + 2, 6) != expected) {
        return false;
      }
      return true;
    }
    delay(5);
  }
  return false;
}

void readSensors(float &temperature, float &humidity, float &soil, uint16_t &battery_mv) {
  temperature = 20.0f + analogRead(TEMP_ADC_PIN) * 40.0f / 4095.0f;
  humidity = 30.0f + analogRead(HUM_ADC_PIN) * 50.0f / 4095.0f;
  soil = analogRead(SOIL_ADC_PIN) * 100.0f / 4095.0f;
  float battery = analogRead(BATT_ADC_PIN) * 3.3f / 4095.0f * 2.0f;
  battery_mv = static_cast<uint16_t>(lround(battery * 1000.0f));
}

void setup() {
  Serial.begin(115200);
  pinMode(E32_POWER_PIN, OUTPUT);
  pinMode(E32_M0_PIN, OUTPUT);
  pinMode(E32_M1_PIN, OUTPUT);
  digitalWrite(E32_M0_PIN, LOW);
  digitalWrite(E32_M1_PIN, LOW);
  digitalWrite(E32_POWER_PIN, HIGH);
  delay(100);
  Serial2.begin(E32_BAUD, SERIAL_8N1, E32_RX_PIN, E32_TX_PIN);
  delay(100);

  float temperature;
  float humidity;
  float soil;
  uint16_t battery_mv;
  readSensors(temperature, humidity, soil, battery_mv);

  uint16_t seq = ++g_seq;
  uint8_t frame[DATA_LEN];
  buildDataFrame(frame, seq, temperature, humidity, soil, battery_mv);

  bool acked = false;
  for (int attempt = 0; attempt <= MAX_RETRIES && !acked; ++attempt) {
    Serial2.write(frame, DATA_LEN);
    Serial2.flush();
    acked = waitForAck(seq);
    if (!acked) {
      delay(400);
    }
  }

  Serial.printf(
      "seq=%u temp=%.2f hum=%.2f soil=%.2f batt=%umV ack=%d\n",
      seq,
      temperature,
      humidity,
      soil,
      battery_mv,
      acked ? 1 : 0);
  Serial.flush();

  digitalWrite(E32_POWER_PIN, LOW);
  esp_sleep_enable_timer_wakeup(static_cast<uint64_t>(SLEEP_SECONDS) * 1000000ULL);
  esp_deep_sleep_start();
}

void loop() {
}
