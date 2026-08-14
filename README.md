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
| `assets/scenario.js` | Playback controls (Animate / Pause / Stop) shared by pages 1–4 |
| `scenarios/*.json` | **The arrow workflow** — editable timeline data per animated page |
| `templates/*.html` | Static shells (background SVG, highlight nodes, labels) with placeholders |
| `tools/scenario.py` | `extract` / `build`: regenerates pages 1–4 from scenarios + templates |
| `tools/serve.py` | Local dev server: static files + save/rebuild API for the editor |
| `editor.html` | **Drag-and-drop arrow editor** — reroute arrows visually, save back to JSON |

## How the animation works

Each animated page runs on **one master clock** (8s, 10s, 36s, 56s) driven
entirely by CSS. Every moving part has a generated `@keyframes` block whose
percentage stops mark its window on that clock:

- **Arrows** "draw in" via the stroke-dash trick: `stroke-dasharray`/`-offset`
  start at the path length (`--len`) and animate to 0. On pages 3–4 a
  completed arrow then fades out entirely (`draw.dim.to: 0`) so each step
  reads on its own — set `to` above 0 if you'd rather it linger.
- **Arrowheads** are generated `<path class="arrow-head">` elements, not
  `marker-end`. A marker is painted at the path's end from the very first
  frame, so the head hangs at the destination while its line is still
  travelling toward it. As their own elements they fade in exactly when the
  line lands, and leave with it. Position and angle are derived from the
  path's last segment at build time; size is `HEAD_LEN`/`HEAD_HALF` in
  `scenario.py`.
- **Dots** ride the same path via `offset-path` + `offset-distance: 0→100%`.
- **Node highlights** are duplicate node groups (`#foreground-nodes`) that
  scale up ~1.1× with a colored `drop-shadow` glow during their step.
- **Captions & edge labels** are stacked elements fading in/out on cue.
- Everything sits at `animation-play-state: paused` until `body.playing` is
  set. That single class is the whole transport, driven by
  `assets/scenario.js`:
  - **Animate** — rewind to zero and run
  - **Pause** — freeze in place (toggles to Resume); useful for inspecting
    one moment while reviewing a sequence
  - **Stop** — halt and rewind to the empty starting frame

  The clock length reaches the script as `<body data-duration-ms="…">`,
  stamped by the builder from `duration_s` in the scenario JSON.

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

### Drag-and-drop editor (easiest way to reroute)

```sh
python3 tools/serve.py                     # NOT `python3 -m http.server`
open http://127.0.0.1:8000/editor.html
```

A plain static server can't write files, so the editor needs `serve.py`; open
it any other way and it shows a setup screen instead of a canvas.

Pick a page, click an arrow, then drag any handle. Endpoints snap to node
edges (hold **Shift** to place freely, or untick *Snap to nodes*), and
elbows square up against the previous point automatically. Double-click a
line to insert a waypoint; **＋ Waypoint** / **− Remove point** do the same
from the panel. **⇄ Reverse direction** flips the arrow, and the flow
dropdown recolors it. ⌘Z undoes. **Save & Rebuild** writes
`scenarios/<page>.json` and regenerates the page in one step — the server
validates the payload first and rolls back if the rebuild fails. **Copy
JSON** is the fallback if you'd rather paste it in by hand.

The editor is geometry only — timing is shown read-only in the panel; change
those numbers in the JSON.

**Arrow direction** is point order in `d`: the arrow draws from the first
point toward the last, the arrowhead sits on the last point, and the dot
travels the same way. Reverse an arrow by swapping its points. Multi-hop
routing is just more points — e.g. the orange redirect on page 1 goes
`M 395 572.62 L 395 483.79 L 608.89 470.34` (FIU up to AA-GW-4, then across
to AA-GW-3). `--len` is recomputed for you.

`tools/scenario.py extract <page>` goes the other way (page → JSON+template);
the extract→build round trip is timeline-identical on all four pages.

### Node labels & static markup

Box labels (`FIU 4`, `FIP-1`, `AA-GW-3`, …) live in `templates/<page>.html`,
usually twice — once in `#background` and once in the `#foreground-nodes`
highlight copy. Change both, then rebuild.

### If a change doesn't show up

`build` and `stamp` append a content hash to each stylesheet link
(`assets/scenario.css?v=8859a697`), so an edited CSS file gets a new URL and
browsers can't serve a stale copy. After editing a stylesheet by hand, run:

```sh
python3 tools/scenario.py stamp --all      # covers index.html + all 5 diagrams
```

If a page still looks unchanged, it's the HTML itself being cached — hard
refresh (⌘⇧R), and note the diagram inside `index.html` lives in an iframe.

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

- **No dimming.** The context ecosystem renders at full opacity
  (`.bg-node` / `.bg-edge` in `scenario.css`) so every box and label keeps
  proper contrast. Emphasis comes from the animated colored arrows and the
  scale+glow on active nodes. Tile fills are chosen to clear 4.5:1 against
  their label text.
- Pages 1–4 are light-only by design; chrome colors live in the
  `--scenario-*` variables in `theme.css`.
- The current diagram palette is a harmonized refresh of the original
  draw.io-style colors (deeper greens/blues aligned with the mesh page
  families). The original values are in git history if you want them back.
- The originals this project was extracted from:
  `~/Downloads/AA-Interop-Arch-14-Aug-2026/` (downloaded 13–14 Aug 2026).
