from __future__ import annotations

import json
import re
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


def test_report_has_numbered_sections_and_as_is_to_be_schema():
    html = (REPORT / "index.html").read_text()

    for section in (
        "01 / OVERVIEW",
        "02 / SOLUTION CHANGE",
        "03 / REACTIVE WORKFLOW",
        "04 / EVIDENCE",
        "05 / EXPERIMENTS",
        "06 / REMAINING LIMITS",
    ):
        assert section in html
    assert "As-is → to-be." in html
    assert "AS-IS · BEFORE PR #7" in html
    assert "TO-BE · THIS PR" in html
    assert "Unchanged foundations" in html


def test_animated_example_has_components_controls_and_twelve_public_steps():
    html = (REPORT / "index.html").read_text()
    javascript = (REPORT / "app.js").read_text()

    assert "fac291d_1" in html
    assert "How many unique songs are there across my Spotify" in html
    assert 'data-example="previous"' in html
    assert 'data-example="play"' in html
    assert 'data-example="next"' in html
    assert 'id="example-progress" type="range" min="0" max="11"' in html
    for component in ("validator", "bridge", "runner", "engine", "model", "world"):
        assert f'data-component="{component}"' in html
    transitions = re.findall(r'from: "([^"]+)", to: "([^"]+)"', javascript)
    assert len(transitions) == 12
    allowed = {"validator", "bridge", "runner", "engine", "model", "world"}
    assert all(source in allowed and target in allowed for source, target in transitions)
    assert 'The deferred final is not released yet.' in javascript
    assert '"answer": "81"' in javascript
    assert "window.setInterval" in javascript
