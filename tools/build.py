#!/usr/bin/env python3
"""Draws every image in the profile README.

    python tools/build.py

Content lives in tools/profile.json. Live numbers (contributions, languages,
stars) come from the GitHub GraphQL API when GITHUB_TOKEN or GH_TOKEN is set;
without a token the last saved answer in tools/data.json is used.

Standard library only, so the GitHub Action needs no install step.
"""
import datetime
import json
import math
import os
import random
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
OUT = ROOT / "assets"

FACES = json.loads((TOOLS / "glyphs.json").read_text(encoding="utf-8"))
ICONS = json.loads((TOOLS / "icons.json").read_text(encoding="utf-8"))
CFG = json.loads((TOOLS / "profile.json").read_text(encoding="utf-8"))

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
EASE = "cubic-bezier(.22,1,.36,1)"

W = 880  # width of a full-row image, close to the README column on desktop

THEMES = {
    "dark": {
        "panel": "#11171d", "raised": "#18212a", "line": "#25303a",
        "ink": "#e9eff0", "soft": "#a5b1b6", "mute": "#74828a",
        "accent": "#9cc7ca", "fill": "#3c6e71", "on_fill": "#ffffff",
        "heat": ["#1e2932", "#25474c", "#3c6e71", "#6fb0b4", "#c6e9eb"],
        "ramp": ["#c6e9eb", "#8cc3c7", "#5f9da2", "#3f777b", "#3a5f7a", "#56636b"],
    },
    "light": {
        "panel": "#f4f5f5", "raised": "#ffffff", "line": "#dcdfdf",
        "ink": "#2b2b2b", "soft": "#565d60", "mute": "#868d90",
        "accent": "#3c6e71", "fill": "#3c6e71", "on_fill": "#ffffff",
        "heat": ["#e2e5e5", "#bdd9db", "#82b6b9", "#3c6e71", "#284b63"],
        "ramp": ["#284b63", "#3c6e71", "#62a0a4", "#9cc7ca", "#8fa3b0", "#b9bfc2"],
    },
}

# Night palette for the hero and footer, the same in both themes.
NIGHT = {"a": "#171b1e", "b": "#1b2932", "c": "#244557", "tint": "#9cc7ca", "teal": "#3c6e71"}

REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


# ---------------------------------------------------------------- helpers

def n(v):
    """Short number for SVG attributes."""
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def fmt(v):
    return f"{v:,}"


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02x}" for i in range(3))


def svg(w, h, body, css="", defs="", title=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{escape(title, {chr(34): "&quot;"})}">'
        f"<title>{escape(title)}</title>"
        f"<style>{css}{REDUCED}</style>"
        f"<defs>{defs}</defs>{body}</svg>\n"
    )


def write(name, content):
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(content, encoding="utf-8")


# ---- display type, drawn as outlines (a README image cannot load fonts)

def glyph_run(text, face, size, tracking=0.0):
    """Returns ([(char, x, path)], width) with kerning applied, in px."""
    f = FACES[face]
    scale = size / f["upm"]
    x = 0.0
    run = []
    prev = None
    for ch in text:
        g = f["glyphs"].get(ch) or f["glyphs"]["?"]
        if prev is not None:
            x += f["kern"].get(prev + ch, 0) * scale
        run.append((ch, x, g["d"]))
        x += g["adv"] * scale + tracking
        prev = ch
    return run, (x - tracking if text else 0.0)


def measure(text, face, size, tracking=0.0):
    return glyph_run(text, face, size, tracking)[1]


def outline(text, face, size, x, y, fill, anchor="start", tracking=0.0, extra=""):
    run, width = glyph_run(text, face, size, tracking)
    if anchor == "end":
        x -= width
    elif anchor == "middle":
        x -= width / 2
    scale = size / FACES[face]["upm"]
    paths = "".join(
        f'<path transform="translate({n(gx / scale)})" d="{d}"/>' for ch, gx, d in run if d
    )
    return f'<g transform="translate({n(x)} {n(y)}) scale({scale:.5f})" fill="{fill}"{extra}>{paths}</g>'


def fit_outline(text, face, size, max_width):
    """Largest size up to `size` at which the text fits."""
    width = measure(text, face, size)
    return size if width <= max_width else size * max_width / width


# ---- small text, set in the system font with a forced length so the layout
# ---- is the same whatever font the reader's machine picks

HELV = {
    " ": 278, "!": 278, '"': 355, "#": 556, "$": 556, "%": 889, "&": 667, "'": 191, "(": 333, ")": 333,
    "*": 389, "+": 584, ",": 278, "-": 333, ".": 278, "/": 278, ":": 278, ";": 278, "<": 584, "=": 584,
    ">": 584, "?": 556, "@": 1015, "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778, "P": 667, "Q": 778,
    "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "X": 667, "Y": 667, "Z": 611, "[": 278,
    "]": 278, "_": 556, "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556, "h": 556,
    "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556, "q": 556, "r": 333,
    "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500, "y": 500, "z": 500, "é": 556, "·": 278,
    "’": 222, "—": 1000, "–": 556,
}


def sans_w(text, size, weight=400):
    units = sum(HELV.get(ch, 556) for ch in text)
    return units / 1000 * size * (1.045 if weight >= 600 else 1.0)


def sans(text, x, y, size, fill, weight=400, anchor="start", extra=""):
    width = sans_w(text, size, weight)
    return (
        f'<text x="{n(x)}" y="{n(y)}" font-family="{SANS}" font-size="{n(size)}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}" textLength="{n(width)}"{extra}>{escape(text)}</text>'
    )


def mono_w(text, size, tracking=0.0):
    return len(text) * size * 0.6 + max(len(text) - 1, 0) * tracking


def mono(text, x, y, size, fill, weight=400, anchor="start", tracking=0.0, extra=""):
    width = mono_w(text, size, tracking)
    return (
        f'<text x="{n(x)}" y="{n(y)}" font-family="{MONO}" font-size="{n(size)}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}" textLength="{n(width)}"{extra}>{escape(text)}</text>'
    )


def wrap(text, size, max_width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if sans_w(trial, size) <= max_width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def icon(name, x, y, size, fill):
    return (
        f'<path transform="translate({n(x)} {n(y)}) scale({size / 24:.4f})" fill="{fill}" d="{ICONS[name]}"/>'
    )


# ---------------------------------------------------------------- data

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name
        stargazerCount
        primaryLanguage { name }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel weekday } }
      }
    }
  }
}
"""


def fetch():
    cache = TOOLS / "data.json"
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        try:
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=json.dumps({"query": QUERY, "variables": {"login": CFG["login"]}}).encode(),
                headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme-build"},
            )
            with urllib.request.urlopen(req, timeout=30) as res:
                payload = json.load(res)
            if payload.get("errors") or not payload.get("data", {}).get("user"):
                raise RuntimeError(payload.get("errors") or "no user in the answer")
            data = payload["data"]["user"]
            cache.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
            return data
        except Exception as err:  # keep the last good numbers rather than fail the build
            print(f"warning: GitHub API call failed ({err}); using tools/data.json", file=sys.stderr)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    sys.exit("No GITHUB_TOKEN or GH_TOKEN set and no tools/data.json to fall back on.")


LEVELS = {
    "NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4,
}


def summarise(data):
    cal = data["contributionsCollection"]["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    counts = [d["contributionCount"] for d in days]

    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    tail = counts[:-1] if counts and counts[-1] == 0 else counts  # today may not have started yet
    for c in reversed(tail):
        if not c:
            break
        current += 1

    best = max(days, key=lambda d: d["contributionCount"]) if days else None

    sizes = {}
    for repo in data["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] = sizes.get(edge["node"]["name"], 0) + edge["size"]
    for name in CFG["languages"]["exclude"]:
        sizes.pop(name, None)
    total = sum(sizes.values()) or 1
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    top = ranked[: CFG["languages"]["top"] - 1]
    other = sum(v for _, v in ranked[len(top):])
    langs = [(name, size / total) for name, size in top]
    if other:
        langs.append(("Other", other / total))

    return {
        "weeks": weeks,
        "total": cal["totalContributions"],
        "commits": data["contributionsCollection"]["totalCommitContributions"],
        "prs": data["contributionsCollection"]["totalPullRequestContributions"],
        "repos": data["repositories"]["totalCount"],
        "active_days": sum(1 for c in counts if c),
        "longest": longest,
        "current": current,
        "best": best,
        "langs": langs,
        "repo": {r["name"]: r for r in data["repositories"]["nodes"]},
    }


# ---------------------------------------------------------------- hero

def night_defs(uid, glow_at=None):
    defs = (
        f'<linearGradient id="{uid}bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{NIGHT["a"]}"/><stop offset=".55" stop-color="{NIGHT["b"]}"/>'
        f'<stop offset="1" stop-color="{NIGHT["c"]}"/></linearGradient>'
        f'<pattern id="{uid}dots" width="22" height="22" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r=".9" fill="#fff" opacity=".055"/></pattern>'
    )
    if glow_at:
        cx, cy, r = glow_at
        defs += (
            f'<radialGradient id="{uid}glow" cx="{cx}" cy="{cy}" r="{r}" gradientUnits="userSpaceOnUse">'
            f'<stop offset="0" stop-color="{NIGHT["teal"]}" stop-opacity=".6"/>'
            f'<stop offset=".6" stop-color="{NIGHT["teal"]}" stop-opacity=".14"/>'
            f'<stop offset="1" stop-color="{NIGHT["teal"]}" stop-opacity="0"/></radialGradient>'
        )
    return defs


def globe(cx, cy, radius, count=38, frames=24, dur=64, signals=5, samples=320):
    """A turning globe of connected nodes with signals running along its edges."""
    rng = random.Random(7)
    golden = math.pi * (3 - math.sqrt(5))
    pts = []
    for i in range(count):
        y = 1 - 2 * (i + 0.5) / count
        r = math.sqrt(1 - y * y)
        a = i * golden
        pts.append((math.cos(a) * r, y, math.sin(a) * r))

    def dist(a, b):
        return sum((a[k] - b[k]) ** 2 for k in range(3))

    edges = set()
    for i, p in enumerate(pts):
        near = sorted((j for j in range(count) if j != i), key=lambda j: dist(p, pts[j]))[:3]
        for j in near:
            edges.add((min(i, j), max(i, j)))
    edges = sorted(edges)
    adj = {i: [] for i in range(count)}
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)

    tilt = math.radians(-20)
    roll = math.radians(12)

    def project(p, theta):
        x, y, z = p
        x, z = x * math.cos(theta) + z * math.sin(theta), -x * math.sin(theta) + z * math.cos(theta)
        y, z = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
        x, y = x * math.cos(roll) - y * math.sin(roll), x * math.sin(roll) + y * math.cos(roll)
        return cx + x * radius, cy + y * radius, (z + 1) / 2  # depth 0 (back) to 1 (front)

    thetas = [2 * math.pi * k / frames for k in range(frames + 1)]

    def anim(attr, values):
        return (
            f'<animate attributeName="{attr}" dur="{dur}s" repeatCount="indefinite" '
            f'values="{";".join(values)}"/>'
        )

    out = [f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{NIGHT["tint"]}" stroke-opacity=".12"/>']

    lines = []
    for a, b in edges:
        fr = [(project(pts[a], t), project(pts[b], t)) for t in thetas]
        (x1, y1, d1), (x2, y2, d2) = fr[0]
        op = lambda d: f"{0.07 + 0.5 * d * d:.2f}"
        lines.append(
            f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke-opacity="{op((d1 + d2) / 2)}">'
            + anim("x1", [n(f[0][0]) for f in fr]) + anim("y1", [n(f[0][1]) for f in fr])
            + anim("x2", [n(f[1][0]) for f in fr]) + anim("y2", [n(f[1][1]) for f in fr])
            + anim("stroke-opacity", [op((f[0][2] + f[1][2]) / 2) for f in fr])
            + "</line>"
        )
    out.append(f'<g stroke="{NIGHT["tint"]}" stroke-width=".9">{"".join(lines)}</g>')

    dots = []
    for p in pts:
        fr = [project(p, t) for t in thetas]
        x, y, d = fr[0]
        rad = lambda d: n(1.2 + 2.1 * d)
        op = lambda d: f"{0.22 + 0.78 * d:.2f}"
        dots.append(
            f'<circle cx="{n(x)}" cy="{n(y)}" r="{rad(d)}" fill-opacity="{op(d)}">'
            + anim("cx", [n(f[0]) for f in fr]) + anim("cy", [n(f[1]) for f in fr])
            + anim("r", [rad(f[2]) for f in fr]) + anim("fill-opacity", [op(f[2]) for f in fr])
            + "</circle>"
        )
    out.append(f'<g fill="#dff1f2">{"".join(dots)}</g>')

    # signals: a bright dot walks from node to node along the edges
    step = 6  # samples per edge
    sig = []
    for s in range(signals):
        node = rng.randrange(count)
        prev = None
        xs, ys, ops = [], [], []
        offset = rng.randrange(samples)
        hops = []
        for _ in range(samples // step + 1):
            choices = [j for j in adj[node] if j != prev] or adj[node]
            nxt = rng.choice(choices)
            hops.append((node, nxt))
            prev, node = node, nxt
        for m in range(samples + 1):
            theta = 2 * math.pi * m / samples
            a, b = hops[min(m // step, len(hops) - 1)]
            t = (m % step) / step
            t = t * t * (3 - 2 * t)
            pa, pb = project(pts[a], theta), project(pts[b], theta)
            x, y, d = (pa[k] + (pb[k] - pa[k]) * t for k in range(3))
            fade = min(1.0, m / 8, (samples - m) / 8)
            xs.append(n(x))
            ys.append(n(y))
            ops.append(f"{(0.25 + 0.75 * d) * fade:.2f}")
        begin = f' begin="-{offset * dur / samples:.1f}s"'
        a2 = lambda attr, vals: (
            f'<animate attributeName="{attr}" dur="{dur}s"{begin} repeatCount="indefinite" values="{";".join(vals)}"/>'
        )
        sig.append(
            f'<circle r="2.6" cx="{xs[0]}" cy="{ys[0]}" fill-opacity="0">'
            + a2("cx", xs) + a2("cy", ys) + a2("fill-opacity", ops) + "</circle>"
        )
    out.append(f'<g fill="#ffffff">{"".join(sig)}</g>')
    return "".join(out)


def typed_line(x, y, size, phrases, colour, cursor_colour):
    """A line that types and deletes each phrase in turn."""
    cw = size * 0.6
    events = []  # (time, phrase, characters shown)
    t = 1.6
    for i, phrase in enumerate(phrases):
        for k in range(1, len(phrase) + 1):
            events.append((t, i, k))
            t += 0.052
        t += 2.3
        for k in range(len(phrase) - 1, -1, -1):
            events.append((t, i, k))
            t += 0.022
        t += 0.55
    total = t

    def discrete(attr, pairs):
        times = ";".join(f"{p[0] / total:.5f}" for p in pairs)
        values = ";".join(n(p[1]) for p in pairs)
        return (
            f'<animate attributeName="{attr}" calcMode="discrete" dur="{total:.2f}s" repeatCount="indefinite" '
            f'keyTimes="{times}" values="{values}"/>'
        )

    defs, body = "", ""
    for i, phrase in enumerate(phrases):
        full = len(phrase) * cw
        pairs = [(0, 0)] + [(time, k * cw) for time, j, k in events if j == i]
        defs += (
            f'<clipPath id="ty{i}"><rect x="{n(x)}" y="{n(y - size * 1.1)}" height="{n(size * 1.6)}" '
            f'width="{n(full if i == 0 else 0)}">{discrete("width", pairs)}</rect></clipPath>'
        )
        body += mono(phrase, x, y, size, colour, extra=f' clip-path="url(#ty{i})"')
    cursor_pairs = [(0, x + 2)] + [(time, x + k * cw + 2) for time, j, k in events]
    body += (
        f'<rect class="cur" x="{n(x + len(phrases[0]) * cw + 2)}" y="{n(y - size * 0.86)}" width="{n(cw * 0.86)}" '
        f'height="{n(size * 1.1)}" rx="1.5" fill="{cursor_colour}">{discrete("x", cursor_pairs)}</rect>'
    )
    return defs, body


def hero():
    h = 340
    gx, gy, gr = 698, 170, 128
    left = 48
    base = 196
    size = fit_outline(CFG["name"], "display", 98, 470)

    css = (
        f".l{{animation:up 1.1s {EASE} both}}"
        f"@keyframes up{{from{{transform:translateY({n(size)}px)}}}}"
        f".f{{animation:fade 1s ease-out both}}"
        f"@keyframes fade{{from{{opacity:0;transform:translateY(8px)}}}}"
        f".g{{animation:gin 2.4s ease-out both}}"
        f"@keyframes gin{{from{{opacity:0}}}}"
        f".cur{{animation:blink 1.06s steps(1) infinite}}"
        f"@keyframes blink{{50%{{opacity:0}}}}"
        f".dot{{animation:pulse 2.4s ease-out infinite;transform-box:fill-box;transform-origin:center}}"
        f"@keyframes pulse{{0%{{transform:scale(1);opacity:.7}}70%,100%{{transform:scale(3.2);opacity:0}}}}"
    )
    defs = night_defs("h", (gx, gy, 250))
    defs += (
        f'<clipPath id="card"><rect width="{W}" height="{h}" rx="24"/></clipPath>'
        f'<clipPath id="name"><rect x="0" y="{n(base - size * 0.9)}" width="560" height="{n(size * 0.96)}"/></clipPath>'
    )

    body = (
        f'<g clip-path="url(#card)">'
        f'<rect width="{W}" height="{h}" fill="url(#hbg)"/>'
        f'<rect width="{W}" height="{h}" fill="url(#hdots)"/>'
        f'<rect width="{W}" height="{h}" fill="url(#hglow)"/>'
        f'<g class="g">{globe(gx, gy, gr)}</g>'
        f"</g>"
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="23.5" fill="none" stroke="#fff" stroke-opacity=".07"/>'
    )

    # availability pill
    status = CFG["status"]
    pw = sans_w(status, 12.5, 500) + 44
    body += (
        f'<g class="f">'
        f'<rect x="{left}" y="40" width="{n(pw)}" height="28" rx="14" fill="#fff" fill-opacity=".06" stroke="#fff" stroke-opacity=".13"/>'
        f'<circle class="dot" cx="{left + 16}" cy="54" r="3.5" fill="#6fdc9a"/>'
        f'<circle cx="{left + 16}" cy="54" r="3.5" fill="#6fdc9a"/>'
        + sans(status, left + 28, 58.3, 12.5, "#e3ecee", 500)
        + "</g>"
    )

    body += f'<g class="f" style="animation-delay:.15s">{mono(CFG["eyebrow"], left, 103, 12, NIGHT["tint"], 500, tracking=1.6)}</g>'

    # name: each letter rises into place from behind a mask
    run, _ = glyph_run(CFG["name"], "display", size)
    scale = size / FACES["display"]["upm"]
    letters = ""
    shown = 0
    for ch, x, d in run:
        if not d:
            continue
        letters += (
            f'<g transform="translate({n(left - 3 + x)} {base})"><g class="l" style="animation-delay:{250 + shown * 75}ms">'
            f'<path transform="scale({scale:.5f})" d="{d}"/></g></g>'
        )
        shown += 1
    body += f'<g clip-path="url(#name)" fill="#fff">{letters}</g>'

    tdefs, tbody = typed_line(left + 26, 243, 16.5, CFG["typed"], "#e6eef0", NIGHT["tint"])
    defs += tdefs
    body += (
        f'<g class="f" style="animation-delay:1s">'
        f'<path d="M{left} 237.5h14m-5-5 5 5-5 5" fill="none" stroke="{NIGHT["tint"]}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round"/>{tbody}</g>'
    )

    body += (
        f'<g class="f" style="animation-delay:1.25s">'
        f'<rect x="{left}" y="280" width="28" height="1.5" fill="{NIGHT["tint"]}" opacity=".7"/>'
        + mono(CFG["school"], left, 303, 10.5, "#c5d2d6", tracking=1.1, extra=' opacity=".72"')
        + "</g>"
    )
    title = f'{CFG["name"]}: full-stack developer and AI engineer. {CFG["status"]}.'
    return svg(W, h, body, css, defs, title)


def footer():
    h = 132
    year = datetime.date.today().year
    css = (
        ".w1{animation:drift 14s linear infinite}.w2{animation:drift 22s linear infinite reverse}"
        ".w3{animation:drift 31s linear infinite}"
        "@keyframes drift{to{transform:translateX(-440px)}}"
    )
    defs = night_defs("f") + f'<clipPath id="card"><rect width="{W}" height="{h}" rx="24"/></clipPath>'

    def wave(mid, amp, cls, opacity, width):
        # two periods of 440 plus one spare, so the loop is seamless
        d = f"M-10 {mid}"
        x = -10
        d = f"M0 {mid}"
        for k in range(6):
            x0 = k * 220
            d += f" Q{x0 + 110} {mid + (amp if k % 2 else -amp)} {x0 + 220} {mid}"
        return (
            f'<path class="{cls}" d="{d}" fill="none" stroke="{NIGHT["tint"]}" stroke-width="{width}" '
            f'stroke-opacity="{opacity}"/>'
        )

    body = (
        f'<g clip-path="url(#card)">'
        f'<rect width="{W}" height="{h}" fill="url(#fbg)"/><rect width="{W}" height="{h}" fill="url(#fdots)"/>'
        + wave(96, 16, "w1", ".5", 1.4) + wave(100, 24, "w2", ".26", 1.2) + wave(92, 10, "w3", ".2", 1)
        + "</g>"
        f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="23.5" fill="none" stroke="#fff" stroke-opacity=".07"/>'
        + outline(CFG["tagline"], "italic", 25, W / 2, 56, "#f2f6f7", "middle")
        + mono(f"{CFG['name'].upper()}  ·  {year}", W / 2, 122, 9.5, "#c5d2d6", anchor="middle", tracking=1.4,
               extra=' opacity=".6"')
    )
    return svg(W, h, body, css, defs, CFG["tagline"])


# ---------------------------------------------------------------- section titles

def section_title(index, section, t):
    h = 66
    num = f"{index:02d}"
    title_w = measure(section["title"], "display", 30)
    note_w = measure(section["note"], "italic", 17) + measure("()", "italic", 17) + 6
    x0 = 34 + title_w + 22
    x1 = W - note_w - 18
    length = x1 - x0
    css = (
        f".r{{stroke-dasharray:{n(length)};animation:draw 1.4s {EASE} .15s both}}"
        f"@keyframes draw{{from{{stroke-dashoffset:{n(length)}}}}}"
        f".t{{animation:in .9s {EASE} both}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}"
        f".e{{animation:tick 2.8s ease-in-out infinite;transform-box:fill-box;transform-origin:center}}"
        f"@keyframes tick{{0%,100%{{transform:scale(1)}}50%{{transform:scale(1.9)}}}}"
    )
    body = (
        f'<g class="t">{mono(num, 0, 30, 11.5, t["accent"], 600, tracking=.6)}'
        + outline(section["title"], "display", 30, 34, 40, t["ink"])
        + "</g>"
        f'<line class="r" x1="{n(x0)}" y1="31" x2="{n(x1)}" y2="31" stroke="{t["line"]}" stroke-width="1.5"/>'
        f'<circle class="e" cx="{n(x1)}" cy="31" r="2.5" fill="{t["accent"]}"/>'
        f'<g class="t" style="animation-delay:.35s">'
        + outline(f"({section['note']})", "italic", 17, W, 36.5, t["soft"], "end")
        + "</g>"
    )
    return svg(W, h, body, css, "", f"{num} {section['title']}")


# ---------------------------------------------------------------- project cards

def project_card(index, project, stats, t):
    w, h, pad = 432, 232, 24
    repo = stats["repo"].get(project["repo"], {})
    stars = repo.get("stargazerCount", 0)
    language = (repo.get("primaryLanguage") or {}).get("name") or project.get("language", "")
    if language == "Jupyter Notebook":
        language = project.get("language", language)

    css = (
        f".run{{stroke-dasharray:110 890;animation:run 9s linear infinite;animation-delay:-{index * 1.5}s}}"
        f"@keyframes run{{to{{stroke-dashoffset:-1000}}}}"
        f".a{{animation:in .9s {EASE} both}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}"
        f".ar{{animation:nudge 2.6s ease-in-out infinite}}"
        f"@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2.5px,-2.5px)}}}}"
    )
    defs = (
        f'<linearGradient id="rg" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{t["accent"]}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{t["accent"]}"/>'
        f'<stop offset="1" stop-color="{t["accent"]}" stop-opacity="0"/></linearGradient>'
    )
    body = (
        f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="18" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>'
        f'<rect class="run" pathLength="1000" x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="18" '
        f'fill="none" stroke="{t["accent"]}" stroke-width="1.5" stroke-linecap="round"/>'
    )

    # top row
    body += f'<g class="a">{mono(f"{index:02d}", pad, 40, 11.5, t["accent"], 600, tracking=.6)}'
    right = w - pad
    body += (
        f'<g class="ar"><path d="M{right - 10} 41.5l9-9m-7.5 0h7.5v7.5" fill="none" stroke="{t["accent"]}" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></g>'
    )
    right -= 24
    meta = language
    if stars:
        meta = f"{language}  ·  ★ {stars}" if language else f"★ {stars}"
    if meta:
        body += mono(meta, right, 40, 11, t["mute"], anchor="end")
    body += "</g>"

    # title
    size = fit_outline(project["title"], "text", 24, w - pad * 2)
    body += f'<g class="a" style="animation-delay:.08s">{outline(project["title"], "text", size, pad - 1, 82, t["ink"])}</g>'

    # description
    lines = wrap(project["text"], 13, w - pad * 2)[:4]
    body += '<g class="a" style="animation-delay:.16s">'
    for i, line in enumerate(lines):
        body += sans(line, pad, 110 + i * 19.5, 13, t["soft"])
    body += "</g>"

    # tags
    x = pad
    y = h - pad - 23
    body += '<g class="a" style="animation-delay:.24s">'
    for tag in project["tags"]:
        tw = mono_w(tag, 10.5) + 18
        if x + tw > w - pad:
            break
        body += (
            f'<rect x="{n(x)}" y="{y}" width="{n(tw)}" height="23" rx="11.5" fill="{t["raised"]}" stroke="{t["line"]}"/>'
            + mono(tag, x + 9, y + 15.2, 10.5, t["soft"])
        )
        x += tw + 6
    body += "</g>"
    return svg(w, h, body, css, defs, f"{project['title']}: {project['text']}")


# ---------------------------------------------------------------- tech stack

def stack(t):
    pad, label_w = 32, 196
    chip_h, gap = 34, 8
    x_min, x_max = pad + label_w, W - pad
    body = ""
    y = pad
    order = 0
    for r, row in enumerate(CFG["stack"]):
        if r:
            body += f'<line x1="{pad}" y1="{n(y)}" x2="{W - pad}" y2="{n(y)}" stroke="{t["line"]}"/>'
            y += 22
        top = y
        body += f'<g class="h" style="animation-delay:{r * 120}ms">'
        body += mono(f"{r + 1:02d}", pad, top + 15, 11.5, t["accent"], 600, tracking=.6)
        for i, line in enumerate(row["title"]):
            body += outline(line, "text", 19, pad + 30, top + 17 + i * 23, t["ink"])
        body += "</g>"

        x, cy = x_min, top
        for label, icon_name in row["items"]:
            tw = sans_w(label, 13, 500)
            cw = 14 + 16 + 8 + tw + 15
            if x + cw > x_max:
                x = x_min
                cy += chip_h + gap
            body += (
                f'<g class="c" style="animation-delay:{200 + order * 34}ms">'
                f'<rect x="{n(x)}" y="{n(cy)}" width="{n(cw)}" height="{chip_h}" rx="17" fill="{t["raised"]}" stroke="{t["line"]}"/>'
            )
            if icon_name:
                body += icon(icon_name, x + 14, cy + 9, 16, t["accent"])
            else:
                body += (
                    f'<path transform="translate({n(x + 22)} {n(cy + 17)})" d="M0-6.5 6.5 0 0 6.5-6.5 0Z" '
                    f'fill="none" stroke="{t["accent"]}" stroke-width="1.6" stroke-linejoin="round"/>'
                    f'<circle cx="{n(x + 22)}" cy="{n(cy + 17)}" r="1.6" fill="{t["accent"]}"/>'
                )
            body += sans(label, x + 38, cy + 21.6, 13, t["ink"], 500) + "</g>"
            x += cw + gap
            order += 1
        y = max(cy + chip_h, top + 17 + (len(row["title"]) - 1) * 23 + 8) + 22
    h = round(y - 22 + pad)
    css = (
        f".c{{animation:pop .7s {EASE} both}}@keyframes pop{{from{{opacity:0;transform:translateY(12px)}}}}"
        f".h{{animation:in .9s {EASE} both}}@keyframes in{{from{{opacity:0;transform:translateX(-10px)}}}}"
    )
    frame = f'<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="20" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>'
    names = ", ".join(label for row in CFG["stack"] for label, _ in row["items"])
    return svg(W, h, frame + body, css, "", f"Tech stack: {names}")


# ---------------------------------------------------------------- contribution calendar

def calendar(stats, t):
    h = 384
    weeks = stats["weeks"][-53:]
    wx, wy = 13.2, -2.4   # one week to the right
    dx, dy = -7.0, 9.0    # one day towards the viewer
    cell = 0.8
    ox = 64 + 7 * -dx
    oy = 246
    peak = max((d["contributionCount"] for w in weeks for d in w), default=0) or 1
    max_h = 52

    def P(u, v, z=0.0):
        return ox + u * wx + v * dx, oy + u * wy + v * dy - z

    def poly(points, fill):
        d = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in points) + "Z"
        return f'<path d="{d}" fill="{fill}"/>'

    cells = []
    today = None
    for j in range(7):
        for i in range(len(weeks) - 1, -1, -1):
            day = next((d for d in weeks[i] if d["weekday"] == j), None)
            if day is None:
                continue
            count = day["contributionCount"]
            level = LEVELS.get(day["contributionLevel"], 0)
            z = 2.0 if not count else 5 + (max_h - 5) * math.sqrt(count / peak)
            colour = t["heat"][level]
            shade = "#000000" if t is THEMES["dark"] else "#16323f"
            a, b = i, j
            faces = (
                poly([P(a, b, z), P(a, b + cell, z), P(a, b + cell), P(a, b)], mix(colour, shade, .42))
                + poly([P(a, b + cell, z), P(a + cell, b + cell, z), P(a + cell, b + cell), P(a, b + cell)], mix(colour, shade, .24))
                + poly([P(a, b, z), P(a + cell, b, z), P(a + cell, b + cell, z), P(a, b + cell, z)], colour)
            )
            delay = 150 + i * 15 + j * 26
            cells.append(f'<g class="c" style="animation-delay:{delay}ms">{faces}</g>')
            if i == len(weeks) - 1:
                today = (i, j, z)  # the last day seen in the newest week

    # month names along the front edge
    slope = math.degrees(math.atan2(wy, wx))
    labels = ""
    last_month, last_i = None, -10
    for i, week in enumerate(weeks):
        month = week[0]["date"][5:7]
        if month != last_month:
            if last_month is not None and i - last_i >= 3 and i <= len(weeks) - 2:
                x, y = P(i, 8.1)
                name = datetime.date(2000, int(month), 1).strftime("%b").upper()
                labels += (
                    f'<text transform="translate({n(x)} {n(y)}) rotate({slope:.1f})" font-family="{MONO}" '
                    f'font-size="9.5" letter-spacing="1" fill="{t["mute"]}">{name}</text>'
                )
                last_i = i
            last_month = month

    marker = ""
    if today:
        i, j, z = today
        x, y = P(i + cell / 2, j + cell / 2, z)
        marker = (
            f'<g class="m"><line x1="{n(x)}" y1="{n(y - 4)}" x2="{n(x)}" y2="{n(y - 26)}" stroke="{t["accent"]}" stroke-width="1.2"/>'
            f'<circle class="ring" cx="{n(x)}" cy="{n(y - 30)}" r="4" fill="none" stroke="{t["accent"]}" stroke-width="1.4"/>'
            f'<circle cx="{n(x)}" cy="{n(y - 30)}" r="3.2" fill="{t["accent"]}"/>'
            + mono("TODAY", x - 10, y - 27, 9.5, t["soft"], anchor="end", tracking=1)
            + "</g>"
        )

    # heading, top left
    body = (
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="20" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>'
        f'<g class="a">{outline(fmt(stats["total"]), "display", 54, 36, 86, t["ink"])}'
        + sans("contributions in the last year", 38, 111, 13.5, t["soft"])
        + "</g>"
        + "".join(cells) + labels + marker
    )

    # streaks, bottom right
    best = stats["best"]
    facts = [
        (str(stats["current"]), "day streak" if stats["current"] == 1 else "day streak", "CURRENT"),
        (str(stats["longest"]), "days", "LONGEST STREAK"),
        (str(best["contributionCount"]) if best else "0", "in one day", "BEST DAY"),
    ]
    x = W - 36
    blocks = ""
    for k, (value, unit, label) in enumerate(reversed(facts)):
        unit_w = sans_w(unit, 12)
        value_w = measure(value, "display", 30)
        block_w = max(value_w + 6 + unit_w, mono_w(label, 9.5, 1.1))
        x0 = x - block_w
        blocks += (
            f'<g class="a" style="animation-delay:{1.1 + (2 - k) * .12:.2f}s">'
            + outline(value, "display", 30, x0 - 1, h - 52, t["ink"])
            + sans(unit, x0 + value_w + 6, h - 52, 12, t["soft"])
            + mono(label, x0, h - 32, 9.5, t["mute"], tracking=1.1)
            + "</g>"
        )
        x = x0 - 34
        if k < 2:
            blocks += f'<line x1="{n(x + 17)}" y1="{h - 74}" x2="{n(x + 17)}" y2="{h - 30}" stroke="{t["line"]}"/>'
    body += blocks

    # legend, bottom left
    lx, ly = 36, h - 41
    legend = mono("LESS", lx, ly + 9, 9.5, t["mute"], tracking=1)
    sx = lx + mono_w("LESS", 9.5, 1) + 10
    for k, colour in enumerate(t["heat"]):
        legend += f'<rect x="{n(sx + k * 16)}" y="{ly - 1}" width="12" height="12" rx="3" fill="{colour}"/>'
    legend += mono("MORE", sx + 5 * 16 + 6, ly + 9, 9.5, t["mute"], tracking=1)
    body += f'<g class="a" style="animation-delay:1s">{legend}</g>'

    css = (
        f".c{{animation:drop .7s {EASE} both}}@keyframes drop{{from{{opacity:0;transform:translateY(-22px)}}}}"
        f".a{{animation:in .9s {EASE} both}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}"
        f".m{{animation:in .8s {EASE} 1.5s both}}"
        f".ring{{animation:ping 2.2s ease-out infinite;transform-box:fill-box;transform-origin:center}}"
        f"@keyframes ping{{0%{{transform:scale(1);opacity:.9}}75%,100%{{transform:scale(3.4);opacity:0}}}}"
    )
    title = (
        f"{fmt(stats['total'])} contributions in the last year. Current streak {stats['current']} days, "
        f"longest streak {stats['longest']} days."
    )
    return svg(W, h, body, css, "", title)


# ---------------------------------------------------------------- the year, replayed

def replay(stats, t):
    """The contribution grid, relit day by day by a signal that travels through it."""
    dark = t is THEMES["dark"]
    h = 262
    pitch, size = 15, 12
    weeks = stats["weeks"][-53:]
    x0 = (W - (len(weeks) * pitch - (pitch - size))) / 2
    gy = 126
    m0, m1, hold, gone = 0.03, 0.87, 0.95, 0.985   # travel starts, travel ends, lights stay, lights out

    base = ""
    active = []
    for i, week in enumerate(weeks):
        for day in week:
            x, y = x0 + i * pitch, gy + day["weekday"] * pitch
            base += f'<rect x="{n(x)}" y="{n(y)}" width="{size}" height="{size}" rx="3"/>'
            if day["contributionCount"]:
                active.append((day, x, y))

    months = ""
    last_month, last_i = None, -10
    for i, week in enumerate(weeks):
        month = week[0]["date"][5:7]
        if month != last_month:
            if last_month is not None and i - last_i >= 3:
                name = datetime.date(2000, int(month), 1).strftime("%b").upper()
                months += mono(name, x0 + i * pitch, gy - 10, 9.5, t["mute"], tracking=1)
                last_i = i
            last_month = month

    frame = (
        f'<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="20" fill="{t["panel"]}" '
        f'stroke="{t["line"]}" stroke-width="1.5"/>'
    )
    eyebrow = mono("THE YEAR, REPLAYED", 36, 46, 10, t["accent"], 600, tracking=1.4)
    legend = mono("MORE", W - 36, 88, 9.5, t["mute"], anchor="end", tracking=1)
    lx = W - 36 - mono_w("MORE", 9.5, 1) - 8 - 5 * 16
    for k, colour in enumerate(t["heat"]):
        legend += f'<rect x="{n(lx + k * 16)}" y="78" width="12" height="12" rx="3" fill="{colour}"/>'
    legend += mono("LESS", lx - 10, 88, 9.5, t["mute"], anchor="end", tracking=1)

    num_size = 42
    scale = num_size / FACES["display"]["upm"]
    label_x = 36 + measure(fmt(stats["total"]), "display", num_size) + 10
    label = sans("contributions", label_x, 92, 13.5, t["soft"])

    def number(value, inner=""):
        run, _ = glyph_run(fmt(value), "display", num_size)
        uses = "".join(
            f'<use href="#n{"c" if ch == "," else ch}" x="{n(gx / scale)}"/>' for ch, gx, d in run
        )
        return uses if not inner else inner + uses

    digit_defs = "".join(
        f'<path id="n{"c" if ch == "," else ch}" d="{FACES["display"]["glyphs"][ch]["d"]}"/>'
        for ch in "0123456789,"
    )

    title = f"{fmt(stats['total'])} contributions in the last year, replayed day by day."

    if len(active) < 2:  # nothing to travel through yet: a plain grid
        lit = "".join(
            f'<rect x="{n(x)}" y="{n(y)}" width="{size}" height="{size}" rx="3" '
            f'fill="{t["heat"][LEVELS.get(d["contributionLevel"], 1)]}"/>' for d, x, y in active
        )
        body = (
            frame + eyebrow + legend + months + f'<g fill="{t["heat"][0]}">{base}</g>' + lit
            + f'<g transform="translate(35 92) scale({scale:.5f})" fill="{t["ink"]}">{number(stats["total"])}</g>' + label
        )
        return svg(W, h, body, "", digit_defs, title)

    # the route: every active day, in date order
    pts = [(x + size / 2, y + size / 2) for _, x, y in active]
    dist = [0.0]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dist.append(dist[-1] + math.hypot(bx - ax, by - ay))
    total = dist[-1]
    at = [m0 + (m1 - m0) * d / total for d in dist]   # when the signal reaches each day
    dur = min(36.0, max(18.0, total / 150 / (m1 - m0)))
    route = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in pts)

    def anim(attr, values, times, mode=""):
        return (
            f'<animate attributeName="{attr}" dur="{dur:.1f}s" repeatCount="indefinite"{mode} '
            f'values="{";".join(str(v) for v in values)}" keyTimes="{";".join(f"{k:.5f}" for k in times)}"/>'
        )

    discrete = ' calcMode="discrete"'
    lit = rings = ""
    for (day, x, y), a in zip(active, at):
        colour = t["heat"][max(LEVELS.get(day["contributionLevel"], 1), 1)]
        flash = "#ffffff" if dark else t["accent"]
        lit += (
            f'<rect x="{n(x)}" y="{n(y)}" width="{size}" height="{size}" rx="3" fill="{colour}">'
            + anim("opacity", [0, 0, 1, 1, 0, 0], [0, a, a + 0.003, hold, gone, 1])
            + anim("fill", [flash, flash, colour, colour], [0, a, a + 0.035, 1])
            + "</rect>"
        )
        rings += (
            f'<circle cx="{n(x + size / 2)}" cy="{n(y + size / 2)}" r="4" opacity="0">'
            + anim("r", [4, 4, 18, 18], [0, a, a + 0.035, 1])
            + anim("opacity", [0, 0, 0.9, 0, 0], [0, a, a + 0.0005, a + 0.035, 1])
            + "</circle>"
        )

    def trail(length, width, opacity):
        return (
            f'<path d="{route}" fill="none" stroke="{t["accent"]}" stroke-width="{width}" stroke-opacity="{opacity}" '
            f'stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{length} {n(total + length + 20)}" '
            f'stroke-dashoffset="{length + 4}">'
            + anim("stroke-dashoffset", [length + 4, length + 4, n(length - total), n(-total - 8), n(-total - 8)],
                   [0, m0, m1, m1 + 0.03, 1])
            + "</path>"
        )

    head_colour = "#ffffff" if dark else "#284b63"
    head = (
        '<g opacity="0">'
        + anim("opacity", [0, 1, 1, 0, 0], [0, m0, m1, m1 + 0.02, 1])
        + f'<circle r="10" fill="{t["accent"]}" opacity=".22"/><circle r="6" fill="{t["accent"]}" opacity=".3"/>'
        + f'<circle r="3.4" fill="{head_colour}"/>'
        + f'<animateMotion dur="{dur:.1f}s" repeatCount="indefinite" calcMode="linear" path="{route}" '
        + f'keyPoints="0;0;1;1" keyTimes="0;{m0};{m1};1"/>'
        + "</g>"
    )

    # the counter and the date tick over as each day is reached
    counts, dates = "", ""
    running = 0
    states = [(0, None, 0.0)]
    for (day, _, _), a in zip(active, at):
        running += day["contributionCount"]
        states.append((running, day["date"], a))
    states[-1] = (stats["total"], states[-1][1], states[-1][2])
    for k, (value, date, a) in enumerate(states):
        last = k == len(states) - 1
        if k == 0:
            show = anim("opacity", [1, 0], [0, states[1][2]], discrete)
        elif last:
            show = anim("opacity", [0, 1], [0, a], discrete)
        else:
            show = anim("opacity", [0, 1, 0], [0, a, states[k + 1][2]], discrete)
        counts += f'<g opacity="{1 if last else 0}">{number(value, show)}</g>'
        if date:
            stamp = datetime.date.fromisoformat(date).strftime("%a %d %b %Y").upper()
            dates += (
                f'<text x="{W - 36}" y="46" text-anchor="end" textLength="{n(mono_w(stamp, 10, 1.4))}" '
                f'opacity="{1 if last else 0}">{show}{stamp}</text>'
            )

    body = (
        frame + eyebrow + legend + months
        + f'<g fill="{t["heat"][0]}">{base}</g>'
        + f'<path d="{route}" fill="none" stroke="{t["accent"]}" stroke-opacity="{".16" if dark else ".22"}" '
        + 'stroke-width="1" stroke-linejoin="round"/>'
        + lit
        + trail(120, 2, ".4") + trail(46, 2.6, ".95")
        + f'<g fill="none" stroke="{t["accent"]}" stroke-width="1.5">{rings}</g>'
        + head
        + f'<g transform="translate(35 92) scale({scale:.5f})" fill="{t["ink"]}">{counts}</g>' + label
        + f'<g font-family="{MONO}" font-size="10" fill="{t["soft"]}">{dates}</g>'
    )
    return svg(W, h, body, "", digit_defs, title)


# ---------------------------------------------------------------- numbers and languages

def metrics(stats, t):
    h = 232
    pad = 36
    tiles = [
        (fmt(stats["commits"]), "COMMITS", "last 12 months"),
        (fmt(stats["prs"]), "PULL REQUESTS", "last 12 months"),
        (fmt(stats["repos"]), "PUBLIC REPOSITORIES", "all time"),
        (fmt(stats["active_days"]), "ACTIVE DAYS", "last 12 months"),
    ]
    col = (W - pad * 2) / 4
    body = f'<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="20" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>'
    for i, (value, label, note) in enumerate(tiles):
        x = pad + i * col
        if i:
            body += f'<line x1="{n(x - 14)}" y1="40" x2="{n(x - 14)}" y2="104" stroke="{t["line"]}"/>'
        body += (
            f'<g class="a" style="animation-delay:{i * 110}ms">'
            + outline(value, "display", 40, x - 1, 76, t["ink"])
            + mono(label, x, 98, 9.5, t["soft"], 600, tracking=1.1)
            + "</g>"
        )

    # language bar
    by = 152
    bw = W - pad * 2
    body += (
        f'<line x1="{pad}" y1="124" x2="{W - pad}" y2="124" stroke="{t["line"]}"/>'
        f'<g class="a" style="animation-delay:.45s">'
        + mono("LANGUAGES BY CODE SIZE", pad, by - 8, 9.5, t["soft"], 600, tracking=1.1)
        + mono("PUBLIC REPOSITORIES", W - pad, by - 8, 9.5, t["mute"], anchor="end", tracking=1.1)
        + "</g>"
    )
    defs = f'<clipPath id="bar"><rect x="{pad}" y="{by}" width="{bw}" height="12" rx="6"/></clipPath>'
    segs = ""
    x = pad
    gap = 2.5
    for i, (name, share) in enumerate(stats["langs"]):
        sw = share * bw
        last = i == len(stats["langs"]) - 1
        segs += f'<rect x="{n(x)}" y="{by}" width="{n(max(sw - (0 if last else gap), 1))}" height="12" fill="{t["ramp"][i % len(t["ramp"])]}"/>'
        x += sw
    body += (
        f'<g clip-path="url(#bar)">{segs}'
        f'<rect class="cover" x="{pad}" y="{by - 1}" width="{bw}" height="14" fill="{t["panel"]}"/></g>'
    )
    # legend
    lx = pad
    ly = by + 40
    for i, (name, share) in enumerate(stats["langs"]):
        pct = f"{share * 100:.1f}%"
        nw = sans_w(name, 13, 500)
        item_w = 18 + nw + 7 + mono_w(pct, 11)
        body += (
            f'<g class="a" style="animation-delay:{.9 + i * .08:.2f}s">'
            f'<rect x="{n(lx)}" y="{ly - 10}" width="10" height="10" rx="3" fill="{t["ramp"][i % len(t["ramp"])]}"/>'
            + sans(name, lx + 18, ly, 13, t["ink"], 500)
            + mono(pct, lx + 18 + nw + 7, ly, 11, t["mute"])
            + "</g>"
        )
        lx += item_w + 26
    css = (
        f".a{{animation:in .9s {EASE} both}}@keyframes in{{from{{opacity:0;transform:translateY(10px)}}}}"
        f".cover{{transform-box:fill-box;transform-origin:right center;transform:scaleX(0);"
        f"animation:reveal 1.6s {EASE} .5s both}}@keyframes reveal{{from{{transform:scaleX(1)}}}}"
    )
    langs = ", ".join(f"{name} {share * 100:.0f}%" for name, share in stats["langs"])
    title = (
        f"{fmt(stats['commits'])} commits and {fmt(stats['prs'])} pull requests in the last 12 months, "
        f"{fmt(stats['repos'])} public repositories. Languages: {langs}."
    )
    return svg(W, h, body, css, defs, title)


# ---------------------------------------------------------------- contact buttons

SHAPES = {
    "globe": '<circle cx="9" cy="9" r="7.6"/><ellipse cx="9" cy="9" rx="3.3" ry="7.6"/><path d="M1.6 9h14.8"/>',
    "mail": '<rect x="1.6" y="3.4" width="14.8" height="11.2" rx="2.2"/><path d="m2.4 5 6.6 5 6.6-5"/>',
    "doc": '<path d="M4.2 1.6h6.3l3.3 3.4v10.2a1.2 1.2 0 0 1-1.2 1.2H4.2A1.2 1.2 0 0 1 3 15.2V2.8a1.2 1.2 0 0 1 1.200-1.200Z"/><path d="M10.300 1.800v3.400h3.300M6 9.600h6M6 12.600h4.200"/>',
}


def button(link, t, order):
    w, h = 208, 56
    primary = link.get("primary")
    fg = t["on_fill"] if primary else t["ink"]
    ic = t["on_fill"] if primary else t["accent"]
    css = (
        f".ar{{animation:nudge 2.6s ease-in-out infinite;animation-delay:{order * .3:.1f}s}}"
        f"@keyframes nudge{{0%,100%{{transform:translate(0,0)}}50%{{transform:translate(2.5px,-2.5px)}}}}"
        f".sh{{animation:sheen 4.8s ease-in-out infinite}}"
        f"@keyframes sheen{{0%,55%{{transform:translateX(-120px)}}100%{{transform:translateX(300px)}}}}"
    )
    defs = (
        f'<clipPath id="b"><rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="27.250"/></clipPath>'
        f'<linearGradient id="s" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="#fff" stop-opacity=".26"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
    )
    if primary:
        body = f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="27.250" fill="{t["fill"]}"/>'
        body += f'<g clip-path="url(#b)"><rect class="sh" x="0" y="0" width="70" height="{h}" fill="url(#s)" transform="skewX(-20)"/></g>'
    else:
        body = (
            f'<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="27.250" fill="{t["panel"]}" '
            f'stroke="{t["line"]}" stroke-width="1.5"/>'
        )
    if link["icon"] in SHAPES:
        body += (
            f'<g transform="translate(24 19)" fill="none" stroke="{ic}" stroke-width="1.5" '
            f'stroke-linecap="round" stroke-linejoin="round">{SHAPES[link["icon"]]}</g>'
        )
    else:
        body += icon(link["icon"], 24, 19.500, 17, ic)
    body += sans(link["label"], 52, 33.2, 14.5, fg, 600)
    body += (
        f'<g class="ar"><path d="M{w - 34} 33l9-9m-7.5 0h7.5v7.5" fill="none" stroke="{ic}" stroke-width="1.7" '
        f'stroke-linecap="round" stroke-linejoin="round"/></g>'
    )
    return svg(w, h, body, css, defs, link["label"])


# ---------------------------------------------------------------- main

def main():
    stats = summarise(fetch())
    write("hero.svg", hero())
    write("footer.svg", footer())
    for name, t in THEMES.items():
        for i, section in enumerate(CFG["sections"], 1):
            write(f"title-{section['slug']}-{name}.svg", section_title(i, section, t))
        for i, project in enumerate(CFG["projects"], 1):
            write(f"project-{i:02d}-{name}.svg", project_card(i, project, stats, t))
        write(f"stack-{name}.svg", stack(t))
        write(f"replay-{name}.svg", replay(stats, t))
        write(f"calendar-{name}.svg", calendar(stats, t))
        write(f"metrics-{name}.svg", metrics(stats, t))
        for i, link in enumerate(CFG["links"]):
            write(f"button-{link['slug']}-{name}.svg", button(link, t, i))
    files = sorted(OUT.glob("*.svg"))
    print(f"wrote {len(files)} images, {sum(f.stat().st_size for f in files) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
