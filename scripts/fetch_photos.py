"""Download the page's photos from Wikimedia Commons and give them one consistent look.

Runs on GitHub Actions (GitHub's runners can reach Wikimedia). Output: img/<key>.webp
The look: slightly muted colour, a touch of contrast, lifted blacks and fine film grain.
Documentary photos stay honest: no retouching, no cropping of people.
"""
import io, json, pathlib, urllib.parse, urllib.request
from PIL import Image, ImageEnhance
import numpy as np

root = pathlib.Path(__file__).resolve().parent.parent
out = root / "img"
out.mkdir(exist_ok=True)
UA = {"User-Agent": "JoudGazaPage/1.0 (github.com/Dushito22/joud)"}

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

for key, title, width in json.loads((root / "scripts/photos.json").read_text()):
    url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(title.replace(" ", "_")) + f"?width={width}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        im = Image.open(io.BytesIO(r.read()))
    im = style(im)
    im.save(out / f"{key}.webp", "WEBP", quality=80, method=6)
    print(key, im.size)
