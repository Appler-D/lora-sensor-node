#pragma once

#include <Arduino.h>

constexpr int E32_RX_PIN = 16;
constexpr int E32_TX_PIN = 17;
constexpr int E32_AUX_PIN = 25;
constexpr int E32_M0_PIN = 26;
constexpr int E32_M1_PIN = 27;
constexpr int E32_POWER_PIN = 32;

constexpr int TEMP_ADC_PIN = 34;
constexpr int HUM_ADC_PIN = 35;
constexpr int SOIL_ADC_PIN = 33;
constexpr int BATT_ADC_PIN = 39;

constexpr long E32_BAUD = 9600;
constexpr uint32_t ACK_TIMEOUT_MS = 600;
constexpr int MAX_RETRIES = 2;
constexpr uint16_t DATA_LEN = 18;
constexpr uint16_t ACK_LEN = 10;
