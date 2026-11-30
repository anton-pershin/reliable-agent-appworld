from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "issue6-fenced-accuracy"


class ReportParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.assets = []
        self.external_assets = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if values.get("id"):
            self.ids.append(values["id"])
        if tag == "script" and values.get("src"):
            self.assets.append(values["src"])
        if tag == "link" and values.get("rel") == "stylesheet" and values.get("href"):
            self.assets.append(values["href"])
        for asset in self.assets:
            if asset.startswith(("https://", "http://", "//")):
                self.external_assets.append(asset)


def test_report_assets_and_ids_are_local_and_unique():
    parser = ReportParser()
    parser.feed((REPORT / "index.html").read_text())

    assert len(parser.ids) == len(set(parser.ids))
    assert parser.assets == ["styles.css", "app.js"]
    assert parser.external_assets == []
    assert all((REPORT / asset).is_file() for asset in parser.assets)


def test_report_matches_authoritative_full_evidence():
    evidence = json.loads(
        (ROOT / ".internal/investigations/evidence/accuracy-issue6-full-result.json").read_text()
    )
    html = (REPORT / "index.html").read_text()

    assert evidence["run_id"] in html
    assert "191 / 630" in html
    assert "82 / 630" in html
    assert "0.30317" in html
    assert "30.32%" in html
    assert "13.02%" in html
    assert "99 vs 92" in html
    assert "30.09 h" in html
    assert "0.76538" in html
    assert "0.02222" in html


def test_report_motion_and_workflow_accessibility_controls_exist():
    html = (REPORT / "index.html").read_text()
    css = (REPORT / "styles.css").read_text()
    javascript = (REPORT / "app.js").read_text()

    assert 'lang="en"' in html
    assert 'class="skip-link"' in html
    assert 'data-action="toggle-motion"' in html
    assert "One action. One observation." in html
    assert "A trailing final is never reused as stale evidence." in html
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert ".motion-paused" in css
    assert ".reveal { opacity: 1" in css
    assert all("--bar-width" in line for line in html.splitlines() if "data-width=" in line)
    assert "IntersectionObserver" in javascript
    assert "fetch(" not in javascript
