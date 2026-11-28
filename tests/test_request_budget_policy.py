import pytest

from luna.mvp.config import ConfigError, MvpConfig


def _env(tmp_path, **extra):
    env = {"LUNA_STATE_DIR": str(tmp_path)}
    env.update(extra)
    return env


def test_default_budget_is_sixty_per_minute(tmp_path):
    cfg = MvpConfig.from_env(_env(tmp_path))
    assert cfg.request_budget_per_minute == 60


def test_budget_can_be_lowered_but_not_raised_above_sixty(tmp_path):
    assert MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="20")).request_budget_per_minute == 20
    with pytest.raises(ConfigError):
        MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="61"))
    with pytest.raises(ConfigError):
        MvpConfig.from_env(_env(tmp_path, LUNA_REQUEST_BUDGET_PER_MINUTE="0"))
