#!/usr/bin/env python3
"""
RydeX 800x480 Linux HUD & XPulse 200 4V Dash Simulator.
Matches the exact resolution of the DWIN LI80480C050HA9098 5.0" 900-nit IPS panel.

Controls (simulating the 4-button left-grip thumb pod):
  W / Up      : Zoom In / Menu Up
  S / Down    : Zoom Out / Menu Down
  Space/Enter : Action (Play/Pause, Answer Call, Reset Fuel Trip on Telemetry)
  Esc / B     : Cycle Page (MAP -> RALLY TELEMETRY -> MEDIA/BIKE)
  D           : Toggle Sun Day / Night Mode
"""

import math
import sys
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush, QPolygonF, QPainterPath
from PySide6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QSlider, QPushButton, QCheckBox, QGroupBox
)


class RydeXScreen(QWidget):
    """Exact 800x480 RydeX display canvas."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(800, 480)
        self.page = 0  # 0=Map, 1=Telemetry, 2=Rally/Media
        self.day_mode = True
        self.zoom = 1.0
        self.sim_t = 0.0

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
        self.grace_sec = 120
        self.music_playing = True
        self.incoming_call = False
        self.saved_pins = [
            ("HP Fuel Bunk", 140, 120, "#E65100"),
            ("Trailhead", 580, 155, "#2E7D32"),
            ("Viewpoint", 640, 310, "#1565C0"),
        ]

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
            road_major = QColor("#F59E0B")
            road_minor = QColor("#CBD5E1")
            park_col = QColor("#BBF7D0")
        else:
            bg = QColor("#0B0F14")
            card = QColor("#151C24")
            border = QColor("#2A3542")
            fg = QColor("#F8FAFC")
            sub = QColor("#94A3B8")
            accent = QColor("#FB923C")
            road_major = QColor("#D97706")
            road_minor = QColor("#334155")
            park_col = QColor("#143326")

        p.fillRect(0, 0, 800, 480, bg)

        if self.page == 0:
            self._draw_map_page(p, bg, card, border, fg, sub, accent, road_major, road_minor, park_col)
        elif self.page == 1:
            self._draw_telemetry_page(p, card, border, fg, sub, accent)
        else:
            self._draw_rally_media_page(p, card, border, fg, sub, accent)

        # Top-right status badges (Battery, Ign, TPMS warning)
        self._draw_status_strip(p, card, border, fg, sub, accent)

        # Bottom persistent media / control hint bar
        self._draw_bottom_bar(p, card, border, fg, sub, accent)

        # Incoming call overlay
        if self.incoming_call:
            self._draw_call_overlay(p, accent)

        # Key-OFF LiPo grace countdown banner
        if not self.ign_on:
            self._draw_grace_banner(p)

    def _draw_map_page(self, p, bg, card, border, fg, sub, accent, road_major, road_minor, park_col):
        # Simulated offline OSM vector map area
        p.save()
        p.setClipRect(0, 0, 800, 434)
        cx, cy = 400, 255
        p.translate(cx, cy)
        p.scale(self.zoom, self.zoom)
        p.translate(-cx, -cy)

        # Forest / terrain patch
        p.setBrush(QBrush(park_col))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(460, 40, 310, 210, 28, 28)

        # Minor grid / trails
        p.setPen(QPen(road_minor, 4, Qt.SolidLine, Qt.RoundCap))
        for y in (120, 210, 310, 385):
            p.drawLine(20, y, 780, y)
        for x in (140, 290, 520, 670):
            p.drawLine(x, 40, x, 420)

        # Main highway curve
        p.setBrush(Qt.NoBrush)
        highway = QPainterPath()
        highway.moveTo(80, 420)
        highway.cubicTo(260, 330, 380, 260, 400, 200)
        highway.cubicTo(420, 140, 560, 120, 740, 85)
        p.setPen(QPen(road_major, 10, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(highway)

        # Active offline route line
        route = QPainterPath()
        route.moveTo(400, 255)
        route.lineTo(400, 200)
        route.cubicTo(420, 140, 560, 120, 640, 105)
        p.setPen(QPen(QColor("#0284C7"), 6, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(route)

        # Exported Google Maps Saved Places pins
        p.setFont(QFont("Sans", 9, QFont.Bold))
        for label, px, py, col in self.saved_pins:
            p.setBrush(QBrush(QColor(col)))
            p.setPen(QPen(Qt.white, 2))
            p.drawEllipse(QPointF(px, py), 9, 9)
            p.setPen(QPen(fg))
            p.drawText(px + 13, py + 4, label)

        # Bike arrow at center
        p.save()
        p.translate(400, 255)
        p.rotate(self.lean_deg * 0.4)
        tri = QPolygonF([QPointF(0, -16), QPointF(12, 13), QPointF(0, 7), QPointF(-12, 13)])
        p.setBrush(QBrush(accent))
        p.setPen(QPen(Qt.white, 2))
        p.drawPolygon(tri)
        p.restore()
        p.restore()

        # Left Turn-by-Turn Card (OsmAnd / Organic Maps style)
        p.setBrush(QBrush(QColor("#0F172A") if self.day_mode else card))
        p.setPen(QPen(accent, 2))
        p.drawRoundedRect(14, 14, 285, 96, 14, 14)
        p.setPen(QPen(QColor("#22C55E"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(46, 86, 46, 42)
        p.drawLine(46, 42, 76, 42)
        p.drawLine(66, 32, 76, 42)
        p.drawLine(66, 52, 76, 42)

        p.setPen(QColor("#F8FAFC"))
        p.setFont(QFont("Sans", 22, QFont.Bold))
        p.drawText(95, 50, "240 m")
        p.setFont(QFont("Sans", 11))
        p.setPen(QColor("#CBD5E1"))
        p.drawText(95, 76, "NH-48 → Nandi Trail")
        p.drawText(95, 96, "ETA 16:42  •  18.4 km")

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
        p.drawText(142, 376, f"G{self.gear}")
        p.setPen(sub)
        p.setFont(QFont("Sans", 10))
        p.drawText(26, 414, f"{self.rpm} RPM  •  {self.eng_temp_c}°C")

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
        p.drawText(558, 41, f"{self.ign_v:.1f}V  |  {self.tpms_f_psi:.0f}/{self.tpms_r_psi:.0f} PSI")
        p.setBrush(QBrush(QColor("#22C55E") if tpms_ok else QColor("#EF4444")))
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
        p.drawText(435, 462, "W/S: Zoom  •  Space: Play/Pause  •  B: Page  •  D: Sun")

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
        p.drawText(200, 101, f"KEY OFF — On LiPo Backup ({self.grace_sec}s to safe shutdown)")


class SimulatorWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RydeX 800x480 Simulator (2026 XPulse 200 4V)")
        root = QHBoxLayout(self)

        self.screen = RydeXScreen()
        root.addWidget(self.screen)

        # Side control panel to test motorcycle states for free
        panel = QGroupBox("Bike & Thumb-Pod Simulator")
        pv = QVBoxLayout(panel)

        self.lbl_speed = QLabel("Speed: 64 km/h")
        sl_speed = QSlider(Qt.Horizontal)
        sl_speed.setRange(0, 125)
        sl_speed.setValue(64)
        sl_speed.valueChanged.connect(self._on_speed)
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
        pv.addWidget(chk_ign)

        chk_tpms = QCheckBox("Simulate Front Puncture (16 PSI)")
        chk_tpms.toggled.connect(lambda v: self._set("tpms_f_psi", 16.0 if v else 25.0))
        pv.addWidget(chk_tpms)

        chk_call = QCheckBox("Simulate Incoming Call")
        chk_call.toggled.connect(lambda v: self._set("incoming_call", v))
        pv.addWidget(chk_call)

        btn_page = QPushButton("Thumb Pod: BACK (Switch Page)")
        btn_page.clicked.connect(self.next_page)
        pv.addWidget(btn_page)

        btn_act = QPushButton("Thumb Pod: ACTION (Play/Pause)")
        btn_act.clicked.connect(self.action_press)
        pv.addWidget(btn_act)

        pv.addStretch()
        root.addWidget(panel)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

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
        self.screen.ign_on = v
        self.screen.ign_v = 14.1 if v else 0.0
        self.screen.grace_sec = 120
        self.screen.update()

    def next_page(self):
        self.screen.page = (self.screen.page + 1) % 3
        self.screen.update()

    def action_press(self):
        if self.screen.incoming_call:
            self.screen.incoming_call = False
        else:
            self.screen.music_playing = not self.screen.music_playing
        self.screen.update()

    def _tick(self):
        if not self.screen.ign_on and self.screen.grace_sec > 0:
            self.screen.grace_sec -= 1
            self.screen.update()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key_W, Qt.Key_Up):
            self.screen.zoom = min(2.2, self.screen.zoom + 0.15)
        elif k in (Qt.Key_S, Qt.Key_Down):
            self.screen.zoom = max(0.6, self.screen.zoom - 0.15)
        elif k in (Qt.Key_B, Qt.Key_Escape):
            self.next_page()
        elif k in (Qt.Key_Space, Qt.Key_Return):
            self.action_press()
        elif k == Qt.Key_D:
            self.screen.day_mode = not self.screen.day_mode
        self.screen.update()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = SimulatorWindow()
    win.show()
    sys.exit(app.exec())
