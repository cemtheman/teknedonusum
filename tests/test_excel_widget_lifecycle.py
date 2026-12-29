"""Exercise actual upload callbacks independently of downstream solar data."""

from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from tests.test_fleet_inventory_analysis import _excel_bytes
from tests.test_phase1_journey_demand_excel_import import _row, _workbook_bytes
from ui import inputs


def _inventory(membership):
    return _excel_bytes(
        [["Yolcu Motoru", membership]],
        headers=["Tekne Cinsi", "Kooperatif Üyeliği"],
    ).getvalue()


def test_excel_upload_replacement():
    journey = _workbook_bytes([_row()]).getvalue()
    with (
        patch.object(inputs, "build_season_solar_resource",
                     side_effect=lambda *args, **kwargs: st.stop()),
        patch.object(inputs, "load_and_analyze_inventory_excel",
                     wraps=inputs.load_and_analyze_inventory_excel) as parse,
    ):
        app = AppTest.from_string(
            "from ui.inputs import render_sidebar\nrender_sidebar(40, True, 50, True)"
        ).run()
        assert not app.exception
        app.file_uploader[0].upload("test.xlsx", _inventory("Evet"))
        app.file_uploader[1].upload("demand.xlsx", journey).run()
        assert not app.exception
        assert not app.session_state["fleet_inventory_plan_active"]
        assert len(app.session_state["journey_demand_periods"]) == 1
        app.checkbox(key="inventory_plan_active").check().run()
        assert app.session_state["fleet_inventory_plan_active"]
        assert parse.call_count == 1

        app.file_uploader[0].upload("test.xlsx", _inventory("Hayır")).run()
        assert not app.session_state["fleet_inventory_plan_active"]
        assert app.session_state["fleet_inventory_allocation"].non_member_vessels == 1
        assert parse.call_count == 2

        app.file_uploader[0].upload("bad.xlsx", b"corrupt").run()
        assert not app.exception
        assert app.session_state["fleet_inventory_analysis"] is None
        assert app.session_state["fleet_inventory_allocation"] is None
        assert len(app.session_state["journey_demand_periods"]) == 1

        app.file_uploader[0].clear()
        app.file_uploader[1].clear().run()
        assert not app.exception
        assert app.session_state["fleet_inventory_analysis"] is None
        assert app.session_state["journey_demand_periods"] is None
