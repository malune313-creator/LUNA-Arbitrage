from luna.rate_policy import ORDER_ONE_MINUTE_CAP, ORDER_TEN_MINUTE_CAP, OrderPlacementGuard


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def test_one_minute_cap_blocks_the_thirty_first_placement_in_a_minute():
    c = Clock()
    g = OrderPlacementGuard(c)
    for _ in range(ORDER_ONE_MINUTE_CAP):
        assert g.try_place() == (True, "OK")
    assert g.try_place() == (False, "ONE_MINUTE_CAP_REACHED")


def test_ten_minute_cap_applies_across_minutes():
    c = Clock()
    g = OrderPlacementGuard(c)
    placed = 0
    for minute in range(10):
        c.t = minute * 60.0
        for _ in range(ORDER_ONE_MINUTE_CAP):
            ok, _ = g.try_place()
            placed += ok
    assert placed == ORDER_TEN_MINUTE_CAP
    # At 599 s the last minute is already full (30), so the one-minute cap reports first.
    c.t = 9 * 60.0 + 59
    assert g.try_place() == (False, "ONE_MINUTE_CAP_REACHED")
    # Once the first minute's placements leave the ten-minute window, capacity returns.
    c.t = 600.0
    assert g.try_place() == (True, "OK")


def test_ten_minute_cap_never_binds_before_the_one_minute_cap():
    """Any 600 s holds ten disjoint 60 s blocks, each at most 30, so 300 per 600 s always holds.

    The ten-minute cap is therefore redundant under the one-minute cap. Kept as a second check.
    """
    c = Clock()
    g = OrderPlacementGuard(c)
    stamps = []
    for t in range(0, 1200):  # one attempt per second for 20 minutes
        c.t = float(t)
        ok, reason = g.try_place()
        assert reason != "TEN_MINUTE_CAP_REACHED"
        if ok:
            stamps.append(t)
    for start in range(0, 1200 - 600 + 1):
        assert sum(1 for x in stamps if start <= x < start + 600) <= ORDER_TEN_MINUTE_CAP


def test_window_frees_capacity_after_it_passes():
    c = Clock()
    g = OrderPlacementGuard(c)
    for _ in range(ORDER_ONE_MINUTE_CAP):
        g.try_place()
    c.t = 61.0
    assert g.try_place() == (True, "OK")


def test_refused_placement_is_not_recorded():
    c = Clock()
    g = OrderPlacementGuard(c)
    for _ in range(ORDER_ONE_MINUTE_CAP):
        g.try_place()
    before = len(g._ten)
    g.try_place()
    assert len(g._ten) == before
