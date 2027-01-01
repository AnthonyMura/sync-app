"""Generate the Sync App sunset icon (PNG + ICO) with stdlib only."""
import struct
import zlib

SIZE = 256


def gradient(y):
    # Deep twilight top -> pink middle -> warm orange horizon.
    stops = [(0, (24, 16, 40)), (0.45, (122, 44, 92)), (0.72, (214, 88, 96)), (1.0, (255, 148, 92))]
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        if y <= y1:
            t = (y - y0) / (y1 - y0)
            return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))
    return stops[-1][1]


def sun(y, x):
    cx, cy, r = 128, 116, 66
    dx, dy = x - cx, y - cy
    if dx * dx + dy * dy > r * r:
        return None
    # Synthwave gaps widen toward the bottom of the disk.
    if y > cy:
        gap = min(7, (y - cy) // 7)
        if (y - cy) % 14 < gap:
            return None
    t = (y - (cy - r)) / (2 * r)
    return tuple(int(a + (b - a) * t) for a, b in zip((255, 214, 122), (255, 96, 118)))


rows = []
for y in range(SIZE):
    row = bytearray()
    for x in range(SIZE):
        color = sun(y, x) or gradient(y / SIZE)
        row += bytes(color) + b"\xff"
    rows.append(bytes(row))

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


raw = b"".join(b"\x00" + row for row in rows)
png = b"".join([
    b"\x89PNG\r\n\x1a\n",
    chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)),
    chunk(b"IDAT", zlib.compress(raw, 9)),
    chunk(b"IEND", b""),
])

ico = struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22) + png

import os

out = os.path.join(os.path.dirname(__file__), "..", "desktop", "build")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "icon.png"), "wb") as handle:
    handle.write(png)
with open(os.path.join(out, "icon.ico"), "wb") as handle:
    handle.write(ico)
print("wrote", os.path.join(out, "icon.png"), os.path.join(out, "icon.ico"))
