"""Generate the Sync App icon (PNG + ICO) with stdlib only.

Design: a translucent glass rounded rectangle carrying four curved sync
arrows in a circle, alternating pink and orange.
"""
import math
import os
import struct
import zlib

SIZE = 256
SS = 2  # supersample factor for antialiasing
W = SIZE * SS

PINK = (255, 111, 157)
ORANGE = (255, 158, 94)
GLASS_TOP = (255, 240, 248)
GLASS_BOTTOM = (255, 186, 208)

CX = CY = SIZE / 2.0
RING_R = 62.0
SHAFT_HALF = 8.0
HEAD_HALF = 13.0
HEAD_TIP_DEG = 20.0
ARC_SPAN = 58.0
ARC_OFFSET = 14.0
PANEL_INSET = 10.0
PANEL_RADIUS = 54.0


def clamp(value):
    return 0.0 if value < 0.0 else (1.0 if value > 1.0 else value)


def lerp(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def over(dst, color, alpha):
    """Source-over composite of (color, alpha) onto accumulated (rgb, alpha)."""
    if alpha <= 0.0:
        return dst
    rgb, a = dst
    if a <= 0.0:
        return (color, alpha)
    na = alpha + a * (1.0 - alpha)
    mixed = tuple((c * alpha + b * a * (1.0 - alpha)) / na for c, b in zip(color, rgb))
    return (mixed, na)


def panel_sdf(x, y):
    hx = hy = CX - PANEL_INSET
    qx = abs(x - CX) - (hx - PANEL_RADIUS)
    qy = abs(y - CY) - (hy - PANEL_RADIUS)
    outside = math.hypot(max(qx, 0.0), max(qy, 0.0))
    inside = min(max(qx, qy), 0.0)
    return outside + inside - PANEL_RADIUS


def arrow_head_cov(x, y, end_deg):
    end = math.radians(end_deg)
    tip_deg = math.radians(end_deg + HEAD_TIP_DEG)
    rx, ry = math.cos(end), math.sin(end)
    b1 = (CX + (RING_R - HEAD_HALF) * rx, CY + (RING_R - HEAD_HALF) * ry)
    b2 = (CX + (RING_R + HEAD_HALF) * rx, CY + (RING_R + HEAD_HALF) * ry)
    tip = (CX + RING_R * math.cos(tip_deg), CY + RING_R * math.sin(tip_deg))
    best = float("inf")
    for a, b in ((b1, b2), (b2, tip), (tip, b1)):
        ex, ey = b[0] - a[0], b[1] - a[1]
        length = math.hypot(ex, ey)
        best = min(best, (ex * (y - a[1]) - ey * (x - a[0])) / length)
    return clamp(best + 0.5)


rows = []
for sy_block in range(SIZE):
    row = bytearray()
    for sx_block in range(SIZE):
        acc_rgb = (0.0, 0.0, 0.0)
        acc_a = 0.0
        for j in range(SS):
            for i in range(SS):
                x = (sx_block * SS + i + 0.5) / SS
                y = (sy_block * SS + j + 0.5) / SS
                t = y / SIZE
                d = panel_sdf(x, y)
                result = ((0.0, 0.0, 0.0), 0.0)
                # Glass body: light translucent wash, denser at the top.
                result = over(result, lerp(GLASS_TOP, GLASS_BOTTOM, t),
                              (0.30 - 0.16 * t) * clamp(0.5 - d))
                # Rim light tracing the panel edge, pink to orange downward.
                result = over(result, lerp(PINK, ORANGE, t),
                              0.65 * clamp(0.5 - abs(d + 0.75)))
                # Four sync arrows, alternating pink and orange.
                dx, dy = x - CX, y - CY
                r = math.hypot(dx, dy)
                if r < RING_R + HEAD_HALF + 4:
                    ang = math.degrees(math.atan2(dy, dx)) % 360.0
                    for k in range(4):
                        start = k * 90.0 + ARC_OFFSET
                        end = start + ARC_SPAN
                        if not start <= ang <= end + HEAD_TIP_DEG:
                            continue
                        cov = clamp((SHAFT_HALF - abs(r - RING_R)) + 0.5)
                        cov *= clamp((ang - start) + 0.5) * clamp((end - ang) + 0.5)
                        cov = max(cov, arrow_head_cov(x, y, end)
                                  if end <= ang <= end + HEAD_TIP_DEG else 0.0)
                        if cov > 0.0:
                            result = over(result, PINK if k % 2 == 0 else ORANGE, cov)
                if result[1] > 0.0:
                    acc_rgb = tuple(c * result[1] + v for c, v in zip(acc_rgb, result[0]))
                    acc_a += result[1]
        total = acc_a
        if total > 0.0:
            color = tuple(max(0, min(255, int(c / total))) for c in acc_rgb)
            row += bytes(color) + bytes((max(0, min(255, int(clamp(total / (SS * SS)) * 255))),))
        else:
            row += b"\x00\x00\x00\x00"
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

out = os.path.join(os.path.dirname(__file__), "..", "desktop", "build")
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "icon.png"), "wb") as handle:
    handle.write(png)
with open(os.path.join(out, "icon.ico"), "wb") as handle:
    handle.write(ico)
print("wrote", os.path.join(out, "icon.png"), os.path.join(out, "icon.ico"))