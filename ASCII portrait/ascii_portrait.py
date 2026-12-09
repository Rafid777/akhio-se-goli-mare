"""
ASCII Portrait Animation & Exporter
Turns a portrait photo into an animated ASCII reveal (live window, MP4, GIF, PNG, TXT, or terminal).

Usage:
    python ascii_portrait.py                    # Live animated window (Space=replay, C=toggle color, Esc=quit)
    python ascii_portrait.py --png              # Save high-res ASCII PNG
    python ascii_portrait.py --mp4              # Save animated draw-in MP4 video
    python ascii_portrait.py --gif              # Save animated draw-in GIF
    python ascii_portrait.py --txt              # Save plain-text ASCII art
    python ascii_portrait.py --terminal         # Print ANSI color ASCII in terminal
    python ascii_portrait.py --mono --png       # Save warm-ink monochrome ASCII PNG
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# ---------- SETTINGS ----------
IMAGE = "portrait.jpg"       # image next to this file (or any path)
COLS = 210                   # ascii characters per row (higher = more detail)
FONT_SIZE = 9                # character pixel size for PNG/MP4/window
BG = (5, 5, 20)              # dark navy background
INK = (240, 220, 205)        # warm skin-tone ink for monochrome mode
INTRO = 4.5                  # seconds for the draw-in reveal effect
HOLD = 2.5                   # extra seconds after reveal in exported MP4/GIF
FPS = 30                     # animation frame rate
RAMP = " .,:;-=+*#%@"        # smooth dark -> bright character ramp
COLOR_MODE = True            # True = original photo colors, False = monochrome INK
CONTRAST = 1.25              # global contrast boost
SHARPNESS = 1.8              # edge crispness for facial features
MIN_BRIGHTNESS = 0.05        # keeps dark hair/watch faintly visible in color mode
# ------------------------------

BASE_DIR = Path(__file__).resolve().parent


def resolve_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Find a crisp monospace TrueType font on Windows/Linux/macOS."""
    candidates = [
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "C:/Windows/Fonts/cour.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default()


def cell_metrics(font: ImageFont.ImageFont) -> tuple[int, int]:
    """Return monospace character width and line height in pixels."""
    dummy = Image.new("RGB", (64, 64))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), "M", font=font)
    cw = max(1, bbox[2] - bbox[0])
    # Add slight breathing room so characters don't collide vertically
    ascent, descent = font.getmetrics() if hasattr(font, "getmetrics") else (cw * 2, 0)
    ch = max(cw + 2, ascent + descent)
    return cw, ch


def load_ascii_grid(
    image_path: Path,
    cols: int,
    cw: int,
    ch: int,
    ramp: str = RAMP,
    contrast: float = CONTRAST,
    sharpness: float = SHARPNESS,
) -> tuple[np.ndarray, np.ndarray]:
    """Load and convert an image into character-index and RGB grids."""
    img = Image.open(image_path).convert("RGB")
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Sharpness(img).enhance(sharpness)

    w, h = img.size
    rows = max(1, round(cols * (h / w) * (cw / ch)))
    small = img.resize((cols, rows), Image.Resampling.LANCZOS)
    rgb = np.asarray(small, dtype=np.float32)

    # Perceptual luminance
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]

    # Blend subtle edge detail so eyes, collar, and beard stay crisp
    gray_small = small.convert("L")
    edges = np.asarray(gray_small.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    lum_boosted = np.clip(lum * 0.92 + edges * 0.14, 0, 255)

    lo, hi = np.percentile(lum_boosted, 1.5), np.percentile(lum_boosted, 99.0)
    norm = np.clip((lum_boosted - lo) / max(hi - lo, 1.0), 0.0, 1.0)
    # Lift midtones so skin, eyes, and facial features stay vivid on dark BG
    norm = np.power(norm, 0.64)

    # Ensure dark regions (hair, watch) still get at least a subtle character in color mode
    idx = np.round(norm * (len(ramp) - 1)).astype(int)
    idx = np.where(norm > MIN_BRIGHTNESS, np.maximum(idx, 1), idx)

    # Boost saturation/brightness smoothly so midtone colors pop on dark navy BG
    hsv = small.convert("HSV")
    h_ch, s_ch, v_ch = hsv.split()
    s_arr = np.clip(np.asarray(s_ch, dtype=np.float32) * 1.15, 0, 255).astype(np.uint8)
    v_norm = np.asarray(v_ch, dtype=np.float32) / 255.0
    v_lifted = np.power(v_norm, 0.68) * 235.0 + 20.0
    v_arr = np.clip(v_lifted, 0, 255).astype(np.uint8)
    popped = Image.merge("HSV", (h_ch, Image.fromarray(s_arr), Image.fromarray(v_arr))).convert("RGB")
    rgb_out = np.asarray(popped, dtype=np.uint8)

    return idx, rgb_out


def make_reveal_order(rows: int, cols: int, seed: int = 7) -> np.ndarray:
    """Create a smooth organic reveal map (radial center-outward + random scatter)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:rows, 0:cols]
    cy, cx = rows * 0.32, cols * 0.50  # center near the portrait face
    dist = np.sqrt(((yy - cy) / max(rows, 1)) ** 2 + ((xx - cx) / max(cols, 1)) ** 2)
    dist_norm = dist / max(dist.max(), 1e-6)
    noise = rng.random((rows, cols))
    score = 0.55 * dist_norm + 0.45 * noise
    return (score - score.min()) / max(score.max() - score.min(), 1e-6)


def render_frame_pil(
    idx_grid: np.ndarray,
    rgb_grid: np.ndarray,
    reveal_map: np.ndarray,
    reveal: float,
    font: ImageFont.ImageFont,
    cw: int,
    ch: int,
    ramp: str,
    bg: tuple[int, int, int],
    ink: tuple[int, int, int],
    color_mode: bool,
    pad: int = 16,
    shimmer_phase: float | None = None,
) -> Image.Image:
    """Render one ASCII frame as a PIL Image."""
    rows, cols = idx_grid.shape
    width = cols * cw + pad * 2
    height = rows * ch + pad * 2
    canvas = Image.new("RGB", (width, height), bg)
    draw = ImageDraw.Draw(canvas)

    # Pre-cache mono/color drawing efficiently
    for r in range(rows):
        y = pad + r * ch
        for c in range(cols):
            k = int(idx_grid[r, c])
            if k <= 0:
                continue
            thresh = float(reveal_map[r, c])
            if thresh > reveal:
                continue

            ch_char = ramp[k]
            if color_mode:
                cr, cg, cb = int(rgb_grid[r, c, 0]), int(rgb_grid[r, c, 1]), int(rgb_grid[r, c, 2])
                color = (cr, cg, cb)
            else:
                # Scale mono ink by character intensity for depth
                scale = 0.25 + 0.75 * (k / max(len(ramp) - 1, 1))
                color = (int(ink[0] * scale), int(ink[1] * scale), int(ink[2] * scale))

            # Brief highlight flash right when a character appears
            age = reveal - thresh
            if age < 0.045 and reveal < 1.0:
                blend = 1.0 - (age / 0.045)
                color = (
                    min(255, int(color[0] + (255 - color[0]) * 0.65 * blend)),
                    min(255, int(color[1] + (255 - color[1]) * 0.65 * blend)),
                    min(255, int(color[2] + (255 - color[2]) * 0.65 * blend)),
                )
            elif shimmer_phase is not None:
                wave = np.sin(shimmer_phase - (r * 0.11 + c * 0.06))
                if wave > 0.92:
                    boost = (wave - 0.92) / 0.08 * 0.30
                    color = (
                        min(255, int(color[0] + (255 - color[0]) * boost)),
                        min(255, int(color[1] + (255 - color[1]) * boost)),
                        min(255, int(color[2] + (255 - color[2]) * boost)),
                    )

            draw.text((pad + c * cw, y), ch_char, font=font, fill=color)

    return canvas


def save_txt(idx_grid: np.ndarray, ramp: str, out_path: Path) -> None:
    lines = ["".join(ramp[int(k)] for k in row) for row in idx_grid]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def print_terminal(idx_grid: np.ndarray, rgb_grid: np.ndarray, ramp: str, color_mode: bool) -> None:
    rows, cols = idx_grid.shape
    out_lines = []
    for r in range(rows):
        parts = []
        for c in range(cols):
            k = int(idx_grid[r, c])
            ch = ramp[k]
            if k == 0:
                parts.append(" ")
            elif color_mode:
                cr, cg, cb = rgb_grid[r, c]
                parts.append(f"\033[38;2;{cr};{cg};{cb}m{ch}")
            else:
                parts.append(ch)
        if color_mode:
            parts.append("\033[0m")
        out_lines.append("".join(parts))
    print("\n".join(out_lines))


def export_video(
    out_path: Path,
    idx_grid: np.ndarray,
    rgb_grid: np.ndarray,
    reveal_map: np.ndarray,
    font: ImageFont.ImageFont,
    cw: int,
    ch: int,
    color_mode: bool,
    as_gif: bool = False,
) -> None:
    import imageio.v2 as imageio

    intro_frames = max(1, int(INTRO * FPS))
    hold_frames = max(1, int(HOLD * FPS))
    total_frames = intro_frames + hold_frames

    frames = []
    for i in range(total_frames):
        if i < intro_frames:
            t = i / max(intro_frames - 1, 1)
            # Smooth ease-out curve for reveal
            reveal = 1.0 - (1.0 - t) ** 1.8
            shimmer = None
        else:
            reveal = 1.0
            shimmer = ((i - intro_frames) / FPS) * 5.5

        img = render_frame_pil(
            idx_grid,
            rgb_grid,
            reveal_map,
            reveal,
            font,
            cw,
            ch,
            RAMP,
            BG,
            INK,
            color_mode,
            shimmer_phase=shimmer,
        )
        if not as_gif:
            # Ensure even dimensions for H.264 video
            w, h = img.size
            ew, eh = w + (w % 2), h + (h % 2)
            if (ew, eh) != (w, h):
                padded = Image.new("RGB", (ew, eh), BG)
                padded.paste(img, (0, 0))
                img = padded
        frames.append(np.asarray(img))

    if as_gif:
        imageio.mimsave(out_path, frames, fps=FPS, loop=0)
    else:
        imageio.mimsave(out_path, frames, fps=FPS, codec="libx264", quality=8)


def run_live_window(
    idx_grid: np.ndarray,
    rgb_grid: np.ndarray,
    reveal_map: np.ndarray,
    font_size: int,
    initial_color: bool,
) -> None:
    """Interactive Tkinter live ASCII reveal window (no pygame required)."""
    import tkinter as tk

    rows, cols = idx_grid.shape
    root = tk.Tk()
    root.title("ASCII Portrait")
    bg_hex = f"#{BG[0]:02x}{BG[1]:02x}{BG[2]:02x}"
    root.configure(bg=bg_hex)

    # Measure tkinter font dimensions so the window fits cleanly on screen
    tk_font = ("Consolas", max(6, font_size - 2))
    canvas_cw = max(5, int(font_size * 0.55))
    canvas_ch = max(9, int(font_size * 1.05))
    pad = 14
    w = cols * canvas_cw + pad * 2
    h = rows * canvas_ch + pad * 2

    # Auto-scale down if taller than 90% of screen height
    screen_h = root.winfo_screenheight()
    if h > screen_h * 0.88:
        scale = (screen_h * 0.85) / h
        canvas_cw = max(3, int(canvas_cw * scale))
        canvas_ch = max(6, int(canvas_ch * scale))
        tk_font = ("Consolas", max(5, int((font_size - 2) * scale)))
        w = cols * canvas_cw + pad * 2
        h = rows * canvas_ch + pad * 2

    canvas = tk.Canvas(root, width=w, height=h, bg=bg_hex, highlightthickness=0)
    canvas.pack()

    state = {
        "color": initial_color,
        "start": time.perf_counter(),
        "drawn": np.zeros((rows, cols), dtype=bool),
        "items": {},
    }

    def color_hex(r: int, c: int, k: int) -> str:
        if state["color"]:
            return f"#{rgb_grid[r, c, 0]:02x}{rgb_grid[r, c, 1]:02x}{rgb_grid[r, c, 2]:02x}"
        s = 0.25 + 0.75 * (k / max(len(RAMP) - 1, 1))
        return f"#{int(INK[0]*s):02x}{int(INK[1]*s):02x}{int(INK[2]*s):02x}"

    def reset_animation(_event=None) -> None:
        canvas.delete("all")
        state["drawn"][:] = False
        state["items"].clear()
        state["start"] = time.perf_counter()

    def toggle_color(_event=None) -> None:
        state["color"] = not state["color"]
        for (r, c), item_id in state["items"].items():
            k = int(idx_grid[r, c])
            canvas.itemconfigure(item_id, fill=color_hex(r, c, k))

    def tick() -> None:
        elapsed = time.perf_counter() - state["start"]
        t = min(1.0, elapsed / max(INTRO, 0.1))
        reveal = 1.0 - (1.0 - t) ** 1.8

        mask = (idx_grid > 0) & (~state["drawn"]) & (reveal_map <= reveal)
        ys, xs = np.where(mask)
        for r, c in zip(ys, xs):
            k = int(idx_grid[r, c])
            item_id = canvas.create_text(
                pad + c * canvas_cw,
                pad + r * canvas_ch,
                text=RAMP[k],
                font=tk_font,
                fill=color_hex(r, c, k),
                anchor="nw",
            )
            state["items"][(int(r), int(c))] = item_id
            state["drawn"][r, c] = True

        root.after(16, tick)

    root.bind("<Escape>", lambda _e: root.destroy())
    root.bind("<space>", reset_animation)
    root.bind("c", toggle_color)
    root.bind("C", toggle_color)

    tick()
    root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description="ASCII Portrait Animation & Exporter")
    parser.add_argument("--image", default=str(BASE_DIR / IMAGE), help="Input image path")
    parser.add_argument("--cols", type=int, default=COLS, help="ASCII columns")
    parser.add_argument("--font-size", type=int, default=FONT_SIZE, help="Font size in pixels")
    parser.add_argument("--mono", action="store_true", help="Use monochrome INK color")
    parser.add_argument("--png", nargs="?", const=str(BASE_DIR / "ascii_portrait.png"), help="Export PNG")
    parser.add_argument("--mp4", nargs="?", const=str(BASE_DIR / "ascii_portrait.mp4"), help="Export MP4")
    parser.add_argument("--gif", nargs="?", const=str(BASE_DIR / "ascii_portrait.gif"), help="Export GIF")
    parser.add_argument("--txt", nargs="?", const=str(BASE_DIR / "ascii_portrait.txt"), help="Export TXT")
    parser.add_argument("--terminal", action="store_true", help="Print ASCII to terminal")
    args = parser.parse_args()

    image_path = Path(args.image)
    if not image_path.exists():
        print(f"Image not found: {image_path}", file=sys.stderr)
        sys.exit(1)

    color_mode = COLOR_MODE and not args.mono
    font = resolve_font(args.font_size)
    cw, ch = cell_metrics(font)
    idx_grid, rgb_grid = load_ascii_grid(image_path, args.cols, cw, ch)
    reveal_map = make_reveal_order(*idx_grid.shape)

    did_export = False
    if args.png:
        out = Path(args.png)
        img = render_frame_pil(idx_grid, rgb_grid, reveal_map, 1.0, font, cw, ch, RAMP, BG, INK, color_mode)
        img.save(out)
        print(f"Saved PNG: {out} ({img.size[0]}x{img.size[1]})")
        did_export = True

    if args.txt:
        out = Path(args.txt)
        save_txt(idx_grid, RAMP, out)
        print(f"Saved TXT: {out}")
        did_export = True

    if args.mp4:
        out = Path(args.mp4)
        export_video(out, idx_grid, rgb_grid, reveal_map, font, cw, ch, color_mode, as_gif=False)
        print(f"Saved MP4: {out}")
        did_export = True

    if args.gif:
        out = Path(args.gif)
        export_video(out, idx_grid, rgb_grid, reveal_map, font, cw, ch, color_mode, as_gif=True)
        print(f"Saved GIF: {out}")
        did_export = True

    if args.terminal:
        print_terminal(idx_grid, rgb_grid, RAMP, color_mode)
        did_export = True

    if not did_export:
        run_live_window(idx_grid, rgb_grid, reveal_map, args.font_size, color_mode)


if __name__ == "__main__":
    main()
