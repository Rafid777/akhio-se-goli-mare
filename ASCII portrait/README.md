# ASCII Portrait

Turns a portrait photo into an interactive ASCII reveal animation (and exports high-resolution PNG, MP4, GIF, TXT, or ANSI terminal art).

## Project structure

```
ASCII portrait/
├── ascii_portrait.py
├── portrait.jpg
├── ascii_portrait.png
├── ascii_portrait_mono.png
├── ascii_portrait.mp4
├── ascii_portrait.txt
├── README.md
└── requirement.txt
```

## Setup

```
pip install -r requirement.txt
```

## Run

Live animated reveal window:

```
python ascii_portrait.py
```

Controls in live window:
- **Space**: Replay draw-in animation
- **C**: Toggle between true-color and warm-ink monochrome
- **Esc**: Close the window

Export files directly:

```
python ascii_portrait.py --png
python ascii_portrait.py --mp4
python ascii_portrait.py --gif
python ascii_portrait.py --txt
python ascii_portrait.py --terminal
python ascii_portrait.py --mono --png ascii_portrait_mono.png
```
