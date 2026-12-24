"""Rebuild README.md and assets/*.svg from profile.yml.  Usage: python scripts/build.py [--offline]"""
import datetime as dt, json, os, random, sys, urllib.request
from html import escape
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
C = yaml.safe_load((ROOT / "profile.yml").read_text(encoding="utf-8"))
USER = C["username"]
THEMES = {
    "dark":  dict(bg="#0d1117", ink="#e6edf3", mute="#8b949e", acc="#ffb000", line="#30363d"),
    "light": dict(bg="#ffffff", ink="#1f2328", mute="#59636e", acc="#9a6700", line="#d1d9e0"),
}

def api(path):
    head = {"Accept": "application/vnd.github+json", "User-Agent": USER}
    if os.getenv("GITHUB_TOKEN"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request("https://api.github.com" + path, headers=head)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def recent_commits():
    out = []
    if "--offline" in sys.argv:
        return out
    try:
        for repo in api(f"/users/{USER}/repos?sort=pushed&per_page=6"):
            if repo["fork"] or repo["name"].lower() == USER.lower() or not repo["size"]:
                continue
            for c in api(f"/repos/{USER}/{repo['name']}/commits?author={USER}&per_page=4"):
                out.append(dict(hash=c["sha"][:7], date=dt.date.fromisoformat(c["commit"]["author"]["date"][:10]),
                                ref=repo["name"][:18], text=c["commit"]["message"].splitlines()[0]))
    except Exception as e:  # keep the pinned entries if GitHub is unreachable
        print("warning: could not fetch commits:", e)
    return out

def timeline():
    seen = {m["hash"]: m for m in recent_commits()}
    seen.update({m["hash"]: dict(m) for m in C.get("milestones", [])})  # your wording wins
    return sorted(seen.values(), key=lambda m: m["date"], reverse=True)[:5]

def when(d):
    days = (dt.date.today() - d).days
    if days <= 0: return "today"
    if days < 7: return "this week"
    if days < 31: return "this month"
    return d.strftime("%b %Y")

def cut(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"

def text(x, y, s, fill, size=15, extra=""):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" {extra}>{escape(str(s))}</text>'

def svg(h, t, body, label, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 {h}" width="1000" height="{h}" role="img" '
            f'aria-label="{escape(label)}" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">'
            f'<style>{style}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<rect x=".5" y=".5" width="999" height="{h-1}" rx="6" fill="{t["bg"]}" stroke="{t["line"]}"/>{body}</svg>')

GLYPHS = {"S": "01111 10000 10000 01110 00001 00001 11110", "R": "11110 10001 10001 11110 10100 10010 10001"}

def hero(t):
    rnd = random.Random(7)  # fixed seed: identical output on every run
    body = "".join(f'<circle cx="{x}" cy="{y}" r="1" fill="{t["line"]}"/>'
                   for x in range(20, 1000, 24) for y in range(20, 300, 24))
    body += f'<rect x="28" y="56" width="292" height="208" fill="{t["bg"]}"/>'
    initials = "".join(w[0] for w in C["name"].split())[:2].upper()
    for i, ch in enumerate(initials):
        for row, bits in enumerate(GLYPHS.get(ch, GLYPHS["S"]).split()):
            for col, bit in enumerate(bits):
                if bit != "1": continue
                for a in (0, 1):
                    for b in (0, 1):
                        x, y = 48 + i * 140 + col * 24 + a * 11, 76 + row * 24 + b * 11
                        dx, dy = rnd.randint(-90, 90), rnd.randint(-70, 70)
                        body += (f'<circle class="d" cx="{x}" cy="{y}" r="4.4" fill="{t["acc"]}" '
                                 f'style="--x:{dx}px;--y:{dy}px;animation-delay:{rnd.random()*.6:.2f}s"/>')
    body += text(360, 112, C["name"], t["ink"], 44, 'font-weight="700"')
    body += text(360, 146, "@" + USER, t["acc"], 18)
    body += text(360, 188, cut(C["tagline"], 62), t["ink"], 17)
    meta = " | ".join(v for v in (C.get("city"), C.get("org")) if v)
    body += text(360, 216, meta, t["mute"], 15)
    x = 360
    for p in C["pills"]:
        w = len(p) * 8.6 + 24
        body += f'<rect x="{x}" y="238" width="{w}" height="28" rx="14" fill="none" stroke="{t["line"]}"/>'
        body += text(x + w / 2, 257, p, t["ink"], 14, 'text-anchor="middle"')
        x += w + 10
    style = (".d{animation:in 1.8s cubic-bezier(.2,.8,.2,1) both}"
             f"@keyframes in{{from{{transform:translate(var(--x),var(--y));fill:{t['mute']}}}}}")
    return svg(320, t, body, f"{C['name']}. {C['tagline']}", style)

def gitlog(t, items):
    h = 70 + 44 * len(items)
    body = text(28, 36, "$ git log --graph --oneline", t["mute"])
    if len(items) > 1:
        body += f'<path d="M36 70V{70+44*(len(items)-1)}" stroke="{t["line"]}" stroke-width="2"/>'
    for i, m in enumerate(items):
        y = 70 + 44 * i
        ref = f"(HEAD -> {m['ref']})" if i == 0 else f"({m['ref']})"
        body += f'<circle cx="36" cy="{y}" r="6" fill="{t["acc"] if i == 0 else t["bg"]}" stroke="{t["acc"]}" stroke-width="2"/>'
        body += text(58, y + 5, m["hash"], t["acc"]) + text(134, y + 5, cut(ref, 24), t["mute"], 14)
        body += text(352, y + 5, cut(m["text"], 56), t["ink"], 15)
        body += text(972, y + 5, when(m["date"]), t["mute"], 13, 'text-anchor="end"')
    return svg(h, t, body, "Recent work: " + "; ".join(m["text"] for m in items))

def stack(t):
    body, y = "", 24
    for group, tools in C["stack"].items():
        body += text(28, y + 31, group, t["mute"])
        for i, name in enumerate(tools):
            x = 180 + (i % 4) * 200
            yy = y + (i // 4) * 60
            body += f'<rect x="{x}" y="{yy}" width="188" height="50" rx="4" fill="none" stroke="{t["line"]}"/>'
            body += f'<circle cx="{x+18}" cy="{yy+25}" r="3.5" fill="{t["acc"]}"/>'
            body += text(x + 34, yy + 30, name, t["ink"])
        y += 60 * ((len(tools) + 3) // 4)
    return svg(y + 14, t, body, "Stack: " + ", ".join(n for v in C["stack"].values() for n in v))

def pipeline(t):
    steps = C["project"]["steps"]
    body, w = "", (944 - 30 * (len(steps) - 1)) / len(steps)
    for i, s in enumerate(steps):
        x = 28 + i * (w + 30)
        body += f'<rect x="{x:.0f}" y="28" width="{w:.0f}" height="64" rx="4" fill="none" stroke="{t["line"]}"/>'
        body += text(f"{x+w/2:.0f}", 65, s, t["ink"], 14, 'text-anchor="middle"')
        if i:
            body += f'<path class="f" d="M{x-28:.0f} 60h26" stroke="{t["acc"]}" stroke-width="4" stroke-dasharray="4 5"/>'
    return svg(120, t, body, "Pipeline: " + ", then ".join(steps),
               ".f{animation:f 1s linear infinite}@keyframes f{to{stroke-dashoffset:-18}}")

def picture(name, alt):
    return (f'<picture>\n  <source media="(prefers-color-scheme: light)" srcset="assets/{name}-light.svg">\n'
            f'  <img src="assets/{name}-dark.svg" alt="{escape(alt)}" width="100%">\n</picture>')

def readme(items):
    p = C["project"]
    url = f"https://github.com/{USER}/{p['repo']}"
    meta = " | ".join(v for v in (C.get("city"), C.get("org")) if v)
    plain = [f"**{C['name']}** (@{USER}). {C['tagline']}"] + ([meta] if meta else [])
    plain += ["", "**Recent work**", ""] + [f"- `{m['hash']}` {m['text']} ({when(m['date'])})" for m in items]
    plain += ["", "**Stack**", ""] + [f"- {g}: {', '.join(v)}" for g, v in C["stack"].items()]
    return "\n".join([
        picture("hero", f"{C['name']}: {C['tagline']}"), "",
        picture("log", "Git log of recent work, listed as text below"), "",
        f"### [{p['title']}]({url})", "", p["summary"], "",
        picture("pipeline", "Pipeline: " + ", then ".join(p["steps"])), "",
        picture("stack", "Tech stack grid, listed as text below"), "",
        "<details>", "<summary>Read this profile as plain text</summary>", "", *plain, "", "</details>", ""])

def main():
    items = timeline()
    (ROOT / "assets").mkdir(exist_ok=True)
    for mode, t in THEMES.items():
        for name, content in (("hero", hero(t)), ("log", gitlog(t, items)), ("stack", stack(t)), ("pipeline", pipeline(t))):
            (ROOT / "assets" / f"{name}-{mode}.svg").write_text(content, encoding="utf-8")
    (ROOT / "README.md").write_text(readme(items), encoding="utf-8")

if __name__ == "__main__":
    main()
