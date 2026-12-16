"""The cover: the Call Sheet is there and the pop-up farmer is gone."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"


def test_cover_has_call_sheet_and_no_farmer(engine):
    app = AppTest.from_file(str(APP), default_timeout=240)
    app.run()
    assert not app.exception, [e.message for e in app.exception]
    assert any(s.value.startswith("Start in ") for s in app.subheader)
    assert not [t for t in app.sidebar.toggle if "farmer" in t.label.lower()]


def test_cover_shows_sallys_brief_word_for_word(engine):
    brief = (APP.parent / "briefs" / "stakeholder-email.md").read_text().strip()
    app = AppTest.from_file(str(APP), default_timeout=240)
    app.run()
    assert not app.exception, [e.message for e in app.exception]
    shown = " ".join(" ".join(m.value.split()) for m in app.markdown)
    for paragraph in brief.split("\n\n"):
        assert " ".join(paragraph.split()) in shown
