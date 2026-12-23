"""Issue #8: the county-change and gains-and-losses charts lose their sliders.

Growth always draws 10 gaining and 10 shrinking counties; Categories always
draws the 5 biggest gains and the 5 biggest losses. Each test opens the real
app, reads the chart that is drawn, and compares it with an independent SQL
answer (the same queries the screen tests use) and the figures in spec.md.
"""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import metrics
from tests.test_screen2 import COUNTY_CHANGE_SQL
from tests.test_screen4 import CATEGORY_CHANGE_SQL

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"


def open_screen(name: str) -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=240)
    app.run()
    app.sidebar.radio[0].set_value(name).run()
    assert not app.exception, [e.message for e in app.exception]
    return app


def chart_spec(app: AppTest, position: int) -> dict:
    return json.loads(app.get("plotly_chart")[position].proto.spec)


def shown(spec: dict) -> dict[str, float]:
    """{bar label: dollars} for the horizontal bars in one chart."""
    trace = spec["data"][0]
    xs = trace["x"]
    if isinstance(xs, dict):  # Plotly may pack numbers as base64
        import base64
        import numpy as np
        xs = np.frombuffer(base64.b64decode(xs["bdata"]), dtype=xs["dtype"])
    return {label.upper(): float(x) for label, x in zip(trace["y"], xs)}


def has_slider(spec: dict) -> bool:
    return bool(spec["layout"].get("sliders"))


@pytest.fixture(scope="module")
def growth() -> AppTest:
    return open_screen("Growth")


@pytest.fixture(scope="module")
def categories() -> AppTest:
    return open_screen("Categories")


def test_ac10_county_change_chart_has_no_slider_and_shows_ten_each_side(growth, engine):
    spec = chart_spec(growth, 1)
    assert not has_slider(spec), "The county-change chart has no 'counties shown' slider"

    expected = metrics.read_sql(engine, COUNTY_CHANGE_SQL)  # biggest decline first
    assert (int((expected["change"] > 0).sum()), int((expected["change"] < 0).sum())) == (27, 72)
    assert round(float(expected["change"].sum()), 2) == -6_537_102.55

    bars = shown(spec)
    assert len(bars) == 20, "10 gaining and 10 shrinking counties, always"
    want = list(expected.head(10).itertuples()) + list(expected.tail(10).itertuples())
    for row in want:
        assert bars[row.name.upper()] == pytest.approx(row.change, abs=0.01)
    assert sum(1 for v in bars.values() if v > 0) == 10
    assert sum(1 for v in bars.values() if v < 0) == 10


def test_ac16_gains_chart_has_no_slider_and_shows_five_gains(categories, engine):
    spec = chart_spec(categories, 0)
    assert not has_slider(spec), "The gains-and-losses chart has no slider"

    expected = metrics.read_sql(engine, CATEGORY_CHANGE_SQL).sort_values("change", ascending=False)
    gains = expected.head(5)
    assert list(gains["name"]) == [
        "AMERICAN SCHNAPPS", "STRAIGHT BOURBON WHISKIES", "SCOTCH WHISKIES",
        "AMERICAN CORDIALS & LIQUEUR", "CANADIAN WHISKIES",
    ]
    assert [round(d) for d in gains["change"]] == [715_940, 353_290, 327_336, 324_675, 218_799]

    bars = shown(spec)
    assert sum(1 for v in bars.values() if v > 0) == 5, "Exactly 5 gains are drawn"
    for row in gains.itertuples():
        assert bars[row.name.upper()] == pytest.approx(row.change, abs=0.01)


def test_ac17_losses_shown_with_gains_five_each_side(categories, engine):
    spec = chart_spec(categories, 0)
    assert not has_slider(spec), "The gains-and-losses chart has no slider"

    expected = metrics.read_sql(engine, CATEGORY_CHANGE_SQL).sort_values("change")
    losses = expected.head(5)  # biggest loss first
    assert list(losses["name"]) == [
        "TEMPORARY & SPECIALTY PACKAGES", "100% AGAVE TEQUILA", "AMERICAN VODKAS",
        "COCKTAILS/RTD", "TENNESSEE WHISKIES",
    ]
    assert [round(d) for d in losses["change"]] == [-1_308_536, -1_108_445, -683_723, -489_186, -478_634]

    bars = shown(spec)
    assert len(bars) == 10, "5 gains and 5 losses, always"
    assert sum(1 for v in bars.values() if v < 0) == 5, "Exactly 5 losses are drawn"
    for row in losses.itertuples():
        assert bars[row.name.upper()] == pytest.approx(row.change, abs=0.01)
