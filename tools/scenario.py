#!/usr/bin/env python3
"""
scenario.py — isolate the animated arrow workflow of the scenario pages.

The four animated pages (1_*, 2_*, 3_*, 4_*.html) are driven by one master
CSS timeline: every arrow, moving dot, edge label, node glow and caption has
a generated @keyframes block whose percentage stops encode WHEN it appears
on a shared clock (8s / 10s / 36s / 56s). Editing that by hand is hopeless,
so this tool splits each page into:

  templates/<page>.html   — static shell: chrome, background SVG, highlight
                            node copies, edge-label markup. Placeholders:
                            {{GEN_ANIM_CSS}} {{GEN_ARROWS}}
                            {{GEN_CAPTIONS}} {{DURATION_MS}}
  scenarios/<page>.json   — THE WORKFLOW: ordered arrows (path, flow color,
                            dash), their draw/dot windows in SECONDS, label
                            show/hide windows, node-glow windows, captions.

Usage:
  python3 tools/scenario.py extract <page.html>    # page -> template + json
  python3 tools/scenario.py build   <page.html>    # template + json -> page
  python3 tools/scenario.py build   --all

Workflow-change loop: edit scenarios/<page>.json (reorder arrows, retime
windows, change captions/flows), then `build`. All times are seconds on the
master clock; percentages are recomputed automatically.
"""
import hashlib, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["1_Priya_finds_her_customerAA.html", "2_discovery_scenario.html",
         "3_consent_scenario.html", "4_data_pull.html"]
ALL_PAGES = ["index.html", "0_aa_full_mesh_17_nodes.html"] + PAGES

# --- asset cache-busting -----------------------------------------------------
# Browsers happily serve a stale assets/*.css after an edit, which looks exactly
# like "my change didn't work". Stamping each link with a hash of the file's
# contents makes the URL change whenever the file does.
ASSET_LINK_RE = re.compile(r'\b(href|src)="(assets/[\w.-]+\.(?:css|js))(?:\?v=[^"]*)?"')

def stamp_assets(text):
    def repl(m):
        p = ROOT / m.group(2)
        h = hashlib.md5(p.read_bytes()).hexdigest()[:8] if p.exists() else "0"
        return f'{m.group(1)}="{m.group(2)}?v={h}"'
    return ASSET_LINK_RE.sub(repl, text)

def unstamp_assets(text):
    return ASSET_LINK_RE.sub(r'\1="\2"', text)

# Original hexes are keys understood by assets/diagram-colors.css, which
# remaps them to CSS variables — JSON stores the readable role names.
FLOW_HEX = {
    "request": "#3b6fd6", "discovery": "#8b5cf6", "consent": "#d79b00",
    "orange": "#e8590c", "violet": "#9c36b5", "green": "#2f9e44",
    "amber2": "#f08c00", "cyan": "#0b7285", "gray": "#6b7280",
    "laa-teal": "#0e8088",
}
HEX_FLOW = {v: k for k, v in FLOW_HEX.items()}
# glow drop-shadow hexes -> CSS variables (emitted as var() in built CSS)
GLOW_VAR = {
    "#333333": "var(--dgm-ink)", "#001DBC": "var(--dgm-fiu-stroke)",
    "#0e8088": "var(--dgm-laa-stroke)", "#d79b00": "var(--flow-consent)",
    "#2D7600": "var(--dgm-fip-stroke)", "#6c8ebf": "var(--dgm-aa-gw-stroke)",
    "#e8590c": "var(--flow-orange)", "#9c36b5": "var(--flow-violet)",
    "#2f9e44": "var(--flow-green)", "#8b5cf6": "var(--flow-discovery)",
    "#666666": "var(--dgm-aa-core-stroke)",
}
VAR_GLOW = {v: k for k, v in GLOW_VAR.items()}

def flow_of(hexcolor):
    return HEX_FLOW.get(hexcolor.lower(), HEX_FLOW.get(hexcolor, hexcolor))

def hex_of(flow):
    return FLOW_HEX.get(flow, flow)

# --------------------------------------------------------------------------
# CSS parsing
# --------------------------------------------------------------------------
KEYFRAMES_RE = re.compile(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})+)\s*\}")
STOP_RE = re.compile(r"([\d.]+)%\s*\{([^{}]*)\}")
RULE_RE = re.compile(r"#([\w-]+)(?:\.[\w-]+)?\s*\{([^{}]*)\}")

def parse_keyframes(css):
    frames = {}
    for name, body in KEYFRAMES_RE.findall(css):
        stops = [(float(p), d.strip()) for p, d in STOP_RE.findall(body)]
        frames[name] = stops
    return frames

def parse_rules(css):
    css_no_kf = KEYFRAMES_RE.sub("", css)
    rules = {}
    for ident, body in RULE_RE.findall(css_no_kf):
        rules.setdefault(ident, []).append(body.strip())
    return rules

def sec(pct, dur):
    return round(pct * dur / 100.0, 4)

def opacity_windows(stops, dur):
    """[(on_s, off_s|None, ramp_s)] from an opacity keyframe timeline."""
    wins, cur_on, ramp = [], None, None
    prev = None  # (pct, opacity)
    for pct, decl in stops:
        m = re.search(r"opacity:\s*([\d.]+)", decl)
        if not m:
            continue
        op = float(m.group(1))
        if op >= 0.99 and (prev is None or prev[1] < 0.99):
            if cur_on is None:
                cur_on = prev[0] if prev else pct
                ramp = pct - cur_on
        if op < 0.01 and prev is not None and prev[1] >= 0.99 and cur_on is not None:
            wins.append((sec(cur_on, dur), sec(pct, dur), sec(ramp, dur)))
            cur_on = None
        prev = (pct, op)
    if cur_on is not None:
        wins.append((sec(cur_on, dur), None, sec(ramp, dur)))
    return wins

def glow_windows(stops, dur):
    wins, cur_on, ramp, color = [], None, None, None
    scale, blur = None, None
    prev = None
    for pct, decl in stops:
        m = re.search(r"scale\((1\.\d+)\)", decl)
        hot = bool(m)
        if m:
            scale = float(m.group(1))
        m = re.search(r"drop-shadow\(0 0 (\d+)px (#[0-9a-fA-F]+|var\([^)]+\))\)", decl)
        if m:
            blur, color = int(m.group(1)), m.group(2)
        if hot and (prev is None or not prev[1]):
            cur_on = prev[0] if prev else pct
            ramp = pct - cur_on
        if not hot and prev is not None and prev[1] and cur_on is not None:
            wins.append((sec(cur_on, dur), sec(pct, dur), sec(ramp, dur)))
            cur_on = None
        prev = (pct, hot)
    if cur_on is not None:
        wins.append((sec(cur_on, dur), None, sec(ramp, dur)))
    return wins, color, scale, blur

def draw_window(stops, dur):
    start = max((p for p, d in stops if "var(--len)" in d), default=0.0)
    end = min((p for p, d in stops if re.search(r"stroke-dashoffset:\s*0(?![.\d])", d)), default=100.0)
    fade = min((p for p, d in stops if "opacity: 1" in d and p > start), default=start) - start
    dim = None  # pages 3/4: arrow holds, then fades to 0.2 so done steps recede
    dims = [(p, float(m.group(1))) for p, d in stops if p < 100
            for m in [re.search(r"opacity:\s*(0\.\d+)", d)] if m]
    if dims:
        hold = max((p for p, d in stops if "opacity: 1" in d and p >= end), default=end)
        dim = {"at": sec(hold, dur), "to": dims[0][1]}
    return sec(start, dur), sec(end, dur), sec(fade, dur), dim

def dot_window(stops, dur):
    start = max((p for p, d in stops if "offset-distance: 0%" in d), default=0.0)
    end = min((p for p, d in stops if "offset-distance: 100%" in d), default=100.0)
    fade_in = min((p for p, d in stops if "opacity: 1" in d and p > start), default=start) - start
    outs = [p for p, d in stops if re.search(r"opacity:\s*0(?![.\d])", d) and p > end and p < 100]
    fade_out = (min(outs) - end) if outs else 0.0
    return sec(start, dur), sec(end, dur), sec(fade_in, dur), sec(fade_out, dur)

# --------------------------------------------------------------------------
# markup parsing
# --------------------------------------------------------------------------
PATH_RE = re.compile(
    r'<path id="([\w-]+)" class="arrow([^"]*)" d="([^"]+)" stroke="(#[0-9a-fA-F]+)" '
    r'stroke-width="([\d.]+)" fill="none"(?: marker-end="url\(#head-[\w-]+\)")?'
    r' style="--len:([\d.]+);"\s*/>')
CIRCLE_RE = re.compile(r'<circle\b[^>]*class="dot"[^>]*/>')

def parse_circle(tag):
    attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
    dpath = re.search(r"offset-path: path\(\x27([^\x27]+)\x27\)", attr["style"]).group(1)
    return attr["r"], attr["fill"], attr["id"][4:], dpath  # id is "dot-<aid>"
AHEAD_RE = re.compile(r'<path id="ahead-[\w-]+" class="arrow-head"[^>]*/>')

# Arrowheads are drawn as their own elements rather than SVG marker-end, so
# each can fade in exactly when its line finishes drawing. A marker would be
# painted at the path's end from the first frame, leaving a triangle floating
# at the destination while the line is still travelling toward it.
HEAD_LEN = 9.0     # user units, tip to base
HEAD_HALF = 3.6    # half-width at the base

def head_geometry(d):
    """End point of a path and the heading (deg) of its final segment."""
    nums = [float(n) for n in re.findall(r"-?\d*\.?\d+", d)]
    pts = list(zip(nums[0::2], nums[1::2]))
    ex, ey = pts[-1]
    px, py = pts[-2] if len(pts) > 1 else pts[-1]
    return ex, ey, math.degrees(math.atan2(ey - py, ex - px))
CAPTION_RE = re.compile(
    r'<div (?:id="(cap-[\w-]+)" class="caption"|class="caption" id="(cap-[\w-]+)")>(.*?)</div>', re.S)

def caption_matches(html):
    return [(m.group(1) or m.group(2), m.group(3)) for m in CAPTION_RE.finditer(html)]

def path_length(d):
    """Numeric length of an absolute M/L/Q/C path."""
    tokens = re.findall(r"([MLQCZz])|(-?[\d.]+)", d)
    cmds, nums, cur = [], [], None
    for c, n in tokens:
        if c:
            if cur: cmds.append(cur)
            cur = [c]
        else:
            cur.append(float(n))
    if cur: cmds.append(cur)
    total, pos, start = 0.0, (0, 0), (0, 0)
    def dist(a, b): return math.hypot(b[0]-a[0], b[1]-a[1])
    def bez(pts, n=64):
        L, prev = 0.0, pts[0]
        for i in range(1, n+1):
            t = i / n
            if len(pts) == 3:
                x = (1-t)**2*pts[0][0] + 2*(1-t)*t*pts[1][0] + t*t*pts[2][0]
                y = (1-t)**2*pts[0][1] + 2*(1-t)*t*pts[1][1] + t*t*pts[2][1]
            else:
                x = (1-t)**3*pts[0][0] + 3*(1-t)**2*t*pts[1][0] + 3*(1-t)*t*t*pts[2][0] + t**3*pts[3][0]
                y = (1-t)**3*pts[0][1] + 3*(1-t)**2*t*pts[1][1] + 3*(1-t)*t*t*pts[2][1] + t**3*pts[3][1]
            L += dist(prev, (x, y)); prev = (x, y)
        return L
    for cmd in cmds:
        op, args = cmd[0], cmd[1:]
        if op == "M":
            pos = start = (args[0], args[1])
            for i in range(2, len(args), 2):
                nxt = (args[i], args[i+1]); total += dist(pos, nxt); pos = nxt
        elif op == "L":
            for i in range(0, len(args), 2):
                nxt = (args[i], args[i+1]); total += dist(pos, nxt); pos = nxt
        elif op == "Q":
            for i in range(0, len(args), 4):
                p1, p2 = (args[i], args[i+1]), (args[i+2], args[i+3])
                total += bez([pos, p1, p2]); pos = p2
        elif op == "C":
            for i in range(0, len(args), 6):
                p1, p2, p3 = (args[i], args[i+1]), (args[i+2], args[i+3]), (args[i+4], args[i+5])
                total += bez([pos, p1, p2, p3]); pos = p3
        elif op in "Zz":
            total += dist(pos, start); pos = start
    return round(total, 2)

# --------------------------------------------------------------------------
# extract
# --------------------------------------------------------------------------
def split_style(html):
    m = re.search(r"(<style>.*?</style>)", html, re.S)
    block = m.group(1)
    lines = block.split("\n")
    cut = max(i for i, l in enumerate(lines) if l.strip().startswith(".caption {"))
    head = "\n".join(lines[:cut+1])
    gen = "\n".join(lines[cut+1:-1])  # up to (excl.) </style>
    return block, head, gen

def extract(page):
    html = (ROOT / page).read_text()
    dur = float(re.search(r"animation-duration:\s*([\d.]+)s", html).group(1))
    style_block, style_head, gen_css = split_style(html)
    frames, rules = parse_keyframes(gen_css), parse_rules(gen_css)
    anim_owner = {}  # keyframes name -> element id that plays it
    for ident, bodies in rules.items():
        for b in bodies:
            m = re.search(r"animation-name:\s*([\w-]+)", b)
            if m:
                anim_owner[m.group(1)] = ident

    arrows_m = re.search(r'<g id="foreground-arrows">\s*(.*?)\s*</g>', html, re.S)
    paths = {p[0]: p for p in PATH_RE.findall(arrows_m.group(1))}
    dots = {c[2]: c for c in (parse_circle(t) for t in CIRCLE_RE.findall(arrows_m.group(1)))}
    order = [i for i in re.findall(r'<path id="([\w-]+)"', arrows_m.group(1))
             if not i.startswith("ahead-")]
    leftover = AHEAD_RE.sub("", re.sub(PATH_RE, "", re.sub(CIRCLE_RE, "", arrows_m.group(1)))).strip()
    assert not leftover, f"{page}: unrecognized markup in foreground-arrows: {leftover[:200]}"

    arrows = []
    for aid in order:
        _, cls, d, stroke, width, ln = paths[aid]
        entry = {
            "id": aid, "flow": flow_of(stroke), "d": d, "width": float(width),
            "dashed": "arrow-dash" in cls,
        }
        s, e, fade, dim = draw_window(frames[f"draw-{aid}"], dur)
        entry["draw"] = {"start": s, "end": e, "fade": fade}
        if dim:
            entry["draw"]["dim"] = dim
        if aid in dots:
            r, fill, _, dpath = dots[aid]
            s, e, fi, fo = dot_window(frames[f"dot-{aid}"], dur)
            dot = {"start": s, "end": e, "fade_in": fi, "fade_out": fo}
            if float(r) != 5: dot["r"] = float(r)
            if flow_of(fill) != entry["flow"]: dot["flow"] = flow_of(fill)
            if dpath != d: dot["path"] = dpath
            entry["dot"] = dot
        if f"label-{aid}" in frames:
            entry["label"] = [
                {"show": on, "hide": off, "fade": ramp}
                for on, off, ramp in opacity_windows(frames[f"label-{aid}"], dur)]
            el = anim_owner.get(f"label-{aid}", f"label-{aid}")
            if el != f"label-{aid}":
                entry["label_id"] = el
        arrows.append(entry)

    glows = {}
    for name, stops in frames.items():
        if name.startswith("glow-"):
            wins, color, scale, blur = glow_windows(stops, dur)
            g = {"color": GLOW_VAR.get(color, color),
                 "windows": [{"on": a, "off": b, "ramp": r} for a, b, r in wins]}
            if scale not in (None, 1.09): g["scale"] = scale
            if blur not in (None, 7): g["blur"] = blur
            glows["hl-" + name[5:]] = g

    captions = []
    for cid, text in caption_matches(html):
        wins = opacity_windows(frames[cid], dur)
        captions.append({"id": cid, "text": text,
                         "windows": [{"show": a, "hide": b, "fade": r} for a, b, r in wins]})

    # sanity: every animated rule must be accounted for
    known = set()
    for a in arrows:
        known |= {a["id"], "dot-" + a["id"], "label-" + a["id"], "ahead-" + a["id"],
                  a.get("label_id", "label-" + a["id"])}
    known |= set(glows) | {c["id"] for c in captions}
    for ident, bodies in rules.items():
        if "animation-name" in " ".join(bodies):
            assert ident in known, f"{page}: unclassified animated element #{ident}"

    data = {"page": page, "duration_s": dur, "arrows": arrows,
            "glows": glows, "captions": captions}

    # ---- template ----
    tpl = html.replace(style_block, style_head + "\n{{GEN_ANIM_CSS}}\n</style>")
    tpl = re.sub(r'(<g id="foreground-arrows">)\s*.*?\s*(</g>)',
                 r"\1{{GEN_ARROWS}}\2", tpl, flags=re.S)
    first_cap = CAPTION_RE.search(tpl)
    tpl = CAPTION_RE.sub("", tpl)
    tpl = tpl[:first_cap.start()] + "{{GEN_CAPTIONS}}" + tpl[first_cap.start():]
    tpl = re.sub(r'(<body[^>]*\bdata-duration-ms=")\d+(")', r"\g<1>{{DURATION_MS}}\g<2>", tpl)
    tpl = unstamp_assets(tpl)  # templates stay version-free; build stamps them

    (ROOT / "scenarios").mkdir(exist_ok=True)
    (ROOT / "templates").mkdir(exist_ok=True)
    stem = Path(page).stem
    (ROOT / "scenarios" / f"{stem}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    (ROOT / "templates" / f"{stem}.html").write_text(tpl)
    print(f"extracted {page}: {len(arrows)} arrows, {len(glows)} glows, "
          f"{len(captions)} captions, {dur}s master clock")

# --------------------------------------------------------------------------
# build
# --------------------------------------------------------------------------
def pct(t, dur, bump=0.0):
    return f"{t / dur * 100 + bump:.3f}%"

def kf_opacity(name, wins, dur):
    lines = [f"@keyframes {name} {{", "  0% { opacity: 0; }"]
    for w in wins:
        on, off, fade = w["show"], w["hide"], w.get("fade", 0.16)
        lines.append(f"  {pct(on, dur)} {{ opacity: 0; }}")
        lines.append(f"  {pct(min(on + fade, dur), dur)} {{ opacity: 1; }}")
        if off is not None:
            lines.append(f"  {pct(max(off - fade, on + fade), dur)} {{ opacity: 1; }}")
            lines.append(f"  {pct(off, dur)} {{ opacity: 0; }}")
        else:
            lines.append("  100% { opacity: 1; }")
    if wins and wins[-1]["hide"] is not None:
        lines.append("  100% { opacity: 0; }")
    lines.append("}")
    return "\n".join(lines)

ANIM = ("animation-duration: {d}s; animation-timing-function: linear; "
        "animation-iteration-count: 1; animation-fill-mode: forwards;")

def build(page):
    stem = Path(page).stem
    data = json.loads((ROOT / "scenarios" / f"{stem}.json").read_text())
    tpl = (ROOT / "templates" / f"{stem}.html").read_text()
    dur = data["duration_s"]
    anim = ANIM.format(d=dur)
    css, arrows_svg = [], []

    for a in data["arrows"]:
        aid, d = a["id"], a["d"]
        stroke = hex_of(a["flow"])
        length = path_length(d)
        head = hex_of(a.get("head_flow", a["flow"]))
        cls = "arrow arrow-dash" if a["dashed"] else "arrow"
        arrows_svg.append(
            f'<path id="{aid}" class="{cls}" d="{d}" stroke="{stroke}" '
            f'stroke-width="{a["width"]:g}" fill="none" '
            f'style="--len:{length};"/>')
        hx, hy, ang = head_geometry(d)
        arrows_svg.append(
            f'<path id="ahead-{aid}" class="arrow-head" '
            f'd="M {-HEAD_LEN:g} {-HEAD_HALF:g} L 0 0 L {-HEAD_LEN:g} {HEAD_HALF:g} z" '
            f'fill="{head}" transform="translate({hx:.2f} {hy:.2f}) rotate({ang:.2f})"/>')
        s, e, fade = a["draw"]["start"], a["draw"]["end"], a["draw"]["fade"]
        dim = a["draw"].get("dim")
        tail = (f"  {pct(dim['at'], dur)} {{ stroke-dashoffset: 0; opacity: 1; }}\n"
                f"  {pct(dim['at'], dur, bump=0.010)} {{ opacity: {dim['to']}; }}\n"
                f"  100% {{ opacity: {dim['to']}; }}\n}}") if dim else \
               "  100% { stroke-dashoffset: 0; opacity: 1; }\n}"
        css.append(
            f"#{aid} {{ stroke-dasharray: var(--len); stroke-dashoffset: var(--len); "
            f"opacity: 0; animation-name: draw-{aid}; {anim} }}\n"
            f"@keyframes draw-{aid} {{\n"
            f"  0% {{ opacity: 0; stroke-dashoffset: var(--len); }}\n"
            f"  {pct(s, dur)} {{ opacity: 0; stroke-dashoffset: var(--len); }}\n"
            f"  {pct(min(s + fade, dur), dur)} {{ opacity: 1; }}\n"
            f"  {pct(e, dur)} {{ stroke-dashoffset: 0; opacity: 1; }}\n"
            + tail)
        if a["dashed"]:
            css.append(f"#{aid} {{ stroke-dasharray: 8 5; }}")
        # head appears only once its line has landed, and leaves with it
        htail = (f"  {pct(dim['at'], dur)} {{ opacity: 1; }}\n"
                 f"  {pct(dim['at'], dur, bump=0.010)} {{ opacity: {dim['to']}; }}\n"
                 f"  100% {{ opacity: {dim['to']}; }}\n}}") if dim else \
                "  100% { opacity: 1; }\n}"
        css.append(
            f"#ahead-{aid} {{ opacity: 0; animation-name: ahead-{aid}; {anim} }}\n"
            f"@keyframes ahead-{aid} {{\n"
            f"  0% {{ opacity: 0; }}\n"
            f"  {pct(e, dur)} {{ opacity: 0; }}\n"
            f"  {pct(min(e + max(fade, 0.04), dur), dur)} {{ opacity: 1; }}\n"
            + htail)
        if "dot" in a:
            dot = a["dot"]
            dfill = hex_of(dot.get("flow", a["flow"]))
            dpath = dot.get("path", d)
            r = dot.get("r", 5)
            arrows_svg.append(
                f'<circle r="{r:g}" fill="{dfill}" id="dot-{aid}" class="dot" '
                f"style=\"offset-path: path('{dpath}');\"/>")
            ds, de = dot["start"], dot["end"]
            fi, fo = dot["fade_in"], dot["fade_out"]
            css.append(
                f"#dot-{aid} {{ animation-name: dot-{aid}; {anim} }}\n"
                f"@keyframes dot-{aid} {{\n"
                f"  0% {{ offset-distance: 0%; opacity: 0; }}\n"
                f"  {pct(ds, dur)} {{ offset-distance: 0%; opacity: 0; }}\n"
                f"  {pct(min(ds + fi, dur), dur)} {{ opacity: 1; }}\n"
                f"  {pct(de, dur)} {{ offset-distance: 100%; opacity: 1; }}\n"
                + (f"  {pct(min(de + fo, dur), dur)} {{ opacity: 0; }}\n" if fo else "")
                + "  100% { opacity: 0; }\n}")
        if "label" in a:
            label_el = a.get("label_id", f"label-{aid}")
            css.append(f"#{label_el} {{ animation-name: label-{aid}; {anim} }}\n"
                       + kf_opacity(f"label-{aid}",
                                    [{"show": w["show"], "hide": w["hide"],
                                      "fade": w.get("fade", 0.03)} for w in a["label"]], dur))

    for hid, g in data["glows"].items():
        color = g["color"] if g["color"].startswith("var(") else GLOW_VAR.get(g["color"], g["color"])
        hot = (f"transform: scale({g.get('scale', 1.09)}); "
               f"filter: drop-shadow(0 0 {g.get('blur', 7)}px {color});")
        lines = [f"#{hid} {{ animation-name: glow-{hid[3:]}; {anim} }}",
                 f"@keyframes glow-{hid[3:]} {{",
                 "  0% { transform: scale(1); filter: none; }"]
        for w in g["windows"]:
            on, off, ramp = w["on"], w["off"], w.get("ramp", 0.16)
            lines.append(f"  {pct(on, dur)} {{ transform: scale(1); filter: none; }}")
            lines.append(f"  {pct(min(on + ramp, dur), dur)} {{ {hot} }}")
            if off is not None:
                lines.append(f"  {pct(max(off - ramp, on + ramp), dur)} {{ {hot} }}")
                lines.append(f"  {pct(off, dur)} {{ transform: scale(1); filter: none; }}")
            else:
                lines.append(f"  100% {{ {hot} }}")
        if g["windows"] and g["windows"][-1]["off"] is not None:
            lines.append("  100% { transform: scale(1); filter: none; }")
        lines.append("}")
        css.append("\n".join(lines))

    caps_html = []
    for c in data["captions"]:
        caps_html.append(f'<div id="{c["id"]}" class="caption">{c["text"]}</div>')
        css.append(f"#{c['id']} {{ animation-name: {c['id']}; {anim} }}\n"
                   + kf_opacity(c["id"], c["windows"], dur))

    out = (tpl.replace("{{GEN_ANIM_CSS}}", "\n".join(css))
              .replace("{{GEN_ARROWS}}", "".join(arrows_svg))
              .replace("{{GEN_CAPTIONS}}", "".join(caps_html))
              .replace("{{DURATION_MS}}", str(int(dur * 1000))))
    (ROOT / page).write_text(stamp_assets(out))
    print(f"built {page} ({len(data['arrows'])} arrows on a {dur}s clock)")

def stamp(page):
    p = ROOT / page
    before = p.read_text()
    after = stamp_assets(before)
    if after != before:
        p.write_text(after)
        print(f"stamped {page}")

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("extract", "build", "stamp"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    arg = sys.argv[2] if len(sys.argv) > 2 else "--all"
    if cmd == "stamp":
        for t in (ALL_PAGES if arg == "--all" else [arg]):
            stamp(t)
    else:
        for t in (PAGES if arg == "--all" else [arg]):
            (extract if cmd == "extract" else build)(t)
