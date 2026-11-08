import pytest
from luna.cycle_state import CycleEventConflict,CycleState,CycleStateError,CycleVersionConflict,PaperCycleStore

def test_lifecycle_and_append_only_history(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); assert s.create("c1","o1","r1").state is CycleState.CREATED
 s.transition("c1","e1",CycleState.RESERVED,expected_version=0)
 s.transition("c1","e2",CycleState.RUNNING,expected_version=1)
 p=s.transition("c1","e3",CycleState.PARTIALLY_FILLED,expected_version=2,details={"filled":"0.25","asset":"BTC"})
 assert p.details["filled"]=="0.25"
 assert [e[2] for e in s.events("c1")]==["RESERVED","RUNNING","PARTIALLY_FILLED"]

def test_partial_fill_recovery_and_reconciliation(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 s.transition("c1","e1",CycleState.RESERVED,expected_version=0)
 s.transition("c1","e2",CycleState.RUNNING,expected_version=1)
 s.transition("c1","e3",CycleState.PARTIALLY_FILLED,expected_version=2)
 s.transition("c1","e4",CycleState.RUNNING,expected_version=3)
 s.transition("c1","e5",CycleState.NEEDS_RECONCILIATION,expected_version=4)
 assert s.transition("c1","e6",CycleState.COMPLETED,expected_version=5).state is CycleState.COMPLETED

def test_terminal_state_cannot_reopen(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 s.transition("c1","e1",CycleState.REJECTED,expected_version=0)
 with pytest.raises(CycleStateError): s.transition("c1","e2",CycleState.RUNNING,expected_version=1)

def test_optimistic_version_rejects_stale_writer(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 s.transition("c1","e1",CycleState.RESERVED,expected_version=0)
 with pytest.raises(CycleVersionConflict): s.transition("c1","e2",CycleState.RUNNING,expected_version=0)

def test_event_idempotency_and_conflict(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 a=s.transition("c1","e1",CycleState.RESERVED,expected_version=0,details={"x":"1"})
 assert s.transition("c1","e1",CycleState.RESERVED,expected_version=0,details={"x":"1"})==a
 with pytest.raises(CycleEventConflict): s.transition("c1","e1",CycleState.REJECTED,expected_version=0)

def test_persistence_and_cycle_identity(tmp_path):
 path=tmp_path/"c.db"; PaperCycleStore(path).create("c1","o1","r1")
 s=PaperCycleStore(path); assert s.get("c1").state is CycleState.CREATED
 with pytest.raises(CycleEventConflict): s.create("c1","o2","r1")

def test_only_reserved_cycle_can_be_released(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 with pytest.raises(CycleStateError): s.transition("c1","e1",CycleState.RELEASED,expected_version=0)

def test_event_details_reject_non_string_values(tmp_path):
 s=PaperCycleStore(tmp_path/"c.db"); s.create("c1","o1","r1")
 with pytest.raises(ValueError): s.transition("c1","e1",CycleState.RESERVED,expected_version=0,details={"qty":0.5})
