#include "../include/power_fsm.h"
#include <cstdio>
#include <cstdlib>
using S = PowerState;
#define CHECK(x) do { if (!(x)) { printf("FAIL line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

struct Bench {
    PowerFsm f; uint32_t t; PowerInputs in{false, false, false, 4.0f};
    explicit Bench(uint32_t t0 = 0) : t(t0) {}
    void run(uint32_t ms) { for (uint32_t i = 0; i < ms; i += 20) { f.step(t, in); t += 20; } }
    void ride() { in.ignOn = true; run(100); in.sbcAlive = true; run(100); CHECK(f.state == S::RUNNING); }
};

static void normal(uint32_t t0) {   // key on, ride, key off, clean shutdown
    Bench b(t0); b.in.ignOn = true; b.run(40);
    CHECK(b.f.state == S::BOOTING_SBC && b.f.radxaOn() && b.f.boostOn());
    b.ride(); b.in.ignOn = false; b.run(119000);
    CHECK(b.f.state == S::GRACE_STOP && b.f.boostOn() && b.f.backlightPct() == 35);
    b.run(2000); CHECK(b.f.shutdownReq() && b.f.radxaOn());
    b.run(5000); b.in.sbcAlive = false; b.run(2000); CHECK(b.f.radxaOn());
    b.run(1500); CHECK(!b.f.radxaOn() && !b.f.boostOn() && b.f.backlightPct() == 0);
}

int main() {
    normal(0);
    normal(0xFFFFFFFFu - 60000u);   // millis() wraps during the grace period
    { Bench b; b.ride(); b.in.ignOn = false; b.run(30000); b.in.ignOn = true; b.run(40);
      CHECK(b.f.state == S::RUNNING); }                                       // short stop
    { Bench b; b.ride(); b.in.ignOn = false; b.run(121000); b.run(18500);
      CHECK(b.f.radxaOn()); b.run(1000); CHECK(!b.f.radxaOn()); }             // Linux hangs
    { Bench b; b.in.ignOn = true; b.run(100); b.in.ignOn = false; b.in.batV = 3.2f; b.run(5200);
      CHECK(b.f.shutdownReq()); b.run(15000); CHECK(b.f.radxaOn());           // still booting: full wait
      b.run(6000); CHECK(!b.f.radxaOn()); }
    { Bench b; b.ride(); b.in.ignOn = false; b.run(121000); b.in.ignOn = true; b.in.sbcAlive = false;
      b.run(3200); CHECK(!b.f.radxaOn() && b.f.boostOn()); b.run(600); CHECK(!b.f.radxaOn());
      b.run(600); CHECK(b.f.state == S::BOOTING_SBC); }                       // key back on mid-shutdown
    { Bench b; b.in.button = true; b.run(5000); CHECK(b.f.state == S::BATTERY_RUN && b.f.boostOn());
      b.in.button = false; b.in.sbcAlive = true; b.run(600000); CHECK(b.f.state == S::BATTERY_RUN);
      b.in.button = true; b.run(1000); CHECK(b.f.state == S::BATTERY_RUN);
      b.run(700); CHECK(b.f.shutdownReq()); b.in.sbcAlive = false; b.run(10000);
      CHECK(!b.f.radxaOn() && !b.f.boostOn()); }                              // long hold must not restart it
    { Bench b; b.in.button = true; b.in.batV = 3.45f; b.run(3000); CHECK(!b.f.radxaOn() && !b.f.boostOn()); }
    { Bench b; b.run(3000); CHECK(!b.f.boostOn()); }                          // no key, no button: off
    { Bench b; b.in.button = true; b.run(100); b.in.button = false; b.in.sbcAlive = true;
      b.in.batV = 3.3f; b.run(3000); b.in.batV = 3.6f; b.run(100); b.in.batV = 3.3f; b.run(4000);
      CHECK(b.f.state == S::BATTERY_RUN); b.run(1500); CHECK(b.f.shutdownReq()); }  // sag vs empty
    { Bench b; b.ride(); b.in.ignOn = false; b.run(1000); b.in.button = true; b.run(2000);
      CHECK(b.f.state == S::BATTERY_RUN); b.in.ignOn = true; b.run(40); CHECK(b.f.state == S::RUNNING); }
    { Bench b; b.ride(); b.in.batV = 0; b.run(60000); CHECK(b.f.state == S::RUNNING); }  // bad LiPo, bike on
    puts("12 power scenarios passed");
}
