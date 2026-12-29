"""Synthetic scenarios sharing a fixed first-year budget and exchange rate."""

import pytest

from calculations.economics import calculate_vessel_economics
from calculations.fleet import calculate_fleet
from calculations.grant_program import calculate_first_year_grant_program
from calculations.vessel_physics import calc_calibrated_vessel_physics
from config.vessel_factory import build_vessel_specs


@pytest.mark.parametrize(
    "v1,v3,investment,need,allocated,equity",
    [
        # V3 remains underfunded. Even though a V1 fits, it must wait.
        (1, 2, 25_999_530, 17_299_738, 6_999_993, 2_999_997),
        # All V3 funded, allowing one V1 to receive support.
        (2, 1, 21_999_090, 13_599_497, 10_299_745, 5_699_795),
    ],
)
def test_fleet_and_first_year_financial_reconciliation(
    v1, v3, investment, need, allocated, equity,
):
  specs = build_vessel_specs(108100, 144140, 180180, 55.5)
  counts = dict.fromkeys(specs, 0)
  counts.update(v1=v1, v3=v3)
  fleet = calculate_fleet(specs, counts, 6.0, 35.0, 8.0, 180)
  assert fleet.fleet_total_cost == investment
  assert fleet.fleet_total_grant == need
  assert fleet.fleet_total_capex == investment - need

  net_cost = 0
  for key in ("v1", "v3"):
    spec = specs[key]
    physics = calc_calibrated_vessel_physics(spec, 6.0, 35.0, 8.0)
    vessel = calculate_vessel_economics(spec, physics, 55.5, 81.81, 3.5, 180)
    assert vessel.grant_amount == fleet.grants_per_type[key]
    assert vessel.old_diesel_cost == pytest.approx(vessel.old_diesel_consumption * 81.81)
    assert vessel.new_elec_cost == pytest.approx(vessel.grid_electricity_consumption * 3.5)
    savings = vessel.old_total_annual - vessel.new_total_annual
    assert vessel.payback_seasons * savings == pytest.approx(vessel.net_capex)
    net_cost += counts[key] * vessel.net_capex
  assert net_cost == fleet.fleet_total_capex

  budget = 11_000_000
  year = calculate_first_year_grant_program(
      specs, counts, fleet.grants_per_type, ministry_budget_tl=budget,
  )
  assert year.funded_by_type["v3"] == 1
  assert year.funded_by_type["v1"] == v1 - 1
  assert year.allocated_grant_tl == allocated
  assert year.required_owner_equity_tl == equity
  assert year.unlocked_investment_tl == allocated + equity
  assert year.remaining_budget_tl == budget - allocated
  assert year.budget_coverage_ratio == pytest.approx(budget / need)
  assert year.allocated_coverage_ratio == pytest.approx(allocated / need)
