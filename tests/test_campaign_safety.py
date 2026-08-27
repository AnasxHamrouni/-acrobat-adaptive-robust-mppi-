"""Campaign safety, envelope, and stop-once helpers (no CAN)."""

from __future__ import annotations

import pytest

from acrobat.campaign.envelope import TravelEnvelope
from acrobat.exceptions import SafetyError
from acrobat.safety import (
    should_emit_campaign_stop,
    validate_campaign_command,
    validate_campaign_plan,
)


def _cmd(**kwargs):
    base = dict(
        max_speed_dps=10.0,
        yaml_max_speed_dps=10.0,
        yaml_min_speed_dps=2.0,
        allow_large_travel=False,
        allow_moderate_speed=False,
    )
    base.update(kwargs)
    return base


def test_large_travel_requires_flag() -> None:
    with pytest.raises(SafetyError, match="allow-large-travel"):
        validate_campaign_command(angle_deg=60.0, speed_dps=2.0, **_cmd())
    validate_campaign_command(
        angle_deg=60.0, speed_dps=2.0, **_cmd(allow_large_travel=True)
    )


def test_moderate_speed_requires_flag() -> None:
    with pytest.raises(SafetyError, match="allow-moderate-speed"):
        validate_campaign_command(angle_deg=10.0, speed_dps=5.0, **_cmd())
    validate_campaign_command(
        angle_deg=10.0, speed_dps=5.0, **_cmd(allow_moderate_speed=True)
    )


def test_yaml_speed_ceiling() -> None:
    with pytest.raises(SafetyError, match="ceiling"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=10.0,
            **_cmd(allow_moderate_speed=True, max_speed_dps=5.0),
        )


def test_does_not_use_yaml_one_deg_cap() -> None:
    validate_campaign_command(
        angle_deg=30.0,
        speed_dps=2.0,
        **_cmd(),
    )


def test_cumulative_travel_rejected() -> None:
    with pytest.raises(SafetyError, match="max-travel-deg"):
        validate_campaign_plan(deltas=[30.0, -30.0, 30.0], max_travel_deg=50.0)


def test_envelope_consume_and_breach() -> None:
    env = TravelEnvelope(max_travel_deg=40.0)
    env.consume(30.0)
    assert env.remaining_deg() == pytest.approx(10.0)
    with pytest.raises(SafetyError, match="exceed"):
        env.consume(-15.0)


def test_without_flag_hard_cap_remains_10() -> None:
    with pytest.raises(SafetyError, match="allow-high-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=10.1,
            **_cmd(allow_moderate_speed=True, max_speed_dps=20.0, yaml_max_speed_dps=20.0),
        )


def test_high_speed_requires_flag_and_yaml() -> None:
    with pytest.raises(SafetyError, match="allow-high-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=20.0,
            **_cmd(allow_moderate_speed=True, max_speed_dps=20.0, yaml_max_speed_dps=20.0),
        )
    validate_campaign_command(
        angle_deg=10.0,
        speed_dps=20.0,
        **_cmd(
            allow_moderate_speed=True,
            allow_high_speed=True,
            max_speed_dps=20.0,
            yaml_max_speed_dps=20.0,
        ),
    )
    with pytest.raises(SafetyError, match="ceiling"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=20.0,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                max_speed_dps=20.0,
                yaml_max_speed_dps=10.0,
            ),
        )
    with pytest.raises(SafetyError, match="allow-very-high-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=20.1,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                max_speed_dps=30.0,
                yaml_max_speed_dps=30.0,
            ),
        )


def test_very_high_speed_requires_flag_and_caps_at_50() -> None:
    with pytest.raises(SafetyError, match="allow-very-high-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=50.0,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                max_speed_dps=50.0,
                yaml_max_speed_dps=50.0,
            ),
        )
    with pytest.raises(SafetyError, match="allow-high-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=50.0,
            **_cmd(
                allow_moderate_speed=True,
                allow_very_high_speed=True,
                max_speed_dps=50.0,
                yaml_max_speed_dps=50.0,
            ),
        )
    validate_campaign_command(
        angle_deg=10.0,
        speed_dps=50.0,
        **_cmd(
            allow_moderate_speed=True,
            allow_high_speed=True,
            allow_very_high_speed=True,
            max_speed_dps=50.0,
            yaml_max_speed_dps=50.0,
        ),
    )
    with pytest.raises(SafetyError, match="allow-extreme-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=50.1,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                allow_very_high_speed=True,
                max_speed_dps=80.0,
                yaml_max_speed_dps=80.0,
            ),
        )


def test_extreme_speed_requires_flag_and_caps_at_120() -> None:
    with pytest.raises(SafetyError, match="allow-extreme-speed"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=120.0,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                allow_very_high_speed=True,
                max_speed_dps=120.0,
                yaml_max_speed_dps=120.0,
            ),
        )
    validate_campaign_command(
        angle_deg=10.0,
        speed_dps=120.0,
        **_cmd(
            allow_moderate_speed=True,
            allow_high_speed=True,
            allow_very_high_speed=True,
            allow_extreme_speed=True,
            max_speed_dps=120.0,
            yaml_max_speed_dps=120.0,
        ),
    )
    with pytest.raises(SafetyError, match="ceiling"):
        validate_campaign_command(
            angle_deg=10.0,
            speed_dps=120.1,
            **_cmd(
                allow_moderate_speed=True,
                allow_high_speed=True,
                allow_very_high_speed=True,
                allow_extreme_speed=True,
                max_speed_dps=200.0,
                yaml_max_speed_dps=200.0,
            ),
        )


def test_stop_once_only_after_motion() -> None:
    assert should_emit_campaign_stop(motion_started=False, stop_issued=False) is False
    assert should_emit_campaign_stop(motion_started=True, stop_issued=False) is True
    assert should_emit_campaign_stop(motion_started=True, stop_issued=True) is True
    assert should_emit_campaign_stop(
        motion_started=True, stop_issued=True, cleanup_attempted=True
    ) is False
    assert should_emit_campaign_stop(
        motion_started=True, stop_issued=False, abnormal_exit=False
    ) is False
