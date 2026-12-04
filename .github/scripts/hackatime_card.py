"""Draw a coding-time card from public Hackatime stats, styled to match the 3D calendar.

If Hackatime can't be reached this fails, and the README keeps showing the last card.

usage: python3 hackatime_card.py <out.svg>
"""
import json
import os
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape

USER = os.environ.get("USERNAME", "Chetan-boi")
API = f"https://hackatime.hackclub.com/api/v1/users/{USER}"
IST = timezone(timedelta(hours=5, minutes=30))
DAYS = 30
W, H = 840, 216


def fetch(path):
    req = urllib.request.Request(f"{API}/{path}", headers={"User-Agent": "profile-readme-card"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def short(seconds):
    """3900 -> '1h 5m', 300 -> '5m'"""
    hours, minutes = divmod(int(seconds) // 60, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def pick_languages(languages):
    """Choose which languages the card shows, at most 5.

    `languages` is sorted by time, most first. Each one is a dict like
    {"name": "C++", "total_seconds": 52302, "color": "#f34b7d"}
    """
    skip = {"Other", "Markdown"}
    return [lang for lang in languages if lang["name"] not in skip][:5]


def text(x, y, cls, s, anchor="start"):
    return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{escape(str(s))}</text>'


def draw_stats(total, first_day):
    hours, minutes = divmod(int(total) // 60, 60)
    return [
        text(28, 40, "t", "Coding time"),
        f'<text x="28" y="126"><tspan class="big">{hours}</tspan><tspan class="unit" dx="3">h</tspan>'
        f'<tspan class="big" dx="9">{minutes}</tspan><tspan class="unit" dx="3">m</tspan></text>',
        text(28, 152, "l", f"since {first_day:%b} {first_day.day}"),
    ]


def draw_days(per_day, today):
    """One bar per day, oldest on the left, growing up from the baseline."""
    left, base, step, height = 256, 176, 10.4, 112
    days = [today - timedelta(days=i) for i in reversed(range(DAYS))]
    peak = max((per_day[d] for d in days), default=0) or 1
    out = [text(left, 40, "t", f"Last {DAYS} days"),
           text(round(left + DAYS * step - 3.4), 40, "l", short(sum(per_day[d] for d in days)), "end")]
    for i, d in enumerate(days):
        h = max(3, per_day[d] / peak * height)
        cls = "bar" if per_day[d] else "bar off"
        out.append(f'<rect class="{cls}" style="animation-delay:{i * 25}ms" x="{left + i * step:.1f}" '
                   f'y="{base - h:.1f}" width="7" height="{h:.1f}" rx="2"/>')
    out.append(text(left, 194, "l", f"{days[0]:%b} {days[0].day}"))
    out.append(text(round(left + DAYS * step - 3.4), 194, "l", "today", "end"))
    return out


def draw_languages(languages):
    """Bars are relative to the top language. Hackatime's language times overlap, so they
    don't add up to the total and percentages would be misleading."""
    left, width = 612, 200
    out = [text(left, 40, "t", "Languages")]
    peak = max((lang["total_seconds"] for lang in languages), default=0) or 1
    for i, lang in enumerate(languages[:5]):
        y = 68 + i * 30
        w = max(4, lang["total_seconds"] / peak * width)
        out += [text(left, y, "lang", lang["name"]),
                text(left + width, y, "l", short(lang["total_seconds"]), "end"),
                f'<rect class="track" x="{left}" y="{y + 7}" width="{width}" height="5" rx="2.5"/>',
                f'<rect class="fill" style="animation-delay:{300 + i * 90}ms" x="{left}" y="{y + 7}" '
                f'width="{w:.1f}" height="5" rx="2.5" fill="{escape(lang.get("color") or "#8b949e")}"/>']
    return out


STYLE = """
text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
.t{font-size:15px;font-weight:600;fill:#e6edf3}
.l{font-size:13px;fill:#8b949e}
.lang{font-size:13px;font-weight:600;fill:#e6edf3}
.big{font-size:50px;font-weight:700;fill:#3fb950;letter-spacing:-1.5px}
.unit{font-size:20px;font-weight:600;fill:#8b949e}
.card{fill:none;stroke:#30363d}
.rule{stroke:#30363d}
.bar{fill:#3fb950;transform-box:fill-box;transform-origin:bottom;animation:up .6s cubic-bezier(.2,.8,.2,1) backwards}
.off,.track{fill:#30363d}
.fill{transform-box:fill-box;transform-origin:left;animation:across .8s cubic-bezier(.2,.8,.2,1) backwards}
@keyframes up{from{transform:scaleY(0)}}
@keyframes across{from{transform:scaleX(0)}}
@media (prefers-reduced-motion:reduce){.bar,.fill{animation:none}}
@media (prefers-color-scheme:light){
.t,.lang{fill:#1f2328}.l,.unit{fill:#59636e}.big,.bar{fill:#1a7f37}
.off,.track{fill:#d1d9e0}.card,.rule{stroke:#d1d9e0}}
"""


def main(out_path):
    stats = fetch("stats")["data"]
    spans = fetch("heartbeats/spans")["spans"]

    per_day = Counter()
    for span in spans:
        per_day[datetime.fromtimestamp(span["start_time"], IST).date()] += span["duration"]
    if not per_day or not stats["total_seconds"]:
        sys.exit("Hackatime returned no activity, keeping the old card")

    total = stats["total_seconds"]
    parts = [
        f'<rect class="card" x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10"/>',
        '<path class="rule" d="M226 28V188M590 28V188"/>',
        *draw_stats(total, min(per_day)),
        *draw_days(per_day, datetime.now(IST).date()),
        *draw_languages(pick_languages(stats["languages"])),
    ]
    label = f"{short(total)} of coding tracked on Hackatime"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
                f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title><style>{STYLE}</style>\n'
                + "\n".join(parts) + "\n</svg>\n")
    print(f"wrote {out_path}: {label}")


if __name__ == "__main__":
    main(sys.argv[1])
