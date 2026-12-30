"""Generate layered, high-detail TokyoNight GitHub analytics SVGs for Asuna647."""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Asuna647")
DISPLAY_NAME = os.environ.get("DISPLAY_NAME", "Sarthak Rai")
EMAIL = os.environ.get("PROFILE_EMAIL", "sarthakrai647@gmail.com")
UTC_OFFSET_HOURS = float(os.environ.get("UTC_OFFSET", "5.5"))
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()

OUT_DIR = Path(os.environ.get("OUT_DIR", ".github/assets/analytics"))

# TokyoNight Palette
BG_TOP = "#1c1e2e"
BG_BOT = "#12131c"
BORDER = "#2f3549"
BORDER_GLOW = "#3b4261"
GRID = "#292e42"
TITLE = "#70a5fd"
TEXT = "#c0caf5"
MUTED = "#787c99"
TEAL = "#38bdae"
PURPLE = "#bf91f3"
BLUE = "#70a5fd"
AMBER = "#e0af68"
PINK = "#f7768e"
CYAN = "#7dcfff"

LANG_COLORS = {
    "Python": "#4b8bbe",
    "Java": "#e0af68",
    "JavaScript": "#f7df1e",
    "TypeScript": "#3178c6",
    "HTML": "#f7768e",
    "CSS": "#a78bfa",
    "C": "#7aa2f7",
    "C++": "#f34b7d",
    "Rust": "#dea584",
    "Shell": "#38bdae",
    "Dockerfile": "#2496ed",
}
FALLBACK_COLORS = [BLUE, PURPLE, TEAL, AMBER, PINK, CYAN]


def api_get(url: str) -> object:
    headers = {
        "User-Agent": "asuna647-profile-analytics",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def text_get(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "asuna647-profile-analytics"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def fetch_github_data() -> dict:
    user = api_get(f"https://api.github.com/users/{USERNAME}")
    repos = api_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&sort=updated")
    if not isinstance(repos, list):
        repos = []

    public_repos = [r for r in repos if not r.get("fork")]
    all_repos = repos
    total_stars = sum(int(r.get("stargazers_count", 0)) for r in all_repos)

    repos_by_lang: dict[str, int] = {}
    for r in all_repos:
        lang = r.get("language")
        if lang:
            repos_by_lang[lang] = repos_by_lang.get(lang, 0) + 1

    # Hourly commits (IST) + commits per language
    tz = dt.timezone(dt.timedelta(hours=UTC_OFFSET_HOURS))
    hours = [0] * 24
    commits_by_lang: dict[str, int] = {}
    total_commits = 0
    seen_shas: set[str] = set()
    user_lower = USERNAME.lower()

    for r in all_repos:
        rname = r.get("name")
        if not rname:
            continue
        rlang = r.get("language")
        try:
            commits = api_get(f"https://api.github.com/repos/{USERNAME}/{rname}/commits?per_page=100")
            if not isinstance(commits, list):
                continue
        except urllib.error.HTTPError:
            continue

        repo_commit_count = 0
        for c in commits:
            sha = c.get("sha")
            if not sha or sha in seen_shas:
                continue
            author = c.get("author") or {}
            author_login = (author.get("login") or "").lower()
            commit_obj = c.get("commit") or {}
            ca = commit_obj.get("author") or {}
            ca_email = (ca.get("email") or "").lower()
            ca_name = (ca.get("name") or "").lower()
            # Keep user's own commits (exclude bot commits)
            if "bot" in author_login or "[bot]" in ca_name:
                continue
            if author_login and author_login != user_lower:
                continue
            if not author_login and EMAIL.lower() not in ca_email and "sarthak" not in ca_name and user_lower not in ca_name:
                continue

            seen_shas.add(sha)
            total_commits += 1
            repo_commit_count += 1
            date_str = ca.get("date")
            if date_str:
                parsed = dt.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                local_dt = parsed.astimezone(tz)
                hours[local_dt.hour] += 1

        if rlang and repo_commit_count > 0:
            commits_by_lang[rlang] = commits_by_lang.get(rlang, 0) + repo_commit_count

    # PRs and Issues count
    total_prs = 0
    total_issues = 0
    try:
        prs = api_get(f"https://api.github.com/search/issues?q=author:{USERNAME}+type:pr")
        total_prs = int(prs.get("total_count", 0))
    except Exception:
        pass
    try:
        iss = api_get(f"https://api.github.com/search/issues?q=author:{USERNAME}+type:issue")
        total_issues = int(iss.get("total_count", 0))
    except Exception:
        pass

    # Exact daily contribution calendar from public GitHub HTML
    daily_contribs: list[tuple[dt.date, int]] = []
    try:
        page = text_get(f"https://github.com/users/{USERNAME}/contributions")
        id_to_date: dict[str, str] = {}
        for m in re.finditer(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="([^"]+)"', page):
            id_to_date[m.group(2)] = m.group(1)
        for m in re.finditer(r'id="([^"]+)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', page):
            id_to_date[m.group(1)] = m.group(2)

        date_counts: dict[dt.date, int] = {}
        for m in re.finditer(r'for="([^"]+)"[^>]*>([^<]+)</tool-tip>', page):
            tid, tip = m.group(1), html.unescape(m.group(2)).strip()
            dstr = id_to_date.get(tid)
            if not dstr:
                continue
            d = dt.date.fromisoformat(dstr)
            if tip.lower().startswith("no contribution"):
                cnt = 0
            else:
                cm = re.search(r"(\d[\d,]*)\s+contribution", tip)
                cnt = int(cm.group(1).replace(",", "")) if cm else 0
            date_counts[d] = cnt

        if date_counts:
            daily_contribs = sorted(date_counts.items(), key=lambda x: x[0])
    except Exception as exc:
        print(f"Warning: could not parse contributions HTML: {exc}")

    created_raw = user.get("created_at", "2025-04-13T00:00:00Z")
    created_dt = dt.datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
    years = max(0, (dt.datetime.now(dt.timezone.utc) - created_dt).days // 365)
    joined_label = f"Joined {created_dt.strftime('%b %Y')}" + (f" ({years}y+)" if years >= 1 else "")

    total_contribs_year = sum(c for _, c in daily_contribs) or total_commits

    return {
        "username": USERNAME,
        "name": DISPLAY_NAME or user.get("name") or USERNAME,
        "email": EMAIL,
        "public_repos": int(user.get("public_repos", len(all_repos))),
        "contributed_to": len(public_repos) or len(all_repos),
        "total_stars": total_stars,
        "total_commits": total_commits,
        "total_prs": total_prs,
        "total_issues": total_issues,
        "joined_label": joined_label,
        "repos_by_lang": dict(sorted(repos_by_lang.items(), key=lambda x: -x[1])),
        "commits_by_lang": dict(sorted(commits_by_lang.items(), key=lambda x: -x[1])),
        "hours": hours,
        "daily_contribs": daily_contribs,
        "total_contribs_year": total_contribs_year,
    }


def nice_ceil(val: float, steps: int = 4) -> tuple[int, int]:
    """Return (axis_max, tick_step) with balanced headroom and zero clipping."""
    if val <= 0:
        return steps, 1
    target = val * 1.18
    raw_step = target / steps
    mag = 10 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    if norm <= 1:
        step = 1 * mag
    elif norm <= 1.5 and mag >= 10:
        step = 1.5 * mag
    elif norm <= 2:
        step = 2 * mag
    elif norm <= 2.5 and mag >= 10:
        step = 2.5 * mag
    elif norm <= 3:
        step = 3 * mag
    elif norm <= 4:
        step = 4 * mag
    elif norm <= 5:
        step = 5 * mag
    else:
        step = 10 * mag
    step_int = max(1, int(math.ceil(step)))
    return step_int * steps, step_int


def monotone_spline_path(pts: list[tuple[float, float]]) -> str:
    """Fritsch-Carlson monotone cubic spline SVG path (never overshoots or clips)."""
    n = len(pts)
    if n == 0:
        return ""
    if n == 1:
        return f"M {pts[0][0]:.2f},{pts[0][1]:.2f}"
    if n == 2:
        return f"M {pts[0][0]:.2f},{pts[0][1]:.2f} L {pts[1][0]:.2f},{pts[1][1]:.2f}"

    dx = [pts[i + 1][0] - pts[i][0] for i in range(n - 1)]
    dy = [pts[i + 1][1] - pts[i][1] for i in range(n - 1)]
    m = [dy[i] / dx[i] if dx[i] != 0 else 0.0 for i in range(n - 1)]

    tangents = [0.0] * n
    tangents[0] = m[0]
    tangents[-1] = m[-1]
    for i in range(1, n - 1):
        if m[i - 1] * m[i] <= 0:
            tangents[i] = 0.0
        else:
            tangents[i] = (m[i - 1] + m[i]) * 0.5

    for i in range(n - 1):
        if m[i] == 0:
            tangents[i] = 0.0
            tangents[i + 1] = 0.0
        else:
            a = tangents[i] / m[i]
            b = tangents[i + 1] / m[i]
            s = a * a + b * b
            if s > 9.0:
                t = 3.0 / math.sqrt(s)
                tangents[i] = t * a * m[i]
                tangents[i + 1] = t * b * m[i]

    d = [f"M {pts[0][0]:.2f},{pts[0][1]:.2f}"]
    for i in range(n - 1):
        h = dx[i]
        c1x = pts[i][0] + h / 3.0
        c1y = pts[i][1] + tangents[i] * h / 3.0
        c2x = pts[i + 1][0] - h / 3.0
        c2y = pts[i + 1][1] - tangents[i + 1] * h / 3.0
        d.append(
            f"C {c1x:.2f},{c1y:.2f} {c2x:.2f},{c2y:.2f} {pts[i + 1][0]:.2f},{pts[i + 1][1]:.2f}"
        )
    return " ".join(d)


def card_shell(w: int, h: int, uid: str, inner_defs: str = "") -> tuple[str, str]:
    """Shared layered TokyoNight card surface with ambient glows, drop shadow & border sheen."""
    defs = f"""<defs>
    <linearGradient id="{uid}_bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{BG_TOP}"/>
      <stop offset="55%" stop-color="#171825"/>
      <stop offset="100%" stop-color="{BG_BOT}"/>
    </linearGradient>
    <linearGradient id="{uid}_sheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.35"/>
      <stop offset="50%" stop-color="{PURPLE}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{TEAL}" stop-opacity="0.20"/>
    </linearGradient>
    <radialGradient id="{uid}_glowA" cx="0.12" cy="0.08" r="0.65">
      <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.13"/>
      <stop offset="100%" stop-color="{BLUE}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="{uid}_glowB" cx="0.88" cy="0.92" r="0.65">
      <stop offset="0%" stop-color="{PURPLE}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="{PURPLE}" stop-opacity="0"/>
    </radialGradient>
    <filter id="{uid}_shadow" x="-18%" y="-18%" width="136%" height="136%">
      <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#05060b" flood-opacity="0.55"/>
    </filter>
    <filter id="{uid}_glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="{uid}_softglow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="7" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="{uid}_clip">
      <rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="13"/>
    </clipPath>
    {inner_defs}
  </defs>"""

    bg_layers = f"""
  <g clip-path="url(#{uid}_clip)">
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}_bg)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}_glowA)"/>
    <rect x="0" y="0" width="{w}" height="{h}" fill="url(#{uid}_glowB)"/>
    <rect x="24" y="0.5" width="{w - 48}" height="1.5" fill="url(#{uid}_sheen)"/>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="13.5" fill="none" stroke="{BORDER}" stroke-width="1.25"/>"""
    return defs, bg_layers


def lang_color(lang: str, idx: int) -> str:
    return LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])


def build_profile_details(data: dict) -> str:
    W, H = 860, 265
    # Aggregate daily contributions into monthly buckets for the past 12 months
    daily = data["daily_contribs"]
    monthly: list[tuple[str, int]] = []
    if daily:
        buckets: dict[tuple[int, int], int] = {}
        for d, c in daily:
            key = (d.year, d.month)
            buckets[key] = buckets.get(key, 0) + c
        for (yr, mo), total in sorted(buckets.items())[-12:]:
            label = dt.date(yr, mo, 1).strftime("%b")
            monthly.append((label, total))
    else:
        monthly = [(m, 0) for m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]]

    max_val = max((v for _, v in monthly), default=1)
    y_max, y_step = nice_ceil(max_val, steps=4)

    # Chart area (right side)
    cx0, cx1 = 356, 818
    cy0, cy1 = 68, 212
    cw, ch = cx1 - cx0, cy1 - cy0

    n = len(monthly)
    pts = [
        (cx0 + (cw * i / max(1, n - 1)), cy1 - (v / y_max) * ch)
        for i, (_, v) in enumerate(monthly)
    ]
    line_d = monotone_spline_path(pts)
    area_d = f"{line_d} L {pts[-1][0]:.2f},{cy1:.2f} L {pts[0][0]:.2f},{cy1:.2f} Z"

    # Secondary gentle smoothed trend curve (layer behind main curve for depth)
    smooth_vals = []
    for i in range(n):
        window = [monthly[j][1] for j in range(max(0, i - 1), min(n, i + 2))]
        smooth_vals.append(sum(window) / len(window))
    s_pts = [
        (cx0 + (cw * i / max(1, n - 1)), cy1 - (v / y_max) * ch)
        for i, v in enumerate(smooth_vals)
    ]
    smooth_d = monotone_spline_path(s_pts)

    inner_defs = f"""
    <linearGradient id="pd_area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{PURPLE}" stop-opacity="0.62"/>
      <stop offset="48%" stop-color="{BLUE}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{BLUE}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="pd_line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{BLUE}"/>
      <stop offset="55%" stop-color="{PURPLE}"/>
      <stop offset="100%" stop-color="{TEAL}"/>
    </linearGradient>
    <linearGradient id="pd_back" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{TEAL}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{TEAL}" stop-opacity="0.0"/>
    </linearGradient>"""
    defs, bg = card_shell(W, H, "pd", inner_defs)

    # Gridlines & Y labels
    grid_svg = []
    for val in range(0, y_max + 1, y_step):
        yy = cy1 - (val / y_max) * ch
        dash = "" if val == 0 else ' stroke-dasharray="4 4"'
        stroke_col = "#3b4261" if val == 0 else GRID
        grid_svg.append(
            f'<line x1="{cx0}" y1="{yy:.1f}" x2="{cx1}" y2="{yy:.1f}" stroke="{stroke_col}" stroke-width="1"{dash}/>'
        )
        grid_svg.append(
            f'<text x="{cx0 - 10}" y="{yy + 4:.1f}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="10.5" fill="{MUTED}">{val}</text>'
        )

    # X axis month labels
    x_labels = []
    for i, (lbl, _) in enumerate(monthly):
        px = pts[i][0]
        if i % 2 == 0 or i == n - 1:
            x_labels.append(
                f'<text x="{px:.1f}" y="{cy1 + 20}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10.5" fill="{MUTED}">{lbl}</text>'
            )
        x_labels.append(
            f'<line x1="{px:.1f}" y1="{cy1}" x2="{px:.1f}" y2="{cy1 + 4}" stroke="#3b4261" stroke-width="1"/>'
        )

    # Peak callout + active dots
    peak_idx = max(range(n), key=lambda i: monthly[i][1])
    peak_x, peak_y = pts[peak_idx]
    peak_lbl, peak_val = monthly[peak_idx]
    badge_w = 88
    badge_x = max(cx0, min(cx1 - badge_w, peak_x - badge_w / 2))
    badge_y = max(cy0 - 30, peak_y - 34)

    dots_svg = []
    for i, (_, val) in enumerate(monthly):
        px, py = pts[i]
        if val > 0:
            if i == peak_idx:
                dots_svg.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="9" fill="{PURPLE}" fill-opacity="0.22" filter="url(#pd_glow)"/>'
                )
                dots_svg.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{BG_BOT}" stroke="{PURPLE}" stroke-width="2.5"/>'
                )
            else:
                dots_svg.append(
                    f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{BG_BOT}" stroke="{BLUE}" stroke-width="1.8"/>'
                )

    # Left-side icon rows
    info_rows = [
        (BLUE, f"{data['total_contribs_year']:,} Contributions (past year)", "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 5v5l3.5 2"),
        (PURPLE, f"{data['public_repos']} Public Repositories", "M4 5.5A2.5 2.5 0 0 1 6.5 3H19v15H6.5A2.5 2.5 0 0 0 4 20.5z"),
        (TEAL, data["joined_label"], "M7 3v3M17 3v3M4 8h16M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"),
        (AMBER, data["email"], "M4 6h16v12H4zM4 7l8 6 8-6"),
    ]
    rows_svg = []
    for i, (col, label, path_d) in enumerate(info_rows):
        ry = 98 + i * 35
        rows_svg.append(
            f"""<g transform="translate(28,{ry - 14})">
      <rect x="0" y="0" width="24" height="24" rx="6" fill="{col}" fill-opacity="0.14"/>
      <svg x="4" y="4" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="{col}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <path d="{path_d}"/>
      </svg>
    </g>
    <text x="64" y="{ry + 3}" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="13.5" fill="{TEXT}">{html.escape(label)}</text>"""
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  {defs}
  {bg}
  <!-- Header -->
  <text x="28" y="44" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="22" font-weight="700" fill="{TITLE}">{html.escape(data['username'])} <tspan font-weight="500" fill="#a9b1d6">({html.escape(data['name'])})</tspan></text>
  <rect x="28" y="56" width="54" height="3" rx="1.5" fill="url(#pd_line)"/>

  <!-- Right Chart Title Pill -->
  <rect x="{cx1 - 196}" y="22" width="196" height="24" rx="12" fill="#24283b" stroke="{BORDER_GLOW}" stroke-width="1"/>
  <circle cx="{cx1 - 181}" cy="34" r="3.5" fill="{TEAL}" filter="url(#pd_glow)"/>
  <text x="{cx1 - 170}" y="38" font-family="ui-monospace,Consolas,monospace" font-size="10.5" font-weight="600" fill="{TEAL}">MONTHLY CONTRIBUTIONS</text>

  <!-- Subtle Divider -->
  <line x1="316" y1="30" x2="316" y2="{H - 30}" stroke="{GRID}" stroke-width="1"/>

  <!-- Left Info Rows -->
  {''.join(rows_svg)}

  <!-- Right Layered Area Chart -->
  {''.join(grid_svg)}
  {''.join(x_labels)}

  <!-- Secondary smoothed layer (depth) -->
  <path d="{smooth_d} L {s_pts[-1][0]:.2f},{cy1:.2f} L {s_pts[0][0]:.2f},{cy1:.2f} Z" fill="url(#pd_back)"/>
  <path d="{smooth_d}" fill="none" stroke="{TEAL}" stroke-opacity="0.35" stroke-width="1.5" stroke-dasharray="5 4"/>

  <!-- Main area + shadow + glowing stroke -->
  <path d="{area_d}" fill="url(#pd_area)"/>
  <path d="{line_d}" fill="none" stroke="{PURPLE}" stroke-opacity="0.38" stroke-width="6" filter="url(#pd_softglow)"/>
  <path d="{line_d}" fill="none" stroke="url(#pd_line)" stroke-width="2.6" stroke-linecap="round"/>

  <!-- Peak vertical guide -->
  <line x1="{peak_x:.1f}" y1="{peak_y:.1f}" x2="{peak_x:.1f}" y2="{cy1:.1f}" stroke="{PURPLE}" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="3 3"/>
  {''.join(dots_svg)}

  <!-- Peak callout pill -->
  <g filter="url(#pd_shadow)">
    <rect x="{badge_x:.1f}" y="{badge_y:.1f}" width="{badge_w}" height="22" rx="11" fill="#24283b" stroke="{PURPLE}" stroke-width="1.1"/>
    <text x="{badge_x + badge_w / 2:.1f}" y="{badge_y + 14.5:.1f}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10.5" font-weight="700" fill="{TEXT}">{peak_lbl}: {peak_val}</text>
  </g>
</svg>
"""
    return svg


def arc_path(cx: float, cy: float, r: float, a0: float, a1: float) -> str:
    """SVG arc path from angle a0 to a1 (radians, 0 = top)."""
    span = a1 - a0
    if span >= math.pi * 1.9999:
        # Full circle using two arcs
        return (
            f"M {cx:.2f},{cy - r:.2f} "
            f"A {r:.2f},{r:.2f} 0 1 1 {cx:.2f},{cy + r:.2f} "
            f"A {r:.2f},{r:.2f} 0 1 1 {cx:.2f},{cy - r:.2f}"
        )
    x0 = cx + r * math.sin(a0)
    y0 = cy - r * math.cos(a0)
    x1 = cx + r * math.sin(a1)
    y1 = cy - r * math.cos(a1)
    large = 1 if span > math.pi else 0
    return f"M {x0:.2f},{y0:.2f} A {r:.2f},{r:.2f} 0 {large} 1 {x1:.2f},{y1:.2f}"


def build_donut_card(
    uid: str,
    title: str,
    items: dict[str, int],
    center_label: str,
    subtitle: str,
) -> str:
    W, H = 420, 232
    defs, bg = card_shell(W, H, uid)

    top_items = list(items.items())[:5]
    total = sum(v for _, v in top_items) or 1

    cx, cy, r = 304, 128, 60
    stroke_w = 21
    gap = 0.055 if len(top_items) > 1 else 0.0
    angle = 0.0
    segs_svg = []
    legend_svg = []

    for i, (lang, val) in enumerate(top_items):
        col = lang_color(lang, i)
        pct = val / total
        sweep = max(0.08, pct * (2 * math.pi))
        a0 = angle + gap / 2
        a1 = angle + sweep - gap / 2
        if a1 > a0:
            # Shadow layer behind segment
            segs_svg.append(
                f'<path d="{arc_path(cx, cy, r, a0, a1)}" fill="none" stroke="{col}" stroke-width="{stroke_w}" stroke-linecap="butt" stroke-opacity="0.35" filter="url(#{uid}_glow)"/>'
            )
            # Main luminous segment
            segs_svg.append(
                f'<path d="{arc_path(cx, cy, r, a0, a1)}" fill="none" stroke="{col}" stroke-width="{stroke_w}" stroke-linecap="butt"/>'
            )
            # Subtle inner sheen ring highlight
            segs_svg.append(
                f'<path d="{arc_path(cx, cy, r + stroke_w * 0.28, a0, a1)}" fill="none" stroke="#ffffff" stroke-opacity="0.16" stroke-width="2"/>'
            )
        angle += sweep

        ly = 84 + i * 26
        pct_txt = f"{pct * 100:.0f}%"
        legend_svg.append(
            f"""<rect x="26" y="{ly - 10}" width="11" height="11" rx="3.5" fill="{col}" filter="url(#{uid}_glow)"/>
  <text x="45" y="{ly}" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="13" font-weight="600" fill="{TEXT}">{html.escape(lang)}</text>
  <text x="196" y="{ly}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="12" fill="{MUTED}">{val} · <tspan fill="{col}" font-weight="700">{pct_txt}</tspan></text>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  {defs}
  {bg}
  <text x="26" y="40" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="18.5" font-weight="700" fill="{TITLE}">{html.escape(title)}</text>
  <text x="26" y="57" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="{MUTED}">{html.escape(subtitle)}</text>

  <!-- Legend -->
  {''.join(legend_svg)}

  <!-- Layered Donut with drop shadow & inner depth ring -->
  <g filter="url(#{uid}_shadow)">
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#232638" stroke-width="{stroke_w + 4}"/>
    {''.join(segs_svg)}
  </g>
  <circle cx="{cx}" cy="{cy}" r="{r - stroke_w / 2 - 4}" fill="#141520" stroke="{BORDER}" stroke-width="1"/>
  <text x="{cx}" y="{cy + 2}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="24" font-weight="800" fill="{TEXT}">{total}</text>
  <text x="{cx}" y="{cy + 18}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9.5" letter-spacing="1.2" fill="{MUTED}">{html.escape(center_label)}</text>
</svg>
"""


def build_commits_by_hour(data: dict) -> str:
    W, H = 420, 232
    hours = data["hours"]
    max_val = max(hours) if hours else 1
    y_max, y_step = nice_ceil(max_val, steps=4)
    peak_hr = max(range(24), key=lambda i: hours[i]) if hours else 0
    peak_val = hours[peak_hr]

    inner_defs = f"""
    <linearGradient id="ch_bar" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{PURPLE}"/>
      <stop offset="65%" stop-color="{BLUE}"/>
      <stop offset="100%" stop-color="#4e63b8"/>
    </linearGradient>
    <linearGradient id="ch_peak" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{TEAL}"/>
      <stop offset="100%" stop-color="{PURPLE}"/>
    </linearGradient>"""
    defs, bg = card_shell(W, H, "ch", inner_defs)

    x0, x1 = 44, 392
    y0, y1 = 68, 192
    cw, ch = x1 - x0, y1 - y0
    slot = cw / 24.0
    bw = slot * 0.68

    grid_svg = []
    for val in range(0, y_max + 1, y_step):
        yy = y1 - (val / y_max) * ch
        dash = "" if val == 0 else ' stroke-dasharray="3 4"'
        stroke_col = "#3b4261" if val == 0 else GRID
        grid_svg.append(
            f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{stroke_col}" stroke-width="1"{dash}/>'
        )
        grid_svg.append(
            f'<text x="{x0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="{MUTED}">{val}</text>'
        )

    bars_svg = []
    for h in range(24):
        bx = x0 + h * slot + (slot - bw) / 2
        val = hours[h]
        # Subtle full-height track behind every hour for depth
        bars_svg.append(
            f'<rect x="{bx:.2f}" y="{y0}" width="{bw:.2f}" height="{ch}" rx="3" fill="#232638" fill-opacity="0.48"/>'
        )
        if val > 0:
            bh = max(4.0, (val / y_max) * ch)
            by = y1 - bh
            grad = "ch_peak" if h == peak_hr else "ch_bar"
            glow_col = TEAL if h == peak_hr else PURPLE
            bars_svg.append(
                f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bw:.2f}" height="{bh:.2f}" rx="3" fill="{glow_col}" fill-opacity="0.28" filter="url(#ch_glow)"/>'
            )
            bars_svg.append(
                f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bw:.2f}" height="{bh:.2f}" rx="3" fill="url(#{grad})"/>'
            )
            bars_svg.append(
                f'<rect x="{bx:.2f}" y="{by:.2f}" width="{bw:.2f}" height="2.5" rx="1.2" fill="#ffffff" fill-opacity="0.42"/>'
            )

    ticks_svg = []
    for h in [0, 6, 12, 18, 23]:
        tx = x0 + h * slot + slot / 2
        ticks_svg.append(
            f'<text x="{tx:.1f}" y="{y1 + 17}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="{MUTED}">{h:02d}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  {defs}
  {bg}
  <text x="26" y="40" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="18.5" font-weight="700" fill="{TITLE}">Commits <tspan font-size="13" font-weight="500" fill="{MUTED}">(UTC +5:30)</tspan></text>

  <!-- Peak hour badge -->
  <rect x="{W - 122}" y="22" width="96" height="22" rx="11" fill="#24283b" stroke="{TEAL}" stroke-opacity="0.65" stroke-width="1"/>
  <text x="{W - 74}" y="36.5" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" font-weight="700" fill="{TEAL}">PEAK {peak_hr:02d}:00 ({peak_val})</text>

  {''.join(grid_svg)}
  {''.join(bars_svg)}
  {''.join(ticks_svg)}
  <text x="{x1}" y="{y1 + 31}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="{MUTED}">hour of day (IST)</text>
</svg>
"""


def build_stats_card(data: dict) -> str:
    W, H = 420, 232
    inner_defs = f"""
    <linearGradient id="st_ring" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{BLUE}"/>
      <stop offset="50%" stop-color="{PURPLE}"/>
      <stop offset="100%" stop-color="{TEAL}"/>
    </linearGradient>"""
    defs, bg = card_shell(W, H, "st", inner_defs)

    stats = [
        ("Total Stars", str(data["total_stars"]), AMBER, "M12 2l2.9 6.26L22 9.27l-5 4.87L18.18 22 12 18.27 5.82 22 7 14.14 2 9.27l7.1-1.01z"),
        ("Total Commits", str(data["total_commits"]), BLUE, "M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 12h6M16 12h6"),
        ("Total PRs", str(data["total_prs"]), PURPLE, "M6 3v12M18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM6 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 9a9 9 0 0 1-9 9"),
        ("Total Issues", str(data["total_issues"]), TEAL, "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20zM12 8v4M12 16h.01"),
        ("Contributed to", str(data["contributed_to"]), PINK, "M4 5.5A2.5 2.5 0 0 1 6.5 3H19v15H6.5A2.5 2.5 0 0 0 4 20.5z"),
    ]
    rows_svg = []
    for i, (label, val, col, d) in enumerate(stats):
        ry = 76 + i * 31
        rows_svg.append(
            f"""<g transform="translate(26,{ry - 12})">
      <rect width="20" height="20" rx="5" fill="{col}" fill-opacity="0.14"/>
      <svg x="3" y="3" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="{col}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
        <path d="{d}"/>
      </svg>
    </g>
    <text x="56" y="{ry + 3}" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="13" fill="{TEXT}">{label}:</text>
    <text x="218" y="{ry + 3}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="14" font-weight="700" fill="{col}">{val}</text>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  {defs}
  {bg}
  <text x="26" y="40" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="18.5" font-weight="700" fill="{TITLE}">GitHub Stats</text>
  <rect x="26" y="48" width="44" height="2.5" rx="1.2" fill="url(#st_ring)"/>

  {''.join(rows_svg)}

  <!-- Layered glowing GitHub Octocat emblem -->
  <g transform="translate(322,126)" filter="url(#st_shadow)">
    <circle r="60" fill="url(#st_ring)" fill-opacity="0.09"/>
    <circle r="53" fill="none" stroke="url(#st_ring)" stroke-width="1.5" stroke-opacity="0.55" stroke-dasharray="6 4"/>
    <circle r="44" fill="url(#st_ring)" fill-opacity="0.18" filter="url(#st_glow)"/>
    <svg x="-34" y="-34" width="68" height="68" viewBox="0 0 24 24" fill="{PURPLE}">
      <path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.55 0-.27-.01-1.17-.02-2.12-3.2.69-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.68-1.28-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.76 2.7 1.25 3.36.96.1-.75.4-1.25.73-1.54-2.55-.29-5.23-1.28-5.23-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11.03 11.03 0 0 1 5.78 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 1.06.78 2.14 0 1.55-.01 2.79-.01 3.17 0 .31.21.67.8.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/>
    </svg>
  </g>
</svg>
"""


def build_contribution_graph(data: dict) -> str:
    W, H = 860, 290
    daily = data["daily_contribs"]
    # Show last 35 days with full activity window (or last 31 days ending today/most recent)
    if len(daily) > 45:
        series = daily[-120:]
        # Downsample into 30 crisp 4-day windows if there are lots of quiet days at the tail
        # Actually, pick the last 32 4-day bins so the chart is rich, detailed, and unclipped!
        # Let's check if recent 31 days has activity; else show full past 6 months by week!
        recent_31 = daily[-31:]
        if sum(c for _, c in recent_31) >= 10:
            points_data = [(d.strftime("%b %d"), c) for d, c in recent_31]
            mode_lbl = "LAST 31 DAYS"
        else:
            # Weekly buckets for the last 26 weeks
            weeks: list[tuple[str, int]] = []
            tail = daily[-182:]
            for i in range(0, len(tail), 7):
                chunk = tail[i : i + 7]
                weeks.append((chunk[0][0].strftime("%b %d"), sum(c for _, c in chunk)))
            points_data = weeks
            mode_lbl = "WEEKLY · LAST 6 MONTHS"
    else:
        points_data = [(d.strftime("%b %d"), c) for d, c in daily] or [("Today", 0)]
        mode_lbl = "ACTIVITY"

    total_window = sum(v for _, v in points_data)
    peak_idx = max(range(len(points_data)), key=lambda i: points_data[i][1])
    peak_lbl, peak_val = points_data[peak_idx]
    active_buckets = sum(1 for _, v in points_data if v > 0)

    # Current daily streak
    streak = 0
    for _, c in reversed(daily):
        if c > 0:
            streak += 1
        elif streak == 0:
            continue
        else:
            break
    # Strictly current streak: only count if today or yesterday had a contribution
    if len(daily) >= 2 and daily[-1][1] == 0 and daily[-2][1] == 0:
        streak = 0

    y_max, y_step = nice_ceil(max((v for _, v in points_data), default=1), steps=4)

    x0, x1 = 54, 822
    y0, y1 = 82, 240
    cw, ch = x1 - x0, y1 - y0
    n = len(points_data)

    pts = [
        (x0 + (cw * i / max(1, n - 1)), y1 - (v / y_max) * ch)
        for i, (_, v) in enumerate(points_data)
    ]
    line_d = monotone_spline_path(pts)
    area_d = f"{line_d} L {pts[-1][0]:.2f},{y1:.2f} L {pts[0][0]:.2f},{y1:.2f} Z"

    # Moving average secondary curve (window=3) for visual layering
    ma_vals = []
    for i in range(n):
        seg = [points_data[j][1] for j in range(max(0, i - 2), min(n, i + 3))]
        ma_vals.append(sum(seg) / len(seg))
    ma_pts = [
        (x0 + (cw * i / max(1, n - 1)), y1 - (v / y_max) * ch)
        for i, v in enumerate(ma_vals)
    ]
    ma_d = monotone_spline_path(ma_pts)

    inner_defs = f"""
    <linearGradient id="cg_area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.52"/>
      <stop offset="50%" stop-color="{PURPLE}" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="{PURPLE}" stop-opacity="0.02"/>
    </linearGradient>
    <linearGradient id="cg_line" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{TEAL}"/>
      <stop offset="45%" stop-color="{BLUE}"/>
      <stop offset="100%" stop-color="{PURPLE}"/>
    </linearGradient>
    <linearGradient id="cg_barfill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{BLUE}" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="{BLUE}" stop-opacity="0.02"/>
    </linearGradient>"""
    defs, bg = card_shell(W, H, "cg", inner_defs)

    grid_svg = []
    for val in range(0, y_max + 1, y_step):
        yy = y1 - (val / y_max) * ch
        dash = "" if val == 0 else ' stroke-dasharray="4 4"'
        stroke_col = "#3b4261" if val == 0 else GRID
        grid_svg.append(
            f'<line x1="{x0}" y1="{yy:.1f}" x2="{x1}" y2="{yy:.1f}" stroke="{stroke_col}" stroke-width="1"{dash}/>'
        )
        grid_svg.append(
            f'<text x="{x0 - 10}" y="{yy + 4:.1f}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="10.5" fill="{MUTED}">{val}</text>'
        )

    # Vertical subtle bars under every point + X labels (prevent collisions near end)
    bars_svg = []
    step_lbl = max(1, n // 7)
    last_label_x = -999.0
    bar_w = max(3.5, min(14.0, (cw / max(1, n)) * 0.45))
    for i, (lbl, val) in enumerate(points_data):
        px, py = pts[i]
        if val > 0:
            bars_svg.append(
                f'<rect x="{px - bar_w / 2:.1f}" y="{py:.1f}" width="{bar_w:.1f}" height="{y1 - py:.1f}" rx="2" fill="url(#cg_barfill)"/>'
            )
        is_regular = i % step_lbl == 0 and (x1 - px) >= 56
        if is_regular or i == n - 1:
            if (px - last_label_x) >= 52 or i == n - 1:
                bars_svg.append(
                    f'<text x="{px:.1f}" y="{y1 + 21}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="{MUTED}">{lbl}</text>'
                )
                bars_svg.append(
                    f'<line x1="{px:.1f}" y1="{y0}" x2="{px:.1f}" y2="{y1}" stroke="{GRID}" stroke-opacity="0.35" stroke-width="1"/>'
                )
                last_label_x = px

    # Dots
    dots_svg = []
    for i, (_, val) in enumerate(points_data):
        px, py = pts[i]
        if i == peak_idx and val > 0:
            dots_svg.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="10" fill="{PURPLE}" fill-opacity="0.25" filter="url(#cg_glow)"/>'
            )
            dots_svg.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.8" fill="{BG_BOT}" stroke="{PURPLE}" stroke-width="2.6"/>'
            )
        elif val > 0:
            dots_svg.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.8" fill="{BG_BOT}" stroke="{CYAN}" stroke-width="1.8"/>'
            )

    px_pk, py_pk = pts[peak_idx]
    badge_w = 112
    badge_x = max(x0, min(x1 - badge_w, px_pk - badge_w / 2))
    badge_y = max(y0 - 22, py_pk - 34)

    # Summary pills (top-right)
    pills = [
        (522, f"TOTAL: {total_window}", BLUE),
        (626, f"PEAK: {peak_val}", PURPLE),
        (722, f"STREAK: {streak}d", TEAL),
    ]
    pills_svg = []
    for px0, ptxt, pcol in pills:
        pills_svg.append(
            f"""<rect x="{px0}" y="22" width="96" height="24" rx="12" fill="#24283b" stroke="{pcol}" stroke-opacity="0.55" stroke-width="1"/>
  <text x="{px0 + 48}" y="37.5" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" font-weight="700" fill="{pcol}">{ptxt}</text>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none">
  {defs}
  {bg}
  <text x="28" y="38" font-family="-apple-system,'Segoe UI',Helvetica,Arial,sans-serif" font-size="19.5" font-weight="700" fill="{TITLE}">Contribution Activity</text>
  <text x="28" y="55" font-family="ui-monospace,Consolas,monospace" font-size="10" fill="{MUTED}">{mode_lbl} · {active_buckets} ACTIVE PERIODS</text>

  {''.join(pills_svg)}

  <!-- Legend micro row -->
  <line x1="28" y1="{H - 18}" x2="46" y2="{H - 18}" stroke="url(#cg_line)" stroke-width="2.5" stroke-linecap="round"/>
  <text x="52" y="{H - 14.5}" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="{MUTED}">Contributions</text>
  <line x1="146" y1="{H - 18}" x2="164" y2="{H - 18}" stroke="{TEAL}" stroke-opacity="0.65" stroke-width="1.5" stroke-dasharray="4 3"/>
  <text x="170" y="{H - 14.5}" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="{MUTED}">Moving trend</text>

  <!-- Chart Layers -->
  {''.join(grid_svg)}
  {''.join(bars_svg)}

  <!-- Area gradient fill -->
  <path d="{area_d}" fill="url(#cg_area)"/>

  <!-- Moving trend line (depth layer) -->
  <path d="{ma_d}" fill="none" stroke="{TEAL}" stroke-opacity="0.55" stroke-width="1.6" stroke-dasharray="5 4"/>

  <!-- Soft outer shadow glow under main curve -->
  <path d="{line_d}" fill="none" stroke="{PURPLE}" stroke-opacity="0.34" stroke-width="7" filter="url(#cg_softglow)"/>

  <!-- Main luminous curve -->
  <path d="{line_d}" fill="none" stroke="url(#cg_line)" stroke-width="2.6" stroke-linecap="round"/>

  <!-- Peak vertical guide -->
  <line x1="{px_pk:.1f}" y1="{py_pk:.1f}" x2="{px_pk:.1f}" y2="{y1:.1f}" stroke="{PURPLE}" stroke-opacity="0.48" stroke-width="1.2" stroke-dasharray="3 3"/>
  {''.join(dots_svg)}

  <!-- Peak callout pill -->
  <g filter="url(#cg_shadow)">
    <rect x="{badge_x:.1f}" y="{badge_y:.1f}" width="{badge_w}" height="22" rx="11" fill="#24283b" stroke="{PURPLE}" stroke-width="1.1"/>
    <text x="{badge_x + badge_w / 2:.1f}" y="{badge_y + 14.5:.1f}" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="10" font-weight="700" fill="{TEXT}">{peak_lbl}: {peak_val}</text>
  </g>
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = fetch_github_data()
    print(
        f"Fetched {data['username']}: repos={data['public_repos']}, stars={data['total_stars']}, "
        f"commits={data['total_commits']}, prs={data['total_prs']}, issues={data['total_issues']}, "
        f"year_contribs={data['total_contribs_year']}, days={len(data['daily_contribs'])}"
    )

    files = {
        "profile-details.svg": build_profile_details(data),
        "repos-per-language.svg": build_donut_card(
            "rl",
            "Top Languages by Repo",
            data["repos_by_lang"],
            "REPOS",
            "PRIMARY LANGUAGE · CODE REPOS",
        ),
        "commits-by-hour.svg": build_commits_by_hour(data),
        "stats.svg": build_stats_card(data),
        "commits-per-language.svg": build_donut_card(
            "cl",
            "Top Languages by Commit",
            data["commits_by_lang"],
            "COMMITS",
            "OWNED COMMITS · CODE REPOS",
        ),
        "contribution-graph.svg": build_contribution_graph(data),
    }

    for name, content in files.items():
        path = OUT_DIR / name
        path.write_text(content, encoding="utf-8")
        print(f"Wrote {path} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
