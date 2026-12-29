#!/usr/bin/env python3
"""Regenerate assets/*.svg and README.md from live GitHub data (stdlib only)."""
import datetime as dt
import json
import os
import random
import sys
import textwrap
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

USER = "vijayraghavan66"
PORTFOLIO = "https://vijayraghavan66.github.io/Portfolio/"
ROOT = Path(__file__).resolve().parent.parent
# Not counted in language stats or activity: this repo, and a repo that carries another project's code.
SKIP = {USER, "MusicAppLossless"}
GH = f"https://github.com/{USER}/"

# ---------------------------------------------------------------- content
# Every claim comes from the repo's README or the portfolio. Edit here to change the page.
MARQUEE_PROOF = [("20,031", "requests in one load test"), ("6.6s", "to get through all of them"),
                 ("0", "double bookings, 0 errors")]

PROJECTS = [
    dict(key="thozha", name="Thozha", repo="ThozhaWebsite", url=GH + "ThozhaWebsite",
         claim=["It asks before it acts."],
         desc="A personal AI assistant: you ask on your phone, your Mac does the work, and anything that matters "
              "waits for your yes. My part is the Android app and the link between the two.",
         tech="Kotlin, Jetpack Compose, Python, WebSockets"),
    dict(key="papertrade", name="PaperTrade", repo="TradingThing", url=GH + "TradingThing",
         claim=["It trades. It never spends."],
         desc="Paper trading for Indian stocks and crypto with virtual money, fees and slippage included. "
              "When market data is missing, the chart shows the gap instead of inventing a price.",
         tech="Python, FastAPI, SQLite, Next.js"),
    dict(key="lastsaved", name="Last Saved 02:14", repo="DetectiveGame", url=f"https://{USER}.github.io/DetectiveGame/",
         claim=["The whole story is a desktop."],
         desc="A detective game inside a missing reporter's laptop: a window manager, a file system with locked "
              "folders and a command prompt that works. Play it in the browser.",
         tech="JavaScript, CSS, SVG, Web Audio"),
    dict(key="cinescore", name="CineScore Studio", repo="AudioEditor", url=GH + "AudioEditor",
         claim=["Scoring to picture, offline."],
         desc="A local-first arrangement editor. No cloud account and no build server.",
         tech="JavaScript, Node.js, FFmpeg"),
]

STACK = [
    ("Languages", "Java, Python, TypeScript, JavaScript, Kotlin"),
    ("Frameworks", "Spring Boot, FastAPI, Next.js, Jetpack Compose, Three.js, Jersey"),
    ("Data", "PostgreSQL, Redis, SQLite, H2, MySQL"),
    ("Tooling", "Maven, Docker, Testcontainers, JUnit 5, Playwright, GitHub Actions, FFmpeg"),
]

THEMES = {
    "dark": dict(bg="#050608", ink="#f1f0ec", ink2="#a0a7b4", dim="#6c7482", rule="#222833", dot="#2b303a",
                 flash="#f1f0ec", blue="#3d8bff"),
    "light": dict(bg="#fbfbfa", ink="#0b0e14", ink2="#454d5c", dim="#6b7382", rule="#dde0e6", dot="#cfd3da",
                  flash="#0b0e14", blue="#0a5cf5"),
}

SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


# ---------------------------------------------------------------- data

def api(url, token, body=None):
    req = urllib.request.Request(url, data=body and json.dumps(body).encode(), headers={
        "Accept": "application/vnd.github+json", "User-Agent": "profile-dashboard",
        **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if body and out.get("errors"):
        raise RuntimeError(out["errors"])  # fail the run; never publish partial numbers
    return out


def gql(token, query, **variables):
    return api("https://api.github.com/graphql", token, {"query": query, "variables": variables})["data"]["user"]


def fetch(token):
    rest = "https://api.github.com"
    today = dt.datetime.now(dt.timezone.utc).date()
    user = api(f"{rest}/users/{USER}", token)
    repos = api(f"{rest}/users/{USER}/repos?per_page=100&type=owner&sort=pushed", token)
    repos = [r for r in repos if not r["private"] and not r["fork"]]

    cal_q = """query($login:String!,$from:DateTime,$to:DateTime){user(login:$login){contributionsCollection(from:$from,to:$to){
      totalCommitContributions contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
    cc = gql(token, cal_q, login=USER)["contributionsCollection"]
    days = [(d["date"], d["contributionCount"]) for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]

    years = {}
    for y in range(int(user["created_at"][:4]), today.year + 1):
        c = gql(token, cal_q, login=USER, **{"from": f"{y}-01-01T00:00:00Z", "to": f"{y}-12-31T23:59:59Z"})
        years[y] = c["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    langs, activity = {}, []
    for r in repos:  # sorted by last push
        if r["name"] in SKIP or not r["size"]:
            continue
        for lang, n in api(r["languages_url"], token).items():
            langs[lang] = langs.get(lang, 0) + n
        if len(activity) < 6:
            c = api(f"{rest}/repos/{r['full_name']}/commits?per_page=1", token)[0]
            activity.append(dict(repo=r["name"], url=c["html_url"], sha=c["sha"][:7],
                                 date=c["commit"]["committer"]["date"][:10],
                                 msg=c["commit"]["message"].splitlines()[0] if c["commit"]["message"] else ""))

    return dict(
        today=today.isoformat(), followers=user["followers"], public_repos=user["public_repos"],
        stars=sum(r["stargazers_count"] for r in repos),
        commits=cc["totalCommitContributions"], contributions=cc["contributionCalendar"]["totalContributions"],
        days=days, years=years, langs=langs,
        activity=sorted(activity, key=lambda a: a["date"], reverse=True),
        repos={r["name"]: dict(pushed=r["pushed_at"][:10], stars=r["stargazers_count"]) for r in repos},
    )


# ---------------------------------------------------------------- drawing

def nice(date):
    return dt.date.fromisoformat(date).strftime("%-d %b %Y") if date else ""


def text(x, y, s, size: float = 14, fill="ink", weight=400, anchor="start", mono=False, extra=""):
    family = f'font-family="{MONO}" ' if mono else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" class="f-{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {family}{extra}>{escape(str(s))}</text>')


def fit(width):
    return f'textLength="{width}" lengthAdjust="spacingAndGlyphs"'


def para(x, y, s, width, size: float = 15, fill="ink2"):
    lines = textwrap.wrap(s, int(width / (size * 0.52)))
    return "".join(text(x, round(y + i * size * 1.55), line, size, fill) for i, line in enumerate(lines)), len(lines)


def rect(x, y, w, h, cls="f-dot", extra=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" class="{cls}" {extra}/>'


def rule(y, w, m):
    return f'<path d="M{m} {y}H{w - m}" class="s-rule"/>'


def svg(t, w, h, body, title):
    classes = "".join(f".f-{k}{{fill:{v}}}.s-{k}{{stroke:{v}}}" for k, v in t.items())
    # The unanimated picture is the finished state, so a still render loses nothing.
    anim = f"""@media (prefers-reduced-motion:no-preference){{
.req{{animation:hit 9s ease-out infinite both}}
.ring{{animation:ring 9s ease-out infinite;transform-box:fill-box;transform-origin:center}}
.blink{{animation:blink 1.6s steps(1) infinite}}
.sweep{{animation:sweep 7s linear infinite}}}}
.ring{{opacity:0}}
@keyframes hit{{0%,6%{{stroke:{t['dim']}}}11%{{stroke:{t['flash']}}}22%,100%{{stroke:{t['dot']}}}}}
@keyframes ring{{0%,10%{{opacity:0;transform:scale(1)}}12%{{opacity:1}}30%{{opacity:0;transform:scale(9)}}100%{{opacity:0}}}}
@keyframes blink{{50%{{opacity:.2}}}}
@keyframes sweep{{from{{transform:translateX(0)}}to{{transform:translateX({w - 100}px)}}}}"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'font-family="{SANS}"><title>{escape(title)}</title><style>{classes}{anim}</style>'
            f'<rect width="{w}" height="{h}" class="f-bg"/>{body}</svg>')


def hero(d, t, mobile):
    """2,000 requests, one seat: one dot per request, no more and no fewer."""
    w, m = (420, 24) if mobile else (880, 40)
    b = [text(m, 46, "VIJAY // SYSTEMS ENGINEER", 17 if mobile else 18, "ink", 700, extra='letter-spacing="2"')]
    b.append(text(m, 70, "Vijay Raghavan. Java backends, Chennai.", 14, "dim"))
    if mobile:
        lines = [("2,000 people", "ink"), ("want seat F7.", "ink"), ("My code sells it", "blue"), ("exactly once.", "blue")]
        for i, (s, c) in enumerate(lines):
            b.append(text(m - 2, 128 + i * 52, s, 46, c, 800, extra='letter-spacing="-1.5"'))
        cols, rows, step, y0 = 40, 50, 9.4, 320
    else:
        b.append(text(m - 2, 150, "2,000 people want seat F7.", 62, "ink", 800, extra=fit(802)))
        b.append(text(m - 2, 220, "My code sells it exactly once.", 62, "blue", 800, extra=fit(802)))
        cols, rows, step, y0 = 80, 25, 10.1, 258
    x0 = m + (w - 2 * m - (cols - 1) * step) / 2
    win = (cols * 13 // 20, rows // 2)
    rnd = random.Random(7)
    waves = [[] for _ in range(12)]
    for r in range(rows):
        for c in range(cols):
            if (c, r) != win:
                waves[rnd.randrange(12)].append(f"M{x0 + c * step:.1f} {y0 + r * step:.1f}h0")
    for i, wave in enumerate(waves):
        b.append(f'<path class="s-dot req" style="animation-delay:{i * .11:.2f}s" d="{"".join(wave)}" '
                 f'stroke-width="5.2" stroke-linecap="round" fill="none"/>')
    wx, wy = round(x0 + win[0] * step, 1), round(y0 + win[1] * step, 1)
    bottom = round(y0 + (rows - 1) * step)
    b.append(f'<circle cx="{wx}" cy="{wy}" r="6" fill="none" stroke-width="2" class="s-blue ring"/>')
    b.append(f'<circle cx="{wx}" cy="{wy}" r="7" class="f-blue"/><path d="M{wx} {wy + 10}V{bottom + 18}" class="s-blue"/>')
    y = bottom + 36
    b.append(text(wx, y, "1 booked   201 Created", 14, "blue", 700, "middle", True, 'xml:space="preserve"'))
    b.append(text(m, y + (26 if mobile else 0), "1,999 refused, 409 Conflict", 14, "ink2", mono=True))
    y += 56 if mobile else 34
    b.append(rule(y, w, m))
    for i, (n, label) in enumerate(MARQUEE_PROOF):
        if mobile:
            yy = y + 56 + i * 62
            b.append(text(m, yy, n, 42, weight=200))
            b.append(text(m + 168, yy - 6, label, 13, "ink2"))
        else:
            x = [40, 322, 560][i]
            b.append(text(x, y + 74, n, 62, weight=200, extra='letter-spacing="-2"'))
            b.append(text(x + 2, y + 100, label, 15, "ink2"))
    y += 56 + 2 * 62 + 40 if mobile else 138
    pushed = d["repos"].get("Ticketbooking-Engine", {}).get("pushed")
    note = ("Marquee: Java 21, Spring Boot, Redis, PostgreSQL. 10,000 simulated users on a laptop VM, 4 CPUs, 6 GB."
            + (f" Last push {nice(pushed)}." if pushed else ""))
    p, n = para(m, y, note, w - 2 * m, 13, "dim")
    b.append(p)
    return svg(t, w, y + n * 20 + 16, "".join(b),
               "Vijay, systems engineer. 2,000 requests for one seat: Marquee sells it exactly once.")


def v_thozha(x, y, w, mobile):
    """A task's timeline, stopped at the approval."""
    steps = [("You ask", "done"), ("It plans", "done"), ("You approve", "wait"), ("Mac does it", "todo"), ("You see what it did", "todo")]
    g = []
    if mobile:
        for i, (label, state) in enumerate(steps):
            yy = y + i * 34
            if i:
                g.append(f'<path d="M{x + 7} {yy - 26}V{yy - 8}" class="s-{"blue" if state != "todo" else "rule"}" stroke-width="2"/>')
            g.append(f'<circle cx="{x + 7}" cy="{yy}" r="6" class="{"f-blue blink" if state == "wait" else "f-blue" if state == "done" else "f-dot"}"/>')
            g.append(text(x + 24, yy + 5, label, 14, "blue" if state == "wait" else "ink" if state == "done" else "dim",
                          700 if state == "wait" else 400))
        return "".join(g), 4 * 34 + 10
    gap = (w - 120) / 4
    for i, (label, state) in enumerate(steps):
        cx = x + 7 + i * gap
        if i:
            g.append(f'<path d="M{cx - gap + 12:.0f} {y}H{cx - 12:.0f}" class="s-{"blue" if state != "todo" else "rule"}" stroke-width="2"/>')
        g.append(f'<circle cx="{cx:.0f}" cy="{y}" r="7" class="{"f-blue blink" if state == "wait" else "f-blue" if state == "done" else "f-dot"}"/>')
        g.append(text(round(cx - 7), y + 32, label, 14, "blue" if state == "wait" else "ink" if state == "done" else "dim",
                      700 if state == "wait" else 400))
    return "".join(g), 40


def v_papertrade(x, y, w, mobile):
    """An illustrative candle series with a hole in it: no prices, no invented data."""
    n = 22 if mobile else 46
    step = w / n
    g, level, rnd = [], 54.0, random.Random(3)
    hole = range(int(n * .55), int(n * .55) + (3 if mobile else 5))
    for i in range(n):
        move = rnd.uniform(-12, 14)
        level = min(80, max(20, level + move))
        cx = x + i * step + step / 2
        if i in hole:
            continue
        top, h = y + 100 - level - max(move, 0), abs(move) + 5
        g.append(f'<path d="M{cx:.1f} {top - 7:.1f}V{top + h + 7:.1f}" class="s-{"blue" if move >= 0 else "dim"}"/>')
        g.append(rect(cx - step * .32, top, step * .64, h, "f-blue" if move >= 0 else "f-dim"))
    a, z = x + hole[0] * step, x + (hole[-1] + 1) * step
    g.append(f'<path d="M{a:.0f} {y}V{y + 100}M{z:.0f} {y}V{y + 100}" class="s-rule" stroke-dasharray="3 4"/>')
    g.append(text(round((a + z) / 2), y + 58, "no data", 12, "ink2", anchor="middle", mono=True))
    g.append(text(x, y + 122, "Illustration, not market data", 11, "dim"))
    return "".join(g), 126


def v_lastsaved(x, y, w, mobile):
    """The game's prompt: what a player types."""
    lines = [("C:\\Users\\mara> dir", "ink2"), ("Pier9_Sources    <locked>", "ink2"), ("Last saved  02:14", "blue")]
    h = 108
    g = [rect(x, y, w, h, "f-bg", 'rx="4"'), f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="none" class="s-rule"/>']
    for i, (s, c) in enumerate(lines):
        g.append(text(x + 18, y + 32 + i * 26, s, 14, c, mono=True, extra='xml:space="preserve"'))
    g.append(rect(x + 18 + len(lines[-1][0]) * 8.5 + 8, y + 72, 9, 15, "f-blue blink"))
    if not mobile:
        for i, (n, label) in enumerate([("16", "clues"), ("3", "endings")]):
            g.append(text(x + w - 190 + i * 100, y + 62, n, 44, weight=200))
            g.append(text(x + w - 188 + i * 100, y + 86, label, 13, "ink2"))
    return "".join(g), h


def v_cinescore(x, y, w, mobile):
    """Picture on top, cues underneath, one playhead."""
    g = [rect(x + i * w / 12, y, w / 12 - 3, 26, "f-dot") for i in range(12)]
    for row, clips in enumerate([[(0, .3), (.34, .28), (.7, .3)], [(.12, .5), (.66, .2)], [(.34, .66)]]):
        for a, length in clips:
            g.append(rect(x + a * w, y + 36 + row * 22, length * w - 3, 14, "f-blue" if row == 0 else "f-dim"))
    g.append(f'<g class="sweep"><path d="M{x + 1} {y - 6}V{y + 102}" class="s-ink" stroke-width="2"/></g>')
    return "".join(g), 104


def card(p, d, t, mobile):
    w, m = (420, 24) if mobile else (880, 40)
    b = [rule(0.5, w, m), text(m, 48, p["name"], 16, "blue", 700)]
    size = 30 if mobile else 46
    claim = textwrap.wrap(p["claim"][0], int((w - 2 * m) / (size * .5)))
    for i, line in enumerate(claim):
        b.append(text(m - 1, 48 + (i + 1) * (size + 6), line, size, weight=800, extra='letter-spacing="-1"'))
    y = 48 + len(claim) * (size + 6) + 34
    desc, n = para(m, y, p["desc"], w - 2 * m if mobile else 620, 15)
    b.append(desc)
    y += n * 23 + 18
    visual, vh = globals()[f"v_{p['key']}"](m, y, w - 2 * m, mobile)
    b.append(visual)
    y += vh + 34
    info = d["repos"].get(p["repo"], {})
    foot = f"Last push {nice(info['pushed'])}" if info.get("pushed") else ""
    if info.get("stars"):
        foot += f", {info['stars']} stars"
    b.append(text(m, y, p["tech"], 13, "ink"))
    if mobile:
        y += 22
        b.append(text(m, y, foot, 12, "dim"))
    else:
        b.append(text(w - m, y, foot, 12, "dim", anchor="end"))
    return svg(t, w, y + 28, "".join(b), f"{p['name']}. {p['claim'][0]} {p['desc']}")


def stack(d, t, mobile):
    w, m = (420, 24) if mobile else (880, 40)
    b, y = [rule(0.5, w, m), text(m, 48, "What I build with", 16, "blue", 700)], 92
    for group, items in STACK:
        b.append(text(m, y, group, 13, "dim"))
        if mobile:
            p, n = para(m, y + 26, items, w - 2 * m, 17, "ink")
            y += 26 + n * 27 + 14
        else:
            p, n = para(190, y, items, 660, 20, "ink")
            y += n * 31 + 16
        b.append(p)
    return svg(t, w, y, "".join(b), "Technology: " + ". ".join(f"{g}: {i}" for g, i in STACK))


def weekly(days):
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    return [(wk[0][0], sum(n for _, n in wk)) for wk in weeks]


def telemetry(d, t, mobile):
    w, m = (420, 24) if mobile else (880, 40)
    stats = [(d["contributions"], "contributions"), (d["commits"], "commits"), (d["public_repos"], "public repos"),
             (d["stars"], "stars"), (d["followers"], "followers")]
    b = [rule(0.5, w, m), text(m, 48, "GitHub, last 12 months", 16, "blue", 700)]
    cols = 3 if mobile else 5
    for i, (v, label) in enumerate(stats):
        x, y = m + (i % cols) * (w - 2 * m) / cols, 108 + (i // cols) * 76
        b.append(text(round(x), y, v, 44, weight=200))
        b.append(text(round(x + 2), y + 22, label, 13, "ink2"))
    y = 108 + (len(stats) - 1) // cols * 76 + 50

    days = d["days"][-26 * 7:] if mobile else d["days"]
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    cell = (w - 2 * m) / len(weeks)
    top = max((n for _, n in days), default=0) or 1
    for i, week in enumerate(weeks):
        for date, n in week:
            row = dt.date.fromisoformat(date).isoweekday() % 7
            attrs = f'class="f-blue" opacity="{.35 + .65 * min(1, n / top):.2f}"' if n else 'class="f-dot" opacity=".5"'
            b.append(f'<rect x="{m + i * cell:.1f}" y="{y + row * cell:.1f}" width="{cell - 3:.1f}" height="{cell - 3:.1f}" rx="2" {attrs}/>')
    y += 7 * cell + 34

    total = sum(d["langs"].values()) or 1
    top5 = sorted(d["langs"].items(), key=lambda kv: -kv[1])[:5]
    b.append(text(m, round(y), "Code in public repositories, by size", 13, "dim"))
    x, shades = float(m), [1, .72, .5, .33, .2]
    for i, (_, n) in enumerate(top5):
        sw = (w - 2 * m) * n / total
        b.append(rect(x, y + 12, max(0, sw - 2), 10, "f-blue", f'opacity="{shades[i]}"'))
        x += sw
    per = 2 if mobile else 5
    for i, (name, n) in enumerate(top5):
        lx, ly = m + (i % per) * (w - 2 * m) / per, y + 48 + (i // per) * 22
        b.append(rect(lx, ly - 9, 9, 9, "f-blue", f'opacity="{shades[i]}"'))
        b.append(text(round(lx + 16), round(ly), f"{name} {100 * n / total:.0f}%", 13, "ink2"))
    h = int(y + 48 + max(0, (len(top5) - 1) // per) * 22 + 26)
    b.append(text(w - m, 48, f"Updated {nice(d['today'])}", 12, "dim", anchor="end"))
    title = (f"{d['contributions']} contributions and {d['commits']} commits in the last 12 months, "
             f"{d['public_repos']} public repositories, {d['stars']} stars, {d['followers']} followers")
    return svg(t, w, h, "".join(b), title)


def site(d, t, mobile):
    w, m = (420, 24) if mobile else (880, 40)
    b = [rule(0.5, w, m)]
    size = 34 if mobile else 56
    b.append(text(m - 1, 84, "Come look inside.", size, weight=800, extra='letter-spacing="-1"'))
    b.append(text(m, 118, "vijayraghavan66.github.io/Portfolio", 14 if mobile else 18, "blue", 700, mono=True))
    return svg(t, w, 152, "".join(b), "Open Vijay's portfolio")


def walk(d, t, mobile):
    """The portfolio button under the headline."""
    w = 420 if mobile else 880
    label = f'<text x="{w / 2}" y="42" font-size="{19 if mobile else 22}" fill="#fff" font-weight="700" text-anchor="middle">Walk through my projects</text>'
    return svg(t, w, 68, rect(0, 0, w, 68, "f-blue") + label, "Walk through my projects in the portfolio")


def picture(name, alt):
    mob = "(max-width: 600px)"
    return (f'<picture><source media="{mob} and (prefers-color-scheme: dark)" srcset="assets/{name}-mobile-dark.svg">'
            f'<source media="{mob}" srcset="assets/{name}-mobile-light.svg">'
            f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{escape(alt, {chr(34): "&quot;"})}" src="assets/{name}-light.svg" width="100%"></picture>')


def readme(d):
    link = lambda url, pic: f'<a href="{url}">{pic}</a>'
    md = lambda s: s.replace("[", "(").replace("]", ")").replace("<", "&lt;").replace("@", "&#64;").replace("|", "/")
    out = [
        "<!-- Generated by scripts/generate.py. Edit the script, not this file. -->",
        link(GH + "Ticketbooking-Engine",
             picture("hero", "Vijay, systems engineer. 2,000 requests for one seat: Marquee sells it exactly once.")), "",
        link(PORTFOLIO, picture("walk", "Walk through my projects in the portfolio")), "",
        *[link(p["url"], picture(p["key"], f"{p['name']}. {p['claim'][0]} {p['desc']}")) for p in PROJECTS], "",
        f"Also: [CurlLite, an API client in Java]({GH}API_HITTER) and "
        f"[a Java MCP server for large codebases]({GH}MCPTrial).", "",
        picture("stack", "Technology: " + ". ".join(f"{g}: {i}" for g, i in STACK)), "",
        picture("telemetry", f"{d['contributions']} contributions, {d['commits']} commits, {d['public_repos']} public "
                             f"repositories, {d['stars']} stars, {d['followers']} followers"), "",
        "#### Latest commits", "",
        *[f"- **[{a['repo']}]({a['url']})** {md(a['msg'])} <sub>{nice(a['date'])}</sub>" for a in d["activity"]], "",
        link(PORTFOLIO, picture("site", "Open the portfolio")), "",
    ]
    return "\n".join(out)


def render(d, root=ROOT):
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    panels = dict(hero=hero, walk=walk, stack=stack, telemetry=telemetry, site=site)
    for p in PROJECTS:
        panels[p["key"]] = lambda d, t, m, p=p: card(p, d, t, m)
    for name, fn in panels.items():
        for theme, t in THEMES.items():
            for mobile in (False, True):
                (assets / f"{name}{'-mobile' if mobile else ''}-{theme}.svg").write_text(fn(d, t, mobile), "utf-8")
    (root / "README.md").write_text(readme(d), "utf-8")


if __name__ == "__main__":
    data = fetch(os.environ.get("GITHUB_TOKEN"))
    render(data)
    print(json.dumps({k: data[k] for k in ("contributions", "commits", "public_repos", "stars", "followers", "years")}),
          file=sys.stderr)
