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


def on_white(im, shape='round', margin=0.06, r=0.16, grow=1.18):
    """Put artwork (transparent background) on a white rounded square or disc."""
    im = im.crop(alpha_bbox(im))
    if shape == 'disc':
        side = int(max(im.size) * (1 + 2 * margin) * grow)
        back = Image.new('RGBA', (side, side), (0, 0, 0, 0))
        m = Image.new('L', (side * 4, side * 4), 0)
        ImageDraw.Draw(m).ellipse((0, 0, side * 4 - 1, side * 4 - 1), fill=255)
        back.paste((255, 255, 255, 255), (0, 0), m.resize((side, side), Image.LANCZOS))
        back.paste(im, ((side - im.width) // 2, (side - im.height) // 2), im)
        return back
    mx, my = int(max(im.size) * margin), int(max(im.size) * margin)
    back = Image.new('RGBA', (im.width + 2 * mx, im.height + 2 * my), (255, 255, 255, 255))
    back.paste(im, (mx, my), im)
    return rounded(back, r=r)


def key_out(im, test):
    """Make pixels transparent where test(r, g, b) is true."""
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            p = px[x, y]
            if test(p[0], p[1], p[2]):
                px[x, y] = (p[0], p[1], p[2], 0)
    return im


def purple_to_white(im, lo=40, span=60):
    """Fade the shirt purple to white (keeps thin white/black detail like feathers)."""
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            k = min(1.0, max(0.0, (b - g - lo) / span))
            px[x, y] = (round(r + (255 - r) * k), round(g + (255 - g) * k), round(b + (255 - b) * k), a)
    return im


def make():
    out = {}
    out['alton'] = fit(on_white(load('alton'), shape='disc', margin=0.07, grow=1.0))
    out['belleville'] = fit(circle(load('belleville'), inset=1))
    be = flood_clear(load('bethalto'), tol=70)          # drop the dark backdrop around the eagle
    out['bethalto'] = fit(on_white(be, margin=0.05, r=0.14))
    # chief-C only, from kahokathletics.com (transparent), on a white disc
    out['collinsville'] = fit(on_white(load('collinsville-c'), shape='disc', margin=0.02, grow=1.12))
    out['columbia'] = fit(load('columbia'))
    eawr = load('east-alton-wood-river')
    bb = bright_bbox(eawr, 150)
    cx, cy = (bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2
    r = max(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 1
    out['east-alton-wood-river'] = fit(circle(eawr, (int(cx - r), int(cy - r), int(cx + r), int(cy + r))))
    out['edwardsville'] = fit(load('edwardsville'))
    out['freeburg-waterloo'] = fit(on_white(load('freeburg-waterloo-site'), shape='disc', margin=0.04, grow=1.0))   # from ragingbulldogshockey.com (cleaner than GameSheet's)
    out['granite-city'] = fit(on_white(load('granite-city'), margin=0.07, r=0.16))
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
    # just the M with the feather; shirt purple faded to white, on a white rounded square like Vianney
    out['mascoutah'] = fit(rounded(purple_to_white(load('mascoutah').crop((54, 110, 131, 172)), lo=35, span=45), r=0.16))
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
