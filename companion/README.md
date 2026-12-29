# RydeX Android Companion App

## Purpose
Keeps your Android smartphone safely protected in your riding jacket or tank bag (away from XPulse handlebar vibration and heat) while feeding live navigation and call control to **RydeX** over BLE.

## Core Features
1. **Google Maps Turn-by-Turn Relay (`NotificationListenerService`):**
   * Captures active Google Maps navigation notifications (turn direction icon, distance to turn, road/exit name, ETA).
   * Encodes into a compact binary/JSON BLE GATT packet pushed to RydeX on every update.
2. **Call Management (`TelecomManager`):**
   * Sends incoming caller name/number to RydeX over BLE.
   * Executes **Accept / Reject** commands triggered from the left-grip thumb pod (audio stays on your helmet Bluetooth intercom).
3. **Google Maps Saved Places & GPX Sync:**
   * Imports Google Takeout Saved Places (`.kml` / `.json`) and `.gpx` trail routes.
   * Syncs routes and POI pins to RydeX over local Wi-Fi HTTP or BLE.
4. **Auto-SOS Emergency Alert:**
   * Listens for RydeX's confirmed Crash-SOS BLE alert (triggered only if bike tips >60° with impact and user doesn't cancel during the 15s buzzer countdown) and sends an SMS with live GPS coordinates.

> **Note on Music Control:** Music Play/Pause/Skip/Volume does **not** depend on this companion app—RydeX pairs as a standard **BLE HID Media Remote** directly with Android.
