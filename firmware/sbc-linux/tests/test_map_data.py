import gzip
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rydex_hud import mvt
from rydex_hud.pmtiles import PMTiles, zxy_to_tile_id


def varint(n):
    out = b""
    while n > 0x7F:
        out += bytes([n & 0x7F | 0x80])
        n >>= 7
    return out + bytes([n])


def field(num, value):
    if isinstance(value, int):
        return varint(num << 3) + varint(value)
    return varint(num << 3 | 2) + varint(len(value)) + value


def directory(entries):
    out, last = varint(len(entries)), 0
    for tid, *_ in entries:
        out, last = out + varint(tid - last), tid
    for i in (1, 2):
        for e in entries:
            out += varint(e[i])
    for e in entries:
        out += varint(e[3] + 1)
    return gzip.compress(out)


def archive(tile_type=1):
    """Root dir -> one leaf dir -> tile 1/0/0 plus a run of two ids (1/1/1, 1/1/0)."""
    a, b = gzip.compress(b"AAA"), gzip.compress(b"BBB")
    leaf = directory([(1, 1, len(a), 0), (3, 2, len(b), len(a))])
    root = directory([(1, 0, len(leaf), 0)])
    leaf_off = 127 + len(root)
    tiles_off = leaf_off + len(leaf)
    head = b"PMTiles\x03" + struct.pack("<8Q", 127, len(root), 0, 0, leaf_off, len(leaf),
                                        tiles_off, len(a + b))
    head += struct.pack("<3Q", 3, 2, 2) + bytes([1, 2, 2, tile_type, 0, 1])
    head += struct.pack("<4i", 777500000, 170000000, 790000000, 178000000)
    return head.ljust(127, b"\0") + root + leaf + a + b


class PMTilesTest(unittest.TestCase):
    def open(self, data):
        f = tempfile.NamedTemporaryFile(suffix=".pmtiles")
        self.addCleanup(f.close)
        f.write(data)
        f.flush()
        return PMTiles(f.name)

    def test_tile_ids_match_spec(self):
        self.assertEqual([zxy_to_tile_id(*t) for t in
                          ((0, 0, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0), (2, 0, 0))],
                         [0, 1, 2, 3, 4, 5])
        self.assertEqual(zxy_to_tile_id(12, 3423, 1763), 19078479)

    def test_leaf_directory_runs_and_gaps(self):
        p = self.open(archive())
        self.addCleanup(p.close)
        self.assertEqual(p.bounds, (77.75, 17.0, 79.0, 17.8))
        self.assertEqual(p.get(1, 0, 0), b"AAA")
        self.assertIsNone(p.get(1, 0, 1))
        self.assertEqual(p.get(1, 1, 1), b"BBB")
        self.assertEqual(p.get(1, 1, 0), b"BBB")
        self.assertIsNone(p.get(0, 0, 0))
        self.assertIsNone(p.get(2, 0, 0))

    def test_rejects_wrong_files(self):
        for bad in (b"", b"SQLite format 3\0" + b"\0" * 200, archive()[:60], archive(tile_type=2)):
            with self.assertRaises(ValueError):
                self.open(bad)


class MvtTest(unittest.TestCase):
    def layer(self, name):
        def cmds(*v):
            return b"".join(map(varint, v))
        zz = lambda n: (n << 1) ^ (n >> 31)
        line = cmds(1 << 3 | 1, zz(10), zz(20), 2 << 3 | 2, zz(-5), zz(300), zz(0), zz(-1))
        poly = cmds(1 << 3 | 1, zz(0), zz(0), 2 << 3 | 2, zz(8), zz(0), zz(0), zz(8), 1 << 3 | 7,
                    1 << 3 | 1, zz(1), zz(1), 1 << 3 | 2, zz(1), zz(1))
        feats = [field(2, cmds(0, 0, 1, 1)) + field(3, 2) + field(4, line),
                 field(3, 3) + field(4, poly)]
        body = field(1, name.encode()) + b"".join(field(2, f) for f in feats)
        body += field(3, b"kind") + field(3, b"rank")
        body += field(4, field(1, "सड़क".encode())) + field(4, field(6, zz(-7))) + field(5, 512)
        return field(3, body + field(15, 2))

    def test_geometry_and_props(self):
        out = mvt.decode(self.layer("roads") + self.layer("junk"), {"roads"})
        self.assertEqual(list(out), ["roads"])
        extent, (line, poly) = out["roads"]
        self.assertEqual(extent, 512)
        self.assertEqual(line, (mvt.LINE, {"kind": "सड़क", "rank": -7}, [[(10, 20), (5, 320), (5, 319)]]))
        self.assertEqual(poly.parts, [[(0, 0), (8, 0), (8, 8), (0, 0)], [(9, 9), (10, 10)]])


if __name__ == "__main__":
    unittest.main()
