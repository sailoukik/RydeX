# How RydeX Works Electronically

Status 2027-01-01: designed and checked on the computer, never built. Items marked *(not written yet)* still need software.

```mermaid
flowchart LR
  BIKE[Bike 12V] --> PROT[Fuse and surge protection] --> BUCK[12V to 5V]
  BUCK --> SW{Bike or battery}
  USB[USB-C / solar] --> CSW{Bike or USB}
  BUCK --> CSW --> CHG[Charger] --> BAT[(Battery)] --> BOOST[Battery to 5V] --> SW
  SW --> RSW[Switch] --> RADXA[Radxa computer]
  SW --> BL[Backlight driver] --> LCD[Screen]
  SW --> V33[5V to 3.3V] --> ESP[ESP32 supervisor]
  V33 --> SW33[Switch] --> CONV[HDMI converter]
  SW33 --> GPS[GPS receiver]
  ESP -. turns on .-> RSW & SW33 & BL
  RADXA == HDMI ==> CONV == 24 colour wires ==> LCD
  GPS -- position --> RADXA
  ESP <-- serial --> RADXA
```

## 1. Two computers

| | Radxa Zero 3W | ESP32-C3 (`U11`) |
| :--- | :--- | :--- |
| Job | Maps, routing, voice, dashcam | Power, brightness, buttons, sensors |
| Runs | Linux, about 20 s to start | One small program, starts in under a second |
| Weakness | Sudden power loss can corrupt its memory card | Cannot draw maps |

The ESP32 exists mainly so the Radxa never loses power without warning.

## 2. Power

### From the bike: 12V made safe
A bike's "12V" swings from about 6V while starting to over 14V while riding, with short spikes far higher.

1. **Fuse (3A, in the cable).** Blows if something shorts, which prevents a fire.
2. **Surge clamp `D1`.** Does nothing normally. Above about 20V it conducts and holds spikes to about 29V. The next chip survives 38V.
3. **Reverse guard `Q1`.** An electronic switch that only turns on if plus and minus are the right way round. A diode would do the same but waste about 1 W. `D2` keeps its control pin below 12V.
4. **Filter `FB1`, `C1`, `C2`.** Smooths out ignition noise.

### 12V to 5.1V (`U1`)
This is a **buck converter**. It connects and disconnects 12V about 400,000 times a second. The coil `L1` resists changes in current, so it turns those pulses into a steady flow, and the capacitors level the voltage. Little energy is lost, whereas a simple regulator would burn more than half as heat.

`R4` and `R5` tell it the output: it adjusts until their midpoint is 1.0V, so output = 1.0 × (1 + 100/24.3) = **5.1V**.

### Battery and charger
* **Charger `U4`:** fills the battery at 0.4A, set by `R19`. It stops when full, after about 9 hours, or when the battery's temperature sensor reads too hot or too cold. Without that sensor connected it does not charge.
* **Boost `U5`:** the opposite of a buck. It stores energy in `L2`, then releases it on top of the battery's 3.4–4.2V to make 5.1V.
* **USB-C:** `U3` picks bike or USB as the charger's source. `R11` and `R12` tell a USB charger to supply 5V. USB charges the battery but does not run RydeX.

### The switch that hides key-off (`U2`)
It watches the bike's 5V through `R6`/`R7`. Below about 4.5V it moves everything to the battery in about 5 millionths of a second. `C12`–`C14` carry the load during that gap, so the Radxa should not notice.

### What the 5V feeds

| Output | Made by | Feeds |
| :--- | :--- | :--- |
| 5V, switched | `U6` | Radxa |
| About 12V, 0.1A | `U10` | Screen backlight |
| 3.3V | `U7` | ESP32, sensors, buttons |
| 3.3V, switched | `U8` | HDMI converter, screen logic, GPS |
| 3.0V, always on | `U9`, from the battery | GPS memory, for a quick fix next time |

LEDs need a fixed current, not a fixed voltage. `U10` raises its voltage until 0.2V appears across `R30` (2 Ω), which means exactly 0.1A. The ESP32 dims it with fast pulses.

## 3. Turning on and off

| Event | What happens |
| :--- | :--- |
| Key on | 5V and 3.3V appear. The ESP32 sees more than 9.5V from the bike, switches on the Radxa, then the backlight |
| Key off | The battery takes over at once. A 120 s timer starts, for fuel stops and traffic lights |
| Key on again in time | Nothing restarts |
| 120 s pass | The ESP32 raises `SHUTDOWN_REQ`. Linux closes its files and lets `SYS_ALIVE` drop. The ESP32 waits for that, 20 s at most, cuts the Radxa, then cuts itself off |
| Parked | About 0.04 mA from the small battery. Nothing beyond leakage from the bike's |
| Button held about 1 s | Starts from the battery alone, for about 1.2 hours. Shuts down below 3.4V |

An ESP32 pin cannot measure 12V, so `R32`/`R33` divide it by 6.2: 14.4V becomes 2.3V.

## 4. Picture

1. The Radxa sends HDMI: three colour pairs and a clock pair. Each pair carries the same signal as opposites. Noise hits both wires alike, and the receiver takes the difference, so it cancels out.
2. That only works if both wires are equally long, which explains the small bumps in the tracks.
3. `U20` and `U21` at the socket absorb static shocks.
4. **The converter `U18`** turns this fast stream into 24 slower wires (8 each for red, green, blue), plus a clock. On each of about 33 million ticks a second the screen takes one dot.
5. `U19` is a small memory that tells the Radxa "I am an 800×480 screen" *(contents not written yet)*.

## 5. GPS

Satellite signals arrive weaker than the background noise. The antenna therefore has its own amplifier, powered up the same cable through `R70` and `L5`: the coil passes steady current but blocks the signal. The track to the receiver `U22` is only 5.9 mm long, at a controlled width. The receiver works out position and sends it to the Radxa as text over a serial line.

## 6. Sensors and controls

All sensors share two wires (**I²C**): one clock, one data. Each chip has an address and speaks only when called.

| Part | Measures | For |
| :--- | :--- | :--- |
| `U13` | Acceleration, rotation | Lean angle, crash detection |
| `U14` | Magnetic field | Heading when stopped |
| `U15` | Air pressure, temperature | Altitude |
| `U16` | Light | Automatic brightness |
| `U17` | 8 extra on/off pins | Thumb buttons, power button |

Each thumb button pulls its line to ground. A resistor and capacitor per button smooth the contact bounce and block noise picked up along the cable.

*The software for the sensors, thumb buttons and buzzer is not written yet.*

## 7. Why the board looks like this

* **Four layers:** parts on top, a solid ground sheet below, then power areas, then more tracks. Current returns directly under its track, which keeps interference down.
* **Wide coloured areas** carry amps, and thin tracks carry signals.
* **Small capacitors beside every chip** are local reserves for sudden demand.
* **Rows of small holes** join layers and carry heat or strong current.
* **GPS in one corner, power in the other**, because switching converters are noisy.

## 8. First power-up, in order

1. **Nothing plugged in:** measure for shorts between ground and 12V, 5V, 3.3V and the battery.
2. **Battery plug `J3`:** pin 1 plus, pin 2 temperature, pin 3 minus. **It has no reverse protection**, and ready-made batteries differ. Check with a meter.
3. Use a bench supply at 12V limited to 0.3A, with no Radxa, screen or battery. Expect 5.1V and 3.3V.
4. Load the ESP32's program over USB-C, then add the battery, the Radxa, and last the screen.
