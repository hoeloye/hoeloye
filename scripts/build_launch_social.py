"""
Launch creative for the Astro Bodyshop social set.

Written as a script rather than done by hand because the artwork has now been
edited in place four times (prices, "weekday", first person, the rose gold),
and each pass risked the one before. Anything that changes should change here
and be rebuilt.

  python3 scripts/build_launch_social.py

Shares the design language of the existing posts: Cormorant Garamond for the
display line, Inter tracked out for the meta lines, rose gold accent on the
forest green, photograph under a scrim.
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np, os

ROOT  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = '/tmp/claude-0/-home-user-hoeloye/3c7d567e-fd83-5c47-8b9f-150f7efca3cb/scratchpad/fonts'
INTER = '/usr/share/fonts/opentype/inter/Inter-Regular.otf'
SERIF = os.path.join(FONTS, 'full.ttf')          # Cormorant Garamond, variable

BLACK = (6, 15, 10)
WHITE = (240, 237, 232)
MIST  = (122, 158, 142)
ROSE  = (232, 189, 189)

def serif(size, weight=300):
    f = ImageFont.truetype(SERIF, size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f

def tracked(d, x, y, text, font, fill, track, anchor='lm'):
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor=anchor)
        x += font.getlength(ch) + track
    return x - track

def tracked_width(text, font, track):
    return sum(font.getlength(c) for c in text) + track * (len(text) - 1)

def scrim(img, start, strength=0.97, top=0.0, top_strength=0.72):
    """Darken from `start` (0-1 of height) downward so type stays legible, and
    optionally the first `top` of the frame as well. The second one matters
    whenever the photograph is bright where the brand lockup sits: on a pale
    wall the monogram all but disappears without it."""
    a = np.asarray(img).astype(float)
    h = a.shape[0]
    y = np.arange(h) / h
    ramp = np.clip((y - start) / max(1e-6, (1 - start)), 0, 1)
    if top > 0:
        ramp = np.maximum(ramp, np.clip((top - y) / top, 0, 1) * top_strength)
    ramp = ramp[:, None, None]
    return Image.fromarray((a * (1 - ramp * strength) + np.array(BLACK) * ramp * strength).astype('uint8'))

def cover(path, w, h, focus=0.5):
    im = Image.open(os.path.join(ROOT, path)).convert('RGB')
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * focus)
    return im.crop((x, y, x + w, y + h))

def build(name, W, H, photo, focus, scrim_at, mark_h, title_px, meta_px, top_scrim=0.0):
    im = scrim(cover(photo, W, H, focus), scrim_at, top=top_scrim)
    d  = ImageDraw.Draw(im)
    pad = int(W * 0.072)

    # brand lockup, top left
    mark = Image.open(os.path.join(ROOT, 'logo.png')).convert('RGBA')
    mark.thumbnail((10000, mark_h), Image.LANCZOS)
    im.paste(mark, (pad, pad), mark)
    f_word = ImageFont.truetype(INTER, int(mark_h * 0.52))
    tracked(d, pad + mark.width + int(mark_h * 0.42), pad + mark.height // 2,
            'Astro Bodyshop', f_word, WHITE, mark_h * 0.012)

    # the copy block sits on the scrim
    y = int(H * 0.705)
    f_k = ImageFont.truetype(INTER, meta_px)
    tracked(d, pad, y, 'NOW OPEN', f_k, MIST, meta_px * 0.26)

    f_t = serif(title_px, 300)
    y += int(title_px * 0.78)
    d.text((pad, y), 'Astro Bodyshop', font=f_t, fill=WHITE, anchor='ls')
    f_i = serif(title_px, 300)
    y += int(title_px * 0.92)
    d.text((pad, y), 'is live.', font=f_i, fill=ROSE, anchor='ls')

    # rose rule
    y += int(title_px * 0.34)
    d.line([(pad, y), (pad + int(W * 0.1), y)], fill=ROSE, width=max(1, W // 900))

    y += int(meta_px * 2.1)
    for line in ['THE 8-WEEK PROGRAMME',
                 'STRETCHING & MOBILITY',
                 '1-ON-1 COACHING, ANY WEEKDAY']:
        tracked(d, pad, y, line, f_k, (200, 206, 202), meta_px * 0.19)
        y += int(meta_px * 1.95)

    y += int(meta_px * 1.1)
    f_u = ImageFont.truetype(INTER, int(meta_px * 1.15))
    tracked(d, pad, y, 'ASTROBODYSHOP.FIT', f_u, ROSE, meta_px * 0.22)

    out = os.path.join(ROOT, 'social', name)
    im.save(out, quality=93, subsampling=0)
    print('  %-34s %s  %d KB' % (name, im.size, os.path.getsize(out) // 1024))

if __name__ == '__main__':
    print('launch creative:')
    build('launch-feed.jpg',  1080, 1350, 'hero.jpg',  0.18, 0.30, 46, 92,  21, top_scrim=0.17)
    build('launch-story.jpg', 1080, 1920, 'about.jpg', 0.12, 0.34, 46, 100, 22, top_scrim=0.13)
