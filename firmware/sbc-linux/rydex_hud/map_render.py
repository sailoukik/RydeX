"""Heading-up vector map renderer: PMTiles -> QPainter.

A dense city view takes far too long to draw at every frame on a small SBC. So a
worker thread draws an image larger than the screen, and the UI thread only
shifts and rotates that image until the bike has moved or turned enough to need a
new one. Zoom follows the 512 px tile convention.
"""
import logging
import math
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

from PySide6.QtCore import QObject, QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QTransform
)

from . import mvt
from .geo import angle_diff, mercator

log = logging.getLogger(__name__)

TILE_PX = 512
MIN_ZOOM, MAX_ZOOM = 9.0, 17.5
CACHE_TILES = 96
MARGIN = 160            # extra pixels drawn around the screen
REDRAW_SHIFT_PX = 50
REDRAW_TURN_DEG = 8.0
LAYERS = {"earth", "landuse", "water", "roads", "buildings", "places", "pois"}

GREEN = {"park", "forest", "wood", "nature_reserve", "national_park", "protected_area",
         "grass", "scrub", "garden", "golf_course", "zoo", "farmland", "orchard"}
# POIs a rider needs, kept few so the screen stays readable at speed.
POIS = {"fuel": ("F", "#C2410C"), "hospital": ("H", "#DC2626"), "police": ("P", "#1D4ED8"),
        "motorcycle_repair": ("R", "#6D28D9"), "car_repair": ("R", "#6D28D9")}

# class -> (casing width, fill width) in px at zoom 15; drawn in this order
ROADS = OrderedDict([
    ("path", (0, 1.6)), ("rail", (0, 2.0)), ("minor", (6.0, 4.0)), ("tertiary", (8.5, 6.0)),
    ("primary", (11.0, 8.0)), ("trunk", (13.0, 9.5)), ("motorway", (15.0, 11.0)),
])
MIN_ROAD_ZOOM = {"path": 14, "minor": 13, "rail": 11}


class Theme(NamedTuple):
    land: str
    green: str
    water: str
    building: str
    casing: str
    roads: dict
    text: str
    halo: str
    route: str


DAY = Theme("#F4F2EC", "#CFE8C4", "#8EC5EE", "#DDD8CE", "#6B7280",
            {"path": "#A8A29E", "rail": "#78716C", "minor": "#FFFFFF", "tertiary": "#FFF7D6",
             "primary": "#FFE08A", "trunk": "#FFC24B", "motorway": "#FF9F1C"},
            "#0B1220", "#FFFFFF", "#0057D9")
NIGHT = Theme("#0B0F14", "#10261B", "#0C2A44", "#1A222C", "#05080B",
              {"path": "#3F4A57", "rail": "#475569", "minor": "#3B4654", "tertiary": "#4B5866",
               "primary": "#7A6532", "trunk": "#94712A", "motorway": "#B07A22"},
              "#E5E7EB", "#05080B", "#38BDF8")


class View(NamedTuple):
    lat: float
    lon: float
    zoom: float
    bearing: float
    night: bool

    def moved_too_far(self, new):
        """True when an image drawn for this view should be replaced for `new`."""
        (ax, ay), (bx, by) = mercator(self.lat, self.lon), mercator(new.lat, new.lon)
        shift = math.hypot(ax - bx, ay - by) * TILE_PX * 2.0 ** new.zoom
        return (self.zoom != new.zoom or self.night != new.night or shift > REDRAW_SHIFT_PX
                or abs(angle_diff(self.bearing, new.bearing)) > REDRAW_TURN_DEG)


class Label(NamedTuple):
    x: float
    y: float
    text: str
    angle: float    # degrees in tile space, for road names
    min_zoom: float
    rank: float     # lower draws first
    style: str      # "place", "road", "shield" or a POI kind
    length: float   # tile units available along the road


class Chunks:
    """Geometry split into small paths by grid cell.

    Qt's cost for stroking one path grows much faster than its size, so a city
    tile as a single path takes seconds. Small paths also allow culling.
    """
    GRID = 8
    MAX_ELEMENTS = 200

    def __init__(self):
        self.paths = []   # (path, bounding rect), filled by finish()
        self._cells = {}

    def add(self, parts, extent):
        x, y = parts[0][0]
        cell = (x * self.GRID // extent, y * self.GRID // extent)
        path = self._cells.get(cell)
        if path is None or path.elementCount() > self.MAX_ELEMENTS:
            path = self._cells[cell] = QPainterPath()
            path.setFillRule(Qt.OddEvenFill)
            self.paths.append(path)
        _add(path, parts)

    def add_lines(self, parts, extent):
        # One feature can bundle every residential road in the tile.
        for part in parts:
            self.add([part], extent)

    def finish(self):
        self.paths = [(q, q.boundingRect()) for q in self.paths]
        self._cells = {}


class Tile:
    __slots__ = ("extent", "green", "water", "streams", "buildings", "roads", "labels")

    def __init__(self):
        self.extent = 4096
        self.green, self.water = QPainterPath(), QPainterPath()
        self.streams, self.buildings = Chunks(), Chunks()
        self.roads = {}    # class -> Chunks
        self.labels = []


def _road_class(props):
    kind, detail = props.get("kind"), props.get("kind_detail", "")
    if kind == "highway":
        return "motorway"
    if kind == "major_road":
        base = detail.removesuffix("_link")
        return {"trunk": "trunk", "primary": "primary"}.get(base, "tertiary")
    return {"minor_road": "minor", "path": "path", "rail": "rail"}.get(kind)


def _name(props):
    return props.get("name:en") or props.get("name")


def _add(path, parts):
    for part in parts:
        path.moveTo(*part[0])
        for x, y in part[1:]:
            path.lineTo(x, y)


def _straightest(parts):
    """Longest single segment: (mid x, mid y, angle, length)."""
    best = None
    for part in parts:
        for (x1, y1), (x2, y2) in zip(part, part[1:]):
            n = math.hypot(x2 - x1, y2 - y1)
            if best is None or n > best[3]:
                best = ((x1 + x2) / 2, (y1 + y2) / 2, math.degrees(math.atan2(y2 - y1, x2 - x1)), n)
    return best


def build_tile(data):
    t = Tile()
    layers = mvt.decode(data, LAYERS)
    for path in (t.green, t.water):
        path.setFillRule(Qt.OddEvenFill)
    for name, (extent, feats) in layers.items():
        t.extent = extent
        for f in feats:
            p = f.props
            if name == "landuse" and f.kind == mvt.POLYGON and p.get("kind") in GREEN:
                _add(t.green, f.parts)
            elif name == "water" and f.kind == mvt.POLYGON:
                _add(t.water, f.parts)
            elif name == "water" and f.kind == mvt.LINE and f.parts:
                t.streams.add_lines(f.parts, extent)
            elif name == "buildings" and f.kind == mvt.POLYGON and p.get("kind") == "building" and f.parts:
                t.buildings.add(f.parts, extent)
            elif name == "roads" and f.kind == mvt.LINE and f.parts:
                cls = _road_class(p)
                if cls is None:
                    continue
                t.roads.setdefault(cls, Chunks()).add_lines(f.parts, extent)
                if cls in ("path", "rail"):
                    continue
                seg = _straightest(f.parts)
                if seg is None:
                    continue
                order = list(ROADS).index(cls)
                if p.get("ref") and cls != "minor" and len(p["ref"]) <= 8:
                    t.labels.append(Label(seg[0], seg[1], p["ref"], 0, 9, 20 - order, "shield", 0))
                if _name(p):
                    t.labels.append(Label(*seg[:2], _name(p), seg[2],
                                          15 if cls == "minor" else 13, 60 - order, "road", seg[3]))
            elif name in ("places", "pois") and f.kind == mvt.POINT and f.parts:
                x, y = f.parts[0][0]
                if not (0 <= x < extent and 0 <= y < extent):
                    continue  # the neighbouring tile owns it
                if name == "places" and _name(p):
                    t.labels.append(Label(x, y, _name(p), 0, p.get("min_zoom", 0) - 1,
                                          10 - p.get("population_rank", 0) / 2, "place", 0))
                elif name == "pois" and p.get("kind") in POIS:
                    # Many Indian fuel pumps have no name in OSM; still show them.
                    text = _name(p) or p["kind"].replace("_", " ").capitalize()
                    rank = 30 if p["kind"] == "fuel" else 40
                    t.labels.append(Label(x, y, text, 0, 14, rank, p["kind"], 0))
    for chunks in (t.streams, t.buildings, *t.roads.values()):
        chunks.finish()
    return t


class MapRenderer(QObject):
    frameReady = Signal()

    def __init__(self, archive, threaded=True):
        super().__init__()
        self.archive = archive
        self._cache = OrderedDict()   # (z, x, y) -> Tile or None when absent
        self._pool = ThreadPoolExecutor(1, "map") if threaded else None
        self._job = None
        self._frame = None            # (View, route, QImage) from the last finished job
        self._text = {}               # (text, size) -> (path, width)
        self._route_chunks = []
        self._route = None

    def close(self):
        if self._pool:
            self._pool.shutdown(wait=True, cancel_futures=True)
        self.archive.close()

    # --- tiles -----------------------------------------------------------
    def _tile(self, key):
        if key not in self._cache:
            try:
                data = self.archive.get(*key)
                self._cache[key] = build_tile(data) if data else None
            except Exception:  # one damaged tile must not take the map down
                log.exception("tile %s unreadable", key)
                self._cache[key] = None
        self._cache.move_to_end(key)
        return self._cache[key]

    def _visible(self, world_rect, zoom):
        z = max(self.archive.min_zoom, min(self.archive.max_zoom, int(zoom)))
        n = 1 << z
        x0, x1 = (max(0, min(n - 1, int(v * n))) for v in (world_rect.left(), world_rect.right()))
        y0, y1 = (max(0, min(n - 1, int(v * n))) for v in (world_rect.top(), world_rect.bottom()))
        keys = [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
        found = [(k, t) for k in keys if (t := self._tile(k))]
        while len(self._cache) > CACHE_TILES:
            self._cache.popitem(last=False)
        return found

    # --- drawing ---------------------------------------------------------
    def paint(self, p, rect, lat, lon, zoom, bearing, anchor, night=False, route=None, pins=(),
              reserved=()):
        """Draw the map into rect with (lat, lon) at `anchor` and `bearing` pointing up.

        No label is placed over the `reserved` rectangles (HUD cards).
        """
        want = View(lat, lon, max(MIN_ZOOM, min(MAX_ZOOM, zoom)), bearing, night)
        if self._pool is None:
            self._render(p, rect, want, anchor, route, pins, reserved)
            return
        if self._job is None or self._job.done():
            if (self._frame is None or self._frame[1] is not route
                    or self._frame[0].moved_too_far(want)):
                self._job = self._pool.submit(self._render_frame, want, QRect(rect),
                                              QPointF(anchor), route, pins, reserved)
        p.save()
        p.setClipRect(rect)
        p.fillRect(rect, QColor((NIGHT if night else DAY).land))
        if self._frame:
            have, _, image = self._frame
            (hx, hy), (cx, cy) = mercator(have.lat, have.lon), mercator(lat, lon)
            px = TILE_PX * 2.0 ** have.zoom
            grow = 2.0 ** (want.zoom - have.zoom)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.setTransform(QTransform().translate(anchor.x(), anchor.y()).rotate(-bearing)
                           .scale(grow, grow).translate((hx - cx) * px, (hy - cy) * px)
                           .rotate(have.bearing)
                           .translate(rect.x() - anchor.x() - MARGIN, rect.y() - anchor.y() - MARGIN))
            p.drawImage(0, 0, image)
        p.restore()

    def _render_frame(self, view, rect, anchor, route, pins, reserved):
        """Worker thread: draw one oversized image and publish it."""
        try:
            image = QImage(rect.width() + 2 * MARGIN, rect.height() + 2 * MARGIN, QImage.Format_RGB32)
            shift = QPointF(MARGIN, MARGIN) - rect.topLeft()
            p = QPainter(image)
            p.setRenderHint(QPainter.Antialiasing)
            self._render(p, image.rect(), view, anchor + shift, route, pins,
                         [QRectF(r).translated(shift) for r in reserved])
            p.end()
            self._frame = view, route, image
        except Exception:
            log.exception("map frame failed")
        self.frameReady.emit()

    def _render(self, p, rect, view, anchor, route, pins, reserved):
        theme = NIGHT if view.night else DAY
        zoom, bearing = view.zoom, view.bearing
        cx, cy = mercator(view.lat, view.lon)
        px = TILE_PX * 2.0 ** zoom  # pixels per world unit

        def world_to_screen(ox, oy, scale):
            # Offsets from the centre are taken first to keep doubles precise.
            return (QTransform().translate(anchor.x(), anchor.y()).rotate(-bearing)
                    .translate((ox - cx) * px, (oy - cy) * px).scale(scale * px, scale * px))

        world = world_to_screen(cx, cy, 1.0).inverted()[0].mapRect(QRectF(rect))
        world.translate(cx, cy)
        tiles = [(k, t, world_to_screen(k[1] / (1 << k[0]), k[2] / (1 << k[0]),
                                        1.0 / ((1 << k[0]) * t.extent)))
                 for k, t in self._visible(world, zoom)]

        p.save()
        p.setClipRect(rect)
        p.fillRect(rect, QColor(theme.land))
        self._fill(p, tiles, "green", theme.green)
        self._fill(p, tiles, "water", theme.water)
        self._stroke(p, rect, tiles, lambda t: t.streams, theme.water, 2.0)
        if zoom >= 15:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.building))
            self._draw_chunks(p, rect, tiles, lambda t: t.buildings)
        k = max(0.45, min(2.6, 2.0 ** ((zoom - 15) * 0.7)))
        shown = [c for c in ROADS if zoom >= MIN_ROAD_ZOOM.get(c, 0)]
        for cls in shown:
            if ROADS[cls][0] and zoom >= 11.5:
                self._stroke(p, rect, tiles, lambda t: t.roads.get(cls), theme.casing, ROADS[cls][0] * k)
        for cls in shown:
            self._stroke(p, rect, tiles, lambda t: t.roads.get(cls), theme.roads[cls], ROADS[cls][1] * k)
        if route:
            self._paint_route(p, route, world, world_to_screen, theme, max(7.0, 9.0 * k))
        self._paint_labels(p, rect, tiles, zoom, bearing, theme, reserved)
        for plat, plon, name in pins:
            wx, wy = mercator(plat, plon)
            self._paint_pin(p, world_to_screen(wx, wy, 1.0).map(QPointF(0, 0)), name, theme)
        p.restore()

    @staticmethod
    def _fill(p, tiles, attr, color):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        for _, t, tr in tiles:
            path = getattr(t, attr)
            if not path.isEmpty():
                p.setTransform(tr)
                p.drawPath(path)
        p.resetTransform()

    @staticmethod
    def _draw_chunks(p, rect, tiles, get, margin=0.0):
        """Draw the chunks that touch the screen, using the current pen and brush."""
        for _, t, tr in tiles:
            chunks = get(t)
            if chunks is None or not chunks.paths:
                continue
            m = margin / math.hypot(tr.m11(), tr.m12())
            view = tr.inverted()[0].mapRect(QRectF(rect)).adjusted(-m, -m, m, m)
            p.setTransform(tr)
            for path, box in chunks.paths:
                # Not intersects(): that is false for the flat box of a straight road.
                if (box.left() <= view.right() and box.right() >= view.left()
                        and box.top() <= view.bottom() and box.bottom() >= view.top()):
                    p.drawPath(path)
        p.resetTransform()

    def _stroke(self, p, rect, tiles, get, color, width):
        pen = QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        pen.setCosmetic(True)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        self._draw_chunks(p, rect, tiles, get, width)

    def _paint_route(self, p, route, world, world_to_screen, theme, width):
        if route is not self._route:
            self._route, self._route_chunks = route, []
            pts = [mercator(*pt) for pt in route.points]
            for i in range(0, len(pts) - 1, 50):
                ox, oy = pts[i]
                path = QPainterPath()
                # 1e7 units per world keeps path coordinates in a comfortable range.
                _add(path, [[((x - ox) * 1e7, (y - oy) * 1e7) for x, y in pts[i:i + 51]]])
                b = path.boundingRect()
                box = QRectF(ox + b.x() / 1e7, oy + b.y() / 1e7, b.width() / 1e7, b.height() / 1e7)
                self._route_chunks.append((ox, oy, box.adjusted(-1e-9, -1e-9, 1e-9, 1e-9), path))
        p.setBrush(Qt.NoBrush)
        for color, w in ((theme.halo, width + 4), (theme.route, width)):
            pen = QPen(QColor(color), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            pen.setCosmetic(True)
            p.setPen(pen)
            for ox, oy, box, path in self._route_chunks:
                if box.intersects(world):
                    p.setTransform(world_to_screen(ox, oy, 1e-7))
                    p.drawPath(path)
        p.resetTransform()

    def _glyphs(self, text, size):
        key = (text, size)
        if key not in self._text:
            if len(self._text) > 2000:
                self._text.clear()
            font = QFont("Sans")
            font.setPixelSize(size)
            font.setBold(True)
            path = QPainterPath()
            width = QFontMetricsF(font).horizontalAdvance(text)
            path.addText(-width / 2, size * 0.36, font, text)
            self._text[key] = path, width
        return self._text[key]

    def _draw_text(self, p, text, size, color, halo):
        path, _ = self._glyphs(text, size)
        if halo:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(halo), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawPath(path)

    def _paint_labels(self, p, rect, tiles, zoom, bearing, theme, reserved):
        labels = []
        for _, t, tr in tiles:
            scale = math.hypot(tr.m11(), tr.m12())
            for lb in t.labels:
                if zoom < lb.min_zoom:
                    continue
                pos = tr.map(QPointF(lb.x, lb.y))
                if rect.contains(pos.toPoint()):
                    labels.append((lb.rank, lb.text, lb, pos, scale))
        labels.sort(key=lambda e: e[:2])
        taken, seen = [QRectF(r) for r in reserved], {}
        for _, text, lb, pos, scale in labels:
            if any((pos - o).manhattanLength() < 320 for o in seen.get(text, ())):
                continue
            size = {"place": 17, "shield": 13, "road": 14}.get(lb.style, 13)
            width = self._glyphs(text, size)[1]
            angle = 0.0
            if lb.style == "road":
                if lb.length * scale < width * 0.8:
                    continue
                angle = (lb.angle - bearing + 90) % 180 - 90  # keep upright
            a = math.radians(angle)
            w, h = width + 10, size + 8
            if lb.style in POIS:
                h += 20
            bw = abs(w * math.cos(a)) + abs(h * math.sin(a))
            bh = abs(w * math.sin(a)) + abs(h * math.cos(a))
            box = QRectF(pos.x() - bw / 2, pos.y() - bh / 2, bw, bh)
            if any(box.intersects(o) for o in taken):
                continue
            taken.append(box)
            seen.setdefault(text, []).append(pos)
            p.save()
            p.translate(pos)
            if lb.style == "shield":
                p.setPen(QPen(QColor("#FFFFFF"), 1.5))
                p.setBrush(QColor("#15803D"))
                p.drawRoundedRect(QRectF(-w / 2, -h / 2, w, h), 4, 4)
                self._draw_text(p, text, size, "#FFFFFF", None)
            elif lb.style in POIS:
                letter, color = POIS[lb.style]
                p.setPen(QPen(QColor("#FFFFFF"), 1.5))
                p.setBrush(QColor(color))
                p.drawEllipse(QPointF(0, -9), 10, 10)
                p.translate(0, -9)
                self._draw_text(p, letter, 13, "#FFFFFF", None)
                p.translate(0, 21)
                self._draw_text(p, text, size, theme.text, theme.halo)
            else:
                p.rotate(angle)
                self._draw_text(p, text, size, theme.text, theme.halo)
            p.restore()

    def _paint_pin(self, p, pos, name, theme):
        p.save()
        p.translate(pos)
        p.setPen(QPen(QColor("#FFFFFF"), 2))
        p.setBrush(QColor("#DC2626"))
        p.drawEllipse(QPointF(0, 0), 9, 9)
        p.translate(0, 22)
        self._draw_text(p, name, 15, theme.text, theme.halo)
        p.restore()
