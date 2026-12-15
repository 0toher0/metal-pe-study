"""앱 아이콘 생성 — 쇳물을 붓는 래들 + 빛나는 쇳물 웅덩이 + '제련' 글자.

실행: python -E -P scripts/make_icons.py
출력: app/icons/ (icon-192·512, maskable-512, apple-touch-icon, favicon-64, app.ico)
1024px로 4배 크게 그린 뒤 줄여서 가장자리를 매끄럽게 한다.
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "icons"
N = 1024
FONT = "C:/Windows/Fonts/malgunbd.ttf"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def radial_bg(size):
    """짙은 남보라 바탕 + 아래쪽 쇳물 빛 번짐."""
    bg = Image.new("RGB", (size, size))
    px = bg.load()
    top, bot = (28, 22, 58), (58, 24, 52)
    for y in range(size):
        base = lerp(top, bot, y / size)
        for x in range(size):
            px[x, y] = base
    glow = Image.new("L", (size, size), 0)
    ImageDraw.Draw(glow).ellipse((size * .12, size * .52, size * .88, size * 1.05), fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(size * .14))
    warm = Image.new("RGB", (size, size), (255, 110, 30))
    return Image.composite(warm, bg, glow.point(lambda v: int(v * .55)))


def draw_icon(size=N, safe=1.0, text=True):
    s = size / N
    img = radial_bg(size).convert("RGBA")

    def P(x, y):  # 안전 영역(maskable) 축소를 반영한 좌표
        c = size / 2
        return (c + (x * s - c) * safe, c + (y * s - c) * safe)

    def poly(pts):
        return [P(*p) for p in pts]

    # --- 쇳물 줄기 (빛 번짐 + 본체 + 흰 심) ---
    stream = [(560, 330), (600, 330), (548, 700), (512, 700)]
    stream_pts = []
    for i in range(41):
        t = i / 40
        x = 612 + 34 * t - 92 * t * t
        stream_pts.append((x, 300 + 400 * t))
    left = [(x - 24 + 8 * (i / 40), y) for i, (x, y) in enumerate(stream_pts)]
    right = [(x + 22 - 6 * (i / 40), y) for i, (x, y) in enumerate(stream_pts)]
    body = left + right[::-1]

    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.polygon(poly(body), fill=(255, 140, 30, 255))
    gd.ellipse([*P(300, 640), *P(800, 790)], fill=(255, 120, 20, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(40 * s))
    img = Image.alpha_composite(img, glow)

    d = ImageDraw.Draw(img)
    # 웅덩이(주형 속 쇳물)
    d.ellipse([*P(330, 660), *P(770, 760)], fill=(255, 122, 26))
    d.ellipse([*P(380, 672), *P(720, 740)], fill=(255, 176, 52))
    d.ellipse([*P(450, 688), *P(640, 722)], fill=(255, 236, 150))
    d.polygon(poly(body), fill=(255, 150, 34))
    core = [(x - 8, y) for x, y in stream_pts] + [(x + 6, y) for x, y in stream_pts][::-1]
    d.polygon(poly(core), fill=(255, 238, 160))

    # --- 래들(쇳물 바가지) : 기울어진 사다리꼴 ---
    ang = math.radians(40)
    cx, cy = 420, 290

    def rot(x, y):
        x, y = x - cx, y - cy
        return (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang))

    shell = [rot(*p) for p in [(285, 175), (575, 175), (545, 420), (315, 420)]]
    lining = [rot(*p) for p in [(305, 190), (555, 190), (528, 404), (332, 404)]]
    sh = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(poly([(x + 18, y + 26) for x, y in shell]), fill=(0, 0, 0, 150))
    img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(18 * s)))
    d = ImageDraw.Draw(img)
    d.polygon(poly(shell), fill=(92, 104, 124))
    d.polygon(poly(lining), fill=(132, 146, 168))
    # 쇳물 표면(입구 쪽)
    mouth = [rot(*p) for p in [(300, 170), (580, 170), (580, 200), (300, 200)]]
    d.polygon(poly(mouth), fill=(255, 168, 44))
    # 테두리 띠·손잡이 링
    band = [rot(*p) for p in [(298, 260), (562, 260), (558, 290), (302, 290)]]
    d.polygon(poly(band), fill=(70, 80, 98))
    for hx in (285, 575):
        x, y = rot(hx + (-22 if hx < 400 else 22), 275)
        r = 26
        d.ellipse([*P(x - r, y - r), *P(x + r, y + r)], outline=(70, 80, 98), width=max(1, int(14 * s * safe)))
    # 반사광
    hi = [rot(*p) for p in [(330, 210), (352, 210), (360, 395), (342, 395)]]
    d.polygon(poly(hi), fill=(190, 202, 220))

    # --- 불꽃 입자 ---
    rnd = random.Random(7)
    for _ in range(26):
        a = rnd.uniform(math.pi * 1.05, math.pi * 1.95)
        r = rnd.uniform(70, 260)
        x, y = 550 + r * math.cos(a) * 1.4, 700 + r * math.sin(a) * .9
        rr = rnd.uniform(4, 10)
        col = rnd.choice([(255, 230, 140), (255, 190, 70), (255, 250, 210)])
        d.ellipse([*P(x - rr, y - rr), *P(x + rr, y + rr)], fill=col)

    # --- 글자 ---
    if text:
        f = ImageFont.truetype(FONT, int(170 * s * safe))
        t = "제련"
        tx, ty = P(512, 880)
        tl = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        tdraw = ImageDraw.Draw(tl)
        tdraw.text((tx, ty), t, font=f, anchor="mm", fill=(0, 0, 0, 170))
        img = Image.alpha_composite(img, tl.filter(ImageFilter.GaussianBlur(10 * s)))
        # 금빛 그라데이션 글자
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).text((tx, ty - 4 * s), t, font=f, anchor="mm", fill=255)
        grad = Image.new("RGBA", (size, size))
        gp = ImageDraw.Draw(grad)
        y0, y1 = int(ty - 90 * s * safe), int(ty + 90 * s * safe)
        for y in range(size):
            k = min(1, max(0, (y - y0) / max(1, y1 - y0)))
            gp.line([(0, y), (size, y)], fill=lerp((255, 248, 220), (255, 176, 60), k) + (255,))
        img.paste(grad, (0, 0), mask)
    return img


def rounded(img, radius_ratio=.22):
    size = img.size[0]
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size - 1, size - 1), radius=int(size * radius_ratio), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), m)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    full = draw_icon()                       # 꽉 찬 정사각형 (OS가 모양을 깎는 곳: 안드로이드·아이폰)
    mask = draw_icon(safe=.78)               # 안드로이드 maskable: 가운데 80% 안에 그림
    round_ = rounded(full)                   # PC 바탕화면·파비콘용 둥근 사각형
    full.convert("RGB").resize((512, 512), Image.LANCZOS).save(OUT / "icon-512.png")
    full.convert("RGB").resize((192, 192), Image.LANCZOS).save(OUT / "icon-192.png")
    full.convert("RGB").resize((180, 180), Image.LANCZOS).save(OUT / "apple-touch-icon.png")
    mask.convert("RGB").resize((512, 512), Image.LANCZOS).save(OUT / "maskable-512.png")
    round_.resize((64, 64), Image.LANCZOS).save(OUT / "favicon-64.png")
    round_.resize((256, 256), Image.LANCZOS).save(OUT / "app.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    round_.resize((512, 512), Image.LANCZOS).save(OUT / "preview-round.png")
    print("ok")


if __name__ == "__main__":
    main()
