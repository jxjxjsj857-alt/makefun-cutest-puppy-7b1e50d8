"""Draw the cutest puppy, procedurally, with the Python standard library.

Renders a 1024x1024 cartoon puppy (big head, floppy ears, huge sparkly
eyes, tongue out, red bandana) on a soft peach-to-pink background with
floating hearts and paw prints, and writes entry.png next to this file.

No third-party libraries, no network. Run: python3 draw_puppy.py
"""
import math
import os
import struct
import zlib

W = H = 1024
HERE = os.path.dirname(os.path.abspath(__file__))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, alpha):
        if alpha <= 0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if alpha >= 1:
            self.px[i:i + 3] = bytes(color)
            return
        inv = 1.0 - alpha
        self.px[i] = int(self.px[i] * inv + color[0] * alpha + 0.5)
        self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha + 0.5)
        self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha + 0.5)

    def span(self, y, x0f, x1f, color, alpha=1.0):
        """Fill row y between float x extents, feathering the edge pixels."""
        if y < 0 or y >= self.h or alpha <= 0:
            return
        xa = max(0, int(math.floor(x0f)))
        xb = min(self.w - 1, int(math.ceil(x1f)))
        for x in range(xa, xb + 1):
            cov = min(x + 1.0, x1f) - max(x + 0.0, x0f)
            if cov > 0:
                self.blend(x, y, color, alpha * min(1.0, cov))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        y0 = max(0, int(cy - ry))
        y1 = min(self.h - 1, int(cy + ry) + 1)
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ellipse_rot(self, cx, cy, rx, ry, deg, color, alpha=1.0):
        """Rotated ellipse, 2x2 supersampled, bbox-limited."""
        th = math.radians(deg)
        c, s = math.cos(th), math.sin(th)
        ext = max(rx, ry)
        x0 = max(0, int(cx - ext)); x1 = min(self.w - 1, int(cx + ext) + 1)
        y0 = max(0, int(cy - ext)); y1 = min(self.h - 1, int(cy + ext) + 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                hits = 0
                for sy in (0.25, 0.75):
                    for sx in (0.25, 0.75):
                        dx, dy = x + sx - cx, y + sy - cy
                        u = dx * c + dy * s
                        v = -dx * s + dy * c
                        if (u / rx) ** 2 + (v / ry) ** 2 <= 1:
                            hits += 1
                if hits:
                    self.blend(x, y, color, alpha * hits / 4.0)

    def _inside_poly(self, x, y, pts):
        inside = False
        n = len(pts)
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > y) != (yj > y):
                xint = (xj - xi) * (y - yi) / (yj - yi) + xi
                if x < xint:
                    inside = not inside
            j = i
        return inside

    def polygon(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        x0 = max(0, int(min(xs))); x1 = min(self.w - 1, int(max(xs)) + 1)
        y0 = max(0, int(min(ys))); y1 = min(self.h - 1, int(max(ys)) + 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                hits = sum(
                    1 for sy in (0.25, 0.75) for sx in (0.25, 0.75)
                    if self._inside_poly(x + sx, y + sy, pts))
                if hits:
                    self.blend(x, y, color, alpha * hits / 4.0)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        """Filled rounded rectangle, 2x2 supersampled."""
        ix0 = max(0, int(x0)); ix1 = min(self.w - 1, int(x1) + 1)
        iy0 = max(0, int(y0)); iy1 = min(self.h - 1, int(y1) + 1)
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                hits = 0
                for sy in (0.25, 0.75):
                    for sx in (0.25, 0.75):
                        px, py = x + sx, y + sy
                        cx = min(max(px, x0 + r), x1 - r)
                        cy = min(max(py, y0 + r), y1 - r)
                        if (px - cx) ** 2 + (py - cy) ** 2 <= r * r:
                            hits += 1
                if hits:
                    self.blend(x, y, color, alpha * hits / 4.0)

    def bezier_line(self, p0, p1, p2, width, color, alpha=1.0, steps=80):
        """Thick quadratic bezier, stamped as circles."""
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            mt = 1 - t
            x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
            y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
            self.circle(x, y, r, color, alpha)

    def heart(self, cx, cy, s, color, alpha=1.0):
        """Heart from two lobe circles + a bottom triangle."""
        self.circle(cx - 0.32 * s, cy - 0.22 * s, 0.36 * s, color, alpha)
        self.circle(cx + 0.32 * s, cy - 0.22 * s, 0.36 * s, color, alpha)
        self.polygon([(cx - 0.66 * s, cy - 0.02 * s),
                      (cx + 0.66 * s, cy - 0.02 * s),
                      (cx, cy + 0.78 * s)], color, alpha)

    def star4(self, cx, cy, r, color, alpha=1.0):
        k = 0.22
        pts = [(cx, cy - r), (cx + r * k, cy - r * k), (cx + r, cy),
               (cx + r * k, cy + r * k), (cx, cy + r), (cx - r * k, cy + r * k),
               (cx - r, cy), (cx - r * k, cy - r * k)]
        self.polygon(pts, color, alpha)

    def paw(self, cx, cy, s, color, alpha=1.0):
        self.ellipse(cx, cy + 0.18 * s, 0.42 * s, 0.34 * s, color, alpha)
        for dx, dy in ((-0.38, -0.28), (0.0, -0.42), (0.38, -0.28)):
            self.circle(cx + dx * s, cy + dy * s, 0.16 * s, color, alpha)


# Palette
CREAM = (255, 246, 232)
TAN = (242, 193, 132)
TAN_DARK = (224, 164, 92)
EAR = (122, 74, 38)
EAR_IN = (169, 116, 63)
DARK = (46, 27, 16)
NOSE = (90, 46, 34)
PINK = (255, 143, 163)
BLUSH = (255, 159, 178)
RED = (228, 87, 75)
WHITE = (255, 255, 255)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


def draw():
    cv = Canvas(W, H)
    # Background: warm cream -> soft pink vertical gradient
    top, bot = (255, 243, 226), (255, 214, 224)
    for y in range(H):
        cv.span(y, 0, W, lerp(top, bot, y / (H - 1)))
    # Faint polka dots
    for (x, y, r) in [(120, 130, 26), (900, 120, 22), (70, 480, 20),
                      (950, 470, 24), (170, 880, 22), (880, 880, 26),
                      (330, 90, 16), (700, 80, 18)]:
        cv.circle(x, y, r, (255, 255, 255), 0.35)
    # Faint background paw prints
    cv.paw(150, 300, 90, (255, 255, 255), 0.30)
    cv.paw(880, 330, 80, (255, 255, 255), 0.30)
    cv.paw(905, 700, 95, (255, 255, 255), 0.28)
    cv.paw(110, 700, 85, (255, 255, 255), 0.28)
    # Floating hearts + sparkles
    cv.heart(185, 215, 34, (255, 120, 150), 0.85)
    cv.heart(845, 195, 28, (255, 120, 150), 0.85)
    cv.heart(880, 600, 24, (255, 150, 175), 0.8)
    cv.heart(140, 610, 22, (255, 150, 175), 0.8)
    cv.heart(700, 130, 20, (255, 120, 150), 0.8)
    cv.star4(255, 330, 16, (255, 210, 90), 0.9)
    cv.star4(780, 300, 14, (255, 210, 90), 0.9)
    cv.star4(920, 480, 12, (255, 210, 90), 0.85)
    cv.star4(95, 520, 12, (255, 210, 90), 0.85)

    # Ground shadow
    cv.ellipse(512, 912, 300, 42, (120, 60, 40), 0.14)

    # Body (sitting)
    cv.ellipse(512, 800, 205, 165, TAN, 1.0)
    cv.ellipse(512, 835, 130, 115, CREAM, 1.0)
    # Haunches
    cv.ellipse(335, 880, 88, 62, TAN, 1.0)
    cv.ellipse(689, 880, 88, 62, TAN, 1.0)
    # Front paws
    cv.ellipse(445, 905, 64, 48, CREAM, 1.0)
    cv.ellipse(579, 905, 64, 48, CREAM, 1.0)
    for cx in (445, 579):
        cv.bezier_line((cx - 20, 880), (cx - 20, 905), (cx - 20, 928), 5, TAN_DARK, 0.8)
        cv.bezier_line((cx + 20, 880), (cx + 20, 905), (cx + 20, 928), 5, TAN_DARK, 0.8)

    # Ears (behind head)
    cv.ellipse_rot(288, 480, 92, 185, 24, EAR, 1.0)
    cv.ellipse_rot(736, 480, 92, 185, -24, EAR, 1.0)
    cv.ellipse_rot(300, 500, 52, 130, 24, EAR_IN, 1.0)
    cv.ellipse_rot(724, 500, 52, 130, -24, EAR_IN, 1.0)

    # Head
    cv.ellipse(512, 470, 265, 235, TAN, 1.0)
    # Forehead tuft
    cv.circle(488, 248, 26, TAN, 1.0)
    cv.circle(512, 238, 30, TAN, 1.0)
    cv.circle(538, 248, 26, TAN, 1.0)
    # Muzzle
    cv.ellipse(512, 585, 165, 105, CREAM, 1.0)

    # Bandana (over the neck, under the chin)
    cv.polygon([(392, 668), (632, 668), (512, 798)], RED, 1.0)
    cv.circle(512, 676, 26, RED, 1.0)
    for (x, y) in [(452, 700), (572, 700), (512, 738), (478, 724), (546, 724)]:
        cv.circle(x, y, 9, WHITE, 0.95)

    # Eyes: huge, dark, sparkly
    for cx in (415, 609):
        cv.circle(cx, 440, 58, DARK, 1.0)
        cv.circle(cx - 18, 420, 20, WHITE, 1.0)
        cv.circle(cx + 16, 456, 9, WHITE, 0.95)
        # happy upper lashes
        cv.bezier_line((cx - 34, 392), (cx - 10, 378), (cx + 14, 388), 6, DARK, 0.9)
    # Eyebrows (soft arcs)
    cv.bezier_line((378, 366), (415, 352), (452, 364), 7, TAN_DARK, 0.9)
    cv.bezier_line((572, 364), (609, 352), (646, 366), 7, TAN_DARK, 0.9)

    # Blush
    cv.ellipse(352, 572, 44, 26, BLUSH, 0.55)
    cv.ellipse(672, 572, 44, 26, BLUSH, 0.55)

    # Nose (soft rounded triangle)
    cv.polygon([(474, 528), (550, 528), (540, 566), (512, 584), (484, 566)], NOSE, 1.0)
    cv.ellipse(496, 540, 12, 7, WHITE, 0.7)

    # Mouth: two curves from under the nose
    cv.bezier_line((512, 584), (490, 622), (462, 628), 7, NOSE, 1.0)
    cv.bezier_line((512, 584), (534, 622), (562, 628), 7, NOSE, 1.0)
    # Tongue hanging out, centre
    cv.rounded_rect(478, 622, 546, 732, 32, PINK, 1.0)
    cv.bezier_line((512, 640), (512, 690), (512, 720), 5, (214, 92, 118), 0.8)

    # Little heart floating above the head
    cv.heart(512, 165, 30, (255, 110, 145), 0.95)
    cv.star4(600, 130, 12, (255, 210, 90), 0.9)
    cv.star4(420, 130, 10, (255, 210, 90), 0.9)
    return cv


def write_png(cv, path):
    raw = bytearray()
    prev = bytes(W * 3)
    for y in range(H):
        row = bytes(cv.px[y * W * 3:(y + 1) * W * 3])
        up = bytes((b - p) & 0xFF for b, p in zip(row, prev))
        raw.append(2)  # filter: Up
        raw.extend(up)
        prev = row
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


if __name__ == "__main__":
    canvas = draw()
    size = write_png(canvas, os.path.join(HERE, "entry.png"))
    print("wrote entry.png", size, "bytes")
    assert size <= 1048576, "entry.png exceeds 1 MiB"
