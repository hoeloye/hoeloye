"""
Product creative for the Astro Bodyshop social set.

Twelve images: three products x {feed 1080x1350, story 1080x1920} x {naira, dollar}.

Why this exists
---------------
The artwork had been edited in place five times (prices, "weekday", the move to
first person, the rose gold, the metallic pass). Each edit was pixel surgery on
a JPEG, and each one risked the pass before it. Everything that can change now
lives in PRODUCTS and PRICES below: change a word or a number there, rerun, and
all twelve images are rebuilt consistently.

    python3 scripts/build_social.py              # rebuild all twelve
    python3 scripts/build_social.py coaching     # just one product
    python3 scripts/build_social.py --check      # rebuild into /tmp and diff

Fonts live in scripts/.fonts, which is gitignored: Inter is copied from the
system if it is installed and Cormorant Garamond is fetched from Google Fonts,
once, on the first run. So the first run needs the network; later ones do not,
and the repository does not carry 2.5 MB of binaries it would also publish.

Design language, measured off the committed artwork:
  Cormorant Garamond Light for the display line and the price (its own oldstyle
  figures, which is where the lowercase look of "50,000" comes from), Inter
  tracked out for the eyebrow, meta lines and URL, a rose rule between the two,
  and the photograph under a scrim heavy enough to keep type legible.
"""
import os
import sys
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTDIR = os.path.join(ROOT, "scripts", ".fonts")

# ---------------------------------------------------------------- palette
# These are the site's brand tokens. Keep them in step with the CSS custom
# properties in index.html (--black, --white, --mist, --cream).
BLACK = (6, 15, 10)        # --black   #060f0a
WHITE = (240, 237, 232)    # --white   #f0ede8   display type
ROSE = (232, 189, 189)     # --cream   #E8BDBD   accent line, price, rule
MIST = (122, 158, 142)     # --mist    #7a9e8e   eyebrow, URL
META = (160, 176, 168)     # meta lines: mist lifted so three stacked lines read

# ---------------------------------------------------------------- prices
# One place. pay.js is the source of truth for the site; these must agree with
# it. Anything "starting from" carries a prefix, which is why it lives here
# rather than being baked into the string.
PRICES = {
    "recomposition": {"naira": "₦50,000", "dollar": "$36", "prefix": ""},
    "mobility": {"naira": "₦25,000", "dollar": "$18", "prefix": "From "},
    "coaching": {"naira": "₦210,000", "dollar": "$150", "prefix": "From "},
}

# ---------------------------------------------------------------- copy
PRODUCTS = {
    "recomposition": {
        "eyebrow": "LOSE FAT AND BUILD MUSCLE",
        "title": [("Recomposition", WHITE, "roman")],
        "meta": [
            "EIGHT WEEKS · FIVE DAYS A WEEK",
            "GYM, HOME OR JOINT-FRIENDLY",
            "NUTRITION, STRETCHING, AND UP TO 10 MINUTES WITH ME EVERY SUNDAY",
        ],
        "url": "ASTROBODYSHOP.FIT/RECOMPOSITION",
        "photo": "about.jpg",
    },
    "mobility": {
        "eyebrow": "HANDS ON",
        "title": [("Stretching", WHITE, "roman"), ("& Mobility", ROSE, "italic")],
        "meta": [
            "LIVE 1-ON-1 VIDEO SESSIONS",
            "I WATCH YOU MOVE AND CORRECT IT LIVE",
            "WRITTEN NOTES AFTER EVERY CALL",
        ],
        "url": "ASTROBODYSHOP.FIT/MOBILITY",
        "photo": "hero.jpg",
    },
    "coaching": {
        "eyebrow": "EVERYTHING, TOGETHER",
        "title": [("1-on-1", WHITE, "roman"), ("Coaching", ROSE, "italic")],
        "meta": [
            "A 45-MINUTE CALL EVERY WEEKDAY",
            "A PROGRAMME BUILT AROUND YOUR WEEK",
            "MESSAGING IN BETWEEN, A FEW CLIENTS AT A TIME",
        ],
        "url": "ASTROBODYSHOP.FIT/COACHING",
        "photo": "about.jpg",
    },
}

# ---------------------------------------------------------------- layout
# Baselines and sizes measured off the committed artwork, so a rebuild lands
# where the existing posts already sit. x is the pen position, not the ink
# edge: the few pixels of difference are the glyphs' left side bearings.
PAD = 78
EYEBROW = dict(size=13, track=3.2)      # Inter, uppercase
METAFONT = dict(size=15, track=2.5)     # Inter, uppercase, three lines
URLFONT = dict(size=14, track=2.65)     # Inter, uppercase, beside the price
RULE_W = 91                             # the short rose rule
URL_GAP = 36                            # pen gap between price and URL
URL_RISE = 0                            # URL sits on the same baseline as the price

LAYOUT = {
    # (product, format): anchors
    ("recomposition", "feed"): dict(
        H=1350, eyebrow=824, titles=[946], title_px=113, rule=995,
        meta=[1041, 1074, 1106], price=1238, price_px=95),
    ("recomposition", "story"): dict(
        H=1920, eyebrow=1316, titles=[1438], title_px=113, rule=1487,
        meta=[1533, 1566, 1598], price=1730, price_px=95),
    ("mobility", "feed"): dict(
        H=1350, eyebrow=778, titles=[885, 982], title_px=96, rule=1027,
        meta=[1072, 1105, 1137], price=1247, price_px=68),
    ("mobility", "story"): dict(
        H=1920, eyebrow=1253, titles=[1372, 1480], title_px=107, rule=1525,
        meta=[1570, 1603, 1635], price=1745, price_px=68),
    ("coaching", "feed"): dict(
        H=1350, eyebrow=778, titles=[885, 982], title_px=96, rule=1027,
        meta=[1072, 1105, 1137], price=1247, price_px=67),
    ("coaching", "story"): dict(
        H=1920, eyebrow=1253, titles=[1372, 1480], title_px=107, rule=1525,
        meta=[1570, 1603, 1635], price=1745, price_px=67),
}

# Photograph placement and scrim, fitted against the committed artwork.
# `wscale` is the photograph's width as a multiple of the frame's; `dy` is where
# its top edge lands, negative meaning pushed up off the frame.
PHOTO = {
    ("recomposition", "feed"): dict(
        wscale=1.00, dy=-24,
        scrim=0.20, strength=1.00, top=0.20, top_strength=0.60, base=0.20),
    ("recomposition", "story"): dict(
        wscale=1.30, dy=8,
        scrim=0.30, strength=1.00, top=0.20, top_strength=0.60, base=0.20),
    ("mobility", "feed"): dict(
        wscale=1.00, dy=-72,
        scrim=0.10, strength=1.00, top=0.10, top_strength=0.60, base=0.20),
    ("mobility", "story"): dict(
        wscale=1.00, dy=0,
        scrim=0.00, strength=0.85, top=0.10, top_strength=1.00, base=0.10),
    # the coaching frame is lit evenly and the subject stands on the right, so
    # it is the one that needs the horizontal reveal -- see scrim().
    ("coaching", "feed"): dict(
        wscale=1.00, dy=-20,
        scrim=0.00, strength=0.85, top=0.40, top_strength=1.00, base=0.20,
        reveal_from=0.50),
    ("coaching", "story"): dict(
        wscale=1.30, dy=8,
        scrim=0.30, strength=0.85, top=0.20, top_strength=1.00, base=0.10,
        reveal_from=0.30),
}

W = 1080
LOCKUP_H = {"feed": 46, "story": 46}

FONT_URLS = {
    "cormorant.ttf":
        "https://raw.githubusercontent.com/google/fonts/main/ofl/cormorantgaramond/"
        "CormorantGaramond%5Bwght%5D.ttf",
    "cormorant-italic.ttf":
        "https://raw.githubusercontent.com/google/fonts/main/ofl/cormorantgaramond/"
        "CormorantGaramond-Italic%5Bwght%5D.ttf",
    "Inter-Regular.otf":
        "https://raw.githubusercontent.com/rsms/inter/master/docs/font-files/Inter-Regular.otf",
}


def fontfile(name):
    """Return a path to a cached font, fetching it once if it is not there."""
    path = os.path.join(FONTDIR, name)
    if not os.path.exists(path):
        os.makedirs(FONTDIR, exist_ok=True)
        local = f"/usr/share/fonts/opentype/inter/{name}"
        if os.path.exists(local):
            with open(local, "rb") as src, open(path, "wb") as dst:
                dst.write(src.read())
        else:
            print(f"  fetching {name} ...")
            urllib.request.urlretrieve(FONT_URLS[name], path)
    return path


def serif(size, italic=False, weight=300):
    """Cormorant Garamond at Light. Its default figures are oldstyle, which is
    what gives the prices their lowercase look -- no feature flag needed."""
    f = ImageFont.truetype(fontfile("cormorant-italic.ttf" if italic else "cormorant.ttf"), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def sans(size):
    return ImageFont.truetype(fontfile("Inter-Regular.otf"), size)


def tracked(d, x, y, text, font, fill, track):
    """Draw letter-spaced text on the baseline, returning the end pen x.

    Pillow has no letter-spacing, so each glyph is placed by hand. That loses
    kerning, which is the right trade here: these lines are tracked out far
    enough that kerning would be wrong anyway."""
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill, anchor="ls")
        x += font.getlength(ch) + track
    return x


def tracked_width(text, font, track):
    return sum(font.getlength(c) for c in text) + track * (len(text) - 1)


def cap_height(font):
    box = font.getbbox("H")
    return box[3] - box[1]


def draw_price(d, x, baseline, text, size):
    """Draw the price, scaling a leading currency symbol to cap height.

    Cormorant's naira sign is drawn well short of the font's own cap height --
    set plainly it sits like a subscript next to the figures. The committed
    artwork compensates, so this does too: the symbol is drawn at whatever size
    makes its height match the cap height of the figures beside it."""
    font = serif(size)
    # split a leading run of non-digits (the prefix word plus the symbol)
    i = 0
    while i < len(text) and not text[i].isdigit():
        i += 1
    head, figures = text[:i], text[i:]

    # the prefix word ("From ") is set plainly; only the symbol is rescaled
    word = head.rstrip("₦$£€")
    symbol = head[len(word):]

    if word:
        d.text((x, baseline), word, font=font, fill=ROSE, anchor="ls")
        x += font.getlength(word)

    if symbol:
        target = cap_height(font)
        box = font.getmask(symbol).getbbox()
        grown = size
        if box:
            have = box[3] - box[1]
            if have:
                # never shrink: a dollar sign is already taller than cap height
                # and is correct as drawn. Only an undersized symbol is grown.
                grown = max(size, int(round(size * target / have)))
        sfont = serif(grown)
        # growing the symbol also grows its left side bearing, which would
        # push it off the margin the rest of the block is set to. Pull it back
        # so the ink starts where the unscaled symbol's ink would have.
        lsb = (sfont.getmask(symbol).getbbox() or (0,))[0] - (box or (0,))[0]
        d.text((x - lsb, baseline), symbol, font=sfont, fill=ROSE, anchor="ls")
        x += font.getlength(symbol)

    d.text((x, baseline), figures, font=font, fill=ROSE, anchor="ls")
    return x + font.getlength(figures)


def scrim(img, start, strength=0.97, top=0.0, top_strength=0.72, base=0.0,
          reveal_from=None):
    """Darken the frame so the type stays legible.

    Four terms, because the three posts need different things of it:
      `start`/`strength`   a ramp from `start` (0-1 of height) down to the foot,
                           which is what carries the copy block;
      `top`/`top_strength` the same from the top edge down, which matters when
                           the photograph is bright where the lockup sits -- on
                           a pale wall the monogram all but disappears without it;
      `base`               a floor under both;
      `reveal_from`        a horizontal clearing: full darkness out to this
                           fraction of the width, easing off to the right edge.
                           The coaching frame is lit evenly and the subject
                           stands on the right, so it is held down across the
                           whole left half, where the headline and price sit,
                           and allowed to come up behind him. A vertical ramp
                           alone cannot do that -- it either buries him or
                           lets him compete with the type.

    The frame is blended toward the brand black rather than multiplied down, so
    the foot of every post lands on exactly #060f0a and butts up to the page.
    """
    a = np.asarray(img).astype(float)
    h, w = a.shape[:2]
    y = np.arange(h) / h
    ramp = np.clip((y - start) / max(1e-6, (1 - start)), 0, 1)
    if top > 0:
        ramp = np.maximum(ramp, np.clip((top - y) / top, 0, 1) * top_strength)
    r = np.clip(base + ramp * strength * (1 - base), 0, 1)[:, None]
    if reveal_from is not None:
        x = np.arange(w) / w
        reveal = np.clip((x - reveal_from) / max(1e-6, 1 - reveal_from), 0, 1)
        r = 1 - (1 - r) * reveal[None, :]
    r = r[:, :, None]
    return Image.fromarray((a * (1 - r) + np.array(BLACK) * r).astype("uint8"))


def place(path, w, h, wscale=1.0, dy=0, dx=0):
    """Scale a photograph to `wscale` x the frame width and lay it on the frame
    at (dx, dy), with the brand black showing wherever it does not reach.

    Not a cover fit. All three frames are set this way -- the photograph scaled
    to the width and pushed up, so the foot of the frame is flat black for the
    copy to sit on -- and a cover fit cannot express that: it would scale the
    landscape frame up by half again to fill the height, which is why the back
    in the mobility post came out cropped to the shoulders.
    """
    im = Image.open(os.path.join(ROOT, path)).convert("RGB")
    pw = int(round(w * wscale))
    ph = max(1, int(round(im.height * pw / im.width)))
    im = im.resize((pw, ph), Image.LANCZOS)
    frame = Image.new("RGB", (w, h), BLACK)
    frame.paste(im, (dx - (pw - w) // 2, dy))
    return frame


def lockup(im, height):
    """Brand mark and wordmark, top left."""
    d = ImageDraw.Draw(im)
    mark = Image.open(os.path.join(ROOT, "logo.png")).convert("RGBA")
    mark.thumbnail((10000, height), Image.LANCZOS)
    im.paste(mark, (PAD, PAD), mark)
    f = sans(int(height * 0.52))
    tracked(d, PAD + mark.width + int(height * 0.42),
            PAD + mark.height // 2 + int(height * 0.19),
            "Astro Bodyshop", f, WHITE, height * 0.012)


def build(product, fmt, currency, outdir):
    spec = PRODUCTS[product]
    lay = LAYOUT[(product, fmt)]
    pho = PHOTO[(product, fmt)]
    H = lay["H"]

    im = scrim(place(spec["photo"], W, H, pho["wscale"], pho["dy"], pho.get("dx", 0)),
               pho["scrim"], pho["strength"], pho["top"], pho["top_strength"],
               pho.get("base", 0.0), pho.get("reveal_from"))
    d = ImageDraw.Draw(im)
    lockup(im, LOCKUP_H[fmt])

    # eyebrow
    f_eye = sans(EYEBROW["size"])
    tracked(d, PAD, lay["eyebrow"], spec["eyebrow"], f_eye, MIST, EYEBROW["track"])

    # display lines, shrunk together if a longer line would run off the frame
    size = lay["title_px"]
    limit = W - PAD * 2
    while size > 24:
        widest = max(serif(size, s == "italic").getlength(t) for t, _, s in spec["title"])
        if widest <= limit:
            break
        size -= 1
    for (text, colour, style), baseline in zip(spec["title"], lay["titles"]):
        d.text((PAD, baseline), text, font=serif(size, style == "italic"),
               fill=colour, anchor="ls")

    # rose rule
    d.line([(PAD - 1, lay["rule"]), (PAD - 1 + RULE_W, lay["rule"])], fill=ROSE, width=1)

    # meta lines
    f_meta = sans(METAFONT["size"])
    for text, baseline in zip(spec["meta"], lay["meta"]):
        tracked(d, PAD, baseline, text, f_meta, META, METAFONT["track"])

    # price, and the URL set beside it
    price = PRICES[product]["prefix"] + PRICES[product][currency]
    end = draw_price(d, PAD, lay["price"], price, lay["price_px"])
    f_url = sans(URLFONT["size"])
    tracked(d, end + URL_GAP, lay["price"] - URL_RISE, spec["url"], f_url, MIST,
            URLFONT["track"])

    name = f"{product}-{fmt}-{currency}.jpg"
    out = os.path.join(outdir, name)
    im.save(out, quality=93, subsampling=0)
    return name, out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    check = "--check" in sys.argv
    outdir = "/tmp/social-check" if check else os.path.join(ROOT, "social")
    os.makedirs(outdir, exist_ok=True)
    products = args or list(PRODUCTS)

    for product in products:
        if product not in PRODUCTS:
            sys.exit(f"unknown product {product!r}; one of {', '.join(PRODUCTS)}")
        for fmt in ("feed", "story"):
            for currency in ("naira", "dollar"):
                name, out = build(product, fmt, currency, outdir)
                line = f"  {name:34} {os.path.getsize(out) // 1024:4} KB"
                if check:
                    ref = os.path.join(ROOT, "social", name)
                    if os.path.exists(ref):
                        a = np.asarray(Image.open(out).convert("RGB")).astype(float)
                        b = np.asarray(Image.open(ref).convert("RGB")).astype(float)
                        line += f"   rms vs committed {np.sqrt(((a - b) ** 2).mean()):6.2f}"
                print(line)


if __name__ == "__main__":
    main()
