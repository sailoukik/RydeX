"""Read-only PMTiles v3 archive reader (stdlib only).

One PMTiles file holds a whole region, so the HUD needs no tile server and no
network. Spec: https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md
"""
import gzip
import mmap
import struct
from bisect import bisect_right
from functools import lru_cache

HEADER_LEN = 127
GZIP = 2
NO_COMPRESSION = 1
TYPE_MVT = 1


def zxy_to_tile_id(z, x, y):
    """Position of a tile along the per-zoom Hilbert curve, offset by lower zooms."""
    if not (0 <= x < 1 << z and 0 <= y < 1 << z):
        raise ValueError(f"tile {z}/{x}/{y} out of range")
    tile_id = ((1 << 2 * z) - 1) // 3
    s = (1 << z) >> 1
    while s:
        rx = 1 if x & s else 0
        ry = 1 if y & s else 0
        tile_id += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1:
                x, y = s - 1 - (x & (s - 1)), s - 1 - (y & (s - 1))
            x, y = y, x
        s >>= 1
    return tile_id


def _read_directory(raw):
    """Decode a directory into parallel lists (ids, run_lengths, lengths, offsets)."""
    pos = 0

    def varint():
        nonlocal pos
        result = shift = 0
        while True:
            b = raw[pos]
            pos += 1
            result |= (b & 0x7F) << shift
            if b < 0x80:
                return result
            shift += 7

    n = varint()
    ids, last = [], 0
    for _ in range(n):
        last += varint()
        ids.append(last)
    runs = [varint() for _ in range(n)]
    lengths = [varint() for _ in range(n)]
    offsets = []
    for i in range(n):
        v = varint()
        # 0 means "directly after the previous entry"
        offsets.append(offsets[i - 1] + lengths[i - 1] if v == 0 and i else v - 1)
    return ids, runs, lengths, offsets


class PMTiles:
    def __init__(self, path):
        self._file = open(path, "rb")
        try:
            self._data = mmap.mmap(self._file.fileno(), 0, access=mmap.ACCESS_READ)
        except ValueError as exc:  # empty file
            self._file.close()
            raise ValueError(f"{path} is not a PMTiles v3 archive") from exc
        h = self._data[:HEADER_LEN]
        if len(h) < HEADER_LEN or h[:7] != b"PMTiles" or h[7] != 3:
            self.close()
            raise ValueError(f"{path} is not a PMTiles v3 archive")
        (self._root_off, self._root_len, _, _, self._leaf_off, _,
         self._tile_off, _) = struct.unpack_from("<8Q", h, 8)
        self._internal_comp, self._tile_comp, tile_type = h[97], h[98], h[99]
        self.min_zoom, self.max_zoom = h[100], h[101]
        w, s, e, n = struct.unpack_from("<4i", h, 102)
        self.bounds = (w / 1e7, s / 1e7, e / 1e7, n / 1e7)  # lon/lat W S E N
        if tile_type != TYPE_MVT:
            self.close()
            raise ValueError(f"{path} does not contain vector (MVT) tiles")
        self._leaf = lru_cache(maxsize=32)(self._load_directory)

    def close(self):
        self._data.close()
        self._file.close()

    @staticmethod
    def _decompress(raw, method):
        if method == GZIP:
            return gzip.decompress(raw)
        if method == NO_COMPRESSION:
            return raw
        raise ValueError(f"unsupported PMTiles compression {method}")

    def _load_directory(self, offset, length):
        return _read_directory(self._decompress(self._data[offset:offset + length], self._internal_comp))

    def get(self, z, x, y):
        """Decompressed MVT bytes, or None when the archive has no such tile."""
        tile_id = zxy_to_tile_id(z, x, y)
        offset, length = self._root_off, self._root_len
        for _ in range(4):  # spec allows root + up to 3 leaf levels
            ids, runs, lengths, offsets = self._leaf(offset, length)
            i = bisect_right(ids, tile_id) - 1
            if i < 0:
                return None
            if runs[i] == 0:  # leaf directory pointer
                offset, length = self._leaf_off + offsets[i], lengths[i]
                continue
            if tile_id - ids[i] >= runs[i]:
                return None
            start = self._tile_off + offsets[i]
            return self._decompress(self._data[start:start + lengths[i]], self._tile_comp)
        return None
