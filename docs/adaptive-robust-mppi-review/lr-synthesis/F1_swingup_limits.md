# F1. What limits the swing-up of an arm with a passive joint: synthesis note

Working note for Chapter 2, Section 2.2.1. Not thesis prose. Numbers and conditions are in [`../paper-cards/evidence_rows.md`](../paper-cards/evidence_rows.md). Claim IDs refer to [`claim_log.md`](claim_log.md).

**Papers:**
- `spong1995`;
- `wiebe2024ram`, `wiebe2025aiolympics`;
- `burchard2025nmpc`, `karydakis2026nmpc`, `li2026nmpc`, `alentev2025vimppi`;
- `xin2005ifac`, `xin2012rda`;
- `moranmacdonald2024vnhc`, `franco2021idapbc`.

**PDFs:** all read or re-checked on 1 Nov 2026.

**Question this family answers:** which model errors decide whether such an arm swings up and stays up, and how this community measures robustness.

## What the family establishes

### 1. Swing-up of an arm with a passive joint is structurally hard, and the Acrobot is the harder configuration

Spong: the Acrobot is not feedback linearizable by static state feedback. Partial feedback linearization leaves zero dynamics, the LQR balance basin is very small, and the response is very sensitive to the outer-loop gains and switching times.

Every paired result found ranks the Acrobot below the Pendubot:

| Paper | Measure | Acrobot | Pendubot |
|---|---|---|---|
| Wiebe 2024 | Summed robustness successes, simulation (M1 / M2) | 382 / 634 | 861 / 827 |
| Burchard | Score; uptime, simulation | 0.508; 30.5 s | 0.769; 46.2 s |
| VIMPPI | Uptime, simulation | 38.6 s | 47.6 s |
| Karydakis | Success with disturbances, hardware | 70% | 100% |
| Li | Zero-score trials, hardware | 8 of 16 | 0 of 16 |
| Wiebe 2025 | Hardware swing-ups of the four finalists, out of 10 | 10, 8, 1, 0 | 10, 10, 7, 2 |

VIMPPI's authors attribute the gap to the Acrobot's reduced direct control authority.

- **So what:** a result on the Pendubot, a quadrotor, or a fully actuated arm does not transfer to the Acrobot by default. The remotely driven Acrobot keeps the passive shoulder. (S30, S31)

### 2. Friction is the error swing-up tolerates least, and at a passive joint it cannot be compensated directly

Eleven papers from at least seven groups point the same way, in simulation and on hardware. The groups are the competition organizers at DFKI and Chalmers, Patras, Okayama, Toronto, Imperial College, Ajou, and Nagoya–Nanzan. Burchard's and Li's papers may be close to the organizers.

**Where the friction sits depends on the mechanism:**
- On the direct-drive benchmark arm, the passive joint's friction was the least tolerated (below).
- On Horibe and Sakamoto's Acrobot, whose elbow is driven through a timing belt, the identified Coulomb friction was 0.0728 at the actuated joint and 0.0004 at the passive joint. An observer estimated and compensated the actuated joint's friction.
- On Eom and Chwa's hardware Pendubot, friction caused a limit cycle at the top under an earlier energy-based controller.

**Simulation:**
- **Wiebe 2024:** Coulomb friction at the passive joint was the least tolerated quantity for the three highest-scoring Acrobot controllers, at 1, 9, and 1 of 21 values. The authors note that the Acrobot "cannot directly compensate for the friction in the first joint".
- **Burchard:** both configurations were weakest to the passive joint's parameters, particularly friction.
- **Franco:** with Coulomb friction of 0.2 on both joints, compensating friction only at the actuated joint left the Acrobot at q1 = 0.176, q2 = −0.431 rad. Estimating it at both joints brought the arm to 0.018 and −0.036 rad.

**Hardware, direct drive:**
- **Karydakis:** up to 5 mNm at the passive joint is "currently needed" for reliable Acrobot performance.
- **Li:** a 5 mNm passive-joint assist, comparable to the identified Coulomb friction, enabled swing-up. It is prohibited in evaluation.
- **Wiebe 2025:** the competition allowed up to 0.5 N m at the passive joint for friction compensation.

**Hardware, other drives:**
- **Xin 2012, remotely driven Acrobot:** with the theoretically sufficient energy reference, the arm did not come close to the upright, which the authors attribute to unmodeled friction.
- **Xin 2005:** the authors attribute the mismatch between simulation and experiment to friction and uncertain parameters.
- **Moran-MacDonald, servo-driven Acrobot:** energy gain stopped below the level reached in simulation, which the authors attribute to unmodeled pivot friction and to servo timing errors.

**Strength:** strong. The evidence converges across independent groups, both drive types, simulation, and hardware.

**So what:**
- For robust control of this class, the literature points to friction as the first error to represent.
- At an actuated joint, friction can be compensated through the motor, as Horibe and Sakamoto did. At a passive joint it cannot, and Franco's simulation shows the offset that is left.
- Which joint carries the friction on the belt rig is a measurement question for Chapter 3 (D6, D7, N26). (S32–S36, S51, S52, S61, S63)

### 3. Delay and noise also limit swing-up

- **Wiebe 2024:** over measurement delays of 0–0.04 s, the best Acrobot controller succeeded at 13 (M1) and 16 (M2) of 21 values. The measured hardware delay was 5–10 ms.
- **Burchard:** delay was the Pendubot's weakest criterion, with good results up to 0.025 s. The Acrobot lost most to torque noise.
- **Wiebe 2025:** in simulation, all four Acrobot finalists were most sensitive to velocity noise.

**Strength:** simulation only, moderate.

**So what:** delay and measurement noise are documented robustness categories. The belt channel's delay has to be measured on the rig (D12). Section 2.4 has one MPPI that treats actuator lag as model mismatch (`yoon2026rcmppi`). (S39, S50)

### 4. Robustness measured in simulation did not predict hardware success on the Acrobot

In the 2nd AI Olympics, hardware Acrobot trials were 10 runs of 10 s under unknown torque perturbations:

| Controller | Robustness score in simulation | Hardware swing-ups |
|---|---|---|
| HistorySAC | 0.75 (highest) | 1/10 |
| EvolSAC | 0.69 | 0/10 |
| MC-PILCO | 0.24 (lowest) | 10/10 |

The authors attribute MC-PILCO's result to training on data recorded from the real system. They attribute EvolSAC's failure to the simulation-reality gap. Wiebe 2024 likewise warns that controllers tuned in simulation often fail on hardware.

**Strength:** one competition, four controllers, 10 trials each. Preprint.

**So what:** a simulated robustness sweep is a screening tool, not the result. For this thesis, the claim about robustness must rest on counted hardware trials (S47), and the model used by the controller has to be checked against hardware data. (S48, S49)

### 5. This community has a robustness protocol, and the robust-MPPI papers do not use it

- **Wiebe 2024:** link parameters 75–125%, friction of both signs, velocity and torque noise, torque response, and delay of 0–0.04 s, each over 21 values, varied one at a time.
- **Wiebe 2025:** the six competition criteria are model parameters, velocity noise, torque noise, torque response, delay, and random torque perturbations.
- **Hardware measures:** uptime and success under disturbances (VIMPPI, Karydakis, Li, Wiebe 2025).
- **In contrast,** the MPPI papers of Sections 2.4–2.5 report collisions, crash rates, RMSE, and task success on their own benchmarks.

**So what:** scoring the thesis's controllers on these categories in simulation, and on uptime and success in hardware, makes the results comparable with this literature (D9). (S43)

## Conflicts and weak evidence

- Wiebe 2024's abstract mentions successful swing-ups on both configurations. The body shows full swing-up and balance in one run only for the Pendubot (N12).
- The friction findings are attributions by the authors, except Wiebe 2024's sweep and Franco's simulation. Quote them as attributions (D10).
- Moran-MacDonald's task is energy regulation, not balance, and its servo had no torque mode.
- Wiebe 2025, Burchard, Karydakis, Li, and VIMPPI are preprints (D11). Spong and Franco are simulation only.

## What this family cannot tell

- How a belt changes friction, delay, or compliance. No paper measured a belt.
- Whether the errors that limit energy and NMPC controllers also limit MPPI. Only VIMPPI tested MPPI here, in simulation, without parameter error.

## Feeds

Section 2.2.1. It supplies the yardstick used in Sections 2.4–2.6: passive-joint friction, delay, noise, and the Acrobot's lower margin.
