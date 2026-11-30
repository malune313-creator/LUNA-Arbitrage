import pytest

from luna.mvp.config import ConfigError, MvpConfig


def _env(tmp_path, **extra):
    env = {"LUNA_STATE_DIR": str(tmp_path)}
    env.update(extra)
    return env


def test_default_is_the_order_book_maximum_and_poll_is_one_second(tmp_path):
    cfg = MvpConfig.from_env(_env(tmp_path))
    assert cfg.request_budget_per_minute == 300
    assert float(cfg.poll_seconds) == 1.0


def test_budget_can_be_lowered_but_not_raised_above_maximum(tmp_path):
    assert MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="20")).request_budget_per_minute == 20
    with pytest.raises(ConfigError):
        MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="301"))
    with pytest.raises(ConfigError):
        MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="0"))
