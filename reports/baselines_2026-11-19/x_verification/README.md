# Is baseline X a faithful implementation, and why does it fail on this robot? (19 Nov 2026)

X = the energy-based swing-up for the remotely driven Acrobot of Xin, Kaneda et al. (IFAC 2005)
and Xin & Yamasaki (IEEE TCST 20(4), 2012), `acrobat.energy_xin`.

## 1. Nothing missing in the method

The 2012 paper was read in full (law, gain conditions, LaSalle proof, normal form, the
partial-linearization comparison, simulation and experiment). The method is the swing-up law
(eq. 19), conditions on kD, kP, kV only (eq. 18, 23), a positive energy reference Er against
friction (their experiment), an LQR on the upright linearization (eq. 27-32) and the switching
region xᵀWx < 0.2 (eq. 29, 33). The model is stated "in the absence of friction and other
disturbances"; the theory has no torque limit and no delay. The conditions guarantee that the arm
eventually gets close to the top for any robot parameters, but say nothing about how fast.

## 2. The implementation reproduces the paper (`xin_repro.py`, `tests/test_energy_xin.py`)

Their robot (Table I) with their gains (kD 2, kP 25, kV 25, Er 0) and 1 ms sampling:

| | This code | Paper |
|---|---|---|
| α1, α2, α3, β1, β2 | 0.1350, 0.1078, 0.0917, 4.6492, 2.9943 | identical (eq. 31) |
| LQR gain F | [−41.61, −0.163, −6.604, −2.479] | [−41.62, −0.163, −6.604, −2.478] (eq. 32) |
| switch to balance | 11.7 s | ~10.9 s (Fig. 4) |
| largest swing-up torque | 9.5 N·m | within ~±10 N·m (Fig. 4) |
| end state | balanced at upright | balanced (Fig. 4) |

With their velocity filter F(s) = s/(0.03 s + 1) (`xin_delay.py`): Er = 0 fails to reach the top
and Er = 0.5 J reaches it at 13.7 s; their real robot failed with Er = 0 and switched at 13.8 s
with Er = 0.5 J. The code reproduces both their simulation and their experimental finding.

## 3. Which property of our robot stops it (`xin_morph.py`, `xin_er.py`, `xin_er2.py`)

Their robot, ideal, with one property of ours added at a time (gains from the paper's rules):

| Their robot plus | Reaches the top? | Fixed by a larger Er (the paper's remedy)? |
|---|---|---|
| nothing | yes, 10.3 s | – |
| our link 1 | yes, 12.8 s | – |
| our 4 ms delay | no (141°) | yes, from Er = 2 J (13 % of the energy gap) |
| our friction | no (121°) | yes, from Er = 4 J (26 %) |
| our torque limit (2.87 N·m) | no (74°) | **no**, up to Er = 8 J (77°) |
| our link 2 (CoM 3.3 cm from the elbow) | no (41-94°) | **no**, up to Er = 8 J (44° in 40 s) |

Our robot, ideal (no friction, no limit, no delay): 27° after 60 s. Our robot, full: 5°.

## Verdict

X is a faithful, verified implementation of the published method. It fails on this robot because
of two hardware properties the method cannot work around: the drive's torque (the method needs
~10 N·m on the paper's robot, ours delivers 2.87 N·m) and link 2's geometry (centre of mass
3.3 cm from the elbow, so the pumping that drives the method is very weak). Friction and delay
also break it, but on a robot like the paper's the paper's own remedy (a larger Er) fixes those.
X is therefore a reliable literature benchmark: its failure is a property of this robot, not a
missing detail of the method.
