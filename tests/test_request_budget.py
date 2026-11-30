import pytest
from luna.request_budget import RequestBudgetExceeded, RequestBudgetPolicy, SlidingWindowRequestBudget

class Clock:
    def __init__(self): self.value=0.0
    def __call__(self): return self.value

def test_budget_allows_requests_within_limit_and_expires_old_events():
    clock=Clock(); budget=SlidingWindowRequestBudget(RequestBudgetPolicy(2,10),clock)
    budget.acquire(); budget.acquire()
    clock.value=10.1; budget.acquire()
    budget.acquire()  # window now holds 2 events (10.1 and this one): the next one must be refused
    with pytest.raises(RequestBudgetExceeded): budget.acquire()

def test_budget_rejects_excess_requests_without_sleeping():
    clock=Clock(); budget=SlidingWindowRequestBudget(RequestBudgetPolicy(1,60),clock)
    budget.acquire()
    with pytest.raises(RequestBudgetExceeded): budget.acquire()

def test_budget_rejects_invalid_policy():
    with pytest.raises(ValueError): RequestBudgetPolicy(0,10)
