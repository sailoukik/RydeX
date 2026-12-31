#include <Arduino.h>
#include <Wire.h>
#include "pins.h"
#include "power_fsm.h"

namespace {
constexpr uint32_t TELEMETRY_PERIOD_MS  = 250;    // 4 Hz status stream to Radxa
constexpr uint32_t EXPANDER_REFRESH_MS  = 1000;   // Rewrite BOOST_EN in case of a bus glitch

PowerFsm power;
bool radxaPowered = false;
int boostWritten = -1;      // Last BOOST_EN level the expander accepted, -1 = none
uint32_t boostWrittenMs = 0;
uint32_t lastTelemetryMs = 0;
uint8_t currentBacklightPct = 0;

bool expWrite(uint8_t reg, uint8_t value) {
    Wire.beginTransmission(RydeXPins::EXP_ADDR);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}

bool powerButtonHeld() {
    Wire.beginTransmission(RydeXPins::EXP_ADDR);
    Wire.write(static_cast<uint8_t>(0x00));  // Input register
    if (Wire.endTransmission() != 0) return false;
    if (Wire.requestFrom(RydeXPins::EXP_ADDR, static_cast<uint8_t>(1)) != 1) return false;
    return (Wire.read() & RydeXPins::EXP_PWR_BTN) != 0;
}

void setBoost(bool on, uint32_t now) {
    if (boostWritten == on && (now - boostWrittenMs) < EXPANDER_REFRESH_MS) return;
    // Level first, then direction (0 = output), so the pin never glitches.
    const bool ok = expWrite(0x01, on ? RydeXPins::EXP_BOOST_EN : 0) &&
                    expWrite(0x03, static_cast<uint8_t>(~RydeXPins::EXP_BOOST_EN));
    boostWritten = ok ? on : -1;
    boostWrittenMs = now;
}

// The UART TX pin must not feed current into an unpowered Radxa.
void setRadxaPower(bool on) {
    if (on == radxaPowered) return;
    radxaPowered = on;
    if (on) {
        digitalWrite(RydeXPins::RADXA_5V_EN, HIGH);
        Serial1.begin(115200, SERIAL_8N1, RydeXPins::RADXA_UART_RX, RydeXPins::RADXA_UART_TX);
    } else {
        Serial1.end();
        pinMode(RydeXPins::RADXA_UART_TX, INPUT);
        digitalWrite(RydeXPins::RADXA_5V_EN, LOW);
    }
}

float readVoltage(uint8_t pin, float dividerRatio) {
    const uint32_t mv = analogReadMilliVolts(pin);
    return (static_cast<float>(mv) / 1000.0f) * dividerRatio;
}

void setBacklightPercent(uint8_t pct) {
    currentBacklightPct = constrain(pct, 0, 100);
    // 8-bit LEDC duty (0..255)
    const uint32_t duty = (static_cast<uint32_t>(currentBacklightPct) * 255U) / 100U;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(RydeXPins::BL_PWM, duty);
#else
    ledcWrite(0, duty);
#endif
}

const char* stateName(PowerState s) {
    switch (s) {
        case PowerState::SLEEP_WAIT_IGN: return "SLEEP_WAIT_IGN";
        case PowerState::BOOTING_SBC:    return "BOOTING_SBC";
        case PowerState::RUNNING:        return "RUNNING";
        case PowerState::GRACE_STOP:     return "GRACE_STOP";
        case PowerState::BATTERY_RUN:    return "BATTERY_RUN";
        case PowerState::SHUTTING_DOWN:  return "SHUTTING_DOWN";
    }
    return "UNKNOWN";
}
} // namespace

void setup() {
    Serial.begin(115200);

    pinMode(RydeXPins::RADXA_UART_TX, INPUT);
    pinMode(RydeXPins::RADXA_5V_EN, OUTPUT);
    digitalWrite(RydeXPins::RADXA_5V_EN, LOW);

    pinMode(RydeXPins::SHUTDOWN_REQ, OUTPUT);
    digitalWrite(RydeXPins::SHUTDOWN_REQ, LOW);

    pinMode(RydeXPins::SYS_ALIVE, INPUT);
    pinMode(RydeXPins::EXP_INT, INPUT_PULLUP);
    pinMode(RydeXPins::BUZZER_PWM, OUTPUT);
    digitalWrite(RydeXPins::BUZZER_PWM, LOW);

    analogReadResolution(12);
    analogSetAttenuation(ADC_11db);

    // 20 kHz PWM prevents audible coil whine from TPS61165 inductor
#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcAttach(RydeXPins::BL_PWM, 20000, 8);
#else
    ledcSetup(0, 20000, 8);
    ledcAttachPin(RydeXPins::BL_PWM, 0);
#endif
    setBacklightPercent(0);

    Wire.begin(RydeXPins::I2C_SDA, RydeXPins::I2C_SCL, 400000);
}

void loop() {
    const uint32_t now = millis();
    const float ignV = readVoltage(RydeXPins::IGN_12V_ADC, RydeXPins::IGN_DIV_RATIO);
    const float batV = readVoltage(RydeXPins::VBAT_ADC, RydeXPins::VBAT_DIV_RATIO);
    const bool sbcAlive = radxaPowered && (digitalRead(RydeXPins::SYS_ALIVE) == HIGH);

    power.step(now, {ignV >= RydeXPins::IGN_ON_VOLTS, sbcAlive, powerButtonHeld(), batV});

    setRadxaPower(power.radxaOn());
    digitalWrite(RydeXPins::SHUTDOWN_REQ, power.shutdownReq() ? HIGH : LOW);
    if (power.backlightPct() != currentBacklightPct) setBacklightPercent(power.backlightPct());
    setBoost(power.boostOn(), now);  // Last: with the key OFF this can cut our own supply

    if (radxaPowered && (now - lastTelemetryMs) >= TELEMETRY_PERIOD_MS) {
        lastTelemetryMs = now;
        Serial1.printf(
            "{\"state\":\"%s\",\"ign_v\":%.2f,\"bat_v\":%.2f,\"bl_pct\":%u,\"sbc_alive\":%d}\n",
            stateName(power.state), ignV, batV, currentBacklightPct, sbcAlive ? 1 : 0);
    }

    delay(20);
}
