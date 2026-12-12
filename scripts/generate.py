#!/usr/bin/env python3
"""Generate the self-hosted, animated SVG cards for the VeeeTech profile.

Run by .github/workflows/profile.yml. Pulls public data from the GitHub
GraphQL API (GITHUB_TOKEN) and writes SVGs into ./dist, which the workflow
publishes to the `output` branch. `--mock` renders with sample data.
"""
import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("PROFILE_USER", "VeeeTech")
PINNED = ["Predictive-Lexical-Analysis-Buffering", "Code-Quality"]
OUT = "dist"

BG = "#0d1117"
PANEL = "#0b1020"
CYAN = "#00f5d4"
PURPLE = "#9b5de5"
PINK = "#f15bb5"
TEXT = "#c9d1d9"
MUTED = "#8b949e"
FONT = "'JetBrains Mono','Fira Code',Consolas,'Courier New',monospace"

QUERY = """
query($login: String!) {
  user(login: $login) {
    login name createdAt
    followers { totalCount }
    following { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: OWNER, first: 100, privacy: PUBLIC) {
      totalCount
      nodes {
        name isFork stargazerCount forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions
      totalIssueContributions totalPullRequestReviewContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

REPO_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    name description stargazerCount forkCount pushedAt isFork
    primaryLanguage { name color }
  }
}
"""


def gql(query, variables):
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]


def mock_data():
    import random
    random.seed(7)
    start = dt.date.today() - dt.timedelta(days=370)
    weeks, d = [], start
    for _ in range(53):
        days = []
        for _ in range(7):
            days.append({"date": d.isoformat(), "contributionCount": random.choice([0, 0, 1, 2, 3, 5, 8, 0, 4])})
            d += dt.timedelta(days=1)
        weeks.append({"contributionDays": days})
    langs = [("Python", "#3572A5", 50000), ("C++", "#f34b7d", 30000), ("JavaScript", "#f1e05a", 15000),
             ("TypeScript", "#3178c6", 9000), ("Shell", "#89e051", 3000)]
    user = {
        "login": USER, "name": USER, "createdAt": "2023-05-01T00:00:00Z",
        "followers": {"totalCount": 12}, "following": {"totalCount": 8},
        "pullRequests": {"totalCount": 9}, "issues": {"totalCount": 4},
        "repositories": {"totalCount": 2, "nodes": [
            {"name": "x", "isFork": False, "stargazerCount": 3, "forkCount": 1,
             "languages": {"edges": [{"size": s, "node": {"name": n, "color": c}} for n, c, s in langs]}}]},
        "contributionsCollection": {
            "totalCommitContributions": 214, "totalPullRequestContributions": 9,
            "totalIssueContributions": 4, "totalPullRequestReviewContributions": 2,
            "restrictedContributionsCount": 0,
            "contributionCalendar": {"totalContributions": 482, "weeks": weeks}},
    }
    repos = [
        {"name": PINNED[0], "description": "Predictive lexical analysis with smart look-ahead buffering for faster tokenisation.",
         "stargazerCount": 2, "forkCount": 0, "pushedAt": "2026-10-31T16:18:07Z", "isFork": False,
         "primaryLanguage": {"name": "C++", "color": "#f34b7d"}},
        {"name": PINNED[1], "description": None, "stargazerCount": 0, "forkCount": 0,
         "pushedAt": "2026-04-12T09:38:51Z", "isFork": True, "primaryLanguage": None},
    ]
    return user, repos


def fmt(n):
    return f"{n/1000:.1f}k" if n >= 1000 else str(n)


def streaks(user):
    days = [d for w in user["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    today = dt.date.today().isoformat()
    days = [d for d in days if d["date"] <= today]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    current = 0
    rev = list(reversed(days))
    if rev and rev[0]["contributionCount"] == 0:  # today not yet counted: don't break the streak
        rev = rev[1:]
    for d in rev:
        if d["contributionCount"] > 0:
            current += 1
        else:
            break
    return current, longest


def languages(user):
    totals = {}
    for r in user["repositories"]["nodes"]:
        if r["isFork"]:
            continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            totals.setdefault(n, [0, e["node"]["color"] or MUTED])
            totals[n][0] += e["size"]
    s = sum(v[0] for v in totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: -kv[1][0])[:6]
    return [(n, c, v / s * 100) for n, (v, c) in top]


def svg_open(w, h, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="{FONT}">{extra}')


def defs_common():
    return f"""<defs>
  <linearGradient id="neon" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{CYAN}"/><stop offset=".55" stop-color="{PURPLE}"/><stop offset="1" stop-color="{PINK}"/>
  </linearGradient>
  <linearGradient id="vbar" x1="0" y1="1" x2="0" y2="0">
    <stop offset="0" stop-color="{PURPLE}"/><stop offset="1" stop-color="{CYAN}"/>
  </linearGradient>
  <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
    <path d="M24 0H0V24" fill="none" stroke="{CYAN}" stroke-opacity=".05"/>
  </pattern>
  <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
    <feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>"""


def frame(w, h, title):
    """Terminal window chrome with an animated neon border."""
    return f"""
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="{BG}"/>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="url(#grid)"/>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="none" stroke="url(#neon)" stroke-width="1.5"
      stroke-dasharray="80 18" opacity=".9">
  <animate attributeName="stroke-dashoffset" from="0" to="-196" dur="6s" repeatCount="indefinite"/>
</rect>
<rect x="1" y="1" width="{w-2}" height="34" rx="12" fill="{PANEL}"/>
<rect x="1" y="24" width="{w-2}" height="11" fill="{PANEL}"/>
<line x1="1" y1="35" x2="{w-1}" y2="35" stroke="{CYAN}" stroke-opacity=".25"/>
<circle cx="22" cy="18" r="5.5" fill="#ff5f56"/><circle cx="40" cy="18" r="5.5" fill="#ffbd2e"/><circle cx="58" cy="18" r="5.5" fill="#27c93f"/>
<text x="{w/2}" y="22" text-anchor="middle" font-size="12" fill="{MUTED}">{escape(title)}</text>
<rect x="1" y="36" width="{w-2}" height="2" fill="{CYAN}" opacity=".07">
  <animate attributeName="y" values="36;{h-4};36" dur="7s" repeatCount="indefinite"/>
</rect>"""


def fade(i, step=0.09, start=0.3):
    return (f'<animate attributeName="opacity" from="0" to="1" begin="{start + i*step:.2f}s" '
            f'dur=".25s" fill="freeze"/>')


def neofetch(user):
    W, H = 900, 400
    cc = user["contributionsCollection"]
    cur, longest = streaks(user)
    stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"] if not r["isFork"])
    forks = sum(r["forkCount"] for r in user["repositories"]["nodes"] if not r["isFork"])
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00")).date()
    age = dt.date.today() - created
    uptime = f"{age.days // 365}y {(age.days % 365) // 30}m {(age.days % 365) % 30}d"
    commits = cc["totalCommitContributions"] + cc["restrictedContributionsCount"]

    rows = [
        ("OS", "GitHub // Linux x86_64"),
        ("Host", f"github.com/{user['login']}"),
        ("Uptime", uptime),
        ("Shell", "zsh + vim + coffee"),
        ("Repos", f"{user['repositories']['totalCount']} public  |  Stars {fmt(stars)}  |  Forks {fmt(forks)}"),
        ("Commits", f"{fmt(commits)} (last 12 months)"),
        ("PRs / Issues", f"{fmt(user['pullRequests']['totalCount'])} PRs  |  {fmt(user['issues']['totalCount'])} issues  |  {fmt(cc['totalPullRequestReviewContributions'])} reviews"),
        ("Contributions", f"{fmt(cc['contributionCalendar']['totalContributions'])} this year"),
        ("Streak", f"{cur} days current  |  {longest} days best"),
        ("Network", f"{fmt(user['followers']['totalCount'])} followers  |  {fmt(user['following']['totalCount'])} following"),
    ]

    logo = [
        r" __      __ _______ ",
        r" \ \    / /|__   __|",
        r"  \ \  / /    | |   ",
        r"   \ \/ /     | |   ",
        r"    \  /      | |   ",
        r"     \/       |_|   ",
    ]

    p = [svg_open(W, H), defs_common(), frame(W, H, f"{user['login'].lower()}@github: ~/neofetch")]
    p.append(f'<text x="28" y="66" font-size="14" fill="{CYAN}">❯ <tspan fill="{TEXT}">neofetch --user {escape(user["login"])}</tspan>'
             f'<tspan fill="{CYAN}">▌<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite"/></tspan></text>')
    # logo
    p.append(f'<g font-size="15" fill="url(#neon)" filter="url(#glow)" font-weight="700">')
    for i, line in enumerate(logo):
        p.append(f'<text x="34" y="{112 + i*20}" xml:space="preserve" opacity="0">{escape(line)}{fade(i, .06, .1)}</text>')
    p.append("</g>")
    p.append(f'<text x="34" y="252" font-size="11" fill="{MUTED}" opacity="0">// engineering the future{fade(6, .06, .1)}</text>')
    # color palette blocks (neofetch style)
    for i, c in enumerate([CYAN, PURPLE, PINK, "#fee440", "#00bbf9", "#27c93f", "#ff5f56", TEXT]):
        p.append(f'<rect x="{34 + i*24}" y="268" width="20" height="12" rx="2" fill="{c}" opacity="0">{fade(i, .05, .5)}</rect>')

    x0 = 290
    p.append(f'<text x="{x0}" y="100" font-size="16" font-weight="700" fill="{CYAN}" opacity="0">'
             f'{escape(user["login"].lower())}<tspan fill="{MUTED}">@</tspan>github{fade(0)}</text>')
    p.append(f'<line x1="{x0}" y1="110" x2="{x0+250}" y2="110" stroke="{CYAN}" stroke-opacity=".4" opacity="0">{fade(0)}</line>')
    for i, (k, v) in enumerate(rows):
        y = 134 + i * 21
        p.append(f'<text x="{x0}" y="{y}" font-size="13.5" opacity="0"><tspan fill="{CYAN}" font-weight="700">{escape(k)}</tspan>'
                 f'<tspan fill="{MUTED}">: </tspan><tspan fill="{TEXT}">{escape(v)}</tspan>{fade(i+1)}</text>')

    # language bar
    langs = languages(user)
    by = 352
    p.append(f'<text x="28" y="{by-14}" font-size="12" fill="{MUTED}" opacity="0">LANGUAGES // by bytes across public repos{fade(12)}</text>')
    p.append(f'<clipPath id="lc"><rect x="28" y="{by}" width="{W-56}" height="9" rx="4.5"/></clipPath><g clip-path="url(#lc)">'
             f'<rect x="28" y="{by}" width="{W-56}" height="9" fill="#161b22"/>')
    x = 28.0
    for n, c, pct in langs:
        w = (W - 56) * pct / 100
        p.append(f'<rect x="{x:.1f}" y="{by}" width="0" height="9" fill="{c}">'
                 f'<animate attributeName="width" from="0" to="{w:.1f}" begin="1.4s" dur=".8s" fill="freeze"/></rect>')
        x += w
    p.append("</g>")
    lx = 28
    for i, (n, c, pct) in enumerate(langs):
        label = f"{n} {pct:.1f}%"
        p.append(f'<g opacity="0">{fade(i, .1, 1.8)}<circle cx="{lx+5}" cy="{by+26}" r="4.5" fill="{c}"/>'
                 f'<text x="{lx+14}" y="{by+30}" font-size="11.5" fill="{TEXT}">{escape(label)}</text></g>')
        lx += 22 + len(label) * 7.2
    if not langs:
        p.append(f'<text x="28" y="{by+30}" font-size="11.5" fill="{MUTED}">no language data yet</text>')
    p.append("</svg>")
    return "\n".join(p)


def activity(user):
    W, H = 900, 260
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-52:]
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    peak = max(totals) or 1
    cur, longest = streaks(user)
    p = [svg_open(W, H), defs_common(), frame(W, H, "activity-monitor — last 52 weeks")]
    stats = [("TOTAL", fmt(cal["totalContributions"])), ("PEAK WEEK", fmt(max(totals) if totals else 0)),
             ("CURRENT STREAK", f"{cur}d"), ("LONGEST STREAK", f"{longest}d")]
    for i, (k, v) in enumerate(stats):
        x = 28 + i * 215
        p.append(f'<g opacity="0">{fade(i, .1, .2)}<text x="{x}" y="66" font-size="10.5" fill="{MUTED}" letter-spacing="1.5">{k}</text>'
                 f'<text x="{x}" y="92" font-size="22" font-weight="700" fill="{CYAN}" filter="url(#glow)">{v}</text></g>')
    base, top = 222, 112
    span = base - top
    for g in range(4):
        y = top + span * g / 3
        p.append(f'<line x1="28" y1="{y:.1f}" x2="{W-28}" y2="{y:.1f}" stroke="{CYAN}" stroke-opacity=".08" stroke-dasharray="3 5"/>')
    n = len(weeks) or 1
    slot = (W - 56) / n
    bw = slot * 0.7
    for i, t in enumerate(totals):
        h = max(2, span * t / peak)
        x = 28 + i * slot + (slot - bw) / 2
        p.append(f'<rect x="{x:.1f}" y="{base}" width="{bw:.1f}" height="0" rx="1.5" fill="url(#vbar)">'
                 f'<title>{escape(weeks[i]["contributionDays"][0]["date"])}: {t}</title>'
                 f'<animate attributeName="height" from="0" to="{h:.1f}" begin="{.4 + i*.02:.2f}s" dur=".5s" fill="freeze"/>'
                 f'<animate attributeName="y" from="{base}" to="{base-h:.1f}" begin="{.4 + i*.02:.2f}s" dur=".5s" fill="freeze"/></rect>')
    last = None
    for i, w in enumerate(weeks):
        m = w["contributionDays"][0]["date"][:7]
        if m != last and i < n - 2:
            label = dt.date.fromisoformat(m + "-01").strftime("%b")
            p.append(f'<text x="{28 + i*slot:.1f}" y="{base+18}" font-size="10.5" fill="{MUTED}">{label}</text>')
            last = m
    p.append("</svg>")
    return "\n".join(p)


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        lines[1] = lines[1][: width - 1] + "…"
    return lines


def repo_card(repo):
    W, H = 440, 160
    p = [svg_open(W, H), defs_common(), frame(W, H, "~/repos --inspect")]
    name = repo["name"] if len(repo["name"]) <= 34 else repo["name"][:33] + "…"
    p.append(f'<text x="22" y="66" font-size="15" font-weight="700" fill="{CYAN}" filter="url(#glow)">⌬ {escape(name)}</text>')
    tag = "FORK" if repo["isFork"] else "PUBLIC"
    p.append(f'<rect x="{W-82}" y="53" width="60" height="18" rx="9" fill="none" stroke="{PURPLE}"/>'
             f'<text x="{W-52}" y="66" text-anchor="middle" font-size="10" fill="{PURPLE}">{tag}</text>')
    desc = repo["description"] or "// no description — the code speaks for itself."
    for i, line in enumerate(wrap(desc, 52)):
        p.append(f'<text x="22" y="{92 + i*18}" font-size="12" fill="{TEXT}" opacity="0">{escape(line)}{fade(i, .15, .2)}</text>')
    lang = repo["primaryLanguage"] or {"name": "n/a", "color": MUTED}
    pushed = dt.datetime.fromisoformat(repo["pushedAt"].replace("Z", "+00:00")).date()
    ago = (dt.date.today() - pushed).days
    p.append(f'<circle cx="27" cy="139" r="5" fill="{lang["color"] or MUTED}"/>'
             f'<text x="38" y="143" font-size="11.5" fill="{TEXT}">{escape(lang["name"])}</text>'
             f'<text x="170" y="143" font-size="11.5" fill="{TEXT}">★ {fmt(repo["stargazerCount"])}   ⑂ {fmt(repo["forkCount"])}</text>'
             f'<text x="{W-22}" y="143" text-anchor="end" font-size="11" fill="{MUTED}">updated {ago}d ago</text>')
    p.append("</svg>")
    return "\n".join(p)


def main():
    os.makedirs(OUT, exist_ok=True)
    if "--mock" in sys.argv:
        user, repos = mock_data()
    else:
        user = gql(QUERY, {"login": USER})["user"]
        repos = []
        for name in PINNED:
            r = gql(REPO_QUERY, {"owner": USER, "name": name})["repository"]
            if r:
                repos.append(r)
    files = {"neofetch.svg": neofetch(user), "activity.svg": activity(user)}
    for r in repos:
        files[f"repo-{r['name']}.svg"] = repo_card(r)
    for fn, s in files.items():
        with open(os.path.join(OUT, fn), "w", encoding="utf-8") as f:
            f.write(s)
        print("wrote", fn)


if __name__ == "__main__":
    main()
