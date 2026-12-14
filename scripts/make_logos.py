"""Clean GameSheet team logos for the schedule strip.
Each output is a 128x128 transparent PNG: background removed or cropped to the logo's own circle,
trimmed to the artwork, centered, scaled to fill the square."""
import os
from collections import deque
from PIL import Image, ImageDraw, ImageFilter

SRC = 'logos/original'  # run from the repo root
OUT = 'logos'
SIZE = 128
PAD = 3
os.makedirs(OUT, exist_ok=True)


def load(name):
    for ext in ('png', 'jpg'):
        p = os.path.join(SRC, name + '.' + ext)
        if os.path.exists(p):
            return Image.open(p).convert('RGBA')
    raise FileNotFoundError(name)


def alpha_bbox(im, thr=64):
    return im.getchannel('A').point(lambda v: 255 if v > thr else 0).getbbox()


def fit(im):
    """Trim to visible artwork, then center in a square canvas."""
    im = im.crop(alpha_bbox(im))
    w, h = im.size
    s = SIZE - 2 * PAD
    k = s / max(w, h)
    im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
    c = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    c.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2), im)
    return c


def circle(im, box=None, inset=0):
    """Crop to a circle (box = square region holding the logo's circle)."""
    if box:
        im = im.crop(box)
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    big = 4
    m = Image.new('L', (s * big, s * big), 0)
    ImageDraw.Draw(m).ellipse((inset * big, inset * big, (s - inset) * big - 1, (s - inset) * big - 1), fill=255)
    m = m.resize((s, s), Image.LANCZOS)
    a = Image.composite(im.getchannel('A'), Image.new('L', (s, s), 0), m)
    im.putalpha(a)
    return im


def rounded(im, box=None, r=0.18):
    if box:
        im = im.crop(box)
    w, h = im.size
    big = 4
    m = Image.new('L', (w * big, h * big), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * big - 1, h * big - 1), radius=int(min(w, h) * r * big), fill=255)
    im.putalpha(m.resize((w, h), Image.LANCZOS))
    return im


def flood_clear(im, tol=40):
    """Make the background colour (taken from the corners) transparent where it touches the edge."""
    px = im.load()
    w, h = im.size
    seen = bytearray(w * h)
    q = deque()
    corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
    ref = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    def close(p):
        return p[3] < 30 or (abs(p[0] - ref[0]) + abs(p[1] - ref[1]) + abs(p[2] - ref[2])) <= tol

    for x in range(w):
        q.append((x, 0)); q.append((x, h - 1))
    for y in range(h):
        q.append((0, y)); q.append((w - 1, y))
    while q:
        x, y = q.popleft()
        i = y * w + x
        if seen[i]:
            continue
        seen[i] = 1
        if not close(px[x, y]):
            continue
        px[x, y] = (px[x, y][0], px[x, y][1], px[x, y][2], 0)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not seen[ny * w + nx]:
                q.append((nx, ny))
    # soften the cut edge a little
    a = im.getchannel('A').filter(ImageFilter.GaussianBlur(0.6))
    im.putalpha(Image.eval(a, lambda v: 0 if v < 40 else v))
    return im


def bright_bbox(im, thr=200):
    g = im.convert('L').point(lambda v: 255 if v > thr else 0)
    return g.getbbox()


def make():
    out = {}
    out['alton'] = fit(load('alton'))
    out['belleville-jv'] = fit(circle(load('belleville-jv'), inset=1))
    out['belleville'] = fit(circle(load('belleville'), inset=1))
    out['bethalto'] = fit(rounded(load('bethalto'), r=0.12))
    out['collinsville'] = fit(circle(load('collinsville'), inset=1))
    out['columbia'] = fit(load('columbia'))
    eawr = load('east-alton-wood-river')
    bb = bright_bbox(eawr, 150)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    r = max(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 1
    out['east-alton-wood-river'] = fit(circle(eawr, (int(cx - r), int(cy - r), int(cx + r), int(cy + r))))
    out['edwardsville'] = fit(load('edwardsville'))
    out['freeburg-waterloo'] = fit(load('freeburg-waterloo'))
    out['granite-city'] = fit(load('granite-city'))
    hl = load('highland')
    hl = hl.crop(alpha_bbox(hl))
    # keep only the orange H (drop the faint dark ring), place it on a white disc like the club logo
    px = hl.load()
    for y in range(hl.height):
        for x in range(hl.width):
            r, g, b, a = px[x, y]
            if not (r > 150 and r > g + 40):
                px[x, y] = (r, g, b, 0)
    hl = hl.crop(alpha_bbox(hl, 100))
    disc = Image.new('RGBA', (SIZE * 4, SIZE * 4), (0, 0, 0, 0))
    ImageDraw.Draw(disc).ellipse((0, 0, SIZE * 4 - 1, SIZE * 4 - 1), fill=(255, 255, 255, 255))
    disc = disc.resize((SIZE - 2 * PAD, SIZE - 2 * PAD), Image.LANCZOS)
    k = (disc.height * 0.62) / hl.height
    hl = hl.resize((round(hl.width * k), round(hl.height * k)), Image.LANCZOS)
    disc.paste(hl, ((disc.width - hl.width) // 2, (disc.height - hl.height) // 2), hl)
    out['highland'] = fit(disc)
    masc = load('mascoutah')
    w, h = masc.size
    out['mascoutah'] = fit(rounded(masc, (int(w * .14), int(h * .24), int(w * .86), int(h * .78)), r=0.14))
    out['o-fallon'] = fit(load('o-fallon'))
    out['triad'] = fit(flood_clear(load('triad'), tol=60))
    vi = load('vianney')
    vi = vi.crop(flood_clear(vi.copy(), tol=60).getchannel('A').point(lambda v: 255 if v > 64 else 0).getbbox())
    m = int(max(vi.size) * 0.06)
    back = Image.new('RGBA', (vi.width + 2 * m, vi.height + 2 * m), (255, 255, 255, 255))
    back.paste(vi, (m, m), vi)
    out['vianney'] = fit(rounded(back, r=0.16))
    for k, im in out.items():
        im.save(os.path.join(OUT, k + '.png'), optimize=True)
    return out


if __name__ == '__main__':
    o = make()
    print(len(o), 'logos')
