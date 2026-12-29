"""python3 scripts/test_generate.py  — offline check: empty and busy data both render valid, self-contained SVGs."""
import datetime as dt
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import generate as g


def data(n, msg):
    start = dt.date(2025, 12, 28)
    days = [((start + dt.timedelta(i)).isoformat(), n * (i % 5)) for i in range(367)]
    return dict(today="2026-12-29", followers=n, public_repos=n, stars=n, commits=n, contributions=sum(v for _, v in days),
                days=days, years={2025: n, 2026: n * 9}, langs={"Java": n * 100} if n else {},
                activity=[dict(repo="r" * 60, url="https://github.com/a/b", sha="abc1234", date="2026-12-29", msg=msg)] if n else [],
                repos={"Portfolio": dict(pushed="2026-12-29", stars=n)})


for d in (data(0, ""), data(99999, '<script>"&@x [y] ' * 20)):
    with tempfile.TemporaryDirectory() as tmp:
        g.render(d, Path(tmp))
        files = list(Path(tmp, "assets").glob("*.svg"))
        assert len(files) == (5 + len(g.PROJECTS)) * 4, len(files)
        for f in files:
            s = f.read_text("utf-8")
            ET.fromstring(s)
            assert "<script" not in s and "href=" not in s and "@import" not in s, f.name
        # the headline says 2,000 requests: 1,999 refused dots plus the one winner
        for name in ("hero-dark.svg", "hero-mobile-dark.svg"):
            assert Path(tmp, "assets", name).read_text("utf-8").count("h0") == 1999, name
        readme = Path(tmp, "README.md").read_text("utf-8")
        assert "<script" not in readme
        for f in files:
            assert f"assets/{f.name}" in readme, f.name
print("ok")
