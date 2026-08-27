"""Per-run report.md / plan.json for the extended motor benchmark."""

from __future__ import annotations

import json
from typing import Any, Sequence

from acrobat.campaign import CAMPAIGN_DISCLAIMER
from acrobat.campaign.extended import (
    ALLOWED_TX,
    UNSUPPORTED_CLAIMS,
    max_command_limits,
    plan_rows,
    predicted_travel_deg,
)
from acrobat.campaign.plans import TrialPlan
from acrobat.runlog import RunDirectory, write_json


def maybe_write_extended_artifacts(
    run: RunDirectory,
    *,
    summary: dict[str, Any],
    extra: dict[str, Any],
    plans: Sequence[TrialPlan],
) -> None:
    if not extra.get("write_report_md"):
        return
    snapshot = {
        "disclaimer": CAMPAIGN_DISCLAIMER,
        "mode": extra.get("mode"),
        "test_type": summary.get("test_type"),
        "dry_run": summary.get("dry_run"),
        "run_label": extra.get("run_label"),
        "allowed_tx": list(ALLOWED_TX),
        "unsupported_claims": list(UNSUPPORTED_CLAIMS),
        "max_travel_deg": extra.get("max_travel_deg"),
        "max_speed_dps": extra.get("max_speed_dps"),
        "yaml_max_speed_dps": extra.get("yaml_max_speed_dps"),
        "predicted_travel_deg": predicted_travel_deg(plans),
        "max_command_abs_deg": max_command_limits(plans)[0] if plans else None,
        "max_command_speed_dps": max_command_limits(plans)[1] if plans else None,
        "trials": plan_rows(plans),
        "config_hash_sha256": summary.get("config_hash_sha256"),
    }
    write_json(run.path / "plan.json", snapshot)
    (run.path / "report.md").write_text(
        render_report(summary=summary, extra=extra, plans=plans),
        encoding="utf-8",
    )


def render_report(
    *,
    summary: dict[str, Any],
    extra: dict[str, Any],
    plans: Sequence[TrialPlan],
) -> str:
    predicted = predicted_travel_deg(plans)
    max_abs, max_spd = max_command_limits(plans) if plans else (None, None)
    tel = summary.get("telemetry_reliability") or {}
    derived = summary.get("derived") or {}
    lines = [
        "# Extended pre-mount motor benchmark",
        "",
        CAMPAIGN_DISCLAIMER,
        "",
        f"- mode: `{extra.get('mode')}`",
        f"- test_type: `{summary.get('test_type')}`",
        f"- dry-run: `{summary.get('dry_run')}`",
        f"- run_id: `{summary.get('run_id')}`",
        f"- run_label: `{extra.get('run_label') or ''}`",
        f"- ok: `{summary.get('ok')}`",
        f"- abort_reason: `{summary.get('abort_reason')}`",
        "",
        "## Command limits",
        "",
        f"- allowed TX: {', '.join(ALLOWED_TX)}",
        "- 0x81 is a stop command, not active hold or braking.",
        f"- max |0xA8| in this plan: {max_abs} deg",
        f"- max commanded speed in this plan: {max_spd} deg/s",
        f"- operator --max-travel-deg: {extra.get('max_travel_deg')}",
        f"- operator --max-speed-dps: {extra.get('max_speed_dps')}",
        f"- YAML safety.max_speed_dps: {extra.get('yaml_max_speed_dps')}",
        f"- predicted cumulative |travel|: {predicted} deg",
        f"- planned trials: {len(plans)}",
        "",
        "## Plan",
        "",
        "| trial | delta_deg | speed_dps | stop_fraction |",
        "| --- | --- | --- | --- |",
    ]
    for row in plan_rows(plans):
        frac = "" if row["stop_fraction"] is None else row["stop_fraction"]
        lines.append(
            f"| {row['trial_id']} | {row['requested_delta_deg']} | "
            f"{row['command_speed_dps']} | {frac} |"
        )
    lines.extend(
        [
            "",
            "## Telemetry reliability (internal 0x92 only)",
            "",
            f"- total_sample_attempts: {tel.get('total_sample_attempts')}",
            f"- valid_first_attempt_samples: {tel.get('valid_first_attempt_samples')}",
            f"- missed_valid_replies: {tel.get('missed_valid_replies')}",
            f"- loss_rate: {tel.get('loss_rate')}",
            f"- recovery_after_loss_events: {tel.get('recovery_after_loss_events')}",
            f"- maximum_consecutive_loss_streak: {tel.get('maximum_consecutive_loss_streak')}",
            f"- loss_burst_histogram: `{json.dumps(tel.get('loss_burst_histogram') or {})}`",
            f"- loss_count_by_trial: `{json.dumps(tel.get('loss_count_by_trial') or {}, default=str)}`",
            f"- loss_count_by_phase: `{json.dumps(tel.get('loss_count_by_phase') or {})}`",
            f"- invalid_candidates: {tel.get('invalid_candidates')}",
            f"- host_echo_count: {tel.get('host_echo_count')}",
            f"- n_trials_with_degraded_telemetry: {tel.get('n_trials_with_degraded_telemetry')}",
            "",
            "## Internal-angle metrics",
            "",
            f"- active_error_mean_deg: {_fmt(derived.get('active_error_mean_deg'))}",
            f"- motion_delay_mean_s: {_fmt(derived.get('motion_delay_mean_s'))}",
            f"- direction_asymmetry_deg: {_fmt(derived.get('direction_asymmetry_deg'))}",
            f"- accumulated_drift_deg: {_fmt(derived.get('accumulated_drift_deg'))}",
            "",
            "## Unavailable (not claimed)",
            "",
        ]
    )
    for name in UNSUPPORTED_CLAIMS:
        lines.append(f"- {name}: unavailable / not measured")
    lines.append("")
    return "\n".join(lines)


def _fmt(value: Any) -> str:
    if value is None:
        return "unavailable"
    return str(value)
