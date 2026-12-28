import asyncio
import math
import os
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import edge_tts

try:
    from gTTS import gTTS
except ImportError:
    gTTS = None

W, H = 1280, 720
FPS = 24
WORK_DIR = "_work"
OUT_MP4 = "arkadas_uyumu.mp4"
VOICE = "tr-TR-EmelNeural"

SCENES = [
    (
        "GİRİŞ",
        "Arkadaş Ortamında Uyum",
        "Güven + Sınır + Empati",
        "İyi bir arkadaş ortamı yalnızca aynı şakalara gülmekle değil; saygı, sınır ve güvenle ayakta kalır. Bugün birlikte beş temel kuralı inceleyeceğiz.",
        (26, 36, 68),
        "hello",
        9.0,
    ),
    (
        "KURAL 1",
        "Söz Kesmeden Dinle",
        "Önce anla, sonra yanıt ver",
        "Birinci kural: Karşındaki konuşurken sözünü kesme. Kendi fikrini yetiştirme telaşı yerine önce onun ne hissettiğini ve ne demek istediğini tam olarak dinle.",
        (24, 72, 96),
        "listen",
        10.5,
    ),
    (
        "KURAL 2",
        "Sınırlara Saygı Duy",
        "Hayır demek bir reddediş değildir",
        "İkinci kural: Herkesin zamanına, özel alanına ve hayır deme hakkına saygı göster. Bir arkadaşın buluşmaya gelemediğinde bunu kişisel bir kırgınlığa dönüştürme.",
        (36, 88, 78),
        "boundary",
        10.5,
    ),
    (
        "KURAL 3",
        "Açık ve Dürüst Konuş",
        "Arkadan değil, doğrudan konuş",
        "Üçüncü kural: Arkadan konuşmak yerine kırgınlığı doğrudan ve sakin bir dille dile getir. Net iletişim, gruptaki gizli gerilimleri büyümeden çözer.",
        (92, 64, 42),
        "talk",
        10.5,
    ),
    (
        "KURAL 4",
        "Sorumluluğu Paylaş",
        "Plan, bütçe ve emek dengesi",
        "Dördüncü kural: Ortak planlara zamanında uy ve yükü tek kişinin sırtına bırakma. Organizasyondan hesaba kadar her şeyde adil paylaşım uyumu korur.",
        (68, 52, 98),
        "share",
        10.5,
    ),
    (
        "KURAL 5",
        "İncitmeyen Mizah",
        "Şaka sınırını birlikte belirleyin",
        "Beşinci kural: Mizah ortamı ısıtmalı, kimseyi küçük düşürmemeli. Bir şaka birini incittiyse savunmaya geçmeden içtenlikle özür dile.",
        (30, 78, 108),
        "smile",
        10.5,
    ),
    (
        "ÖZET",
        "Sağlıklı Dostluk",
        "Küçük alışkanlıklar büyük bağ kurar",
        "Özetle: Dinlemek, sınır koymak, dürüst olmak ve sorumluluk paylaşmak dostluğu kalıcı kılar. Sağlıklı bir ortam, en zor günlerde bile birlikte kalabilmektir.",
        (26, 44, 76),
        "hello",
        10.0,
    ),
]


def font(size, bold=True):
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size) if os.path.exists(path) else ImageFont.load_default()


def ffprobe_sec(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], text=True).strip()
    return float(out)


def clamp(v):
    return max(0, min(255, int(v)))


def shade(rgb, factor):
    return (clamp(rgb[0] * factor), clamp(rgb[1] * factor), clamp(rgb[2] * factor))


def draw_centered(draw, text, y, f, fill):
    bbox = draw.textbbox((0, 0), text, font=f)
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) / 2, y), text, font=f, fill=fill)


def wrap_text(draw, text, f, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=f)
        if bbox[2] - bbox[0] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


async def _edge_save(text, mp3_path):
    comm = edge_tts.Communicate(text, VOICE, rate="-4%")
    await asyncio.wait_for(comm.save(mp3_path), timeout=30)


def make_tts(text, mp3_path):
    try:
        asyncio.run(_edge_save(text, mp3_path))
        if os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 400:
            return True
    except Exception as exc:
        print(f"[edge-tts fallback] {exc}")

    if gTTS is not None:
        try:
            gTTS(text=text, lang="tr").save(mp3_path)
            return os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 400
        except Exception as exc:
            print(f"[tts failed] {exc}")
            return False
    return False


def draw_3d_floor(bg):
    horizon = 445
    base = Image.new("RGBA", (W, H), (*bg, 255))
    draw = ImageDraw.Draw(base)

    for y in range(horizon):
        t = y / horizon
        c = (
            clamp(bg[0] * (0.65 + 0.45 * (1 - t))),
            clamp(bg[1] * (0.65 + 0.45 * (1 - t))),
            clamp(bg[2] * (0.70 + 0.45 * (1 - t))),
        )
        draw.line([(0, y), (W, y)], fill=c)

    draw.rectangle([0, horizon, W, H], fill=shade(bg, 0.55))
    grid_col = shade(bg, 1.35)

    for k in range(1, 9):
        p = (k / 8.0) ** 1.7
        y = int(horizon + p * (H - horizon))
        draw.line([(0, y), (W, y)], fill=grid_col, width=1)

    vp_x = W // 2
    for i in range(-8, 9):
        draw.line([(vp_x + i * 75, horizon), (vp_x + i * 240, H)], fill=grid_col, width=1)

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([240, 120, W - 240, 560], fill=(255, 255, 255, 26))
    glow = glow.filter(ImageFilter.GaussianBlur(55))
    base.alpha_composite(glow)
    return base


def draw_3d_person(canvas, x, y, coat, hair=(48, 36, 32), skin=(236, 196, 166), arm_up=False, tag=None, scale=1.0):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    rx, ry = int(86 * scale), int(20 * scale)
    d.ellipse([x - rx, y + int(92 * scale) - ry, x + rx, y + int(92 * scale) + ry], fill=(0, 0, 0, 95))

    bw, bh = int(64 * scale), int(102 * scale)
    d.rounded_rectangle([x - bw + 8, y + 6, x + bw + 8, y + bh + 6], radius=int(28 * scale), fill=shade(coat, 0.58))
    d.rounded_rectangle([x - bw, y, x + bw, y + bh], radius=int(28 * scale), fill=coat)
    d.rounded_rectangle([x - bw + 10, y + 8, x - bw + 28, y + bh - 12], radius=10, fill=shade(coat, 1.22))

    nw = int(14 * scale)
    d.rectangle([x - nw, y - int(22 * scale), x + nw, y + int(10 * scale)], fill=shade(skin, 0.88))

    r = int(38 * scale)
    hy = y - int(56 * scale)
    d.ellipse([x - r + 5, hy - r + 6, x + r + 5, hy + r + 6], fill=(0, 0, 0, 65))
    d.ellipse([x - r, hy - r, x + r, hy + r], fill=skin)
    d.ellipse([x - r + 8, hy - r + 6, x + r - 10, hy + r - 12], fill=shade(skin, 1.12))

    d.pieslice([x - r - 2, hy - r - 7, x + r + 2, hy + int(8 * scale)], 180, 360, fill=hair)
    d.pieslice([x - r + 6, hy - r - 4, x + r - 12, hy - int(4 * scale)], 190, 330, fill=shade(hair, 1.25))

    eo = int(15 * scale)
    d.ellipse([x - eo - 5, hy - 4, x - eo + 5, hy + 6], fill=(24, 28, 36))
    d.ellipse([x + eo - 5, hy - 4, x + eo + 5, hy + 6], fill=(24, 28, 36))
    d.ellipse([x - eo - 2, hy - 2, x - eo + 1, hy + 1], fill=(255, 255, 255))
    d.ellipse([x + eo - 2, hy - 2, x + eo + 1, hy + 1], fill=(255, 255, 255))
    d.arc([x - int(14 * scale), hy + 4, x + int(14 * scale), hy + int(22 * scale)], 15, 165, fill=(102, 48, 48), width=3)

    if arm_up:
        d.line([(x + bw - 4, y + 26), (x + bw + 42, y - 34)], fill=shade(skin, 0.92), width=int(14 * scale))
        d.ellipse([x + bw + 30, y - 48, x + bw + 54, y - 24], fill=skin)

    if tag:
        tf = font(18, bold=True)
        bbox = d.textbbox((0, 0), tag, font=tf)
        tw = bbox[2] - bbox[0]
        pad_x = 16
        bx1, bx2 = x - tw / 2 - pad_x, x + tw / 2 + pad_x
        by1, by2 = hy - r - 64, hy - r - 24
        d.rounded_rectangle([bx1 + 3, by1 + 4, bx2 + 3, by2 + 4], radius=14, fill=(0, 0, 0, 70))
        d.rounded_rectangle([bx1, by1, bx2, by2], radius=14, fill=(248, 251, 255, 245))
        d.polygon([(x - 9, by2), (x + 9, by2), (x, by2 + 12)], fill=(248, 251, 255, 245))
        d.text((x - tw / 2, by1 + 9), tag, font=tf, fill=(20, 28, 48))

    overlay = overlay.filter(ImageFilter.GaussianBlur(0.35))
    canvas.alpha_composite(overlay)


def draw_3d_scene(tag_label, heading, sub_note, narration, bg, mode, idx):
    base = draw_3d_floor(bg)
    draw = ImageDraw.Draw(base)

    badge_f = font(20, bold=True)
    bbox = draw.textbbox((0, 0), tag_label, font=badge_f)
    bw = max(180, (bbox[2] - bbox[0]) + 44)
    draw.rounded_rectangle([(W - bw) // 2, 26, (W + bw) // 2, 64], radius=19, fill=(255, 255, 255, 240))
    draw_centered(draw, tag_label, 34, badge_f, (18, 26, 44))

    draw_centered(draw, heading, 78, font(46, bold=True), (255, 255, 255))
    draw_centered(draw, sub_note, 134, font(22, bold=False), (218, 232, 252))

    if mode == "hello":
        draw_3d_person(base, 360, 412, (232, 112, 86), arm_up=True, tag="Selam!", scale=1.0)
        draw_3d_person(base, 640, 404, (72, 178, 152), hair=(72, 46, 32), tag="Birlikte", scale=1.06)
        draw_3d_person(base, 920, 412, (236, 180, 74), hair=(52, 38, 32), tag="Uyum", scale=1.0)
    elif mode == "listen":
        draw_3d_person(base, 390, 412, (82, 152, 226), tag="Fikrim...", scale=1.0)
        draw_3d_person(base, 650, 406, (228, 134, 102), tag="Dinliyorum", scale=1.04)
        draw_3d_person(base, 900, 414, (118, 192, 146), scale=0.98)
    elif mode == "boundary":
        draw_3d_person(base, 415, 412, (222, 112, 124), tag="Bugün pas", scale=1.02)
        draw_3d_person(base, 830, 412, (92, 176, 156), tag="Anlayışlıyım", scale=1.02)
    elif mode == "talk":
        draw_3d_person(base, 430, 412, (232, 166, 78), tag="Açık konuşalım", scale=1.02)
        draw_3d_person(base, 830, 412, (104, 146, 214), tag="Çözeriz", scale=1.02)
    elif mode == "share":
        draw_3d_person(base, 360, 414, (112, 184, 136), arm_up=True, tag="Ben alırım", scale=1.0)
        draw_3d_person(base, 640, 406, (226, 132, 98), tag="Bölüştük", scale=1.05)
        draw_3d_person(base, 920, 414, (138, 126, 214), tag="Hazır", scale=1.0)
    elif mode == "smile":
        draw_3d_person(base, 430, 412, (236, 162, 88), arm_up=True, tag="Güzel şaka", scale=1.02)
        draw_3d_person(base, 830, 412, (88, 184, 176), tag="Özür dilerim", scale=1.02)

    panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle([76, 566, W - 76, 696], radius=22, fill=(10, 16, 30, 215))
    panel = panel.filter(ImageFilter.GaussianBlur(1))
    base.alpha_composite(panel)

    nf = font(22, bold=False)
    lines = wrap_text(draw, narration, nf, W - 210)[:2]
    start_y = 594 if len(lines) == 2 else 616
    for i, line in enumerate(lines):
        draw_centered(draw, line, start_y + i * 38, nf, (244, 248, 255))

    out_png = os.path.join(WORK_DIR, f"frame_{idx}.png")
    base.convert("RGB").save(out_png)
    return out_png


def main():
    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)
    if os.path.exists(OUT_MP4):
        os.remove(OUT_MP4)
    os.makedirs(WORK_DIR, exist_ok=True)

    segments = []
    for i, (tag_label, heading, sub_note, narration, bg, mode, min_dur) in enumerate(SCENES):
        png_path = draw_3d_scene(tag_label, heading, sub_note, narration, bg, mode, i)
        mp3_path = os.path.join(WORK_DIR, f"voice_{i}.mp3")
        seg_path = os.path.join(WORK_DIR, f"seg_{i}.mp4")

        ok = make_tts(narration, mp3_path)
        tts_dur = ffprobe_sec(mp3_path) if ok else 0.0
        dur = max(tts_dur + 1.2, min_dur)

        total_frames = max(int(math.ceil(dur * FPS)), 24)
        vf = (
            f"scale=1408:792,"
            f"crop=w='1408-(1408-1280)*min(n/{total_frames},1)':h='792-(792-720)*min(n/{total_frames},1)':"
            f"x='(1408-out_w)/2':y='(792-out_h)/2',"
            f"fps={FPS},fade=t=in:st=0:d=0.45,fade=t=out:st={max(dur-0.45, 0.5):.2f}:d=0.45,format=yuv420p"
        )

        cmd = ["ffmpeg", "-y", "-loop", "1", "-i", png_path]
        if ok:
            cmd += ["-i", mp3_path]
        else:
            cmd += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=r=44100:cl=stereo"]

        cmd += [
            "-t", f"{dur:.2f}",
            "-vf", vf,
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "fast", "-crf", "21",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest",
            seg_path,
        ]
        print(f"3D Sahne {i} ({dur:.1f}s) üretiliyor...")
        subprocess.run(cmd, check=True)
        segments.append(seg_path)

    concat_list = os.path.join(WORK_DIR, "list.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"file '{os.path.abspath(seg)}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
        "-c:v", "libx264", "-preset", "fast", "-crf", "21",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        OUT_MP4,
    ], check=True)

    print("TAMAMLANDI:", OUT_MP4)


if __name__ == "__main__":
    main()
