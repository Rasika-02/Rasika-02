"""Draws assets/stats.svg and assets/activity.svg from GitHub contribution data.

Runs daily through .github/workflows/stats.yml. Uses only the standard library.
"""
import datetime as dt
import json
import os
import pathlib
import urllib.request

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
BG, TEXT, SOFT = "#160E20", "#FFE9F3", "#D3C1EA"
PINK, LAVENDER, PEACH = "#FF8AC4", "#C9A7FF", "#FFB38A"
FONT = "font-family=\"'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif\""
QUERY = """query($login: String!) { user(login: $login) {
  repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount } } } } } }"""


def fetch(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    user = body["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = {d["date"]: d["contributionCount"] for w in calendar["weeks"] for d in w["contributionDays"]}
    return days, user["repositories"]["totalCount"]


def best_streak(days):
    best = run = 0
    for day in sorted(days):
        run = run + 1 if days[day] else 0
        best = max(best, run)
    return best


def by_month(days, today):
    months = [(today.year + (today.month - 1 - i) // 12, (today.month - 1 - i) % 12 + 1) for i in range(11, -1, -1)]
    return [(dt.date(y, m, 1).strftime("%b"), sum(n for d, n in days.items() if d.startswith(f"{y}-{m:02d}"))) for y, m in months]


def stats_svg(days, repos):
    def cell(x, value, label, colour):
        return (f'<text x="{x}" y="92" font-size="46" font-weight="700" fill="{TEXT}" text-anchor="middle">{value}</text>'
                f'<text x="{x}" y="134" font-size="20" font-weight="600" fill="{colour}" text-anchor="middle">{label}</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 200" {FONT} role="img" '
            f'aria-label="{sum(days.values())} contributions in the past year, {repos} public repositories, best streak {best_streak(days)} days">'
            f'<rect x="1" y="1" width="798" height="198" rx="22" fill="{BG}" stroke="#4B2F6B" stroke-width="2"/>'
            f'<path d="M267 44V156M533 44V156" stroke="#4B2F6B" stroke-width="2"/>'
            f'<circle cx="400" cy="77" r="50" fill="none" stroke="{PINK}" stroke-width="6"/>'
            + cell(133, sum(days.values()), "Contributions, past year", LAVENDER)
            + cell(400, repos, "", PINK)
            + f'<text x="400" y="166" font-size="20" font-weight="600" fill="{PINK}" text-anchor="middle">Public repositories</text>'
            + cell(667, best_streak(days), "Best streak, in days", PEACH) + "</svg>")


def activity_svg(months):
    left, right, top, bottom = 62, 1000 - 34, 84, 300
    peak = max([n for _, n in months] + [4])
    step = next(s for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 5000) if s * 5 >= peak)
    ceiling = step * -(-peak // step)
    xs = [left + i * (right - left) / 11 for i in range(12)]
    ys = [bottom - n / ceiling * (bottom - top) for _, n in months]
    line = f"M{xs[0]:.1f} {ys[0]:.1f}"
    for i in range(11):
        mid = (xs[i] + xs[i + 1]) / 2
        line += f"C{mid:.1f} {ys[i]:.1f} {mid:.1f} {ys[i + 1]:.1f} {xs[i + 1]:.1f} {ys[i + 1]:.1f}"
    grid = "".join(
        f'<path d="M{left} {y:.1f}H{right}" stroke="#35214D"/><text x="{left - 14}" y="{y + 6:.1f}" font-size="17" fill="{SOFT}" text-anchor="end">{v}</text>'
        for v in range(0, ceiling + 1, step) for y in [bottom - v / ceiling * (bottom - top)])
    marks = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{TEXT}" stroke="{PINK}" stroke-width="3"/>'
        f'<text x="{x:.1f}" y="{bottom + 34}" font-size="18" fill="{SOFT}" text-anchor="middle">{name}</text>'
        for x, y, (name, _) in zip(xs, ys, months))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 356" {FONT} role="img" '
            f'aria-label="Contributions per month: {", ".join(f"{m} {n}" for m, n in months)}">'
            f'<defs><linearGradient id="l"><stop stop-color="{LAVENDER}"/><stop offset=".5" stop-color="{PINK}"/><stop offset="1" stop-color="{PEACH}"/></linearGradient>'
            f'<linearGradient id="f" x2="0" y2="1"><stop stop-color="{PINK}" stop-opacity=".45"/><stop offset="1" stop-color="{LAVENDER}" stop-opacity=".04"/></linearGradient></defs>'
            f'<rect x="1" y="1" width="998" height="354" rx="22" fill="{BG}" stroke="#4B2F6B" stroke-width="2"/>'
            f'<text x="500" y="46" font-size="22" font-weight="600" fill="{TEXT}" text-anchor="middle">Contributions per month</text>{grid}'
            f'<path d="{line}L{right} {bottom}L{left} {bottom}Z" fill="url(#f)"/><path d="{line}" fill="none" stroke="url(#l)" stroke-width="5" stroke-linecap="round"/>{marks}</svg>')


def write(days, repos, today):
    (ASSETS / "stats.svg").write_text(stats_svg(days, repos), encoding="utf-8")
    (ASSETS / "activity.svg").write_text(activity_svg(by_month(days, today)), encoding="utf-8")


if __name__ == "__main__":
    write(*fetch(os.environ["GITHUB_REPOSITORY_OWNER"], os.environ["GITHUB_TOKEN"]), dt.date.today())
