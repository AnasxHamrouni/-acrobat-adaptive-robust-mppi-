"""Kinematic MuJoCo replay of logged MPPI trajectories."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from acrobat.sim_view import load_run_q, render_frames, wrap_q, write_replay_gif

def _can_render() -> bool:
    try:
        import mujoco
        from mujoco.cgl.cgl import CGLError
    except ImportError:
        try:
            import mujoco

            _ = mujoco
            return True
        except ImportError:
            return False
    try:
        model = mujoco.MjModel.from_xml_string("<mujoco><worldbody><geom size='0.1'/></worldbody></mujoco>")
        with mujoco.Renderer(model, height=8, width=8):
            return True
    except Exception:
        return False


def test_wrap_q_into_pi() -> None:
    q = wrap_q(np.array([[np.pi + 0.2, 2.0 * np.pi + 0.1]]))
    assert q[0, 0] == pytest.approx(-np.pi + 0.2, abs=1e-8)
    assert q[0, 1] == pytest.approx(0.1, abs=1e-8)


def test_render_replay_gif(tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    if not _can_render():
        pytest.skip("no GPU/display for MuJoCo Renderer")
    csv_path = tmp_path / "raw.csv"
    csv_path.write_text(
        "t,q1,q2,qd1,qd2,q1_meas,q2_meas,u_cmd,u_applied,energy,best_cost\n"
        "0.000,0.0,0.0,0,0,0,0,0,0,0,0\n"
        "0.020,0.1,0.2,0,0,0,0,0,0,0,0\n"
        "0.040,0.2,0.3,0,0,0,0,0,0,0,0\n",
        encoding="utf-8",
    )
    t, q = load_run_q(tmp_path)
    assert t.shape == (3,)
    frames = render_frames(q, 0.02, xml_path=tmp_path / "acrobat.xml", fps=10.0, width=160, height=120)
    assert len(frames) >= 2
    assert frames[0].ndim == 3
    gif = write_replay_gif(frames, tmp_path / "replay.gif", fps=10.0)
    assert gif.is_file()
    assert gif.stat().st_size > 100


def test_cli_replay_writes_gif(tmp_path: Path) -> None:
    pytest.importorskip("mujoco")
    if not _can_render():
        pytest.skip("no GPU/display for MuJoCo Renderer")
    from acrobat.cli.mppi_run import main

    csv_path = tmp_path / "raw.csv"
    csv_path.write_text(
        "t,q1,q2,qd1,qd2,q1_meas,q2_meas,u_cmd,u_applied,energy,best_cost\n"
        "0.000,0.0,0.0,0,0,0,0,0,0,0,0\n"
        "0.020,0.15,0.1,0,0,0,0,1,1,0,0\n",
        encoding="utf-8",
    )
    rc = main(["--replay", str(tmp_path), "--video"])
    assert rc == 0
    assert (tmp_path / "replay.gif").is_file()
