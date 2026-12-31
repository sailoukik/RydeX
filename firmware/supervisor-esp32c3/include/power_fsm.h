#pragma once
#include <stdint.h>

// Power state machine. No Arduino calls, so tests/run.sh can check it on a PC.
// Times are millis(); unsigned subtraction keeps them right across the 49-day wrap.
enum class PowerState : uint8_t {
    SLEEP_WAIT_IGN,   // Radxa off. Without ignition the board cuts its own supply here.
    BOOTING_SBC,
    RUNNING,
    GRACE_STOP,       // Key OFF: keep Radxa alive on LiPo for traffic lights / fuel stops
    BATTERY_RUN,      // Rider asked to run on the LiPo without the bike
    SHUTTING_DOWN,    // Waiting for Linux SYS_ALIVE to drop
};

struct PowerInputs {
    bool ignOn;
    bool sbcAlive;
    bool button;      // PWR_BTN held
    float batV;
};

struct PowerFsm {
    static constexpr uint32_t GRACE_MS       = 120000;
    static constexpr uint32_t SHUTDOWN_MS    = 20000;  // Max wait for Linux poweroff
    static constexpr uint32_t ALIVE_LOW_MS   = 3000;   // SYS_ALIVE low this long = Linux is down
    static constexpr uint32_t BOOT_MS        = 25000;
    static constexpr uint32_t MIN_OFF_MS     = 1000;   // Radxa needs a real power cycle
    static constexpr uint32_t BUTTON_HOLD_MS = 1500;
    static constexpr uint32_t LOW_BAT_MS     = 5000;   // Ignore short sags
    static constexpr float    LOW_BAT_V      = 3.4f;
    static constexpr float    START_BAT_V    = 3.5f;

    PowerState state = PowerState::SLEEP_WAIT_IGN;

    bool radxaOn() const { return state != PowerState::SLEEP_WAIT_IGN; }
    bool shutdownReq() const { return state == PowerState::SHUTTING_DOWN; }
    bool boostOn() const { return boost_; }
    uint8_t backlightPct() const {
        switch (state) {
            case PowerState::SLEEP_WAIT_IGN: return 0;
            case PowerState::BOOTING_SBC:
            case PowerState::RUNNING:        return 85;
            default:                         return 35;  // On LiPo
        }
    }

    void step(uint32_t now, const PowerInputs& in) {
        if (!started_) {
            started_ = true;
            enteredMs_ = now - MIN_OFF_MS;  // Power-up: the Radxa was already off
            aliveLowMs_ = lowBatMs_ = pressMs_ = now;
        }
        if (in.sbcAlive) everAlive_ = true;
        if (in.sbcAlive) aliveLowMs_ = now;
        if (in.ignOn || in.batV >= LOW_BAT_V) lowBatMs_ = now;
        if (!in.button) { pressMs_ = now; pressUsed_ = false; }

        const uint32_t inState = now - enteredMs_;
        const bool lowBat = now - lowBatMs_ >= LOW_BAT_MS;
        const bool held = !pressUsed_ && now - pressMs_ >= BUTTON_HOLD_MS;

        switch (state) {
            case PowerState::SLEEP_WAIT_IGN:
                everAlive_ = false;
                if (inState < MIN_OFF_MS) break;
                if (in.ignOn) {
                    enter(PowerState::BOOTING_SBC, now);
                } else if (in.button && !pressUsed_ && in.batV >= START_BAT_V) {
                    pressUsed_ = true;  // The same press must not also switch it off
                    enter(PowerState::BATTERY_RUN, now);
                }
                break;
            case PowerState::BOOTING_SBC:
                if (!in.ignOn) enter(PowerState::GRACE_STOP, now);
                else if (in.sbcAlive || inState > BOOT_MS) enter(PowerState::RUNNING, now);
                break;
            case PowerState::RUNNING:
                if (!in.ignOn) enter(PowerState::GRACE_STOP, now);
                break;
            case PowerState::GRACE_STOP:
                if (in.ignOn) {
                    enter(PowerState::RUNNING, now);
                } else if (lowBat || inState >= GRACE_MS) {
                    enter(PowerState::SHUTTING_DOWN, now);
                } else if (held) {
                    pressUsed_ = true;
                    enter(PowerState::BATTERY_RUN, now);
                }
                break;
            case PowerState::BATTERY_RUN:
                if (in.ignOn) {
                    enter(PowerState::RUNNING, now);
                } else if (lowBat || held) {
                    pressUsed_ = true;
                    enter(PowerState::SHUTTING_DOWN, now);
                }
                break;
            case PowerState::SHUTTING_DOWN:
                // If Linux never reported in, it may still be booting: give it the full time.
                if ((everAlive_ && now - aliveLowMs_ >= ALIVE_LOW_MS && inState >= ALIVE_LOW_MS) ||
                    inState >= SHUTDOWN_MS) {
                    enter(PowerState::SLEEP_WAIT_IGN, now);
                }
                break;
        }
        // Dropping boost without ignition switches off the whole board, this chip included.
        boost_ = state != PowerState::SLEEP_WAIT_IGN || in.ignOn;
    }

private:
    void enter(PowerState next, uint32_t now) { state = next; enteredMs_ = now; }

    uint32_t enteredMs_ = 0, aliveLowMs_ = 0, lowBatMs_ = 0, pressMs_ = 0;
    bool started_ = false, everAlive_ = false, pressUsed_ = false, boost_ = false;
};
