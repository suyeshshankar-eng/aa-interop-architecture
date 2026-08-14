# AA Interoperability Architecture — Diagram Viewer

Editable source for the AA-to-AA interoperability diagram set. A sidebar
shell (`index.html`) loads five self-contained diagram pages into an iframe.

All node names (AA-1…AA-17, FIP-1…FIP-6) and the customer "Priya" are
**synthetic placeholders** — no real AA/FIP/FIU identities or regulated data
are represented.

## Run it

Open `index.html` directly in a browser, or (more reliable across browsers):

```sh
python3 -m http.server 8000
# then visit http://localhost:8000/
```

## Layout

| File | What it is |
|---|---|
| `index.html` | Viewer shell: sidebar nav, title bar, iframe |
| `0_aa_full_mesh_17_nodes.html` | Static full-mesh reference diagram (17 nodes, 136 edges) |
| `1_Priya_finds_her_customerAA.html` | Animated: discovery & redirect to the Customer-AA |
| `2_discovery_scenario.html` | Animated: /Discover fan-out across AAs |
| `3_consent_scenario.html` | Animated: end-to-end consent lifecycle |
| `4_data_pull.html` | Animated: FI/Request, notify & fetch round trip |
| `assets/theme.css` | Shell + mesh page design tokens (light + dark) |
| `assets/scenario.css` | Shared chrome (layout, header, play button, captions, legend) for the four animated pages |
| `assets/diagram-colors.css` | **Scenario diagram palette** — node & flow colors as CSS variables |
| `scenarios/*.json` | **The arrow workflow** — editable timeline data per animated page |
| `templates/*.html` | Static shells (background SVG, highlight nodes, labels) with placeholders |
| `tools/scenario.py` | `extract` / `build`: regenerates pages 1–4 from scenarios + templates |

## How the animation works

Each animated page runs on **one master clock** (8s, 10s, 36s, 56s) driven
entirely by CSS. Every moving part has a generated `@keyframes` block whose
percentage stops mark its window on that clock:

- **Arrows** "draw in" via the stroke-dash trick: `stroke-dasharray`/`-offset`
  start at the path length (`--len`) and animate to 0. On pages 3–4 arrows
  then dim to opacity 0.2 so completed steps recede.
- **Dots** ride the same path via `offset-path` + `offset-distance: 0→100%`.
- **Node highlights** are duplicate node groups (`#foreground-nodes`) that
  scale up ~1.1× with a colored `drop-shadow` glow during their step.
- **Captions & edge labels** are stacked elements fading in/out on cue.
- Everything sits at `animation-play-state: paused` until the Animate button
  restarts the animations and adds `body.playing` (see `playOnce()`).

## Changing the arrow workflow (feedback loop)

The timeline is isolated in `scenarios/<page>.json` — all times in **seconds**
on the master clock. Edit, then rebuild:

```sh
python3 tools/scenario.py build --all          # or one page filename
```

Per arrow: `flow` (color role), `d` (SVG path), `dashed`, `draw.start/end`,
optional `dot` (travel window), `label` windows, and `draw.dim` (when it
fades back). Plus `glows` (node highlight windows) and `captions` (text +
show/hide). Reordering a sequence = shifting the window numbers; `--len` and
all keyframe percentages are recomputed by the builder. To stretch/compress
the whole thing, scale `duration_s` and the windows together.

Adding a **new arrow**: append an entry with a fresh `id` — path, flow, and
windows are all it needs (markers, dots, CSS are generated). New highlighted
nodes or edge labels need a small markup block copied inside
`templates/<page>.html` (`#foreground-nodes` / `#edge-labels`) with a
matching id in the JSON.

`tools/scenario.py extract <page>` goes the other way (page → JSON+template);
the extract→build round trip is timeline-identical on all four pages.

## Where to change what

- **Diagram colors (pages 1–4)** — `assets/diagram-colors.css` `:root` vars:
  node roles (`--dgm-fip-*`, `--dgm-fiu-*`, `--dgm-caa-*`, …) and flow roles
  (`--flow-request`, `--flow-discovery`, …). The hex codes inside the
  selectors are lookup keys for the generated SVG — edit only the variables.
- **Shell / mesh page colors, light + dark** — `assets/theme.css`.
- **Look of the animated pages** (header, canvas card, play button, captions,
  legend) — `assets/scenario.css`, applies to pages 1–4 at once.
- **Sidebar entries** — the `<nav id="navLinks">` block in `index.html`.
- **Static diagram content** (node positions, background edges, label text) —
  `templates/<page>.html`, then rebuild. The mesh page (`0_*.html`) is edited
  directly.
- ⚠ Pages 1–4 are **generated files** — don't hand-edit them; changes will be
  overwritten by the next `build`. Edit the JSON or the template instead.

## Notes

- Pages 1–4 are light-only by design; chrome colors live in the
  `--scenario-*` variables in `theme.css`.
- The current diagram palette is a harmonized refresh of the original
  draw.io-style colors (deeper greens/blues aligned with the mesh page
  families). The original values are in git history if you want them back.
- The originals this project was extracted from:
  `~/Downloads/AA-Interop-Arch-14-Aug-2026/` (downloaded 13–14 Aug 2026).
