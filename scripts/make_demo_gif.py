"""Record the terminal demo GIF from a real CLI run.

    python scripts/make_demo_gif.py [--sandbox docker]

The command is run for real; its coloured output is replayed line by line and
drawn with Pillow. The model is the scripted mock, which the GIF says.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
BG, FG, DIM = (24, 26, 31), (222, 224, 228), (128, 134, 145)
COLORS = {"31": (240, 98, 98), "32": (92, 207, 120), "33": (240, 190, 80), "34": (102, 164, 245)}
W, H, PAD, SIZE, LINE = 1180, 400, 26, 17, 25
ANSI = re.compile(r"\033\[(\d+)m")


def spans(line: str) -> list[tuple[str, tuple, bool]]:
    """Split a line with ANSI codes into (text, colour, bold) runs."""
    out, colour, bold, pos = [], FG, False, 0
    for m in ANSI.finditer(line):
        if m.start() > pos:
            out.append((line[pos : m.start()], colour, bold))
        code = m.group(1)
        if code == "0":
            colour, bold = FG, False
        elif code == "1":
            bold = True
        elif code == "2":
            colour = DIM
        elif code in COLORS:
            colour = COLORS[code]
        pos = m.end()
    if pos < len(line):
        out.append((line[pos:], colour, bold))
    return out


def frame(lines: list[str], caption: str) -> Image.Image:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    regular, bold = ImageFont.truetype(FONT, SIZE), ImageFont.truetype(FONT_BOLD, SIZE)
    for i, colour in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((PAD + i * 22, 14, PAD + i * 22 + 12, 26), fill=colour)
    d.text((W // 2, 20), "tdd-agent", fill=DIM, font=regular, anchor="mm")
    y = 50
    for line in lines[-13:]:
        x = PAD
        for text, colour, is_bold in spans(line):
            font = bold if is_bold else regular
            d.text((x, y), text, fill=colour, font=font)
            x += d.textlength(text, font=font)
        y += LINE
    d.text((PAD, H - 30), caption, fill=DIM, font=ImageFont.truetype(FONT, 14))
    return img


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sandbox", default="local")
    args = parser.parse_args()
    shown = f"tdd-agent solve benchmark/tasks/sensor_csv --workflow C --sandbox {args.sandbox}"
    env = os.environ | {"FORCE_COLOR": "1"}
    exe = str(Path(sys.executable).with_name("tdd-agent"))
    proc = subprocess.run([exe, *shown.split()[1:]], cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    output = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    caption = "scripted mock model (offline demo)   real sandbox, real tests, real failure analysis"
    frames, durations = [], []
    prompt = "\033[32m$\033[0m "
    for i in range(0, len(shown) + 1, 3):  # type the command
        frames.append(frame([prompt + shown[:i] + "\033[2m_\033[0m"], caption))
        durations.append(45)
    frames.append(frame([prompt + shown], caption))
    durations.append(500)
    lines = [prompt + shown]
    for ln in output:
        lines.append(ln)
        frames.append(frame(lines, caption))
        durations.append(1100 if "attempt" in ln or "solved" in ln else 650)
    durations[-1] = 4000
    palette = frames[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    out = ROOT / "assets" / "demo.gif"
    quantized[0].save(out, save_all=True, append_images=quantized[1:], duration=durations, loop=0, optimize=False)
    print(f"wrote {out.relative_to(ROOT)} ({len(frames)} frames, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
