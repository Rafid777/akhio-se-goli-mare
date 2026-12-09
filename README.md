# akhio-se-goli-mare (Py-animation)

🐍 A collection of creative Python animation projects, 3D renders, and ASCII visual experiments built with code.

## Projects

| Project | Description | Preview / Output |
|---|---|---|
| **[ASCII portrait](./ASCII%20portrait)** | Turns a portrait photo into a live animated ASCII draw-in reveal (Tkinter window) and exports high-res color/monochrome PNG, MP4, GIF, TXT, and ANSI terminal art. | [ascii_portrait.png](./ASCII%20portrait/ascii_portrait.png) |
| **[ASCII eyes](./ASCII%20eyes)** | Converts a video into a live pygame ASCII reveal animation frame by frame. | — |
| **[3D heart](./3D%20heart)** | Neon 3D heart animation in Python. | — |
| **[3d Rose](./3d%20Rose)** | 3D blooming rose animation + code typing composite video. | — |
| **[Couple-rose](./Couple-rose)** | Animated rose visual with timed trace, shimmer, and quote overlay. | — |

---

## Featured: ASCII Portrait

![ASCII Portrait Preview](./ASCII%20portrait/ascii_portrait.png)

### Quick Start

```bash
cd "ASCII portrait"
pip install -r requirement.txt
python ascii_portrait.py
```

**Live window controls:**
- `Space` — Replay the draw-in animation
- `C` — Toggle between true-color and warm-ink monochrome mode
- `Esc` — Close the window

**Export options:**
```bash
python ascii_portrait.py --png
python ascii_portrait.py --mp4
python ascii_portrait.py --gif
python ascii_portrait.py --txt
python ascii_portrait.py --terminal
python ascii_portrait.py --mono --png ascii_portrait_mono.png
```

---

## License

See [LICENSE](./LICENSE) for details.
