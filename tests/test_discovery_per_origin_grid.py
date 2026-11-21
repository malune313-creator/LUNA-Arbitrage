"""I9: capital grid per origin (each origin's amounts are in its own unit)."""
from decimal import Decimal as D

import pytest

from luna.discovery import DiscoveryConfig, discover
from test_discovery import books, constraints, markets


def test_each_origin_is_priced_only_on_its_own_grid():
    config = DiscoveryConfig(capital_grids={"USDT": (D("1"),)})
    result = discover(markets(), books(), constraints(), config)
    usdt_routes = [r for r in result.priced if r.origin == "USDT"]
    assert usdt_routes, "a USDT-origin triangle must be priced"
    assert all(r.best_amount == D("1") for r in usdt_routes)
    assert all(r.capacity <= D("1") for r in usdt_routes)


def test_origin_without_own_grid_uses_default_grid():
    config = DiscoveryConfig(capital_grids={"USDT": (D("1"),)})
    assert config.grid_for("IRT") == config.capital_grid
    assert config.grid_for("USDT") == (D("1"),)


@pytest.mark.parametrize("bad", [{"XYZ": (D("1"),)}, {"USDT": ()}, {"USDT": (D("0"),)}])
def test_invalid_per_origin_grids_are_rejected(bad):
    with pytest.raises(ValueError):
        DiscoveryConfig(capital_grids=bad)
