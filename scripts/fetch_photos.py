"""Download the page's photos from Wikimedia Commons and give them one consistent look.

Runs on GitHub Actions (GitHub's runners can reach Wikimedia). Output: img/<key>.webp
The look: slightly muted colour, a touch of contrast, lifted blacks and fine film grain.
Documentary photos stay honest: no retouching, no cropping of people.
"""
import io, json, pathlib, urllib.error, urllib.parse, urllib.request
from PIL import Image, ImageEnhance
import numpy as np

root = pathlib.Path(__file__).resolve().parent.parent
out = root / "img"
out.mkdir(exist_ok=True)
UA = {"User-Agent": "JoudGazaPage/1.0 (https://github.com/Dushito22/joud; joud page photo fetch)"}

def style(im: Image.Image) -> Image.Image:
    im = im.convert("RGB")
    im = ImageEnhance.Color(im).enhance(0.86)
    im = ImageEnhance.Contrast(im).enhance(1.06)
    a = np.asarray(im).astype(np.float32)
    a = 10 + a * (245 / 255)                      # lift blacks, soften whites (film fade)
    rng = np.random.default_rng(7)
    g = rng.normal(0, 7.5, a.shape[:2])[..., None]  # monochrome grain
    a = np.clip(a + g, 0, 255).astype(np.uint8)
    return Image.fromarray(a)

import time

def get(url, tries=6):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and i < tries - 1:
                wait = int(e.headers.get("Retry-After") or 0) or 10 * (i + 1)
                print("rate limited, waiting", wait); time.sleep(wait); continue
            raise

STD = [1280, 1920]  # Wikimedia's standard thumbnail widths
for key, title, width in json.loads((root / "scripts/photos.json").read_text()):
    if (out / f"{key}.webp").exists():
        print(key, "exists"); continue
    w = min(STD, key=lambda s: abs(s - width))
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&prop=imageinfo&iiprop=url"
           f"&iiurlwidth={w}&titles=" + urllib.parse.quote("File:" + title))
    info = json.loads(get(api))
    ii = next(iter(info["query"]["pages"].values()))["imageinfo"][0]
    im = Image.open(io.BytesIO(get(ii.get("thumburl") or ii["url"])))
    time.sleep(4)
    im = style(im)
    im.save(out / f"{key}.webp", "WEBP", quality=80, method=6)
    print(key, im.size)
