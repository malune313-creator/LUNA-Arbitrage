import pytest

from luna.cycles import ArbitrageCycle, ConversionEdge
from luna.opportunities import OpportunityAdmission, OpportunityInstance


def cycle():
    return ArbitrageCycle((
        ConversionEdge("IRT", "BTC", "BTCIRT"),
        ConversionEdge("BTC", "USDT", "BTCUSDT"),
        ConversionEdge("USDT", "IRT", "USDTIRT"),
    ))


def make_opportunity(ts=1000, config="v1"):
    return OpportunityInstance.create(
        cycle(),
        [("BTCIRT", ts), ("BTCUSDT", ts), ("USDTIRT", ts)],
        config,
    )


def test_same_route_new_snapshot_is_new_opportunity():
    first = make_opportunity(1000)
    later = make_opportunity(1001)
    assert first.route_id == later.route_id
    assert first.opportunity_id != later.opportunity_id


def test_same_snapshot_and_config_are_deduplicated():
    assert make_opportunity() == make_opportunity()


def test_config_version_changes_opportunity_identity():
    assert make_opportunity(config="v1").opportunity_id != make_opportunity(config="v2").opportunity_id


def test_admission_blocks_same_active_instance_but_allows_route_reentry():
    admission = OpportunityAdmission()
    first = make_opportunity(1000)
    later = make_opportunity(1001)
    assert admission.reserve(first)
    assert not admission.reserve(first)
    assert admission.reserve(later)


def test_unreconciled_route_blocks_reentry_until_reconciled():
    admission = OpportunityAdmission()
    candidate = make_opportunity()
    admission.mark_unreconciled(candidate.route_id)
    assert not admission.reserve(candidate)
    admission.reconcile(candidate.route_id)
    assert admission.reserve(candidate)


def test_invalid_snapshot_versions_rejected():
    with pytest.raises(ValueError):
        OpportunityInstance.create(cycle(), [("BTCIRT", 0)], "v1")
