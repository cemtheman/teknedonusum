"""Synthetic three-day seasons with two actual sailing days."""

from datetime import date

import pytest

from calculations.fleet_energy_balance import build_fleet_energy_balance
from calculations.vessel_hourly_energy import build_vessel_hourly_energy_balance
from config.vessels import BASE_VESSEL_SPECS


@pytest.mark.parametrize("counts", [
    {"v1": 1, "v3": 2},
    {"v1": 2, "v3": 1},
    {"v2": 2, "v4_24": 1, "v4_32": 2},
])
def test_hourly_fleet_conserves_energy_and_offsets_only_operated_diesel(counts):
    profiles = {"v1": "v1", "v2": "v2", "v3": "v3", "v4_24": "v1", "v4_32": "v2"}
    scenario = dict(
        cruise_speed=6.0,
        daily_miles=35.0,
        season_start=date(2026, 6, 1),
        season_end=date(2026, 6, 3),
        operating_days=2,
        typical_hourly_specific_pv={
            (6, day, hour): 0.25 if 8 <= hour <= 17 else 0.0
            for day in (1, 2, 3) for hour in range(24)
        },
    )
    fleet = build_fleet_energy_balance(
        BASE_VESSEL_SPECS, counts, sun_hours=None, **scenario
    )
    solar = shore = propulsion = diesel_litres = 0.0
    for key, count in counts.items():
        profile = profiles[key]
        spec = BASE_VESSEL_SPECS[profile]
        result = build_vessel_hourly_energy_balance(
            vessel_id=profile, spec=spec, **scenario
        )
        assert result.pv_balance_error_kwh == pytest.approx(0.0, abs=1e-9)
        assert result.propulsion_balance_error_kwh == pytest.approx(0.0, abs=1e-9)
        assert result.battery_balance_error_kwh == pytest.approx(0.0, abs=1e-9)
        solar += result.season_solar_generation_kwh * count
        shore += result.normalized_shore_energy_kwh * count
        propulsion += result.season_propulsion_kwh * count
        exponent = 3.3 if profile == "v1" else 2.85
        diesel_litres += count * spec["merged"] * 30 * 0.6**exponent * (35 / 6) * 2

    assert fleet.annual_solar_kwh == pytest.approx(solar)
    assert fleet.annual_grid_kwh == pytest.approx(shore)
    assert fleet.daily_propulsion_kwh * 3 == pytest.approx(propulsion)
    assert fleet.total_co2_reduction_tonnes == pytest.approx(
        (diesel_litres * 2.68 - shore * 0.44) / 1000
    )
