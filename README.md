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
| `assets/theme.css` | **All colors/design tokens** (light + dark), shared by every page |
| `assets/scenario.css` | Shared chrome (layout, header, play button, captions, legend) for the four animated pages |

## Where to change what

- **Colors / dark mode** — `assets/theme.css` only. Every page consumes these
  variables; nothing else defines colors except the SVG legends' inline
  swatches and the diagram-specific stroke colors inside each page's SVG.
- **Look of the animated pages** (header, canvas card, play button, captions,
  legend) — `assets/scenario.css`, applies to pages 1–4 at once. Per-page
  caption height/font-size overrides sit in each page's own small `<style>`.
- **Sidebar entries / titles / descriptions** — the `<nav id="navLinks">`
  block in `index.html`. To add a diagram: drop the new HTML file in this
  folder and copy one `<a class="nav-item">` block.
- **Diagram content** — each page's inline `<svg>`. The animated pages also
  carry generated `@keyframes` blocks (one per arrow/dot/caption) keyed to a
  single master duration (e.g. 56s in `4_data_pull.html`); timeline changes
  mean regenerating or hand-adjusting those percentage stops.

## Notes

- Pages 1–4 are light-only by design; their palette lives in the
  `--scenario-*` variables in `theme.css`.
- Two near-identical token values were unified when extracting `theme.css`
  (`--text-primary` `#2c2c2a` → `#222222` on the mesh page); the difference is
  not visually perceptible.
- The originals this project was extracted from:
  `~/Downloads/AA-Interop-Arch-14-Aug-2026/` (downloaded 13–14 Aug 2026).
