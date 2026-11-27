api/"""Nalora V5 split-flap countdown GIF renderer (fast version for a web server).

Draws 4 tiles (108 x 120 at 1x, drawn @2x), 24 px gaps, 8 px radius,
dark green tiles, cream Anton digits and an olive split line, with a
flip-down animation every second. No branding.
"""
import io
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 2                               # @2x for sharp phone screens
TILE_W, TILE_H, GAP, RADIUS = 108, 120, 24, 8
W, H = TILE_W * 4 + GAP * 3, TILE_H  # 504 x 120 at 1x
BG = (244, 241, 234)                # #F4F1EA
TILE = (47, 55, 39)                 # #2F3727
DIGIT = (244, 241, 234)
SPLIT = (92, 107, 60)               # #5C6B3C
FLIP_FRAMES = 6
FLIP_MS = 40
HOLD_MS = 1000 - FLIP_FRAMES * FLIP_MS

_font = ImageFont.truetype(os.path.join(HERE, "Anton-Regular.ttf"), 72 * S)
_rgb_cache, _p_cache = {}, {}
_palette = None


def _tile_rgb(text):
    if text not in _rgb_cache:
        im = Image.new("RGB", (TILE_W * S, TILE_H * S), BG)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, TILE_W * S - 1, TILE_H * S - 1], RADIUS * S, fill=TILE)
        d.text((TILE_W * S / 2, TILE_H * S / 2 + 2 * S), text, font=_font, fill=DIGIT, anchor="mm")
        _rgb_cache[text] = im
    return _rgb_cache[text]


def _split(im):
    y = TILE_H * S // 2
    ImageDraw.Draw(im).rectangle([0, y - S, TILE_W * S, y + S - 1], fill=SPLIT)
    return im


def _flip_rgb(old, new):
    w, h = TILE_W * S, TILE_H * S
    half = h // 2
    a, b = _tile_rgb(old), _tile_rgb(new)
    a_top, a_bot = a.crop((0, 0, w, half)), a.crop((0, half, w, h))
    b_top, b_bot = b.crop((0, 0, w, half)), b.crop((0, half, w, h))
    out = []
    for i in range(1, FLIP_FRAMES + 1):
        t = i / FLIP_FRAMES
        im = Image.new("RGB", (w, h), BG)
        im.paste(b_top, (0, 0))
        im.paste(a_bot, (0, half))
        if t <= 0.5:                                  # old top flap falls
            k = 1 - t / 0.5
            fh = max(1, int(half * k))
            f = 0.7 + 0.3 * k
            im.paste(a_top.resize((w, fh)).point(lambda v: int(v * f)), (0, half - fh))
        else:                                         # new bottom flap lands
            k = (t - 0.5) / 0.5
            fh = max(1, int(half * k))
            f = 0.7 + 0.3 * k
            im.paste(b_bot.resize((w, fh)).point(lambda v: int(v * f)), (0, half))
        out.append(_split(im))
    return out


def _pal():
    """Fixed palette built from the exact brand colours and their blends."""
    global _palette
    if _palette is None:
        def mix(a, b, t):
            return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))

        cols = [BG, TILE, DIGIT, SPLIT]
        cols += [mix(TILE, DIGIT, i / 23) for i in range(1, 23)]
        cols += [mix(BG, TILE, i / 7) for i in range(1, 7)]
        cols += [mix(TILE, SPLIT, 0.5), mix(DIGIT, SPLIT, 0.5)]
        for f in (0.7, 0.775, 0.85, 0.925):
            dt = tuple(int(v * f) for v in TILE)
            dd = tuple(int(v * f) for v in DIGIT)
            cols += [mix(dt, dd, i / 11) for i in range(12)]
        seen = []
        for c in cols:
            if c not in seen:
                seen.append(c)
        flat = [v for c in seen for v in c]
        flat += flat[:3] * (256 - len(seen))
        _palette = Image.new("P", (1, 1))
        _palette.putpalette(flat)
    return _palette


_pal_np = None


def _q(im):
    """Exact nearest-colour mapping onto the fixed palette (keeps brand colours exact)."""
    global _pal_np
    if _pal_np is None:
        _pal_np = np.array(_pal().getpalette()[:768], dtype=np.int32).reshape(256, 3)
    a = np.asarray(im.convert("RGB"), dtype=np.int32)
    key = (a[:, :, 0] << 16) | (a[:, :, 1] << 8) | a[:, :, 2]
    uniq, inv = np.unique(key, return_inverse=True)
    rgb = np.stack([(uniq >> 16) & 255, (uniq >> 8) & 255, uniq & 255], axis=1)
    d = ((rgb[:, None, :] - _pal_np[None, :, :]) ** 2).sum(-1)
    idx = d.argmin(1).astype(np.uint8)[inv].reshape(key.shape)
    out = Image.fromarray(idx, "P")
    out.putpalette(_pal().getpalette())
    return out


def _flat(text):
    key = ("flat", text)
    if key not in _p_cache:
        _p_cache[key] = _q(_split(_tile_rgb(text).copy()))
    return _p_cache[key]


def _flip(old, new):
    key = ("flip", old, new)
    if key not in _p_cache:
        _p_cache[key] = [_q(f) for f in _flip_rgb(old, new)]
    return _p_cache[key]


def _parts(sec):
    sec = max(0, int(sec))
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    return [f"{min(d, 99):02d}", f"{h:02d}", f"{m:02d}", f"{s:02d}"]


def _frame(tiles):
    base = Image.new("P", (W * S, H * S), 0)
    base.putpalette(_pal().getpalette())
    bg_index = _q(Image.new("RGB", (1, 1), BG)).getpixel((0, 0))
    base.paste(bg_index, (0, 0, W * S, H * S))
    for i, t in enumerate(tiles):
        base.paste(t, (i * (TILE_W + GAP) * S, 0))
    return base


def render_gif(seconds_left, ticks=60):
    """GIF bytes counting down from seconds_left; plays `ticks` seconds once."""
    cur = _parts(seconds_left)
    frames, durations = [_frame([_flat(t) for t in cur])], [HOLD_MS]
    for k in range(1, ticks + 1):
        if seconds_left - k < 0:
            break
        nxt = _parts(seconds_left - k)
        anim = [(_flip(o, n) if o != n else None) for o, n in zip(cur, nxt)]
        for f in range(FLIP_FRAMES):
            frames.append(_frame([a[f] if a else _flat(o) for a, o in zip(anim, cur)]))
            durations.append(FLIP_MS)
        frames.append(_frame([_flat(t) for t in nxt]))
        durations.append(HOLD_MS)
        cur = nxt
    durations[-1] = 60_000
    buf = io.BytesIO()
    frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:],
                   duration=durations, disposal=1, optimize=False)
    return buf.getvalue()
