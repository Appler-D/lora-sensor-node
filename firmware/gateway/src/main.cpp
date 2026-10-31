#include <Arduino.h>

#include "config.h"

constexpr uint8_t SYNC0 = 0xAA;
constexpr uint8_t SYNC1 = 0x55;
constexpr uint8_t VERSION = 1;
constexpr uint8_t TYPE_DATA = 1;
constexpr uint8_t TYPE_ACK = 2;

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

uint16_t getU16(const uint8_t *buffer) {
  return static_cast<uint16_t>(buffer[0]) |
         static_cast<uint16_t>(buffer[1] << 8);
}

void putU16(uint8_t *buffer, uint16_t value) {
  buffer[0] = static_cast<uint8_t>(value & 0xFF);
  buffer[1] = static_cast<uint8_t>((value >> 8) & 0xFF);
}

void sendAck(uint8_t node_id, uint16_t seq) {
  uint8_t ack[ACK_LEN];
  ack[0] = SYNC0;
  ack[1] = SYNC1;
  ack[2] = VERSION;
  ack[3] = TYPE_ACK;
  ack[4] = node_id;
  putU16(ack + 5, seq);
  ack[7] = 0;
  putU16(ack + 8, crc16_ccitt(ack + 2, 6));
  Serial2.write(ack, ACK_LEN);
  Serial2.flush();
}

void handleFrame(const uint8_t *frame) {
  if (crc16_ccitt(frame + 2, 14) != getU16(frame + 16)) {
    Serial.println("{\"error\":\"bad_crc\"}");
    return;
  }
  uint8_t node_id = frame[4];
  uint16_t seq = getU16(frame + 5);
  int16_t temperature = static_cast<int16_t>(getU16(frame + 8));
  uint16_t humidity = getU16(frame + 10);
  uint16_t soil = getU16(frame + 12);
  uint16_t battery = getU16(frame + 14);

  Serial.printf(
      "{\"node\":%u,\"seq\":%u,\"temp_c\":%.2f,\"humidity_pct\":%.2f,"
      "\"soil_pct\":%.2f,\"battery_mv\":%u}\n",
      node_id,
      seq,
      temperature / 100.0f,
      humidity / 100.0f,
      soil / 100.0f,
      battery);
  sendAck(node_id, seq);
}

uint8_t buffer[DATA_LEN * 2];
size_t buffer_len = 0;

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
}

void loop() {
  while (Serial2.available() > 0) {
    if (buffer_len >= sizeof(buffer)) {
      buffer_len = 0;
    }
    buffer[buffer_len++] = static_cast<uint8_t>(Serial2.read());
  }

  while (buffer_len > 0) {
    if (buffer[0] != SYNC0 || (buffer_len > 1 && buffer[1] != SYNC1)) {
      memmove(buffer, buffer + 1, buffer_len - 1);
      --buffer_len;
      continue;
    }
    if (buffer_len < 4) {
      return;
    }
    uint8_t type = buffer[3];
    size_t expected = (type == TYPE_DATA) ? DATA_LEN : (type == TYPE_ACK ? ACK_LEN : 0);
    if (expected == 0) {
      memmove(buffer, buffer + 1, buffer_len - 1);
      --buffer_len;
      continue;
    }
    if (buffer_len < expected) {
      return;
    }
    if (type == TYPE_DATA) {
      handleFrame(buffer);
    }
    memmove(buffer, buffer + expected, buffer_len - expected);
    buffer_len -= expected;
  }
}
