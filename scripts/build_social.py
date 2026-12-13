"""
Product creative for Astro Bodyshop.

Sixteen images from one set of copy:

  social/   twelve posts -- three products x {feed 1080x1350, story 1080x1920}
            x {naira, dollar}, for Instagram, WhatsApp status and ads
  og-*.jpg  four share cards, 1200x630, which the site itself serves as
            og:image when a page is pasted into WhatsApp, iMessage or Slack

Why this exists
---------------
The artwork had been edited in place five times (prices, "weekday", the move to
first person, the rose gold, the metallic pass). Each edit was pixel surgery on
a JPEG, and each one risked the pass before it. Everything that can change now
lives in PRODUCTS and PRICES below: change a word or a number there, rerun, and
all sixteen are rebuilt consistently. The share cards matter most here, since
they are the ones the site actually serves.

    python3 scripts/build_social.py              # rebuild all sixteen
    python3 scripts/build_social.py coaching     # just one product
    python3 scripts/build_social.py --og         # just the four share cards
    python3 scripts/build_social.py --social     # just the twelve posts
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
# rather than being baked into the string. `period` is only set on the
# recurring one and only the share cards show it.
PRICES = {
    "recomposition": {"naira": "₦50,000", "dollar": "$36", "prefix": "", "period": ""},
    "mobility": {"naira": "₦25,000", "dollar": "$18", "prefix": "From ", "period": ""},
    "coaching": {"naira": "₦210,000", "dollar": "$150", "prefix": "From ", "period": " / mo"},
}

# ---------------------------------------------------------------- copy
PRODUCTS = {
    "recomposition": {
        "eyebrow": "LOSE FAT AND BUILD MUSCLE",
        "title": [("Recomposition", WHITE, "roman")],
        "meta": [
            "EIGHT WEEKS · FIVE DAYS A WEEK",
            "GYM, HOME OR JOINT-FRIENDLY",
            "NUTRITION, STRETCHING, AND A CHECK-IN EVERY SUNDAY",
        ],
        "url": "ASTROBODYSHOP.FIT/RECOMPOSITION",
        "photo": "about.jpg",
        "og": {
            "eyebrow": "THE PROGRAMME",
            "meta": ["8 WEEKS", "5 DAYS A WEEK", "GYM · HOME · JOINTS"],
            "label": "LOSE FAT, BUILD MUSCLE",
            "url": "ASTROBODYSHOP.FIT/RECOMPOSITION",
            "photo": "transformation-2026.jpg",
        },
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
        "og": {
            "eyebrow": "HANDS ON",
            "meta": ["LIVE 1-ON-1", "20 MINUTES", "NOTES AFTER"],
            "label": "FROM",
            "url": "ASTROBODYSHOP.FIT",
            "photo": "hero.jpg",
        },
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
        "og": {
            "eyebrow": "EVERYTHING, TOGETHER",
            "meta": ["WEEKDAY CALLS", "BUILT FOR YOU", "CANCEL ANY TIME"],
            "label": "FROM",
            "url": "ASTROBODYSHOP.FIT",
            "photo": "about.jpg",
        },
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

# ---------------------------------------------------------------- share cards
# The four og:image cards, 1200x630, which are what the site itself serves when
# a page is pasted into WhatsApp, iMessage, Slack or X. These were made by hand
# and had drifted: on the coaching card "WEEKDAY CALLS" is set two pixels taller
# than the two items beside it, left over from the edit that put "weekday" in.
# Rebuilt from here they come out consistent.
#
# Same design language as the posts at a smaller scale, laid out as a split:
# type on a flat black left panel, photograph revealed on the right.
OG = dict(
    W=1200, H=630, pad=65, lockup_h=31, lockup_y=61,
    rule_x=64, rule_w=84,
    eyebrow=dict(size=11, track=2.9),
    meta=dict(size=11, track=3.0, gap=34),     # one row, items set apart by `gap`
    label=dict(size=11, track=2.8),            # "FROM", or a benefit line
    url=dict(size=11, track=2.0),
    label_base=486, price_base=533, url_base=567,
    photo_x=770,                               # where the photograph starts
    # The photograph is not pasted at full strength and then feathered. It is
    # blended toward the brand black by a falloff across the whole panel --
    # total at the left edge, easing to a floor at the right -- which is what
    # keeps it a backdrop rather than a second subject competing with the type.
    # Fitted off the three committed cards, which agree on it to two decimals.
    photo_floor=0.08, photo_falloff=1.44,
)

OG_LAYOUT = {
    "recomposition": dict(
        eyebrow=217, titles=[288], title_px=74, rule=325, meta=357, price_px=50,
        zoom=1.00, focus=0.50, xfocus=1.00),
    "mobility": dict(
        eyebrow=197, titles=[247, 302], title_px=58, rule=349, meta=381, price_px=45,
        zoom=1.00, focus=0.00, xfocus=0.50),
    "coaching": dict(
        eyebrow=197, titles=[256, 309], title_px=59, rule=349, meta=381, price_px=45,
        zoom=1.00, focus=0.00, xfocus=0.50),
}

# The home card carries no product copy, only the lockup on a green field. Its
# ground is two soft radial glows over the brand black, fitted off the original
# to within an rms of 1.5, since there is no photograph to hide behind.
OG_HOME = dict(
    mark_h=146, mark_y=168,
    word=dict(size=58, track=7.90, baseline=406),
    tag=dict(size=19, track=1.20, baseline=458,
             text="The 8-Week Programme · Coaching · Mobility"),
    base=(5.0, 10.8, 6.6),
    glows=[((0.55, 0.20), 1.10, (17.0, 31.8, 26.4)),
           ((0.10, 0.90), 0.70, (9.9, 18.8, 16.0))],
)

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


def lockup(im, height, x=None, y=None):
    """Brand mark and wordmark, top left."""
    x = PAD if x is None else x
    y = PAD if y is None else y
    d = ImageDraw.Draw(im)
    mark = Image.open(os.path.join(ROOT, "logo.png")).convert("RGBA")
    mark.thumbnail((10000, height), Image.LANCZOS)
    im.paste(mark, (x, y), mark)
    f = sans(int(height * 0.52))
    tracked(d, x + mark.width + int(height * 0.42),
            y + mark.height // 2 + int(height * 0.19),
            "Astro Bodyshop", f, WHITE, height * 0.012)


def panel(path, w, h, zoom=1.0, focus=0.5, xfocus=0.5):
    """A cover crop of a photograph at `zoom`, for the share cards' right side."""
    im = Image.open(os.path.join(ROOT, path)).convert("RGB")
    s = max(w / im.width, h / im.height) * zoom
    im = im.resize((max(w, int(im.width * s) + 1), max(h, int(im.height * s) + 1)), Image.LANCZOS)
    return im.crop((int((im.width - w) * xfocus), int((im.height - h) * focus),
                    int((im.width - w) * xfocus) + w, int((im.height - h) * focus) + h))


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


def build_og(product, outdir):
    """A product share card: type on black at the left, photograph at the right."""
    spec = PRODUCTS[product]
    og = spec["og"]
    lay = OG_LAYOUT[product]
    cw, ch, pad = OG["W"], OG["H"], OG["pad"]

    im = Image.new("RGB", (cw, ch), BLACK)
    px = OG["photo_x"]
    shot = np.asarray(panel(og["photo"], cw - px, ch,
                            lay["zoom"], lay["focus"], lay["xfocus"])).astype(float)
    t = np.linspace(0, 1, cw - px)
    r = (OG["photo_floor"] + (1 - OG["photo_floor"]) * (1 - t) ** OG["photo_falloff"])[None, :, None]
    shot = shot * (1 - r) + np.array(BLACK, float) * r
    im.paste(Image.fromarray(shot.astype("uint8")), (px, 0))

    d = ImageDraw.Draw(im)
    lockup(im, OG["lockup_h"], pad + 1, OG["lockup_y"])

    tracked(d, pad, lay["eyebrow"], og["eyebrow"], sans(OG["eyebrow"]["size"]), MIST,
            OG["eyebrow"]["track"])

    # Both lines are roman cream here, unlike the posts, where the second line
    # is rose italic. On a share card the title is read at thumbnail size in a
    # chat list, so it is set as one block and the rose is left to the rule and
    # the price.
    f_title = serif(lay["title_px"])
    for (text, _colour, _style), baseline in zip(spec["title"], lay["titles"]):
        d.text((pad, baseline), text, font=f_title, fill=WHITE, anchor="ls")

    d.line([(OG["rule_x"], lay["rule"]), (OG["rule_x"] + OG["rule_w"], lay["rule"])],
           fill=ROSE, width=1)

    f_meta = sans(OG["meta"]["size"])
    x = pad
    for item in og["meta"]:
        x = tracked(d, x, lay["meta"], item, f_meta, META, OG["meta"]["track"])
        x += OG["meta"]["gap"] - OG["meta"]["track"]

    tracked(d, pad, OG["label_base"], og["label"], sans(OG["label"]["size"]), MIST,
            OG["label"]["track"])

    price = PRICES[product]["naira"] + PRICES[product]["period"]
    draw_price(d, pad, OG["price_base"], price, lay["price_px"])
    tracked(d, pad + 3, OG["url_base"], og["url"], sans(OG["url"]["size"]), MIST,
            OG["url"]["track"])

    name = f"og-{product}.jpg"
    out = os.path.join(outdir, name)
    im.save(out, quality=93, subsampling=0)
    return name, out


def build_og_home(outdir):
    """The home share card: the lockup centred on a green field, no photograph."""
    cw, ch = OG["W"], OG["H"]
    yy, xx = np.mgrid[0:ch, 0:cw]
    field = np.broadcast_to(np.array(OG_HOME["base"], float), (ch, cw, 3)).copy()
    for (cx, cy), r, colour in OG_HOME["glows"]:
        dist = np.sqrt((xx - cx * cw) ** 2 + (yy - cy * ch) ** 2) / (r * cw)
        field += np.clip(1 - dist, 0, 1)[..., None] ** 2 * np.array(colour, float)
    im = Image.fromarray(np.clip(field, 0, 255).astype("uint8"))

    mark = Image.open(os.path.join(ROOT, "logo.png")).convert("RGBA")
    mark.thumbnail((10000, OG_HOME["mark_h"]), Image.LANCZOS)
    im.paste(mark, ((cw - mark.width) // 2, OG_HOME["mark_y"]), mark)

    d = ImageDraw.Draw(im)
    for part, text, fill in ((OG_HOME["word"], "ASTRO BODYSHOP", WHITE),
                             (OG_HOME["tag"], OG_HOME["tag"]["text"], MIST)):
        f = sans(part["size"])
        # tracking adds a trailing space the glyphs do not fill, so the run is
        # centred on its ink rather than on its advance
        width = tracked_width(text, f, part["track"])
        tracked(d, (cw - width) / 2, part["baseline"], text, f, fill, part["track"])

    out = os.path.join(outdir, "og-image.jpg")
    im.save(out, quality=93, subsampling=0)
    return "og-image.jpg", out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    check = "--check" in sys.argv
    # The posts live in social/ and the share cards at the repo root, so output
    # is rooted at the repo and each writes to its own place below it.
    outdir = "/tmp/astro-creative-check" if check else ROOT
    os.makedirs(outdir, exist_ok=True)
    products = args or list(PRODUCTS)

    only_og = "--og" in sys.argv
    only_social = "--social" in sys.argv

    def report(name, out, refdir):
        line = f"  {name:34} {os.path.getsize(out) // 1024:4} KB"
        if check:
            ref = os.path.join(ROOT, refdir, name)
            if os.path.exists(ref):
                a = np.asarray(Image.open(out).convert("RGB")).astype(float)
                b = np.asarray(Image.open(ref).convert("RGB")).astype(float)
                if a.shape == b.shape:
                    line += f"   rms vs committed {np.sqrt(((a - b) ** 2).mean()):6.2f}"
        print(line)

    for product in products:
        if product not in PRODUCTS:
            sys.exit(f"unknown product {product!r}; one of {', '.join(PRODUCTS)}")

    if not only_og:
        os.makedirs(os.path.join(outdir, "social"), exist_ok=True)
        for product in products:
            for fmt in ("feed", "story"):
                for currency in ("naira", "dollar"):
                    name, out = build(product, fmt, currency,
                                      os.path.join(outdir, "social"))
                    report(name, out, "social")

    if not only_social:
        for product in products:
            name, out = build_og(product, outdir)
            report(name, out, "")
        if not args:
            name, out = build_og_home(outdir)
            report(name, out, "")


if __name__ == "__main__":
    main()
