# Hero XPulse 200 4V Integration Guide

**Target Bike:** 2026 Hero XPulse 200 4V — Industrial Grey

## 1. Cockpit Mounting & Clearance

* **Preferred Location:** Above the digital LCD instrument cluster on a **22 mm aftermarket windshield/GPS crossbar** (rally tower position).
  * Keeps RydeX in your forward line of sight while standing on pegs or riding highways.
  * Avoids blocking the ignition key barrel or crowding the center handlebar risers.
* **Vibration Isolation:** Use rubber-bushed clamps or TPU damping washers between the 22 mm crossbar bracket and the RydeX enclosure to protect PCB solder joints and prevent IMU saturation from single-cylinder buzz.
* **Screen Tilt & Glare:** Angle the enclosure ~15–20° upward toward seated/standing eye level, paired with a **35 mm deep integrated sun hood** and a **matte anti-glare PET film** over the display glass.

## 2. Electrical Wiring on the Bike

* **Tap Point:** Locate an **ignition-switched +12V** wire behind the headlamp/front cowl (verify with a multimeter: `0V` with key OFF, `12V+` with key ON; e.g., parking/pilot lamp feed or accessory tap—never splice blindly into ECU sensor wires).
* **Ground:** Clean ring terminal directly to a chassis ground bolt or battery negative return.
* **Connector at Dash:** Use a **2-pin (or 3-pin with IGN sense) IP67 waterproof connector** (e.g., Deutsch DT04-2P / JST JWPF / M12 aviation) so RydeX can be unclipped and brought indoors for firmware updates or security when parked overnight.

## 3. Left-Grip Handlebar Thumb Remote Pod

Operating a screen with riding gloves at 60–90 km/h is unsafe. RydeX moves all primary interaction to a slim **3D-printed 4-button thumb pod** clamped beside the left mirror/switch cube:

* **Button 1 (Up / Vol+):** Scroll map zoom in / menu up / volume up (long-press)
* **Button 2 (Down / Vol-):** Scroll map zoom out / menu down / volume down (long-press)
* **Button 3 (Action / Play-Pause / Answer):** Play/Pause music, Answer incoming call, or Confirm selection
* **Button 4 (Back / Next / Drop Pin):** Switch UI page (Map ↔ Telemetry ↔ Music), Skip Track (long-press), or Drop a "Trail Waypoint" pin on the SD card!

Wired to the main RydeX unit via a single shielded 5-conductor (or 2-wire resistor-ladder) waterproof cable.

## 4. Visual Match (Industrial Grey Theme)

* **Main Body & Sun Hood:** Matte Charcoal / Dark Grey **ASA** (UV & summer-heat resistant).
* **Front Bezel / Accent Ring:** Matte **Industrial Grey** trim.
* **Thumb Pod Keycaps:** Rally Red/Orange TPU or anodized tactile caps matching XPulse accents.
