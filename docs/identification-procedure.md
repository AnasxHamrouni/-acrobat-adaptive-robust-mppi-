# Plant identification procedure (regressor method)

13 November 2026. Code: `src/acrobat/identify/regressor.py` (base-parameter regressor, filtered derivatives, fit), `src/acrobat/identify/excitation_design.py` (multi-sine torque design checked in simulation). Tests: `tests/test_identify_regressor.py`.

## What is identified

Ten base parameters of the remote-drive model. The motion is linear in them, Y(q, q̇, q̈, u)·π = 0:

| Parameter | Meaning |
|---|---|
| p1 | link 1 inertia about the shoulder (including m2·l1²) |
| p2 | link 2 inertia about the elbow plus the rotor inertia (these two cannot be separated) |
| p3 | coupling term, m2·l1·lc2 |
| p4, p5 | gravity terms |
| b1, fc1, b2, fc2 | viscous and Coulomb friction at each joint |
| k | torque scale |

One parameter has to be fixed to set the scale, because the equations are homogeneous. Use **p5 = g·m2·lc2**: m2 is the scale-measured mass and lc2 comes from CAD. Then k is identified from the data. Delay is measured separately, in step 1.

## What simulation showed

All results below are on a hidden simulated plant with 200 Hz encoders, quantization and 1.5-count noise.

- With exact states, every parameter is recovered exactly. The regressor matches the simulator to 1e-15 N·m.
- The derivatives decide accuracy. Local-polynomial derivatives biased p1 and p4 by up to 75–90 %. A zero-phase low-pass at **6 Hz**, with the same filter applied to the torque, gives inertia, gravity and k within about 5 %, and elbow friction within about 15 %.
- Shoulder viscous friction (b1) is **not identifiable from driven runs alone**: the shoulder swings only about 0.3 rad. Adding three passive releases fixes it (b1 = 0.0208 against a true 0.0200). **Always combine driven runs with releases.**
- The elbow speed cap limits the driven amplitude. With a cap of 12 rad/s, the amplitude is about 0.53 N·m, the shoulder moves under 0.5 rad, and the condition number is 11–21 (good).

## Steps on the rig

**0. Prerequisites**
- Run the torque probe (`acrobat-torque-probe`) on the mounted arm. Driven runs need the verdict `iq_feedback_present`.
- The current-playback cap is ±32 counts, a probe-safety value. Designed profiles need about 0.5 N·m. Raising the cap is your decision, after you have checked counts-to-N·m on the bench.
- Log both encoders at a **uniform 200 Hz**. The September releases ran at about 27 Hz, which is too slow for the filter.

**1. Delay.** Run torque steps with the arm mounted, logging command and encoders on one clock. Delay = time from command to first motion. Fix it in all controllers, and shift u by it before fitting.

**2. Passive releases.** With the e-stop pressed and the motor unpowered, release the arm three or more times from different shoulder and elbow angles, 20 s each.

**3. Driven multi-sine.** Play one fit profile and one held-out profile, built with the different frequency sets in `excitation_design.py`. Keep the e-stop in hand; a run aborts at the shoulder limit or the speed cap.

**4. Fit.**
- Concatenate the driven and release logs.
- Filter with `prepare_log(cutoff_hz=6)`.
- Fit with `fit_base_params(fixed={"p5": ...})`.
- Check four things: condition number below 50; relative standard deviations; no physical warnings; held-out torque residual lower than with the CAD model.

**5. Repeat on a second day.** The spread between days sets the parameter ranges for robust and adaptive MPPI.

## Still to build

- A command-line tool that writes the designed profiles as current-count files, after the torque scale is known.
- Recording the **measured** motor current, not just the command.
- A fit command that runs on real log files.

## Known issue: sticky drive and possible cogging (found 14 Nov 2026)

Mounted calibration runs showed a large static resistance on the motor side. With zero current, link 2 stayed at −28° (about 0.14 N·m held) and at +5° (about 0.03 N·m). Below about 16 counts the arm does not move. Static-tilt calibration of k is therefore unreliable: rough range 1.5–4 × 10⁻³ N·m per count. Identify k from moving data instead.

**To check during identification and to report:** if the resistance depends on motor angle (magnetic cogging), the current model, which only has velocity-dependent friction, cannot capture it. Look at the fit residual plotted against motor angle (q1 + q2). A periodic pattern means cogging. In that case add a position-dependent term, e.g. a few Fourier terms in the motor angle, and report it as a model limitation. The same holds for a direction-dependent asymmetry.
