#pragma once
#include <Arduino.h>

// Verified against ESP32-C3-MINI-1-N4 (C2838502) schematic pinmap
namespace RydeXPins {
    // Analog Sense Inputs (ADC1)
    constexpr uint8_t IGN_12V_ADC   = 0;   // IO0: 28.7k / 5.49k divider (14.4V -> ~2.31V)
    constexpr uint8_t VBAT_ADC      = 1;   // IO1: 1M / 1M divider (4.20V -> 2.10V, ~2 uA)

    // Strapping-safe Shared I2C Bus (4.7k pull-ups keep IO2 & IO8 HIGH at boot)
    constexpr uint8_t I2C_SDA       = 2;   // IO2
    constexpr uint8_t I2C_SCL       = 8;   // IO8

    // Power Sequencing & Linux Handshake
    constexpr uint8_t RADXA_5V_EN   = 3;   // IO3: 100k pull-down (active HIGH -> TPS22965)
    constexpr uint8_t BUZZER_PWM    = 4;   // IO4: Piezo alert / Crash-SOS buzzer
    constexpr uint8_t BL_PWM        = 5;   // IO5: 20 kHz PWM -> TPS61165 CTRL
    constexpr uint8_t SHUTDOWN_REQ  = 6;   // IO6: Output to Radxa GPIO (HIGH = poweroff)
    constexpr uint8_t SYS_ALIVE     = 7;   // IO7: Input from Radxa GPIO (HIGH = Linux up)
    constexpr uint8_t EXP_INT       = 10;  // IO10: Expander / IMU interrupt

    // UART Link to Radxa Zero 3W
    constexpr uint8_t RADXA_UART_RX = 20;  // RXD0
    constexpr uint8_t RADXA_UART_TX = 21;  // TXD0

    // TCA9534 I2C expander (A2..A0 = GND). Pins power up as inputs, so BOOST_EN starts OFF.
    constexpr uint8_t EXP_ADDR      = 0x20;
    constexpr uint8_t EXP_BOOST_EN  = 1 << 6;  // P6: holds the LiPo 5V boost on
    constexpr uint8_t EXP_PWR_BTN   = 1 << 7;  // P7: HIGH while the power button is held

    // Divider Conversion Ratios (from atopile solved values)
    constexpr float IGN_DIV_RATIO   = (28.7f + 5.49f) / 5.49f;  // ~6.2277
    constexpr float VBAT_DIV_RATIO  = 2.0f;
    constexpr float IGN_ON_VOLTS    = 9.5f;   // Threshold to treat bike ignition as ON
}
