"""Drawing the silences of a chorale.

A chorale is first laid out on a flat strip, time running from left to right
and pitch from bottom to top. Nothing that is sung is drawn. The strip is
filled with fine threads of light, a few per semitone, and every place where a
voice is singing is left dark. What remains is the silence: the unsung pitches
between and around the voices, the written rests and the breaths at the ends
of phrases. A pitch that has just been sung is dimmer and slowly recovers its
light, so each note leaves a faint wake.

The strip is then wound into a ring: time turns clockwise from the top, low
pitches lie near the centre and high pitches near the rim, and the threads
become concentric circles. The silence before the first chord and the silence
after the last one meet at the top of the ring.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import VOICES
from .humdrum import Chorale
from .silence import Timeline

INK = (16, 13, 12)
VOICE_LIGHT = {
    "soprano": (250, 208, 128),
    "alto": (242, 146, 122),
    "tenor": (124, 212, 190),
    "bass": (128, 156, 246),
}
OPEN_LIGHT = (252, 242, 222)
BREATH_LIGHT = (255, 246, 226)

PAD_PITCH = 8.0
OUTER_FALLOFF = 3.2
WAKE_DEPTH = 0.38
WAKE_RECOVERY = 0.9
REST_FADE = 0.14
LEAD = 0.5
TAIL = 1.75


@dataclass
class Canvas:
    width: int
    height: int
    pixels: bytearray

    @classmethod
    def blank(cls, width: int, height: int, color=INK) -> "Canvas":
        if width <= 0 or height <= 0:
            raise ValueError("size must be positive")
        return cls(width, height, bytearray(bytes(color) * (width * height)))

    def paste(self, other: "Canvas", x0: int, y0: int) -> None:
        for y in range(other.height):
            ty = y0 + y
            if not 0 <= ty < self.height:
                continue
            xa = max(0, -x0)
            xb = min(other.width, self.width - x0)
            if xb <= xa:
                continue
            src = other.pixels[(y * other.width + xa) * 3:(y * other.width + xb) * 3]
            d = (ty * self.width + x0 + xa) * 3
            self.pixels[d:d + len(src)] = src

    def blend_rect(self, x0: int, y0: int, x1: int, y1: int, color, alpha: float) -> None:
        x0, x1 = max(0, x0), min(self.width, x1)
        y0, y1 = max(0, y0), min(self.height, y1)
        for y in range(y0, y1):
            for x in range(x0, x1):
                i = (y * self.width + x) * 3
                for c in range(3):
                    v = self.pixels[i + c]
                    self.pixels[i + c] = _clip(v + (color[c] - v) * alpha)


def _hash01(n: int) -> float:
    n = (n * 0x9E3779B1 + 0x7F4A7C15) & 0xFFFFFFFF
    n ^= n >> 15
    n = (n * 0x2C1B3C6D) & 0xFFFFFFFF
    n ^= n >> 12
    n = (n * 0x297A2D39) & 0xFFFFFFFF
    n ^= n >> 15
    return (n & 0xFFFFFF) / float(0x1000000)


def _smooth(edge0: float, edge1: float, x: float) -> float:
    if x <= edge0:
        return 0.0
    if x >= edge1:
        return 1.0
    t = (x - edge0) / (edge1 - edge0)
    return t * t * (3.0 - 2.0 * t)


def _mix(a, b, t: float):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _clip(v: float) -> int:
    return 0 if v < 0 else 255 if v > 255 else int(v + 0.5)


class Frame:
    """Maps a chorale onto a rectangle of pixels."""

    def __init__(self, timeline: Timeline, width: int, height: int,
                 lead: float = LEAD, tail: float = TAIL) -> None:
        self.tl = timeline
        self.width = width
        self.height = height
        self.t0 = -lead
        self.t1 = timeline.length + tail
        self.p_top = timeline.high + PAD_PITCH
        self.p_bottom = timeline.low - PAD_PITCH

    def time(self, x: float) -> float:
        return self.t0 + (x + 0.5) / self.width * (self.t1 - self.t0)

    def x_of(self, t: float) -> float:
        return (t - self.t0) / (self.t1 - self.t0) * self.width - 0.5

    def pitch(self, y: float) -> float:
        return self.p_top - (y + 0.5) / self.height * (self.p_top - self.p_bottom)

    def y_of(self, p: float) -> float:
        return (self.p_top - p) / (self.p_top - self.p_bottom) * self.height - 0.5

    @property
    def px_per_semitone(self) -> float:
        return self.height / (self.p_top - self.p_bottom)

    @property
    def px_per_quarter(self) -> float:
        return self.width / (self.t1 - self.t0)


def voice_registers(chorale: Chorale) -> dict[str, tuple[float, float]]:
    """The span of pitches each voice uses in this chorale, as (top, bottom)."""
    out = {}
    for v in VOICES:
        ps = [e.pitch for e in chorale.voices[v] if e.pitch is not None]
        lo, hi = (min(ps), max(ps)) if ps else (60, 60)
        out[v] = (hi + 0.5, lo - 0.5)
    return out


def _rest_weight(spans: list[tuple[float, float]], t: float, fade: float) -> float:
    w = 0.0
    for a, b in spans:
        if a - fade < t < b + fade:
            f = min(fade, (b - a) / 2.0)
            w = max(w, _smooth(a - 0.001, a + f, t) * (1.0 - _smooth(b - f, b + 0.001, t)))
    return w


def _glide_pitch(tl: Timeline, voice: str, t: float, glide: float) -> float | None:
    """The sung pitch at ``t``, with a short glide between notes so the dark lines join like drawn lines."""
    ev = tl.event_at(voice, t)
    if ev is None or ev.pitch is None:
        return None
    p = float(ev.pitch)
    start = float(ev.start)
    if t - start < glide:
        prev = tl.event_at(voice, start - 1e-6)
        if prev is not None and prev.pitch is not None:
            u = _smooth(0.0, 1.0, (t - start) / glide)
            p = prev.pitch + (p - prev.pitch) * (0.5 + 0.5 * u)
    end = float(ev.end)
    if end - t < glide:
        nxt = tl.event_at(voice, end + 1e-6)
        if nxt is not None and nxt.pitch is not None:
            u = _smooth(0.0, 1.0, (end - t) / glide)
            p = nxt.pitch + (p - nxt.pitch) * (0.5 + 0.5 * u)
    return p


def silence_strip(chorale: Chorale, width: int, height: int, lead: float = LEAD, tail: float = TAIL,
                  exposure: float = 1.0, salt: int = 0, space: float = 1.0) -> Canvas:
    """Only the silences of ``chorale``, on a flat strip.

    ``space`` scales the light of the unsung pitch space relative to the rests and breaths.
    """
    tl = Timeline(chorale)
    frame = Frame(tl, width, height, lead, tail)
    canvas = Canvas.blank(width, height)
    px = canvas.pixels
    pitches = [frame.pitch(y) for y in range(height)]

    pps = frame.px_per_semitone
    # Threads per semitone; on small images one thread every few semitones keeps them apart.
    per = max(1, min(3, int(pps / 5.0))) if pps >= 3.0 else 1.0 / math.ceil(3.0 / pps)
    spacing = pps / per
    haze = 0.05
    thread, thread_index = [], []
    for y in range(height):
        u = (frame.p_top - pitches[y]) * per
        k = int(math.floor(u + 0.5))
        d = abs(u - k) * spacing
        thread.append(haze + (1.0 - haze) * max(0.0, 1.0 - d / 0.85))
        thread_index.append(k)
    n_threads = max(thread_index) + 2
    thread_gain = [0.8 + 0.3 * _hash01(salt * 7919 + k) for k in range(n_threads)]
    thread_phase = [6.283 * _hash01(salt * 104729 + k + 17) for k in range(n_threads)]

    seam_core = 0.3 + 0.35 / max(1.0, pps)
    seam_soft = seam_core + 0.35 + 1.2 / max(1.0, pps)
    glide = min(0.12, 3.0 / frame.px_per_quarter)
    breath_sigma = max(0.035, 1.3 / frame.px_per_quarter)
    centre = (tl.high + tl.low) / 2.0
    spread = (tl.high - tl.low) / 2.0 + 4.0
    lo_k = int(math.floor(min(pitches))) - 1
    hi_k = int(math.ceil(max(pitches))) + 1
    registers = voice_registers(chorale)
    rest_spans = {v: [(r.start, r.end) for r in tl.rests if r.voice == v] for v in VOICES}
    grain_seed = salt * 31337 + 11

    for x in range(width):
        t = frame.time(x)
        inside = 0.0 <= t < tl.length
        sung: list[tuple[float, str]] = []
        if inside:
            for v in VOICES:
                p = _glide_pitch(tl, v, t, glide)
                if p is not None:
                    sung.append((p, v))
        sung.sort(reverse=True)
        sung_p = [p for p, _ in sung]
        sung_c = [VOICE_LIGHT[v] for _, v in sung]
        n_sung = len(sung)

        wake = {}
        for k in range(lo_k, hi_k + 1):
            since = tl.since_sung(k, t) if t >= 0 else 64.0
            wake[k] = 1.0 - WAKE_DEPTH * math.exp(-since / WAKE_RECOVERY)

        breath = 0.0
        for b in tl.breaths:
            d = (t - b) / breath_sigma
            if -4.0 < d < 4.0:
                breath = max(breath, math.exp(-0.5 * d * d))

        if t < 0:
            open_amt = 0.75 * _smooth(frame.t0, frame.t0 * 0.3, t) * (1.0 - _smooth(-REST_FADE, 0.0, t))
        elif t >= tl.length:
            open_amt = _smooth(tl.length, tl.length + REST_FADE, t) * (1.0 - _smooth(tl.length, frame.t1, t)) ** 1.3
        else:
            open_amt = _rest_weight(tl.tutti, t, REST_FADE)

        veils = []
        if inside:
            for v in VOICES:
                w = _rest_weight(rest_spans[v], t, REST_FADE)
                if w > 0.0:
                    top, bottom = registers[v]
                    veils.append((top, bottom, VOICE_LIGHT[v], w))

        gains = [thread_gain[k] * (0.88 + 0.12 * math.sin(x * 0.011 + thread_phase[k])) for k in range(n_threads)]

        for y in range(height):
            p = pitches[y]
            dark = 1.0
            if n_sung:
                j = 0
                while j < n_sung and sung_p[j] > p:
                    j += 1
                if j == 0:
                    amp = math.exp(-(p - sung_p[0]) / OUTER_FALLOFF)
                    col = sung_c[0]
                elif j == n_sung:
                    amp = math.exp(-(sung_p[-1] - p) / OUTER_FALLOFF)
                    col = sung_c[-1]
                else:
                    a, b = sung_p[j - 1], sung_p[j]
                    span = a - b
                    u = (a - p) / span if span > 1e-6 else 0.5
                    col = _mix(sung_c[j - 1], sung_c[j], _smooth(0.0, 1.0, u))
                    amp = 1.0
                for q in sung_p:
                    dist = p - q if p > q else q - p
                    if dist < seam_soft:
                        dark *= _smooth(seam_core, seam_soft, dist)
                amp *= dark * space
            else:
                amp = 0.0
                col = OPEN_LIGHT
            if open_amt > 0.0:
                d = (p - centre) / spread
                o = open_amt * math.exp(-1.1 * d * d) * 1.2
                if o > 0.004:
                    col = _mix(col, OPEN_LIGHT, o / (o + amp + 1e-9))
                    amp = max(amp, o)
            for top, bottom, vcol, w in veils:
                if bottom - 2.0 < p < top + 2.0:
                    e = w * _smooth(bottom - 2.0, bottom + 0.5, p) * (1.0 - _smooth(top - 0.5, top + 2.0, p))
                    if e > 0.0:
                        col = _mix(col, vcol, 0.7 * e)
                        amp = amp + 0.8 * e * dark
            k0 = int(math.floor(p))
            fk = p - k0
            w = wake.get(k0, 1.0) * (1.0 - fk) + wake.get(k0 + 1, 1.0) * fk
            light = amp * w * thread[y] * gains[thread_index[y]] * exposure
            if breath > 0.0 and n_sung:
                top_p = sung_p[0] + 3.0
                bot_p = sung_p[-1] - 3.0
                bmask = _smooth(bot_p - 3.0, bot_p, p) * (1.0 - _smooth(top_p, top_p + 3.0, p))
                bl = breath * bmask
                if bl > 0.01:
                    col = _mix(col, BREATH_LIGHT, min(1.0, bl))
                    light = light + bl * (0.5 + 0.7 * thread[y]) * exposure
            if light > 0.004:
                i = (y * width + x) * 3
                f = 1.0 - math.exp(-1.6 * light)
                g = (_hash01(grain_seed + i) - 0.5) * 6.0 * f
                px[i] = _clip(INK[0] + (col[0] - INK[0]) * f + g)
                px[i + 1] = _clip(INK[1] + (col[1] - INK[1]) * f + g)
                px[i + 2] = _clip(INK[2] + (col[2] - INK[2]) * f + g)
    return canvas


def notes_strip(chorale: Chorale, width: int, height: int, lead: float = LEAD, tail: float = TAIL) -> Canvas:
    """The same chorale drawn the usual way: every note as a fine bar in its voice's colour."""
    tl = Timeline(chorale)
    frame = Frame(tl, width, height, lead, tail)
    canvas = Canvas.blank(width, height)
    px = canvas.pixels
    half = max(1.0, frame.px_per_semitone * 0.5)
    gap = max(0.8, min(2.5, frame.px_per_quarter * 0.03))
    for v in VOICES:
        col = VOICE_LIGHT[v]
        for e in chorale.voices[v]:
            if e.pitch is None:
                continue
            xa = frame.x_of(float(e.start)) + gap
            xb = frame.x_of(float(e.end)) - gap
            yc = frame.y_of(e.pitch)
            for y in range(int(yc - half - 2), int(yc + half + 3)):
                if not 0 <= y < height:
                    continue
                cov_y = _smooth(-0.5, 0.5, half - abs(y - yc))
                if cov_y <= 0:
                    continue
                for x in range(max(0, int(xa) - 1), min(width, int(xb) + 2)):
                    cov = cov_y * _smooth(-0.5, 0.5, min(x - xa, xb - x))
                    if cov <= 0:
                        continue
                    i = (y * width + x) * 3
                    a = 0.9 * cov
                    for c in range(3):
                        px[i + c] = _clip(px[i + c] + (col[c] - px[i + c]) * a)
    return canvas


def ring_geometry(size: int, inner: float = 0.2, outer: float = 0.485) -> tuple[float, float, int, int]:
    """Inner and outer radius of the ring, and the size of the strip wound into it."""
    r0 = size * inner
    r1 = size * outer
    return r0, r1, max(64, int(2 * math.pi * r1 * 1.05)), max(8, int(r1 - r0))


def wind(strip: Canvas, size: int, r0: float, r1: float) -> Canvas:
    """Wind a strip into a ring, time clockwise from the top and low pitches inside."""
    out = Canvas.blank(size, size)
    sw, sh, sp, op = strip.width, strip.height, strip.pixels, out.pixels
    c = size / 2.0
    two_pi = 2.0 * math.pi
    edge = 1.2
    for y in range(size):
        dy = y + 0.5 - c
        row = y * size
        for x in range(size):
            dx = x + 0.5 - c
            r = math.sqrt(dx * dx + dy * dy)
            if r < r0 - edge or r > r1 + edge:
                continue
            a = (math.atan2(dx, -dy) / two_pi) % 1.0
            fx = a * sw - 0.5
            fy = (r1 - r) / (r1 - r0) * sh - 0.5
            x0 = int(math.floor(fx))
            ax = fx - x0
            y0 = int(math.floor(fy))
            ay = fy - y0
            x0 %= sw
            x1 = (x0 + 1) % sw
            ya = min(sh - 1, max(0, y0))
            yb = min(sh - 1, max(0, y0 + 1))
            cover = _smooth(r0 - edge, r0 + edge, r) * (1.0 - _smooth(r1 - edge, r1 + edge, r))
            i00, i01 = (ya * sw + x0) * 3, (ya * sw + x1) * 3
            i10, i11 = (yb * sw + x0) * 3, (yb * sw + x1) * 3
            o = (row + x) * 3
            for ch in range(3):
                v = ((sp[i00 + ch] * (1 - ax) + sp[i01 + ch] * ax) * (1 - ay)
                     + (sp[i10 + ch] * (1 - ax) + sp[i11 + ch] * ax) * ay)
                op[o + ch] = _clip(INK[ch] + (v - INK[ch]) * cover)
    return out


def _box_blur(values: list[float], width: int, height: int, radius: int) -> list[float]:
    """Separable box blur, applied twice so it approaches a soft gaussian."""
    if radius < 1:
        return values
    out = values
    for _ in range(2):
        tmp = [0.0] * (width * height)
        norm = 1.0 / (2 * radius + 1)
        for y in range(height):
            row = out[y * width:(y + 1) * width]
            acc = row[0] * (radius + 1) + sum(row[1:radius + 1]) if width > radius else sum(row)
            base = y * width
            for x in range(width):
                tmp[base + x] = acc * norm
                add = row[min(width - 1, x + radius + 1)]
                sub = row[max(0, x - radius)]
                acc += add - sub
        res = [0.0] * (width * height)
        for x in range(width):
            col = tmp[x::width]
            acc = col[0] * (radius + 1) + sum(col[1:radius + 1])
            for y in range(height):
                res[y * width + x] = acc * norm
                acc += col[min(height - 1, y + radius + 1)] - col[max(0, y - radius)]
        out = res
    return out


def bloom(canvas: Canvas, radius: int, strength: float) -> Canvas:
    """Add a soft halo of light around bright threads, computed at a quarter of the resolution."""
    w, h, px = canvas.width, canvas.height, canvas.pixels
    f = 4 if min(w, h) >= 256 else 1
    sw, sh = w // f, h // f
    if sw < 2 or sh < 2 or radius < f:
        return canvas
    halos = []
    for ch in range(3):
        small = [0.0] * (sw * sh)
        for y in range(sh):
            for x in range(sw):
                acc = 0.0
                for dy in range(f):
                    i = ((y * f + dy) * w + x * f) * 3 + ch
                    for dx in range(f):
                        acc += max(0, px[i + dx * 3] - INK[ch])
                small[y * sw + x] = acc / (f * f)
        halos.append(_box_blur(small, sw, sh, max(1, radius // f)))
    out = bytearray(px)
    for y in range(h):
        sy = min(sh - 1, y // f)
        for x in range(w):
            sx = min(sw - 1, x // f)
            i = (y * w + x) * 3
            j = sy * sw + sx
            for ch in range(3):
                v = out[i + ch]
                glow = halos[ch][j] * strength
                out[i + ch] = _clip(v + glow * (1.0 - v / 255.0))
    return Canvas(w, h, out)


def silence_ring(chorale: Chorale, size: int, exposure: float = 1.35, salt: int = 0,
                 glow: float = 0.9, space: float = 1.0, lead: float = LEAD, tail: float = TAIL) -> Canvas:
    r0, r1, sw, sh = ring_geometry(size)
    strip = silence_strip(chorale, sw, sh, lead=lead, tail=tail, exposure=exposure, salt=salt, space=space)
    ring = wind(strip, size, r0, r1)
    if glow > 0:
        ring = bloom(ring, max(2, size // 90), glow)
    return ring


def notes_ring(chorale: Chorale, size: int, glow: float = 0.6) -> Canvas:
    r0, r1, sw, sh = ring_geometry(size)
    ring = wind(notes_strip(chorale, sw, sh), size, r0, r1)
    if glow > 0:
        ring = bloom(ring, max(2, size // 90), glow)
    return ring
