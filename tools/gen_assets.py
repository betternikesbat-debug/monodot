"""Generate Monodot raster assets (wallpapers, plymouth, previews). Deterministic."""
import math, os, sys
from PIL import Image, ImageDraw, ImageFont

T = sys.argv[1]  # theme dir
FONT = os.path.join(T, "fonts", "DotoRounded-900.ttf")
INTER = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def hexc(h): return tuple(int(h[i:i+2], 16) for i in (1, 3, 5))
def mix(a, b, t): return tuple(round(a[i] + (b[i]-a[i])*t) for i in range(3))

def wallpaper(w, h, bg, base, hi, sig, path, ss=1):
    im = Image.new("RGB", (w, h), hexc(bg)); d = ImageDraw.Draw(im)
    step = max(8, round(h / 68)); r = step * 0.085
    cx, cy, R, band = w * 0.66, h * 0.52, h * 0.30, step * 2.6
    head = math.radians(-38)          # arc head angle
    sweep = math.radians(250)         # arc length
    B, H, S = hexc(base), hexc(hi), hexc(sig)
    best = None
    for y in range(step // 2, h, step):
        for x in range(step // 2, w, step):
            dx, dy = x - cx, y - cy
            dist = math.hypot(dx, dy); col, rad = B, r
            if abs(dist - R) < band:
                a = (head - math.atan2(dy, dx)) % (2 * math.pi)   # 0 at head, grows behind it
                if a < sweep:
                    t = (1 - a / sweep) ** 1.6 * (1 - abs(dist - R) / band)
                    col = mix(B, H, t); rad = r * (1 + 1.4 * t)
                    if a < 0.06 and abs(dist - R) < step * 0.6:
                        best = (x, y)
            d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
    if best:
        x, y = best; rr = r * 3.2
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=S)
    im.save(path, optimize=True)

wp = os.path.join(T, "wallpapers", "Monodot", "contents", "images")
wpd = os.path.join(T, "wallpapers", "Monodot", "contents", "images_dark")
os.makedirs(wp, exist_ok=True); os.makedirs(wpd, exist_ok=True)
for (w, h) in [(3840, 2160), (2560, 1440), (1920, 1080)]:
    wallpaper(w, h, "#000000", "#161616", "#D8D8D4", "#E4202C", f"{wpd}/{w}x{h}.png")
    wallpaper(w, h, "#F4F4F1", "#E2E2DD", "#1A1A1A", "#D41C27", f"{wp}/{w}x{h}.png")
wallpaper(1280, 720, "#000000", "#161616", "#D8D8D4", "#E4202C", os.path.join(T, "wallpapers", "Monodot", "contents", "screenshot.png"))

# SDDM background
os.makedirs(os.path.join(T, "sddm", "monodot"), exist_ok=True)
wallpaper(2560, 1440, "#000000", "#141414", "#9A9A96", "#E4202C", os.path.join(T, "sddm", "monodot", "background.png"))

# wordmark + plymouth assets
def wordmark(text, size, fg, path, pad=8):
    f = ImageFont.truetype(FONT, size)
    l, t, r_, b = f.getbbox(text)
    im = Image.new("RGBA", (r_ - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=fg)
    im.save(path)
ply = os.path.join(T, "plymouth", "monodot"); os.makedirs(ply, exist_ok=True)
wordmark("monodot", 96, (244, 244, 241, 255), f"{ply}/logo.png")
for name, col in [("dot-off", (42, 42, 42, 255)), ("dot-on", (228, 32, 44, 255)), ("dot-white", (244, 244, 241, 255))]:
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0)); ImageDraw.Draw(im).ellipse([1, 1, 14, 14], fill=col); im.save(f"{ply}/{name}.png")
im = Image.new("RGBA", (360, 44), (0, 0, 0, 0)); ImageDraw.Draw(im).rounded_rectangle([0, 0, 359, 43], 10, outline=(42, 42, 42, 255), width=2, fill=(17, 17, 17, 255)); im.save(f"{ply}/entry.png")

# look-and-feel preview + splash logo
lnf = os.path.join(T, "look-and-feel", "org.monodot.desktop", "contents")
os.makedirs(f"{lnf}/previews", exist_ok=True); os.makedirs(f"{lnf}/splash/images", exist_ok=True)
wallpaper(1280, 720, "#000000", "#161616", "#D8D8D4", "#E4202C", f"{lnf}/previews/fullscreenpreview.jpg".replace(".jpg", ".png"))
Image.open(f"{lnf}/previews/fullscreenpreview.png").resize((320, 180)).save(f"{lnf}/previews/preview.png")
wordmark("monodot", 72, (244, 244, 241, 255), f"{lnf}/splash/images/logo.png")
print("ok")
