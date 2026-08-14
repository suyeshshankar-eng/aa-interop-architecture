#!/usr/bin/env python3
"""
serve.py — local dev server for the arrow endpoint editor.

Serves the project directory like `python3 -m http.server`, plus three small
endpoints the editor needs (a browser page cannot write to disk on its own):

  GET  /api/flows              -> {flow name: hex key} straight from scenario.py
  GET  /api/pages             -> the animated page filenames
  POST /api/scenario/<stem>   -> validate + write scenarios/<stem>.json,
                                 then rebuild that page

Usage:
  python3 tools/serve.py [port]        # default 8000
  open http://127.0.0.1:8000/editor.html

Binds to 127.0.0.1 only. The page name is checked against the known-page
whitelist and the payload is parsed as JSON and structurally validated before
anything touches disk — no request data is ever executed or path-joined raw.
"""
import json
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenario  # noqa: E402  (shared source of truth for flows/pages/build)

ROOT = scenario.ROOT
STEMS = {Path(p).stem: p for p in scenario.PAGES}


def validate(data, stem):
    """Reject anything that isn't a plausible scenario document."""
    if not isinstance(data, dict):
        return "payload is not an object"
    if data.get("page") != STEMS[stem]:
        return f"page mismatch: {data.get('page')!r} != {STEMS[stem]!r}"
    if not isinstance(data.get("duration_s"), (int, float)) or data["duration_s"] <= 0:
        return "duration_s must be a positive number"
    arrows = data.get("arrows")
    if not isinstance(arrows, list) or not arrows:
        return "arrows must be a non-empty list"
    for a in arrows:
        if not isinstance(a, dict) or not isinstance(a.get("id"), str):
            return "every arrow needs a string id"
        d = a.get("d")
        if not isinstance(d, str) or not re.fullmatch(r"[MLQCZz0-9.,\-\s]+", d.strip()):
            return f"arrow {a.get('id')!r} has an invalid path"
        if not d.strip().upper().startswith("M"):
            return f"arrow {a.get('id')!r} path must start with M"
        if a.get("flow") not in scenario.FLOW_HEX:
            return f"arrow {a.get('id')!r} has unknown flow {a.get('flow')!r}"
    for key in ("glows", "captions"):
        if key not in data:
            return f"missing {key}"
    return None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):  # keep the console readable
        if "/api/" in (self.path or ""):
            sys.stderr.write("  %s\n" % (fmt % args))

    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # the editor re-reads scenarios/templates constantly; never cache those
        if self.path.startswith(("/scenarios/", "/templates/")):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path == "/api/flows":
            return self.send_json(scenario.FLOW_HEX)
        if self.path == "/api/pages":
            return self.send_json(scenario.PAGES)
        return super().do_GET()

    def do_POST(self):
        m = re.fullmatch(r"/api/scenario/([\w.-]+)", self.path)
        if not m:
            return self.send_json({"ok": False, "error": "unknown endpoint"}, 404)
        stem = m.group(1)
        if stem not in STEMS:                      # whitelist, no path traversal
            return self.send_json({"ok": False, "error": f"unknown page {stem!r}"}, 400)
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json({"ok": False, "error": f"bad JSON: {e}"}, 400)

        err = validate(data, stem)
        if err:
            return self.send_json({"ok": False, "error": err}, 400)

        target = ROOT / "scenarios" / f"{stem}.json"
        backup = target.read_text() if target.exists() else None
        target.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        try:
            scenario.build(STEMS[stem])
        except Exception as e:                     # roll back a bad save
            if backup is not None:
                target.write_text(backup)
            return self.send_json({"ok": False, "error": f"build failed, change rolled back: {e}"}, 500)
        return self.send_json({"ok": True, "message": f"saved and rebuilt {STEMS[stem]}"})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"serving {ROOT} at http://127.0.0.1:{port}")
    print(f"editor:  http://127.0.0.1:{port}/editor.html")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
