# Swim3D

[![License: LGPL-2.1](https://img.shields.io/badge/license-LGPL--2.1-blue.svg)](LICENSE)
[![Live demo](https://img.shields.io/badge/demo-GitHub%20Pages-2ea44f)](https://forumdata-collab.github.io/Swim3D/four-strokes.html)
[![Fork of rene78/Swim3D](https://img.shields.io/badge/fork-rene78%2FSwim3D-lightgrey)](https://github.com/rene78/Swim3D)

**Live demo:** [four-strokes.html](https://forumdata-collab.github.io/Swim3D/four-strokes.html) · [freestyle viewer (upstream)](https://forumdata-collab.github.io/Swim3D/)

[Swim3D](https://rene78.github.io/Swim3D/) is an interactive 3D visualization of a freestyle swimming stroke.

It is designed for:
- swimmers who want to better understand technique
- coaches and educators
- 3D artists and developers interested in motion and biomechanics

The project breaks down the freestyle stroke cycle into a clean, easy-to-study 3D experience.

![Picture of App][screenshot]

[screenshot]: img/multi-devices.png "Picture of the App"

---

## Four-Strokes Extension (this fork)

This fork extends upstream Swim3D with the roadmap strokes — **breaststroke, backstroke and butterfly** — plus a reworked freestyle. Each stroke is a loopable 256-frame cycle (4.00 s at 1×, 64 fps sampling), and ships with a teaching frontend that adds per-frame captions, phase ticks and stroke breakdowns.

Open **[`four-strokes.html`](four-strokes.html)** (self-contained page; needs `DecompressionStream` — Chrome / Safari 16.4+).

![Four-strokes teaching page](docs/screenshots/four-strokes.jpg)

*Upstream freestyle viewer (unchanged):*

![Upstream freestyle viewer](docs/screenshots/freestyle.jpg)

| File | What it is |
|---|---|
| `four-strokes.html` | Self-contained teaching/demo page (model + SDF embedded, printable teaching sheet) |
| `3D_Assets/Swimmer-four-strokes.blend` | Modified Blender source — LGPL-2.1 corresponding source (918-bone Rigify rig, 171 DEF joints, 41 morphs, 4 actions × 257 keys) |
| `3D_Assets/swimmer-four-strokes.glb` | Runtime asset — 4 clips (`breast` / `back` / `fly` / `free`), 4.00 s each; meshopt-compressed (2.39 MB, needs `MeshoptDecoder`) |
| `src/` | Frontend source (`app62.js`, `data256.js`, `index-full.html`) |
| `scripts/` | Build pipeline (joint tracks, Blender headless build, SDF bake, single-file pack, verification) |
| `textures/` | Tileable skin maps + SDF garment texture |
| `NOTICE.md` | Dual attribution + full modification list |
| `PROJECT-README.md` | Detailed project notes (rig, animation, technique audits, frontend) |
| `README-FOUR-STROKES.md` | Integration and rebuild notes |

Upstream assets (`3D_Assets/Swimmer.blend`, `3D_Assets/swimmer.glb`) are **unchanged**; the extension lives alongside them.

Licensing: upstream code and the modified asset remain **LGPL-2.1** (`LICENSE`, unmodified); the base mesh by **angelaxiotis** stays **CC BY 4.0**. See [`NOTICE.md`](NOTICE.md).

---

## Features

- Interactive 3D swimmer animation
- Realistic freestyle stroke cycle
- Clean visualization for analysis and learning
- Runs directly in the browser
- Fork extension: breaststroke, backstroke and butterfly cycles + teaching frontend (`four-strokes.html`)
- Can be used offline ('Add to Home Screen' in mobile browser, 'Install' button on desktop browsers. See [screenshot](https://github.com/rene78/Swim3D/blob/main/img/pwa.webp))

---

## Project Goals

- Make swimming technique easier to understand visually
- Provide high-quality reference animations
- Build an open library of swimming movements
- Enable reuse in education, animation, and research

---

## Roadmap

Planned improvements include:

- Additional swimming styles:
  - Breaststroke
  - Backstroke
  - Butterfly
- Flip turns
- Underwater phases
- Stroke breakdown (catch, pull, recovery, kick timing)
- UI improvements and annotations

---

## Contributing

Contributions are very welcome — especially from people with experience in **Blender**.

### What we’re looking for

We are actively looking for help creating new swimming animations:

- Breaststroke
- Backstroke
- Butterfly
- Flip turns
- Starts and underwater phases

If you enjoy character animation or biomechanics, this is a great project to contribute to.

https://github.com/user-attachments/assets/50ee00c4-9aaf-4654-9929-2c41ddc45559

---

### How to contribute

1. Fork the repository  
2. Create a new animation in Blender (within ```Swimmer.blend```)
3. Export the animation (GLTF/GLB preferred)
4. Open a pull request with:
   - the updated ```Swimmer.blend``` file
   - a short description
   - optionally a preview (GIF/video)

---

### Animation guide (coming soon)

I am currently creating a step-by-step YouTube tutorial explaining:

- how to rig a swimmer
- how to animate realistic strokes
- how to export for this project

This will be linked here once available.

---

### Guidelines

- Keep animations **loopable** where possible
- Aim for **realistic timing and biomechanics**
- Use reference videos of a professional swimmer, if possible

---

## Tech Stack

- Vanilla JS
- Three.js
- Blender for animation creation
- GLTF/GLB for animations

---

## Inspiration / References

The creator of this repo couldn't find high quality 3D animations of professional swimmers online so decided to do them on his own.

---

## License

GNU Lesser General Public License

---

## Acknowledgements

- Freestyle animation: Dan Smith and the video [Is This The Easiest 1:10/100m Freestyle Ever?](https://www.youtube.com/watch?v=b-aG10Hv-NM) - by **Effortless Swimming**.
