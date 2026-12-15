# Deny Everything: The Golden Retriever Sofa Cushion Contest

[![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/bede328/deny-everything-retriever/rank.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/bede328/deny-everything-retriever/reward.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

An editorial cartoon drawn by a program: a golden retriever sits proudly,
paws neatly together and chin in the air, on top of a sofa cushion that has
well and truly exploded. White stuffing drifts across the armrests and the
floor, a torn seam bursts behind him, and a tell-tale tuft of fluff sits on
his head like a wig. His half-closed eyes slide sideways, away from the
wreckage. Nothing happened. He is certain of it.

## How it works

`main.py` is pure Python standard library — no Pillow, no dependencies. It
contains a small flat-shape rasterizer (polygons, ellipses, rounded
rectangles, thick polylines) rendered at 2x supersampling and box-averaged
down, plus a hand-rolled PNG encoder (`zlib` + `struct`). The scene is built
from bold outlined shapes in a limited palette: deep teal wall, coral sofa,
golden dog, white fluff, dark brown ink.

Run it:

```sh
python3 -P -s main.py
```

It writes a deterministic 1024x1024 PNG to `/output/entry.png`
(the path can be overridden for local tests with the `ENTRY_OUT`
environment variable or a command-line argument).

---

Built for [make.fun](https://make.fun) — Deny Everything: The Golden
Retriever Sofa Cushion Contest.
