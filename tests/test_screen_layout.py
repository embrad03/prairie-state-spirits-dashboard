"""Numbers first (issue #6, AC-20).

On Revenue, Growth, Big stores and Categories, the takeaway and the headline
tiles come first under the question banner: no photo strip above them, and the
screen's animation sits below the tiles. The Growth barrel rolls once and stops.

Each test opens the real app, picks a screen, and reads the page top to bottom.
"""

import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"
SCREENS = ["Revenue", "Growth", "Big stores", "Categories"]


def _flatten(block, out):
    """Every element in page order as (type, text). The takeaway box counts as
    one item, so its own sentence is not mistaken for a section headline."""
    for child in block.children.values():
        text = str(getattr(child, "value", "") or child.proto)
        if hasattr(child, "children") and "takeaway" not in text:
            _flatten(child, out)
        else:
            out.append((child.type, text))
    return out


def _is_style(item) -> bool:
    kind, text = item
    return kind == "markdown" and text.lstrip().startswith("<style") and 'class="art"' not in text


def _is_animation(item) -> bool:
    kind, text = item
    return (kind == "markdown" and 'class="art"' in text) or (kind == "bidi_component" and "drag-" in text)


@pytest.fixture(scope="module")
def pages() -> dict[str, list[tuple[str, str]]]:
    """Open each question screen once and keep what is on it, in order."""
    at = AppTest.from_file(str(APP), default_timeout=240)
    at.run()
    assert not at.exception, [e.message for e in at.exception]
    found = {}
    for screen in SCREENS:
        at.sidebar.radio[0].set_value(screen).run()
        assert not at.exception, [e.message for e in at.exception]
        found[screen] = _flatten(at.main, [])
    return found


def _under_banner(items):
    """What follows the question banner, with page-styling blocks left out."""
    kinds = [kind for kind, _ in items]
    assert "info" in kinds, "the question banner is missing"
    return [item for item in items[kinds.index("info") + 1:] if not _is_style(item)]


@pytest.mark.parametrize("screen", SCREENS)
def test_ac20_takeaway_and_tiles_follow_banner_on_each_screen(pages, screen):
    after = _under_banner(pages[screen])
    kind, text = after[0]
    assert kind == "flex_container" and "takeaway" in text, (
        f"{screen}: the first thing under the banner is a {kind}, not the takeaway")
    # The headline tiles come next: the metrics before the first section headline or chart.
    tiles = []
    for kind, _ in after[1:]:
        if kind in ("subheader", "plotly_chart"):
            break
        if kind == "metric":
            tiles.append(kind)
    assert len(tiles) >= 3, f"{screen}: expected the headline tiles right after the takeaway, found {len(tiles)}"


@pytest.mark.parametrize("screen", SCREENS)
def test_ac20_no_photo_strip_on_question_screens(pages, screen):
    for kind, text in pages[screen]:
        assert 'class="strip"' not in text, f"{screen}: the photo strip is still on the screen"
        # The sidebar menu's glass icons are small SVG drawings (data:image/svg+xml), not photos.
        assert "data:image/jpeg" not in text and "<img" not in text, f"{screen}: a photo is still on the screen"


@pytest.mark.parametrize("screen", SCREENS)
def test_ac20_animation_after_tiles_on_each_screen(pages, screen):
    after = _under_banner(pages[screen])
    animation = next((n for n, item in enumerate(after) if _is_animation(item)), None)
    assert animation is not None, f"{screen}: the screen's animation is missing"
    metrics_before = [n for n, (kind, _) in enumerate(after[:animation]) if kind == "metric"]
    assert len(metrics_before) >= 3, f"{screen}: the animation comes before the headline tiles"


def test_ac20_barrel_animation_plays_once(pages):
    css = " ".join(text for kind, text in pages["Growth"] if kind == "markdown")
    rules = re.findall(r"\.crawl(?:-spin)?\s*\{[^}]*\}", css)
    assert len(rules) == 2, f"expected the barrel and its spin rules, found {rules}"
    for rule in rules:
        assert "infinite" not in rule and "alternate" not in rule, f"the barrel keeps rolling: {rule}"
        assert "forwards" in rule or "both" in rule, f"the barrel would snap back after it stops: {rule}"
