"""Minimal Mapbox Vector Tile (MVT 2.1) decoder, stdlib only."""
import struct
from typing import NamedTuple

POINT, LINE, POLYGON = 1, 2, 3


class Feature(NamedTuple):
    kind: int      # POINT, LINE or POLYGON
    props: dict
    parts: list    # list of [(x, y), ...] in tile units (0..extent)


def _varint(buf, pos):
    result = shift = 0
    while True:
        b = buf[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if b < 0x80:
            return result, pos
        shift += 7


def _fields(buf):
    """Yield (field_number, value) for each protobuf field in buf."""
    pos, end = 0, len(buf)
    while pos < end:
        key, pos = _varint(buf, pos)
        wire = key & 7
        if wire == 0:
            val, pos = _varint(buf, pos)
        elif wire == 2:
            n, pos = _varint(buf, pos)
            val = buf[pos:pos + n]
            pos += n
        elif wire == 5:
            val = buf[pos:pos + 4]
            pos += 4
        elif wire == 1:
            val = buf[pos:pos + 8]
            pos += 8
        else:
            raise ValueError(f"bad protobuf wire type {wire}")
        yield key >> 3, val


def _packed(buf):
    out, pos, end = [], 0, len(buf)
    while pos < end:
        b = buf[pos]
        pos += 1
        if b >= 0x80:
            result, shift = b & 0x7F, 7
            while True:
                b = buf[pos]
                pos += 1
                result |= (b & 0x7F) << shift
                if b < 0x80:
                    break
                shift += 7
            out.append(result)
        else:
            out.append(b)
    return out


def _value(buf):
    for num, v in _fields(buf):
        if num == 1:
            return v.decode("utf-8", "replace")
        if num == 2:
            return struct.unpack("<f", v)[0]
        if num == 3:
            return struct.unpack("<d", v)[0]
        if num == 4:
            return v - (1 << 64) if v >> 63 else v
        if num == 5:
            return v
        if num == 6:
            return (v >> 1) ^ -(v & 1)
        if num == 7:
            return bool(v)
    return None


def _geometry(cmds):
    parts, cur = [], []
    x = y = i = 0
    n = len(cmds)
    while i < n:
        op, count = cmds[i] & 7, cmds[i] >> 3
        i += 1
        if op == 7:  # ClosePath
            if cur:
                cur.append(cur[0])
            continue
        for _ in range(count):
            dx, dy = cmds[i], cmds[i + 1]
            i += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if op == 1:  # MoveTo starts a new part
                cur = [(x, y)]
                parts.append(cur)
            else:
                cur.append((x, y))
    return parts


def decode(data, layers=None):
    """Return {layer_name: (extent, [Feature, ...])}, limited to `layers` if given."""
    out = {}
    for num, raw in _fields(data):
        if num != 3:
            continue
        name, extent, keys, values, feats = "", 4096, [], [], []
        for f, v in _fields(raw):
            if f == 1:
                name = v.decode()
                if layers is not None and name not in layers:
                    break
            elif f == 2:
                feats.append(v)
            elif f == 3:
                keys.append(v.decode())
            elif f == 4:
                values.append(_value(v))
            elif f == 5:
                extent = v
        if layers is not None and name not in layers:
            continue
        decoded = []
        for raw_feat in feats:
            tags, kind, geom = [], 0, []
            for f, v in _fields(raw_feat):
                if f == 2:
                    tags = _packed(v)
                elif f == 3:
                    kind = v
                elif f == 4:
                    geom = _packed(v)
            props = {keys[tags[i]]: values[tags[i + 1]] for i in range(0, len(tags) - 1, 2)}
            decoded.append(Feature(kind, props, _geometry(geom)))
        out[name] = (extent, decoded)
    return out
