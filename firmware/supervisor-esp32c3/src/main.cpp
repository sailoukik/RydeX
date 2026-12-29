#include <Arduino.h>
#include <Wire.h>
#include "pins.h"

namespace {
enum class PowerState : uint8_t {
    SLEEP_WAIT_IGN,
    BOOTING_SBC,
    RUNNING,
    GRACE_STOP,       // Key OFF: keep Radxa alive on LiPo for traffic lights / fuel stops
    SHUTTING_DOWN,    // Key stayed OFF: waiting for Linux SYS_ALIVE to drop
};

constexpr uint32_t GRACE_TIMEOUT_MS     = 120000; // 2 min short-stop grace window
constexpr uint32_t SHUTDOWN_TIMEOUT_MS  = 20000;  // Max wait for Linux systemctl poweroff
constexpr uint32_t TELEMETRY_PERIOD_MS  = 250;    // 4 Hz status stream to Radxa

PowerState state = PowerState::SLEEP_WAIT_IGN;
uint32_t stateEnteredMs = 0;
uint32_t lastTelemetryMs = 0;
uint8_t currentBacklightPct = 80;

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

void transitionTo(PowerState next) {
    state = next;
    stateEnteredMs = millis();
}

const char* stateName(PowerState s) {
    switch (s) {
        case PowerState::SLEEP_WAIT_IGN: return "SLEEP_WAIT_IGN";
        case PowerState::BOOTING_SBC:    return "BOOTING_SBC";
        case PowerState::RUNNING:        return "RUNNING";
        case PowerState::GRACE_STOP:     return "GRACE_STOP";
        case PowerState::SHUTTING_DOWN:  return "SHUTTING_DOWN";
    }
    return "UNKNOWN";
}
} // namespace

void setup() {
    Serial.begin(115200);
    Serial1.begin(115200, SERIAL_8N1, RydeXPins::RADXA_UART_RX, RydeXPins::RADXA_UART_TX);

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
    transitionTo(PowerState::SLEEP_WAIT_IGN);
}

void loop() {
    const uint32_t now = millis();
    const float ignV = readVoltage(RydeXPins::IGN_12V_ADC, RydeXPins::IGN_DIV_RATIO);
    const float batV = readVoltage(RydeXPins::VBAT_ADC, RydeXPins::VBAT_DIV_RATIO);
    const bool ignOn = (ignV >= RydeXPins::IGN_ON_VOLTS);
    const bool sbcAlive = (digitalRead(RydeXPins::SYS_ALIVE) == HIGH);

    switch (state) {
        case PowerState::SLEEP_WAIT_IGN:
            digitalWrite(RydeXPins::RADXA_5V_EN, LOW);
            digitalWrite(RydeXPins::SHUTDOWN_REQ, LOW);
            setBacklightPercent(0);
            if (ignOn) {
                digitalWrite(RydeXPins::RADXA_5V_EN, HIGH);
                setBacklightPercent(85);
                transitionTo(PowerState::BOOTING_SBC);
            }
            break;

        case PowerState::BOOTING_SBC:
            if (!ignOn) {
                transitionTo(PowerState::GRACE_STOP);
            } else if (sbcAlive || (now - stateEnteredMs) > 25000) {
                transitionTo(PowerState::RUNNING);
            }
            break;

        case PowerState::RUNNING:
            if (!ignOn) {
                setBacklightPercent(35); // Dim screen to save LiPo during traffic stops
                transitionTo(PowerState::GRACE_STOP);
            }
            break;

        case PowerState::GRACE_STOP:
            if (ignOn) {
                setBacklightPercent(85);
                transitionTo(PowerState::RUNNING);
            } else if ((now - stateEnteredMs) >= GRACE_TIMEOUT_MS) {
                digitalWrite(RydeXPins::SHUTDOWN_REQ, HIGH);
                transitionTo(PowerState::SHUTTING_DOWN);
            }
            break;

        case PowerState::SHUTTING_DOWN:
            if ((!sbcAlive && (now - stateEnteredMs) > 3000) ||
                (now - stateEnteredMs) >= SHUTDOWN_TIMEOUT_MS) {
                digitalWrite(RydeXPins::RADXA_5V_EN, LOW);
                digitalWrite(RydeXPins::SHUTDOWN_REQ, LOW);
                setBacklightPercent(0);
                transitionTo(PowerState::SLEEP_WAIT_IGN);
            }
            break;
    }

    if ((now - lastTelemetryMs) >= TELEMETRY_PERIOD_MS) {
        lastTelemetryMs = now;
        Serial1.printf(
            "{\"state\":\"%s\",\"ign_v\":%.2f,\"bat_v\":%.2f,\"bl_pct\":%u,\"sbc_alive\":%d}\n",
            stateName(state), ignV, batV, currentBacklightPct, sbcAlive ? 1 : 0);
    }

    delay(20);
}
