# Hardware characterization plan (saved 15 Nov 2026)

**Status 18 Nov 2026:** tests 1–3 done (staircase instead of a single coast-down for friction, two e-stop coasts) plus a phone base-vibration test. Data, plots and results: `reports/hardware_characterization_2026-11-18/README.md`. Tests 4–5 and the existing-data plots 6–10 are still open.

Goal: plots of the drive and arm for a "Hardware characterization" PDF next to the identification documents, as extra evidence for credible experiments.

**Before any rig test:** check the belt tensioner idler (bearing, tension, flange rubbing; squeak in the negative direction). If it is serviced, run these tests afterwards, on the final setup.

## Rig tests (link 1 clamped to the frame, 1-3 min each)

| # | Test | How | Plot |
|---|---|---|---|
| 1 | Torque-speed curve | ±300 counts from standstill; log speed and measured current during spin-up | Deliverable current vs speed (motor limit line), both directions |
| 2 | Friction vs speed (coast-down, drive powered) | Spin to top speed, then zero current; deceleration × inertia = friction at every speed | Friction vs speed, both directions |
| 3 | Coast-down, drive unpowered | Same, operator presses the e-stop at top speed | Powered vs unpowered friction = drive braking |
| 4 | Breakaway vs angle (cogging map) | Slow current ramp at ~12 link-2 angles until motion | Breakaway torque vs motor angle |
| 5 | Current loop | Existing logs: command vs measured current | Tracking error, step response |

Tests 1-3 run with the existing `acrobat-ident-run hold` mode (e.g. `--levels 300 --hold-s 3 --rest-s 8`, `--tilt-limit-deg 0`, shoulder limit ~9 deg from hanging, bus-voltage auto-stop 27 V). Test 4 needs a new slow-ramp mode, to be built and tested on the simulated rig first.

## From existing data (no rig time)

| # | Plot |
|---|---|
| 6 | Delay histogram (10 steps, ident_step_172501) |
| 7 | Encoder rate and sample-age histograms (orbis_rx runs) |
| 8 | Free-swing decay of the shoulder (release runs) |
| 9 | Predicted vs measured trajectories on the held-out run (ident_profile_180323) |
| 10 | Bus voltage during spin-up and coast-down |

Data: Jetson `data/2026-11-14/`, local copy `data/rig_2026-11-14/` (git-ignored). Model: `params/identified_model_2026-11-14.yaml`.
