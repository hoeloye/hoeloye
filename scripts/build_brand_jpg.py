"""
JPG versions of the brand marks.

The kit in brand/ is PNG and SVG, which is right for the site and for anything
that honours transparency. Plenty of places do not: Paystack and Stripe product
images, WhatsApp Business and Instagram profile pictures, print shops, and the
odd form that rejects a PNG outright. JPG has no alpha, so every one of these
has to be flattened onto a decided background rather than whatever the uploader
happens to put behind it.

    python3 scripts/build_brand_jpg.py

Two grounds, because the mark reads differently on each and both are correct:
on the brand black it is an outlined monogram, on the cream it reads as a solid
dark green letterform with a rose-gold edge. Neither is a fallback for the
other -- use the one that matches what it is sitting on.

`avatar` is the one to upload as a profile picture. The mark occupies about
half of its own square, which is right on a page and too timid in a 40px
circle, so that version enlarges it to roughly two thirds and keeps it well
inside the circle every platform crops to.
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, "brand")

BLACK = (6, 15, 10)       # --black  #060f0a
CREAM = (240, 237, 232)   # --white  #f0ede8

# Quality 95 with no chroma subsampling. The mark's whole identity is a one or
# two pixel rose-gold edge against dark green, which is exactly the high
# frequency colour detail that 4:2:0 smears into mud.
SAVE = dict(quality=95, subsampling=0, optimize=True)


def flatten(im, bg):
    """Composite an RGBA image onto a solid ground."""
    im = im.convert("RGBA")
    out = Image.new("RGB", im.size, bg)
    out.paste(im, (0, 0), im)
    return out


def ink_for_light(im, dark=(13, 31, 24)):
    """Turn the lockup's white wordmark dark so it survives on a light ground.

    "ASTRO BODYSHOP" is set in the near-white brand cream, which simply
    disappears on the cream background -- the first cut of this file produced a
    light lockup that was the monogram and nothing else.

    Luminance alone cannot pick the wordmark out, because the rose-gold edge of
    the monogram is bright too and would go dark with it. Chroma separates them
    outright: the wordmark sits at about 9, the rose edge between 36 and 59.
    The weight is continuous in both brightness and neutrality, so antialiased
    glyph edges darken by the same fraction they were drawn at and no halo is
    left behind.
    """
    a = np.asarray(im.convert("RGBA")).astype(float)
    rgb = a[..., :3]
    lum = rgb @ [0.299, 0.587, 0.114]
    chroma = rgb.max(2) - rgb.min(2)
    # Both ramps reach a full 1 well before the wordmark's own values (lum 213,
    # chroma 9) and are back to 0 before the rose edge's (chroma 36 and up), so
    # the wordmark converts completely instead of landing halfway at a grey.
    bright = np.clip((lum - 90) / 90.0, 0, 1)
    neutral = np.clip((26.0 - chroma) / 11.0, 0, 1)
    w = (bright * neutral)[..., None]
    a[..., :3] = rgb * (1 - w) + np.array(dark, float) * w
    return Image.fromarray(a.astype("uint8"), "RGBA")


def ink_box(im):
    """The bounding box of everything that is not fully transparent."""
    return im.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()


def padded(path, bg, pad_frac=0.10, for_light=False):
    """Trim to the ink and re-pad evenly, so the result has margins of its own.

    The lockup PNG runs its artwork to within seven pixels of the edge, which
    is fine as a transparent overlay and looks like a mistake the moment it is
    a JPG sitting on someone else's background."""
    src = Image.open(path).convert("RGBA")
    if for_light:
        src = ink_for_light(src)
    im = src.crop(ink_box(src))
    pad = int(round(im.height * pad_frac))
    out = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    out.paste(im, (pad, pad))
    return flatten(out, bg)


def avatar(path, bg, size=1024, fill=0.66):
    """The mark enlarged to `fill` of the frame and centred, for profile pictures."""
    src = Image.open(path).convert("RGBA")
    art = src.crop(ink_box(src))
    scale = (size * fill) / max(art.width, art.height)
    art = art.resize((max(1, int(art.width * scale)), max(1, int(art.height * scale))),
                     Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(art, ((size - art.width) // 2, (size - art.height) // 2))
    return flatten(out, bg)


def main():
    jobs = [
        ("mark-1024.jpg", lambda: flatten(Image.open(f"{BRAND}/mark-1024.png"), BLACK)),
        ("mark-light-1024.jpg", lambda: flatten(Image.open(f"{BRAND}/mark-1024.png"), CREAM)),
        ("avatar-1024.jpg", lambda: avatar(f"{BRAND}/mark-1024.png", BLACK)),
        ("avatar-light-1024.jpg", lambda: avatar(f"{BRAND}/mark-1024.png", CREAM)),
        ("lockup.jpg", lambda: padded(f"{BRAND}/lockup.png", BLACK)),
        ("lockup-light.jpg", lambda: padded(f"{BRAND}/lockup.png", CREAM, for_light=True)),
        ("product-square-1024.jpg",
         lambda: Image.open(f"{BRAND}/product-square-1024.png").convert("RGB")),
    ]
    for name, make in jobs:
        out = os.path.join(BRAND, name)
        im = make()
        im.save(out, **SAVE)
        print(f"  {name:28} {im.size[0]}x{im.size[1]:<5} {os.path.getsize(out) // 1024:4} KB")


if __name__ == "__main__":
    main()
