"""Static accessibility audit of the rendered shell and client script.

These checks do not replace a browser audit (axe or Lighthouse), but they stop the
most common regressions: missing language, unlabeled controls, broken skip links,
and charts with no text alternative.
"""

from html.parser import HTMLParser
from pathlib import Path

import pytest

from marketmate import create_app

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "marketmate" / "static" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "marketmate" / "static" / "css" / "styles.css").read_text(encoding="utf-8")


class _Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang = None
        self.ids = set()
        self.labels_for = set()
        self.controls = []  # (tag, attrs) for inputs/selects/textareas that need a name
        self.live_regions = []
        self.skip_links = []
        self.imgs_without_alt = 0
        self.svgs_without_role = 0
        self.main_present = False
        self._in_label_wrapping = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.html_lang = a.get("lang")
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "label" and "for" in a:
            self.labels_for.add(a["for"])
        if tag == "label":
            self._in_label_wrapping += 1
        if tag in ("input", "select", "textarea"):
            if a.get("type") not in ("hidden", "submit", "button"):
                self.controls.append((tag, a))
        if a.get("aria-live") or a.get("role") in ("status", "alert"):
            self.live_regions.append(a)
        if tag == "a" and str(a.get("href", "")).startswith("#"):
            self.skip_links.append(a["href"][1:])
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt += 1
        if tag == "svg" and "aria-hidden" not in a and "role" not in a:
            self.svgs_without_role += 1
        if tag == "main":
            self.main_present = True

    def handle_endtag(self, tag):
        if tag == "label":
            self._in_label_wrapping -= 1


@pytest.fixture(scope="module")
def audit(tmp_path_factory):
    import os

    os.environ.pop("MARKETMATE_ACCESS_PASSWORD", None)
    os.environ.pop("VERCEL", None)
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path_factory.mktemp("a11y") / "a11y.db"),
            "SEED_DEMO_DATA": True,
        }
    )
    body = app.test_client().get("/").get_data(as_text=True)
    parser = _Audit()
    parser.feed(body)
    return parser


def test_document_declares_english_language(audit):
    assert audit.html_lang == "en"


def test_skip_link_points_to_existing_target(audit):
    assert audit.skip_links, "expected a skip link"
    for target in audit.skip_links:
        assert target in audit.ids


def test_main_landmark_exists(audit):
    assert audit.main_present


def test_every_form_control_has_an_accessible_name(audit):
    unnamed = [
        a.get("id") or a.get("name")
        for _tag, a in audit.controls
        if a.get("id") not in audit.labels_for and not a.get("aria-label")
    ]
    assert unnamed == [], f"controls without a label: {unnamed}"


def test_live_regions_announce_status_and_errors(audit):
    roles = {a.get("role") for a in audit.live_regions}
    assert "status" in roles
    assert "alert" in roles


def test_images_have_alt_text(audit):
    assert audit.imgs_without_alt == 0


def test_decorative_or_labelled_svgs_are_exposed_correctly(audit):
    assert audit.svgs_without_role == 0


def test_chart_has_text_alternative_in_script():
    assert "Screen-reader text alternative" in JS
    assert 'className = \"sr-only\"' in JS or 'className = "sr-only"' in JS


def test_escape_closes_simulator_and_restores_focus():
    assert 'event.key === "Escape"' in JS
    assert "simReturnFocus = document.activeElement" in JS
    assert "closeMetricsSim" in JS


def test_keyboard_focus_and_reduced_motion_styles_are_present():
    assert ":focus-visible" in CSS
    assert "prefers-reduced-motion: reduce" in CSS
