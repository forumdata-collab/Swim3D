# Changelog

All notable changes to this fork are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- GitHub Pages live demo on the `gh-pages` branch (`four-strokes.html` and the upstream freestyle viewer); the upstream `CNAME` (`swim3d.top`) is removed there.
- README badges, live demo links and screenshots (`docs/screenshots/`).
- `3D_Assets/swimmer-four-strokes.glb` compressed with `EXT_meshopt_compression` (5.21 MB → 2.39 MB); loaders need `MeshoptDecoder`. Same 4 clips, 171 bones, 3 skinned meshes, 73,978 triangles as the uncompressed export.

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

[1.0.0]: https://github.com/forumdata-collab/Swim3D/releases/tag/v1.0.0
