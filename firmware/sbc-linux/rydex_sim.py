#!/usr/bin/env python3
"""
RydeX 800x480 Linux HUD & XPulse 200 4V Dash Simulator.
Matches the exact resolution of the DWIN LI80480C050HA9098 5.0" 900-nit IPS panel.

Controls (simulating the 4-button left-grip thumb pod):
  W / Up      : Zoom In / Menu Up
  S / Down    : Zoom Out / Menu Down
  Space/Enter : Action (Destination menu on the map, Play/Pause elsewhere, Answer Call)
  Esc / B     : Back in the menu, otherwise Cycle Page (MAP -> TELEMETRY -> MEDIA)
  D           : Toggle Sun Day / Night Mode

The map is real offline OpenStreetMap data (tools/fetch_map.sh) and the ride is a
replay along the planned route or a GPX file. With --gps the position is real, from
a GPS receiver. With --serial the power state comes from the ESP32-C3.
RPM, gear, TPMS, lean, music and calls are still simulated.
"""

import argparse
import math
import signal
import sqlite3
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPointF, QRect
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QSlider, QPushButton, QCheckBox, QGroupBox
)

from rydex_hud.geo import angle_diff, bearing_deg
from rydex_hud.gps import GpsLog, GpsReceiver, GpsTracker
from rydex_hud.map_render import MAX_ZOOM, MIN_ZOOM, MapRenderer
from rydex_hud.menu import MUTE, STOP_NAVIGATION, UNMUTE, DestinationMenu
from rydex_hud.places import Place, Places
from rydex_hud.pmtiles import PMTiles
from rydex_hud.prompts import PromptPlanner
from rydex_hud.route import Route
from rydex_hud.router import Navigator, NoRoute, Router
from rydex_hud.speech import Speaker, find_player, piper_voice
from rydex_hud.telemetry import SupervisorLink

HERE = Path(__file__).resolve().parent
CHARMINAR, ANANTHAGIRI = (17.3616, 78.4747), (17.3120, 77.8630)
FRAME_MS = 66            # ~15 fps, enough for a map
GRACE_S = 120            # must match GRACE_TIMEOUT_MS in the supervisor firmware
SNAP_M = 20.0            # show the bike on the route line when GPS is this close to it
BIKE_ANCHOR = QPointF(430, 315)
# Turn card, speed pill, status strip, attribution and the bike arrow
MAP_RESERVED = (QRect(14, 14, 300, 96), QRect(14, 336, 170, 88), QRect(545, 14, 241, 44),
                QRect(620, 414, 172, 18), QRect(412, 295, 36, 40))
TURN_ANGLES = {"left": -90, "slight left": -45, "sharp left": -135, "right": 90,
               "slight right": 45, "sharp right": 135, "straight": 0, "uturn": 180}


def lat_lon(text):
    lat, lon = map(float, text.split(","))
    if not (-85 <= lat <= 85 and -180 <= lon <= 180):
        raise ValueError(text)
    return lat, lon


def format_distance(m):
    if m >= 10000:
        return f"{m / 1000:.0f} km"
    if m >= 1000:
        return f"{m / 1000:.1f} km"
    return f"{max(0, round(m / 10) * 10)} m"


class RydeXScreen(QWidget):
    """Exact 800x480 RydeX display canvas."""

    def __init__(self, renderer=None, route=None, map_error=""):
        super().__init__()
        self.setFixedSize(800, 480)
        self.renderer, self.route, self.map_error = renderer, route, map_error
        if renderer:
            renderer.frameReady.connect(self.update)
        self.page = 0  # 0=Map, 1=Telemetry, 2=Rally/Media
        self.day_mode = True
        self.zoom = 15.5
        self.ride_path = route   # what the simulated bike rides; may leave the route
        self.ride_m = 0.0
        self.menu = None         # DestinationMenu when place search is available
        self.nav_note = ""       # "Finding route..." or why planning failed
        self.progress = None
        self.lat, self.lon, self.heading = 17.3616, 78.4747, 0.0
        self.avg_kmh = 45.0
        self.gps_ok = None       # None = simulated position, otherwise "signal is live"
        self.now = time.time     # replaced by satellite time when GPS is used
        self.link_ok = None      # None = no supervisor configured
        self.power_state = "RUNNING"

        # Live bike / supervisor state
        self.speed_kmh = 64
        self.rpm = 5400
        self.gear = 4
        self.eng_temp_c = 86
        self.lean_deg = 8
        self.ign_v = 14.1
        self.bat_v = 4.12
        self.tpms_f_psi = 25.0
        self.tpms_r_psi = 29.0
        self.fuel_trip_km = 184.6
        self.chain_km = 420.0
        self.ign_on = True
        self.grace_sec = GRACE_S
        self.music_playing = True
        self.incoming_call = False
        self.ride(0.0)

    def ride(self, dt):
        """Advance the simulated position by dt seconds and update guidance."""
        if not self.ride_path:
            return
        if self.ign_on:
            self.ride_m = min(self.ride_path.length, self.ride_m + self.speed_kmh / 3.6 * dt)
            self.avg_kmh += (self.speed_kmh - self.avg_kmh) * min(1.0, dt / 60.0)
        self.lat, self.lon, bearing = self.ride_path.at(self.ride_m)
        self._turn_to(bearing, dt)
        self._update_progress()

    def _turn_to(self, bearing, dt):
        # Ease into turns instead of snapping the whole map round.
        turn = angle_diff(bearing, self.heading)
        self.heading = (self.heading + turn * (min(1.0, dt * 4) if dt else 1.0)) % 360

    def _update_progress(self):
        if self.route:
            self.progress = self.route.progress(self.lat, self.lon,
                                                self.progress and self.progress.dist)

    def ride_gps(self, pos, dt):
        """Show a real GPS position, pulled onto the route line when it is close."""
        self.lat, self.lon, bearing = pos.lat, pos.lon, pos.heading
        self.speed_kmh = round(pos.speed_kmh)
        if pos.speed_kmh > 5:
            self.avg_kmh += (pos.speed_kmh - self.avg_kmh) * min(1.0, dt / 60.0)
        self._update_progress()
        if self.progress and self.progress.offset < SNAP_M:
            lat, lon, along = self.route.at(self.progress.dist)
            if abs(angle_diff(along, bearing)) < 45:
                self.lat, self.lon, bearing = lat, lon, along
        self._turn_to(bearing, dt)

    def follow(self, route):
        """Switch guidance (and the simulated rider) to a newly planned route."""
        self.route = self.ride_path = route
        self.progress = None
        if route and self.gps_ok is None:
            self.ride_m = route.progress(self.lat, self.lon).dist
            self.ride(0.0)
        else:
            self._update_progress()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        if self.day_mode:
            bg = QColor("#F3F4F6")
            card = QColor("#FFFFFF")
            border = QColor("#CBD5E1")
            fg = QColor("#0F172A")
            sub = QColor("#475569")
            accent = QColor("#EA580C")  # XPulse Rally Orange
        else:
            bg = QColor("#0B0F14")
            card = QColor("#151C24")
            border = QColor("#2A3542")
            fg = QColor("#F8FAFC")
            sub = QColor("#94A3B8")
            accent = QColor("#FB923C")

        p.fillRect(0, 0, 800, 480, bg)

        if self.page == 0:
            self._draw_map_page(p, card, border, fg, sub, accent)
        elif self.page == 1:
            self._draw_telemetry_page(p, card, border, fg, sub, accent)
        else:
            self._draw_rally_media_page(p, card, border, fg, sub, accent)

        # Top-right status badges (Battery, Ign, TPMS warning)
        self._draw_status_strip(p, card, border, fg, sub, accent)

        # Bottom persistent media / control hint bar
        self._draw_bottom_bar(p, card, border, fg, sub, accent)

        if self.menu and self.menu.is_open and self.page == 0:
            self._draw_menu(p, bg, card, border, fg, sub, accent)

        # Incoming call overlay
        if self.incoming_call:
            self._draw_call_overlay(p, accent)

        # Key-OFF LiPo grace countdown banner
        if self.power_state in ("GRACE_STOP", "SHUTTING_DOWN"):
            self._draw_grace_banner(p)

    def _draw_map_page(self, p, card, border, fg, sub, accent):
        if self.renderer:
            self.renderer.paint(p, QRect(0, 0, 800, 434), self.lat, self.lon, self.zoom,
                                self.heading, BIKE_ANCHOR, not self.day_mode, self.route,
                                self.route.pins if self.route else (), MAP_RESERVED)
            p.setFont(QFont("Sans", 7))
            p.setPen(fg)
            p.drawText(QRect(560, 414, 232, 18), Qt.AlignRight | Qt.AlignVCenter,
                       "© OpenStreetMap contributors")
        else:
            p.setPen(fg)
            p.setFont(QFont("Sans", 13, QFont.Bold))
            p.drawText(QRect(200, 170, 580, 100), Qt.AlignCenter | Qt.TextWordWrap, self.map_error)

        # Bike arrow: the map turns, the arrow always points up
        p.save()
        p.translate(BIKE_ANCHOR)
        p.setBrush(QBrush(accent))
        p.setPen(QPen(Qt.white, 3))
        p.drawPolygon(QPolygonF([QPointF(0, -20), QPointF(15, 16), QPointF(0, 8), QPointF(-15, 16)]))
        p.restore()

        if self.progress or self.nav_note:
            self._draw_turn_card(p, card, accent)

        # Bottom-left Speed + Gear Pill
        p.setBrush(QBrush(card))
        p.setPen(QPen(border, 2))
        p.drawRoundedRect(14, 336, 170, 88, 14, 14)
        p.setPen(fg)
        p.setFont(QFont("Sans", 32, QFont.Bold))
        p.drawText(26, 392, f"{self.speed_kmh}")
        p.setFont(QFont("Sans", 10, QFont.Bold))
        p.setPen(sub)
        p.drawText(92, 392, "km/h")
        p.setPen(accent)
        p.setFont(QFont("Sans", 18, QFont.Bold))
        live = self.gps_ok is not None  # gear, RPM and temperature are still simulated
        p.drawText(142, 376, "" if live else f"G{self.gear}")
        p.setPen(sub)
        p.setFont(QFont("Sans", 10))
        p.drawText(26, 414, "GPS speed" if live else f"{self.rpm} RPM  •  {self.eng_temp_c}°C")

    def _draw_turn_card(self, p, card, accent):
        pr = self.progress
        p.setBrush(QBrush(QColor("#0F172A") if self.day_mode else card))
        p.setPen(QPen(QColor("#EF4444") if pr is None or pr.off_route else accent, 2))
        p.drawRoundedRect(14, 14, 300, 96, 14, 14)
        if pr is None:
            p.setPen(QColor("#F8FAFC"))
            p.setFont(QFont("Sans", 13, QFont.Bold))
            p.drawText(QRect(28, 14, 274, 96), Qt.AlignVCenter | Qt.TextWordWrap, self.nav_note)
            return

        turn = pr.next.turn if pr.next else ("arrive" if pr.remaining < 30 else "straight")
        if pr.off_route:
            big = "OFF ROUTE"
            small = self.nav_note or f"Route is {format_distance(pr.offset)} away"
        elif turn == "arrive" and pr.remaining < 30:
            big, small = "ARRIVED", pr.next.text if pr.next else self.route.name
        else:
            big = format_distance(pr.to_next)
            small = pr.next.text if pr.next else "Follow the route"
        if self.gps_ok is False:
            small = "GPS signal lost"
        self._draw_turn_icon(p, turn)

        p.setPen(QColor("#F8FAFC"))
        p.setFont(QFont("Sans", 22, QFont.Bold))
        p.drawText(95, 50, big)
        font = QFont("Sans", 11)
        p.setFont(font)
        p.setPen(QColor("#CBD5E1"))
        p.drawText(95, 76, p.fontMetrics().elidedText(small, Qt.ElideRight, 210))
        if self.route.seconds:
            left = self.route.seconds * pr.remaining / self.route.length
        else:
            left = pr.remaining / (max(15.0, self.avg_kmh) / 3.6)
        eta = time.localtime(self.now() + left)
        p.drawText(95, 98, f"ETA {time.strftime('%H:%M', eta)}  •  {pr.remaining / 1000:.1f} km")

    @staticmethod
    def _draw_turn_icon(p, turn):
        p.save()
        p.translate(54, 62)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#22C55E"), 6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        if turn == "arrive":
            p.drawEllipse(QPointF(0, 0), 20, 20)
            p.setBrush(QColor("#22C55E"))
            p.drawEllipse(QPointF(0, 0), 6, 6)
        elif turn == "roundabout":
            p.drawEllipse(QPointF(0, -4), 14, 14)
            p.drawLine(0, 10, 0, 28)
        else:
            angle = TURN_ANGLES.get(turn, 0)
            if angle == 180:
                p.drawPolyline([QPointF(12, 28), QPointF(12, -14), QPointF(-12, -14), QPointF(-12, 0)])
                p.translate(-12, 0)
            else:
                p.drawLine(0, 28, 0, 0)
            p.rotate(angle)
            p.drawPolyline([QPointF(0, 0), QPointF(0, -26)])
            p.drawPolyline([QPointF(-11, -15), QPointF(0, -26), QPointF(11, -15)])
        p.restore()

    def _draw_menu(self, p, bg, card, border, fg, sub, accent):
        m = self.menu
        p.fillRect(0, 0, 800, 434, bg)
        p.setPen(accent)
        p.setFont(QFont("Sans", 16, QFont.Bold))
        p.drawText(24, 38, m.title)
        p.setPen(QColor("#DC2626") if m.notice else sub)
        p.setFont(QFont("Sans", 12, QFont.Bold))
        p.drawText(QRect(300, 14, 476, 34), Qt.AlignRight | Qt.AlignVCenter,
                   m.notice or f"{m.index + 1} / {len(m.items)}")
        if m.state == "letters":
            self._draw_letters(p, card, border, fg, sub, accent)
            return
        rows = 6
        first = max(0, min(m.index - rows // 2, len(m.items) - rows))
        for i, item in enumerate(m.items[first:first + rows], first):
            y = 58 + (i - first) * 62
            chosen = i == m.index
            p.setBrush(accent if chosen else card)
            p.setPen(QPen(accent if chosen else border, 2))
            p.drawRoundedRect(18, y, 764, 55, 10, 10)
            p.setPen(QColor("#FFFFFF") if chosen else fg)
            self._draw_row(p, item, QRect(36, y, 728, 55), 19)

    def _draw_row(self, p, item, box, size):
        p.setFont(QFont("Sans", size, QFont.Bold))
        width = box.width()
        if isinstance(item, Place):
            brg = bearing_deg(self.lat, self.lon, item.lat, item.lon)
            side = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[round(brg / 45) % 8]
            where = f"{format_distance(item.dist)} {side}"
            p.drawText(box, Qt.AlignRight | Qt.AlignVCenter, where)
            width -= p.fontMetrics().horizontalAdvance(where) + 20
            item = item.name
        p.drawText(QRect(box.x(), box.y(), width, box.height()), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(item, Qt.ElideRight, width))

    def _draw_letters(self, p, card, border, fg, sub, accent):
        m = self.menu
        p.setBrush(card)
        p.setPen(QPen(border, 2))
        p.drawRoundedRect(18, 58, 764, 60, 10, 10)
        p.setPen(fg)
        p.setFont(QFont("Sans", 24, QFont.Bold))
        p.drawText(QRect(36, 58, 728, 60), Qt.AlignVCenter, m.typed.upper().replace(" ", "\u2423") + "_")
        # Letter wheel: the current choice is large, its neighbours show what is next.
        n = len(m.items)
        for step in range(-2, 3):
            if 2 * abs(step) > n or (2 * step == -n):
                continue  # a short list must not show one item twice
            item = m.items[(m.index + step) % n]
            box = QRect(18, 246 + step * 62 - 29, 180, 58)
            if step == 0:
                p.setBrush(accent)
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(box, 10, 10)
            p.setPen(QColor("#FFFFFF") if step == 0 else sub)
            p.setFont(QFont("Sans", 28 if step == 0 else 18, QFont.Bold))
            p.drawText(box, Qt.AlignCenter, "SPACE" if item == " " else item.upper())
        p.setPen(fg)
        for i, place in enumerate(m.preview[:5]):
            self._draw_row(p, place, QRect(224, 128 + i * 58, 550, 52), 15)
        if not m.typed:
            p.setPen(sub)
            p.setFont(QFont("Sans", 14))
            p.drawText(QRect(224, 128, 550, 200), Qt.AlignCenter | Qt.TextWordWrap,
                       "UP / DOWN to pick a letter, ACTION to add it.\nOK shows the matches.")

    def _draw_telemetry_page(self, p, card, border, fg, sub, accent):
        p.setPen(fg)
        p.setFont(QFont("Sans", 16, QFont.Bold))
        p.drawText(20, 38, "XPULSE 200 4V  •  LIVE TELEMETRY")

        tiles = [
            ("SPEED", f"{self.speed_kmh} km/h", f"{self.rpm} RPM  •  Gear {self.gear}"),
            ("ENGINE / BATT", f"{self.eng_temp_c} °C", f"Bike {self.ign_v:.1f}V  •  LiPo {self.bat_v:.2f}V"),
            ("TPMS TIRES", f"{self.tpms_f_psi:.0f} / {self.tpms_r_psi:.0f} PSI",
             "ALERT: LOW PSI!" if (self.tpms_f_psi < 20 or self.tpms_r_psi < 22) else "Front / Rear OK"),
            ("LEAN ANGLE", f"{abs(self.lean_deg)}° {'L' if self.lean_deg < 0 else 'R'}", "BMI270 6-Axis IMU"),
            ("FUEL TRIP", f"{self.fuel_trip_km:.1f} km", f"Est. {max(0, 360 - self.fuel_trip_km):.0f} km left (13L)"),
            ("CHAIN / SERVICE", f"{self.chain_km:.0f} / 500 km", "Lube due in 80 km"),
        ]
        for idx, (title, val, detail) in enumerate(tiles):
            col = idx % 3
            row = idx // 3
            x = 18 + col * 258
            y = 66 + row * 174
            is_alert = "ALERT" in detail
            p.setBrush(QBrush(QColor("#7F1D1D") if is_alert else card))
            p.setPen(QPen(QColor("#EF4444") if is_alert else border, 2))
            p.drawRoundedRect(x, y, 244, 156, 14, 14)

            p.setPen(QColor("#FCA5A5") if is_alert else sub)
            p.setFont(QFont("Sans", 10, QFont.Bold))
            p.drawText(x + 16, y + 30, title)

            p.setPen(Qt.white if is_alert else fg)
            p.setFont(QFont("Sans", 22, QFont.Bold))
            p.drawText(x + 16, y + 86, val)

            p.setPen(QColor("#FECACA") if is_alert else accent)
            p.setFont(QFont("Sans", 10, QFont.Bold))
            p.drawText(x + 16, y + 132, detail)

    def _draw_rally_media_page(self, p, card, border, fg, sub, accent):
        p.setPen(fg)
        p.setFont(QFont("Sans", 16, QFont.Bold))
        p.drawText(20, 38, "RALLY ROADBOOK & MEDIA")

        # Dual Rally Tripmeter
        p.setBrush(QBrush(card))
        p.setPen(QPen(border, 2))
        p.drawRoundedRect(18, 66, 375, 340, 14, 14)
        p.setPen(sub)
        p.setFont(QFont("Sans", 11, QFont.Bold))
        p.drawText(36, 98, "TRIP A (RALLY)")
        p.setPen(fg)
        p.setFont(QFont("Sans", 40, QFont.Bold))
        p.drawText(36, 156, f"{self.fuel_trip_km:.2f} km")
        p.setPen(accent)
        p.setFont(QFont("Sans", 22, QFont.Bold))
        p.drawText(36, 224, "CAP 042° NE")
        p.setPen(sub)
        p.setFont(QFont("Sans", 12))
        p.drawText(36, 276, "Altitude: 942 m   •   Grade: +6%")
        p.drawText(36, 310, "MAX-M10S: 18 Sats (HDOP 0.7)")
        p.drawText(36, 344, "CSI Dashcam: REC 1080p Loop")

        # Media + Controls card
        p.setBrush(QBrush(card))
        p.setPen(QPen(border, 2))
        p.drawRoundedRect(410, 66, 372, 340, 14, 14)
        p.setPen(sub)
        p.setFont(QFont("Sans", 11, QFont.Bold))
        p.drawText(428, 98, "HELMET BT AUDIO / MEDIA")
        p.setPen(fg)
        p.setFont(QFont("Sans", 18, QFont.Bold))
        p.drawText(428, 152, "Highway Run — Playlist")
        p.setPen(accent)
        p.setFont(QFont("Sans", 13, QFont.Bold))
        p.drawText(428, 186, "▶ PLAYING" if self.music_playing else "⏸ PAUSED")
        p.setPen(sub)
        p.setFont(QFont("Sans", 11))
        p.drawText(428, 250, "Thumb Pod Mapping:")
        p.drawText(428, 278, "  UP / DN   : Zoom / Vol")
        p.drawText(428, 304, "  ACTION    : Play/Pause / Answer")
        p.drawText(428, 330, "  BACK      : Switch Page / Drop Pin")

    def _draw_status_strip(self, p, card, border, fg, sub, accent):
        p.setBrush(QBrush(card))
        p.setPen(QPen(border, 2))
        p.drawRoundedRect(545, 14, 241, 44, 10, 10)
        p.setPen(fg)
        p.setFont(QFont("Sans", 10, QFont.Bold))
        tpms_ok = (self.tpms_f_psi >= 20 and self.tpms_r_psi >= 22)
        if self.gps_ok is not None:
            p.setPen(QColor("#15803D") if self.gps_ok else QColor("#DC2626"))
            p.drawText(712, 41, "GPS")
            p.setPen(fg)
        volts = "NO LINK" if self.link_ok is False else f"{self.ign_v:.1f}V"
        p.drawText(558, 41, f"{volts}  |  {self.tpms_f_psi:.0f}/{self.tpms_r_psi:.0f} PSI")
        p.setBrush(QBrush(QColor("#22C55E") if tpms_ok and self.link_ok is not False else QColor("#EF4444")))
        p.setPen(Qt.NoPen)
        p.drawEllipse(762, 29, 12, 12)

    def _draw_bottom_bar(self, p, card, border, fg, sub, accent):
        p.setBrush(QBrush(card))
        p.setPen(QPen(border, 1))
        p.drawRect(0, 434, 800, 46)
        p.setPen(fg)
        p.setFont(QFont("Sans", 10, QFont.Bold))
        pages = ["[MAP]", "[TELEMETRY]", "[RALLY/MEDIA]"]
        p.drawText(16, 462, "  ".join(
            f"● {name}" if i == self.page else name for i, name in enumerate(pages)
        ))
        p.setPen(sub)
        if self.menu and self.page == 0:
            hint = ("W/S: Move  •  Space: Select  •  B: Back" if self.menu.is_open
                    else "W/S: Zoom  •  Space: Go to...  •  B: Page  •  D: Sun")
        else:
            hint = "W/S: Zoom  •  Space: Play/Pause  •  B: Page  •  D: Sun"
        p.drawText(435, 462, hint)

    def _draw_call_overlay(self, p, accent):
        p.setBrush(QBrush(QColor("#111827")))
        p.setPen(QPen(QColor("#22C55E"), 3))
        p.drawRoundedRect(190, 130, 420, 160, 18, 18)
        p.setPen(QColor("#22C55E"))
        p.setFont(QFont("Sans", 12, QFont.Bold))
        p.drawText(220, 168, "INCOMING CALL (HELMET BT)")
        p.setPen(Qt.white)
        p.setFont(QFont("Sans", 22, QFont.Bold))
        p.drawText(220, 212, "Rider Buddy (+91 98xxx)")
        p.setPen(QColor("#CBD5E1"))
        p.setFont(QFont("Sans", 11))
        p.drawText(220, 258, "[ACTION] Answer   •   [BACK] Reject")

    def _draw_grace_banner(self, p):
        p.setBrush(QBrush(QColor("#991B1B")))
        p.setPen(QPen(QColor("#FCA5A5"), 2))
        p.drawRoundedRect(180, 74, 440, 44, 10, 10)
        p.setPen(Qt.white)
        p.setFont(QFont("Sans", 11, QFont.Bold))
        if self.power_state == "SHUTTING_DOWN":
            text = "SHUTTING DOWN — saving data, please wait"
        else:
            text = f"KEY OFF — On LiPo Backup ({self.grace_sec:.0f}s to safe shutdown)"
        p.drawText(200, 101, text)


class SimulatorWindow(QWidget):
    def __init__(self, renderer=None, route=None, map_error="", link=None, nav=None, gps=None, speaker=None):
        super().__init__()
        self.link = link
        self.nav = nav
        self.gps, self.tracker = gps, GpsTracker()
        self.speaker, self.prompts = speaker, PromptPlanner()
        self.start_to = None     # (lat, lon), name: planned at the first GPS fix
        self.setWindowTitle("RydeX 800x480 Simulator (2026 XPulse 200 4V)")
        root = QHBoxLayout(self)

        self.screen = RydeXScreen(renderer, route, map_error)
        root.addWidget(self.screen)

        # Side control panel to test motorcycle states for free
        panel = QGroupBox("Bike & Thumb-Pod Simulator")
        pv = QVBoxLayout(panel)

        self.lbl_speed = QLabel("Speed: 64 km/h")
        sl_speed = QSlider(Qt.Horizontal)
        sl_speed.setRange(0, 125)
        sl_speed.setValue(64)
        sl_speed.valueChanged.connect(self._on_speed)
        sl_speed.setEnabled(gps is None)
        pv.addWidget(self.lbl_speed)
        pv.addWidget(sl_speed)

        self.lbl_lean = QLabel("Lean Angle: 8°")
        sl_lean = QSlider(Qt.Horizontal)
        sl_lean.setRange(-45, 45)
        sl_lean.setValue(8)
        sl_lean.valueChanged.connect(self._on_lean)
        pv.addWidget(self.lbl_lean)
        pv.addWidget(sl_lean)

        chk_day = QCheckBox("Harsh Afternoon Sun (Day Mode)")
        chk_day.setChecked(True)
        chk_day.toggled.connect(lambda v: self._set("day_mode", v))
        pv.addWidget(chk_day)

        chk_ign = QCheckBox("XPulse +12V Ignition ON")
        chk_ign.setChecked(True)
        chk_ign.toggled.connect(self._on_ign)
        chk_ign.setEnabled(link is None)  # the real supervisor decides when connected
        pv.addWidget(chk_ign)

        chk_tpms = QCheckBox("Simulate Front Puncture (16 PSI)")
        chk_tpms.toggled.connect(lambda v: self._set("tpms_f_psi", 16.0 if v else 25.0))
        pv.addWidget(chk_tpms)

        chk_call = QCheckBox("Simulate Incoming Call")
        chk_call.toggled.connect(lambda v: self._set("incoming_call", v))
        pv.addWidget(chk_call)

        self.chk_voice = QCheckBox("Voice prompts")
        self.chk_voice.setChecked(speaker is not None)
        self.chk_voice.setEnabled(speaker is not None)
        self.chk_voice.toggled.connect(lambda on: self._set_muted(not on))
        pv.addWidget(self.chk_voice)

        btn_wrong = QPushButton("Take a wrong turn (test rerouting)")
        btn_wrong.clicked.connect(self.wrong_turn)
        btn_wrong.setEnabled(nav is not None and gps is None)
        pv.addWidget(btn_wrong)

        btn_page = QPushButton("Thumb Pod: BACK")
        btn_page.clicked.connect(self.back_press)
        pv.addWidget(btn_page)

        btn_act = QPushButton("Thumb Pod: ACTION")
        btn_act.clicked.connect(self.action_press)
        pv.addWidget(btn_act)

        pv.addStretch()
        root.addWidget(panel)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._last_tick = time.monotonic()
        self.timer.start(FRAME_MS)

    def _set(self, attr, val):
        setattr(self.screen, attr, val)
        self.screen.update()

    def _on_speed(self, v):
        self.screen.speed_kmh = v
        self.screen.rpm = 1400 + v * 65
        self.screen.gear = 1 if v < 18 else (2 if v < 36 else (3 if v < 54 else (4 if v < 78 else 5)))
        self.lbl_speed.setText(f"Speed: {v} km/h")
        self.screen.update()

    def _on_lean(self, v):
        self.screen.lean_deg = v
        self.lbl_lean.setText(f"Lean Angle: {v}°")
        self.screen.update()

    def _on_ign(self, v):
        self.screen.ign_v = 14.1 if v else 0.0
        self._set_power("RUNNING" if v else "GRACE_STOP", v)

    def _set_power(self, state, ign_on):
        s = self.screen
        if state == "GRACE_STOP" and s.power_state != state:
            s.grace_sec = GRACE_S
        s.power_state, s.ign_on = state, ign_on
        s.update()

    def _menu_open(self):
        s = self.screen
        return s.page == 0 and s.menu is not None and s.menu.is_open

    def back_press(self):
        if self._menu_open():
            self.screen.menu.back()
            self.screen.update()
        else:
            self.next_page()

    def up_down(self, step):
        """step: -1 for UP, +1 for DOWN."""
        s = self.screen
        if self._menu_open():
            s.menu.move(step)
        else:
            s.zoom = max(MIN_ZOOM, min(MAX_ZOOM, s.zoom - step * 0.5))
        s.update()

    def _menu_action(self):
        s = self.screen
        if not s.menu.is_open and self.gps and self.tracker.fix is None:
            return  # nothing is "nearest" until we know where we are
        if not s.menu.is_open:
            s.menu.open(s.lat, s.lon, self.nav.destination is not None)
            return
        choice = s.menu.action(s.speed_kmh)
        if choice is None:
            return
        if choice in (MUTE, UNMUTE):
            self.chk_voice.setChecked(choice == UNMUTE)
            return
        # The simulated bike keeps riding its old road until a new route arrives.
        s.route = s.progress = None
        if choice == STOP_NAVIGATION:
            self.nav.stop()
        else:
            self.nav.go_to((s.lat, s.lon), (choice.lat, choice.lon), choice.name)

    def next_page(self):
        self.screen.page = (self.screen.page + 1) % 3
        self.screen.update()

    def action_press(self):
        if self.screen.incoming_call:
            self.screen.incoming_call = False
        elif self.screen.page == 0 and self.screen.menu:
            self._menu_action()
        else:
            self.screen.music_playing = not self.screen.music_playing
        self.screen.update()

    def _tick(self):
        now = time.monotonic()
        dt, self._last_tick = min(1.0, now - self._last_tick), now
        s = self.screen
        if self.link:
            for st in self.link.poll():
                s.ign_v, s.bat_v = st.ign_v, st.bat_v
                self._set_power(st.state, st.state in ("BOOTING_SBC", "RUNNING"))
            s.link_ok = self.link.alive
        if s.power_state == "GRACE_STOP":
            s.grace_sec = max(0.0, s.grace_sec - dt)
            if s.grace_sec == 0 and not self.link:
                self._set_power("SHUTTING_DOWN", False)
        if self.gps:
            self._read_gps(dt)
        else:
            s.ride(dt)
        if self.nav:
            self._navigate()
        if self.speaker:
            self._speak()
        s.update()

    def _set_muted(self, muted):
        self.speaker.set_muted(muted)
        if self.screen.menu:
            self.screen.menu.muted = muted

    def _speak(self):
        s = self.screen
        prompt = self.prompts.update(s.route, s.progress, s.speed_kmh, self.nav.error if self.nav else "",
                                     s.gps_ok, self.speaker.busy)
        if prompt:
            self.speaker.say(prompt.text, prompt.urgent)
        elif s.progress and s.progress.next and s.progress.to_next < 1000:
            soon = self.prompts.now_text(s.route, s.progress.next)
            if soon:
                self.speaker.prepare(soon)

    def _read_gps(self, dt):
        s, tracker = self.screen, self.tracker
        for fix in self.gps.poll():
            tracker.update(fix)
        s.gps_ok = tracker.live
        pos = tracker.position()
        if pos is None:
            return
        s.now = lambda: tracker.utc() or time.time()
        s.ride_gps(pos, dt)
        if self.start_to:
            (to, name), self.start_to = self.start_to, None
            self.nav.go_to((s.lat, s.lon), to, name)

    def _navigate(self):
        s, nav = self.screen, self.nav
        # Without a signal the position is stale, so never replan from it.
        off = bool(s.progress and s.progress.off_route and s.gps_ok is not False)
        if nav.update((s.lat, s.lon), s.heading, off):
            s.follow(nav.route)
        if s.menu:
            s.menu.lock_if_moving(s.speed_kmh)
        if self.gps and self.tracker.fix is None:
            s.nav_note = "Waiting for GPS..."
        elif s.gps_ok is False:
            s.nav_note = "GPS signal lost"
        else:
            s.nav_note = "Finding a route..." if nav.planning else nav.error

    def wrong_turn(self):
        """Send the simulated rider down another road, about 1.5 km to the side."""
        s = self.screen
        for side in (90, -90, 180):
            a = math.radians(s.heading + side)
            aim = (s.lat + 0.0135 * math.cos(a), s.lon + 0.0141 * math.sin(a))
            try:
                s.ride_path, s.ride_m = self.nav.router.plan((s.lat, s.lon), aim), 0.0
                return
            except NoRoute:
                continue

    def keyPressEvent(self, e):
        k, menu = e.key(), self.screen.menu
        if self._menu_open() and menu.state == "letters" and (
                k == Qt.Key_Backspace or (e.text() and e.text().isalnum())):
            # Bench shortcut: spell with the PC keyboard instead of the picker.
            menu.delete() if k == Qt.Key_Backspace else menu.type(e.text().lower())
        elif k in (Qt.Key_W, Qt.Key_Up):
            self.up_down(-1)
        elif k in (Qt.Key_S, Qt.Key_Down):
            self.up_down(1)
        elif k in (Qt.Key_B, Qt.Key_Escape):
            self.back_press()
        elif k in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.action_press()
        elif k == Qt.Key_D:
            self.screen.day_mode = not self.screen.day_mode
        self.screen.update()


def main():
    ap = argparse.ArgumentParser(description="RydeX 800x480 HUD")
    ap.add_argument("--map", type=Path, default=HERE / "maps/hyderabad.pmtiles")
    ap.add_argument("--routing", type=Path, default=HERE / "maps/hyderabad-routing/tiles.tar")
    ap.add_argument("--from", dest="start", type=lat_lon, default=CHARMINAR,
                    metavar="LAT,LON", help="default: Charminar")
    ap.add_argument("--to", type=lat_lon, metavar="LAT,LON",
                    help="default: Ananthagiri Hills, or nowhere with live GPS")
    ap.add_argument("--name", help="destination name to show")
    ap.add_argument("--gpx", type=Path, help="follow this GPX instead of planning a route")
    ap.add_argument("--serial", help="ESP32-C3 supervisor UART, e.g. /dev/ttyS4")
    ap.add_argument("--gps", help="GPS receiver serial port, e.g. /dev/ttyS2")
    ap.add_argument("--gps-baud", type=int, default=9600, choices=(4800, 9600, 38400, 57600, 115200))
    ap.add_argument("--gps-log", type=Path, help="play back a recorded NMEA file as live GPS")
    ap.add_argument("--voice", type=Path, default=HERE / "voices/en_GB-cori-medium.onnx")
    ap.add_argument("--mute", action="store_true", help="start without spoken prompts")
    ap.add_argument("--start-km", type=float, default=0.0, help="begin the replay this far along")
    ap.add_argument("--zoom", type=float, default=15.5)
    ap.add_argument("--page", type=int, choices=(0, 1, 2), default=0)
    ap.add_argument("--night", action="store_true")
    ap.add_argument("--screenshot", type=Path, help="save one 800x480 frame and exit")
    args = ap.parse_args()

    app = QApplication(sys.argv[:1])
    renderer, map_error = None, ""
    try:
        renderer = MapRenderer(PMTiles(args.map), threaded=not args.screenshot)
    except (OSError, ValueError) as exc:
        map_error = f"No offline map\n{exc}\nRun tools/fetch_map.sh"
    try:
        gps = (GpsLog(args.gps_log) if args.gps_log
               else GpsReceiver(args.gps, args.gps_baud) if args.gps else None)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    start_to = None
    if gps is None and args.to is None:
        args.to = ANANTHAGIRI
    route = nav = None
    gpx = args.gpx
    if not gpx:
        try:
            nav = Navigator(Router(args.routing))
        except (ImportError, OSError) as exc:
            print(f"Routing is off, using the sample ride (see README): {exc}", file=sys.stderr)
            gpx = None if gps else HERE / "routes/charminar-ananthagiri.gpx"
    try:
        if gpx:
            route = Route.load(gpx)
        elif nav and args.to:
            name = args.name or ("Ananthagiri Hills" if args.to == ANANTHAGIRI else "Destination")
            if gps:
                start_to = args.to, name  # planned from the first real position
            else:
                nav.destination = args.to, name
                route = nav.route = nav.router.plan(args.start, args.to, name)
    except NoRoute as exc:
        nav.error = f"No route: {exc}"
    except (OSError, ValueError, TypeError, SyntaxError) as exc:  # ParseError is a SyntaxError
        print(f"No route loaded: {exc}", file=sys.stderr)
    link = SupervisorLink(args.serial) if args.serial else None

    speaker = None
    if not args.screenshot:
        try:
            if not args.voice.exists():
                raise FileNotFoundError(f"{args.voice} (run tools/fetch_voice.sh)")
            speaker = Speaker(lambda: piper_voice(args.voice), find_player())
        except OSError as exc:
            print(f"Voice is off: {exc}", file=sys.stderr)

    win = SimulatorWindow(renderer, route, map_error, link, nav, gps, speaker)
    win.start_to = start_to
    s = win.screen
    s.gps_ok = False if gps else None
    s.zoom = max(MIN_ZOOM, min(MAX_ZOOM, args.zoom))
    s.page, s.day_mode = args.page, not args.night
    s.ride_m = args.start_km * 1000
    s.ride(0.0)
    if not route:
        s.lat, s.lon = args.start
        s.nav_note = nav.error if nav else ""
    if nav:
        try:
            s.menu = DestinationMenu(Places(args.map.with_suffix(".places.sqlite")))
        except sqlite3.Error as exc:
            print(f"Place search is off, run tools/build_places.py: {exc}", file=sys.stderr)
    if speaker:
        win._set_muted(args.mute)
        win.chk_voice.setChecked(not args.mute)
    if args.screenshot:
        win.timer.stop()
        code = 0 if s.grab().save(str(args.screenshot)) else 1
    else:
        signal.signal(signal.SIGINT, lambda *_: app.quit())
        win.show()
        code = app.exec()
        win.timer.stop()
    if renderer:
        renderer.close()
    if link:
        link.close()
    if nav:
        nav.close()
    if gps:
        gps.close()
    if speaker:
        speaker.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
