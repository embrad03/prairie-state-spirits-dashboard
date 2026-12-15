"""Screen 1 map: every county's sales and change equal an independent SQL answer,
zoom is off, and the cover has no map."""

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from dashboard import charts, db, metrics
from tests.conftest import county_changes

APP = Path(__file__).resolve().parent.parent / "streamlit_app.py"

BY_COUNTY_SQL = """
    WITH by_store AS (SELECT store_no, SUM(sale_dollars) AS sales FROM sales GROUP BY store_no)
    SELECT co.county_name AS name, SUM(b.sales)::float8 AS sales
    FROM by_store b
    JOIN store st USING (store_no)
    JOIN county co USING (county_fips)
    GROUP BY co.county_name
"""


def maps(app):
    specs = [json.loads(chart.proto.spec) for chart in app.get("plotly_chart")]
    return [s for s in specs if s["data"][0]["type"] == "choropleth"]


def signed(value):
    return ("+" if value >= 0 else "") + charts.fmt(value, "money")


def test_map_ties_to_sales_records(engine):
    app = AppTest.from_file(str(APP), default_timeout=240)
    app.run()
    assert not maps(app)  # the cover opens first, without a map
    app.sidebar.radio[0].set_value("Revenue").run()
    assert not app.exception, [e.message for e in app.exception]

    (drawn,) = maps(app)
    hover = {row[0]: row[1:] for trace in drawn["data"] if trace["type"] == "choropleth"
             for row in trace["customdata"]}
    sales = metrics.read_sql(db.get_engine(), BY_COUNTY_SQL)
    changes = county_changes(engine)  # biggest drop first
    change_of = dict(changes)
    assert len(hover) == 99
    for name, total in zip(sales["name"], sales["sales"]):
        assert hover[name.title()] == [charts.fmt(total, "money"), signed(change_of[name])]

    assert drawn["layout"]["dragmode"] is False
    assert not [s for s in app.subheader if s.value.startswith("Biggest ")]
