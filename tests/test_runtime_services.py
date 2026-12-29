from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from services.solar_hourly import parse_hourly_specific_pv
from services.solar_resource import parse_monthly_specific_yield


@pytest.mark.parametrize("bad", ["NaN", "inf", True])
def test_invalid_production_is_rejected(bad):
  with pytest.raises(ValueError):
    parse_hourly_specific_pv({"outputs": {"hourly": [
        {"time": "20250101:1200", "P": bad}
    ]}})
  with pytest.raises(ValueError):
    parse_monthly_specific_yield({"outputs": {"monthly": {"fixed": [
        {"month": m, "E_d": bad} for m in range(1, 13)
    ]}}})


@pytest.mark.parametrize("monthly", [False, True])
def test_outage_keeps_independent_analysis(monthly):
  with (
      patch("services.market_data.fetch_tcmb_eur", return_value=(55.5, False)),
      patch("services.market_data.fetch_aytemiz_diesel", return_value=(81.81, False)),
      patch("services.solar_resource.fetch_pvgis_monthly_specific_yield",
            side_effect=None if monthly else TimeoutError,
            return_value=dict.fromkeys(range(1, 13), 4.0)),
      patch("services.solar_hourly.fetch_pvgis_hourly_specific_pv",
            side_effect=TimeoutError),
      patch("calculations.fleet.calculate_fleet") as fleet,
  ):
    app = AppTest.from_file("../app.py").run(timeout=20)
    assert not app.exception
    assert any("Ön Boyutlandırma" in s.value for s in app.subheader)
    assert any("PVGIS" in w.value for w in app.warning)
    fleet.assert_not_called()


def test_pvgis_cache_does_not_mix_coordinates_or_cache_html():
  import json
  from io import BytesIO
  from services.solar_resource import fetch_pvgis_monthly_specific_yield as fetch

  def response(value):
    return BytesIO(json.dumps({"outputs": {"monthly": {"fixed": [
        {"month": m, "E_d": value} for m in range(1, 13)
    ]}}}).encode())

  fetch.clear()
  try:
    with patch("services.solar_resource.urlopen", side_effect=[
        BytesIO(b"<!DOCTYPE html>Outage"), response(4), response(5),
    ]) as network:
      with pytest.raises(ValueError, match="HTML"):
        fetch(36, 28)
      trace = []
      assert fetch(36, 28, _trace=trace)[1] == 4
      assert trace
      trace = []
      assert fetch(36, 28, _trace=trace)[1] == 4
      assert not trace
      assert fetch(36, 29)[1] == 5
      assert network.call_count == 3
  finally:
    fetch.clear()


def test_complete_hourly_profile_and_rerun():
  from datetime import datetime, timedelta
  from io import BytesIO
  import json
  from services import solar_hourly, solar_resource

  def reply(request, timeout):
    if "seriescalc" in request.full_url:
      start = datetime(2020, 1, 1)
      outputs = {"hourly": [
          {"time": (start + timedelta(hours=h)).strftime("%Y%m%d:%H%M"),
           "P": 500 if 8 <= h % 24 < 16 else 0}
          for h in range(35064)
      ]}
    else:
      outputs = {"monthly": {"fixed": [
          {"month": m, "E_d": 4} for m in range(1, 13)
      ]}}
    return BytesIO(json.dumps({"outputs": outputs}).encode())

  def clear():
    solar_hourly.fetch_pvgis_hourly_specific_pv.clear()
    solar_resource.fetch_pvgis_monthly_specific_yield.clear()

  clear()
  try:
    with (
        patch("services.market_data.fetch_tcmb_eur", return_value=(55.5, True)),
        patch("services.market_data.fetch_aytemiz_diesel", return_value=(81.81, True)),
        patch.object(solar_resource, "urlopen", side_effect=reply) as monthly,
        patch.object(solar_hourly, "urlopen", side_effect=reply) as hourly,
    ):
      app = AppTest.from_file("../app.py").run(timeout=30)
      assert not app.exception and not app.error
      assert any("saatlik profil · canlı" in x.value for x in app.caption)
      app.number_input(key="market_eur").set_value(61.0).run(timeout=30)
      assert not app.exception and not app.error
      assert any("saatlik profil · önbellek" in x.value for x in app.caption)
      assert any("TCMB — manuel" in x.value for x in app.caption)
      assert monthly.call_count == hourly.call_count == 1
  finally:
    clear()
