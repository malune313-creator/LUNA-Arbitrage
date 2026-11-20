import pytest
from luna.opportunities import OpportunityAdmission
from luna.recurrence import RecurrencePolicy, RecurrenceTracker

def tracker(max_repeats=3, cooldown=1000):
    return RecurrenceTracker(RecurrencePolicy(max_repeats, cooldown))

def test_first_evaluation_allowed():
    t = tracker()
    assert t.may_reevaluate("r1", "s1", 0, OpportunityAdmission()) == (True, "FIRST_EVALUATION")

def test_same_snapshot_is_denied_after_completion():
    t = tracker()
    t.record_completion("r1", "s1", 0)
    ok, reason = t.may_reevaluate("r1", "s1", 5000, OpportunityAdmission())
    assert not ok and reason == "SAME_SNAPSHOT_NO_NEW_EVIDENCE"

def test_new_snapshot_after_cooldown_is_allowed():
    t = tracker(cooldown=1000)
    t.record_completion("r1", "s1", 0)
    assert t.may_reevaluate("r1", "s2", 1500, OpportunityAdmission()) == (True, "NEW_EVIDENCE")

def test_cooldown_blocks_new_snapshot():
    t = tracker(cooldown=1000)
    t.record_completion("r1", "s1", 0)
    ok, reason = t.may_reevaluate("r1", "s2", 500, OpportunityAdmission())
    assert not ok and reason == "COOLDOWN"

def test_repeat_limit_is_enforced():
    t = tracker(max_repeats=2, cooldown=0)
    t.record_completion("r1", "s1", 0)
    t.record_completion("r1", "s2", 1)
    ok, reason = t.may_reevaluate("r1", "s3", 10, OpportunityAdmission())
    assert not ok and reason == "REPEAT_LIMIT_REACHED"

def test_unreconciled_route_is_denied():
    t = tracker()
    adm = OpportunityAdmission()
    adm.mark_unreconciled("r1")
    ok, reason = t.may_reevaluate("r1", "s1", 0, adm)
    assert not ok and reason == "ROUTE_UNRECONCILED"

def test_missing_identity_is_denied():
    assert tracker().may_reevaluate("", "s1", 0, OpportunityAdmission())[0] is False

def test_invalid_policy_fails():
    with pytest.raises(ValueError):
        RecurrencePolicy(0, 0)
    with pytest.raises(ValueError):
        RecurrencePolicy(1, -1)
