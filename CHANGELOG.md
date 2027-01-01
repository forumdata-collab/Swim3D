# Changelog

All notable changes to this fork are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [2.0.3] — 2027-01-01

Breaststroke arms rebuilt Olympic-style (outsweep catch → high-elbow insweep → palms-together prayer under the chin → fast prayer shoot → stacked-hand streamline, low-lift breathing) with matching bilingual coaching copy; English caption roll labels fixed.

### Changed

- `src/app62.js` — breaststroke hand/leg drill copy split into a hand 4-step plus leg 4-step coach list (zh-Hant + EN), breaststroke breathing window retimed (`0.42–0.53`), subtitle events follow the prayer-hand sequence, credits updated; EN `capMeta` renders roll as `L … / R …` instead of leaking 左／右; phase-step buttons round the frame index up (`Math.ceil`) so a step never lands a frame early.
- `src/i18n62.js` — breaststroke arm copy in both languages, English breaststroke events, wording sync.
- `index.html`, `five-strokes.html` — rebuilt bundles; `src/index-full.html` licence footer notes the breaststroke arm rebuild.
- `src/data256.js`, `scripts/joints62.py`, `scripts/blender_full.py` — regenerated motion data and build scripts.
- `3D_Assets/Swimmer-fullDEF.blend`, `3D_Assets/swim-full.glb` — added full-DEF source blend and WebGL export.

## [2.0.2] — 2027-01-01

Top-of-page layout fix: the EN / 中文 switch now sits in a header topbar beside the eyebrow instead of a fixed floating button, and the header/heading spacing is tightened on desktop and mobile.

### Changed

- `index.html`, `five-strokes.html`, `src/index-full.html` — new `.topbar` flex row (eyebrow + `#langBtn`), reduced `header`/`main` top padding, `.h1-sub` subtitle line (headline moved into a visually-compact two-line title, full text kept for screen readers with `.sr-only`), responsive `clamp()` heading sizes, wrapped step links.
- `src/i18n62.js` — shorter eyebrow / h1 / lede strings for zh-Hant and English, plus new `step5` / `stepFifth` / `stepRecords` labels.
- `screenshots/mobile-en.png` — refreshed.

## [2.0.1] — 2027-01-01

Package refresh: repo root `index.html` now serves the five-stroke page (GitHub Pages demo entry), copy refinements and refreshed screenshots.

### Changed

- `index.html` — replaced the upstream freestyle viewer entry with the same five-stroke bilingual page as `five-strokes.html`, so the GitHub Pages root opens the five-stroke demo. Upstream viewer files (`css/`, `js/`, `img/`, `sw.js`) are left in place, and `3D_Assets/Swimmer.blend` / `swimmer.glb` are untouched.
- `five-strokes.html` — synced with the refreshed source (copy refinements).
- `README.md`, `README.zh-Hant.md` — document `index.html` as the GitHub Pages demo entry.
- `src/app62.js`, `src/i18n62.js` — small wording/behaviour fixes.
- `screenshots/*.png` — refreshed.

## [2.0.0] — 2027-01-01

Five-stroke release: adds the underwater dolphin kick, a bilingual (English / written Traditional Chinese) interface, world-record tables and professional bilingual documentation.

### Added

- `five-strokes.html` — single-file bilingual teaching page: five-stroke switcher (breaststroke / backstroke / butterfly / freestyle 2-beat & 6-beat / underwater dolphin kick), 256-frame scrub, 8 phase ticks, 32 sub-event captions per stroke, measured joint angles, stroke breakdowns, workout, biomechanics, world-record tables and printable teaching sheet.
- Underwater dolphin kick (fifth stroke) clip derived at runtime from the butterfly traveling wave and breaststroke streamline pose (256 frames, depth profile cruising at -0.65 m, breakout ascent); labelled in-page as derived, not motion capture.
- Top-right **EN / 中文** switch for the whole page (captions, breakdowns, workout, biomechanics, records, print sheet, ARIA labels, document title); language persists via `localStorage` and `?lang=en|zh`.
- Long-course 50 m world-record top-3 tables (men / women, four strokes), verified 2027-01-01.
- `src/i18n62.js` — bilingual string tables, plus updated frontend sources (`src/app62.js`, `src/index-full.html`, `src/data256.js`).
- `README.md` (English) and `README.zh-Hant.md` (Traditional Chinese) — cross-linked bilingual documentation.
- `screenshots/` — four UI screenshots (dolphin kick, breakout, English UI, mobile).
- `docs/DEVLOG.md` — development log (four-stroke era archived); `docs/README-FOUR-STROKES.md` — previous integration notes.
- `scripts/verify-five-strokes.mjs` — headless verification script for the five-stroke page.

### Changed

- `3D_Assets/swimmer-four-strokes.glb` — re-exported with five actions (freestyle 2-beat included).
- `NOTICE.md` — modification list extended with the fifth stroke, bilingual UI and world-record tables.
- GitHub Pages demo leader is now `five-strokes.html`.

### Removed

- `four-strokes.html`, `PROJECT-README.md`, `README-FOUR-STROKES.md` (archived under `docs/`), `docs/screenshots/`.

## [1.0.0] — 2027-01-01

First fork release: four-strokes extension on top of upstream Swim3D (`rene78/Swim3D`).

### Added

- `four-strokes.html` — self-contained teaching/demo frontend (four-stroke switcher, 256-frame scrub, 8 phase ticks, 32 sub-event captions per stroke, stroke breakdowns, force/roll guides, skeleton view, error ghost, wet-skin/water/foam shaders, printable teaching sheet with licence notice).
- `3D_Assets/Swimmer-four-strokes.blend` — modified Blender source (LGPL-2.1 corresponding source).
- `3D_Assets/swimmer-four-strokes.glb` — runtime asset with four clips (`breast` / `back` / `fly` / `free`), 4.00 s each.
- Breaststroke, backstroke and butterfly animations; each a loopable 256-frame cycle (64 fps sampling).
- Reworked freestyle animation.
- 41 corrective / muscle morph targets driven by per-frame activation and joint-deviation curves.
- Texture set: tileable skin albedo/normal/roughness, SDF jammer/cap garment layer, goggle strap.
- Build pipeline under `scripts/` (joint tracks, Blender headless build, SDF bake, single-file pack, headless verification) and frontend source under `src/`.
- `NOTICE.md` — dual attribution (LGPL-2.1 upstream + CC BY 4.0 base mesh) and full modification list.
- `PROJECT-README.md`, `README-FOUR-STROKES.md` — project notes and integration/rebuild instructions.
- Repository files: `.gitignore`, `SECURITY.md`, `CHANGELOG.md`.

### Changed

- Technique audits: backstroke knee-bend polarity fix (supine flutter); breaststroke frog-kick catch geometry (knees narrower than ankles, dorsiflexion ≈ 83°); butterfly outsweep width ≈ 1.5× shoulder width; feet waterline caps.
- `README.md` — added a Four-Strokes Extension section and linked `four-strokes.html`.

### Unchanged

- `LICENSE` (LGPL-2.1, upstream copy).
- Upstream assets `3D_Assets/Swimmer.blend`, `3D_Assets/swimmer.glb`, and the upstream freestyle viewer (`index.html`, `js/`, `css/`, `img/`).

[2.0.1]: https://github.com/forumdata-collab/Swim3D/releases/tag/v2.0.1
[2.0.0]: https://github.com/forumdata-collab/Swim3D/releases/tag/v2.0.0
[1.0.0]: https://github.com/forumdata-collab/Swim3D/releases/tag/v1.0.0
