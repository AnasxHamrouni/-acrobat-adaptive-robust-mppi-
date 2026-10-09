"""Build the shareable literature-review files.

    .venv/bin/python -m pip install --target docs/literature-review/.build/pylib openpyxl markdown
    .venv/bin/python docs/literature-review/build.py

Outputs, next to this file:
    literature-references.xlsx  (tabs: References, Novelty map, About)
    literature-references.csv   (References tab only)
    supervisor-report.html, supervisor-report.pdf
"""

from __future__ import annotations

import csv
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / ".build" / "pylib"))

import markdown  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

COLUMNS = [
    ("Ref", 7),
    ("Group", 16),
    ("Priority", 10),
    ("Authors", 26),
    ("Year", 8),
    ("Title", 42),
    ("Venue", 28),
    ("Type", 12),
    ("Identifier", 24),
    ("Link", 30),
    ("Problem", 34),
    ("Method", 40),
    ("Key finding", 44),
    ("Rules out (novelty claim it closes)", 36),
    ("Leaves open for this thesis", 36),
    ("Plant / hardware", 30),
    ("Google Scholar", 10),
    ("Semantic Scholar", 10),
    ("OpenAlex", 10),
    ("IEEE Xplore", 10),
    ("Other count", 22),
    ("Counts retrieved", 12),
    ("Notes", 44),
]

S6 = "2026-10-06"
S8 = "2026-10-08"

# Citation cells: None means the source was not checked or had no record. Never 0 unless the source showed 0.
REFS: list[dict] = [
    dict(
        Ref="[1]", Group="Acrobot control", Priority="Core",
        Authors="M. W. Spong", Year="1994",
        Title="Swing up control of the Acrobot",
        Venue="Proc. IEEE ICRA, pp. 2356–2361", Type="Conference",
        Identifier="doi:10.1109/ROBOT.1994.350934", Link="https://doi.org/10.1109/ROBOT.1994.350934",
        Problem="Swing the elbow-actuated Acrobot up and balance it",
        Method="Partial feedback linearization; conference version of [2]",
        Finding="Foundational Acrobot swing-up result",
        Closes="Acrobot swing-up as novelty",
        Leaves="Belt-drive behaviour under delay, current, and cable-wrap limits",
        Plant="Planar Acrobot; simulation vs. hardware not recorded",
        GS=None, S2=189, OA=154, IEEE=1665, Other=None, Retrieved=S6,
        Notes="Google Scholar showed no count. OpenAlex dates this DOI 2002; the conference year is 1994.",
    ),
    dict(
        Ref="[2]", Group="Acrobot control", Priority="Core",
        Authors="M. W. Spong", Year="1995",
        Title="The swing up control problem for the Acrobot",
        Venue="IEEE Control Systems Magazine 15(1):49–55", Type="Journal",
        Identifier="doi:10.1109/37.341864", Link="https://doi.org/10.1109/37.341864",
        Problem="Swing the elbow-actuated Acrobot up and balance it",
        Method="Collocated and non-collocated partial feedback linearization; energy and zero-dynamics analysis; switch to a balancing controller",
        Finding="Two swing-up designs. The published abstract reports simulation.",
        Closes="Energy-based or PFL swing-up as novelty",
        Leaves="Whether a classical baseline still captures under delay, current limits, and wrap constraints",
        Plant="Ideal planar Acrobot (simulation), motor at the elbow",
        GS=1614, S2=1047, OA=960, IEEE=None, Other=None, Retrieved=S6,
        Notes="IEEE Xplore showed no count. Assumes the torque acts on the elbow angle; for the chassis-mounted motor the baseline is [3].",
    ),
    dict(
        Ref="[3]", Group="Acrobot hardware", Priority="Core",
        Authors="X. Xin, T. Yamasaki", Year="2012",
        Title="Energy-based swing-up control for a remotely driven Acrobot: Theoretical and experimental results",
        Venue="IEEE Trans. Control Systems Technology 20(4):1048–1056", Type="Journal",
        Identifier="doi:10.1109/TCST.2011.2159220", Link="https://doi.org/10.1109/TCST.2011.2159220",
        Problem="Swing up an Acrobot whose second link is belt-driven by a motor on the fixed base",
        Method="Lyapunov-based energy swing-up; global motion analysis of the closed loop",
        Finding="Conditions on controller gains for successful swing-up, validated on an experimental setup",
        Closes="First belt-driven (remotely driven) Acrobot hardware; energy swing-up on it",
        Leaves="Actuator delay, torque loss, and friction model selection; predictive control of this mechanism",
        Plant="Remotely driven Acrobot: motor on the base, belt to link 2. Same mechanism as our rig",
        GS=None, S2=None, OA=61, IEEE=None, Other=None, Retrieved=S8,
        Notes="Classical baseline for the thesis. Read from the abstract only so far. OpenAlex year 2011 is early access; print issue July 2012. Judged by title, none of its 61 OpenAlex citing works is a predictive controller for this mechanism.",
    ),
    dict(
        Ref="[4]", Group="Benchmark hardware", Priority="Core",
        Authors="F. Wiebe, S. Kumar, L. J. Shala, S. Vyas, M. Javadi, F. Kirchner", Year="2024",
        Title="Open source dual-purpose Acrobot and Pendubot platform: Benchmarking control algorithms for underactuated robotics",
        Venue="IEEE Robotics & Automation Magazine 31(2):113–124", Type="Journal (magazine)",
        Identifier="doi:10.1109/MRA.2023.3341257", Link="https://doi.org/10.1109/MRA.2023.3341257",
        Problem="Give the community a reproducible Acrobot and Pendubot",
        Method="Open quasi-direct-drive double pendulum, software stack, metrics, benchmark protocol",
        Finding="One mechanism can be either robot; several controllers compared on hardware",
        Closes="First open Acrobot platform; first systematic hardware Acrobot benchmark",
        Leaves="A non-transparent (belt) actuator channel",
        Plant="Quasi-direct-drive double pendulum",
        GS=30, S2=27, OA=16, IEEE=41, Other=None, Retrieved=S6,
        Notes="Q1, JIF 7.1, CiteScore 7.9 (2025 IEEE title list). Print June 2024; 2023 in Scholar/OpenAlex is early access. 4 of 15 OpenAlex citing works are from the same group.",
    ),
    dict(
        Ref="[5]", Group="Benchmark hardware", Priority="Core",
        Authors="F. Wiebe et al. (20 authors)", Year="2025",
        Title="Reinforcement learning for robust athletic intelligence: Lessons from the 2nd 'AI Olympics with RealAIGym' competition",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2503.15290", Link="https://arxiv.org/abs/2503.15290",
        Problem="Compare learned controllers on the physical pendulum under disturbances",
        Method="IROS 2024 competition: simulation stage, remote hardware, on-site disturbance evaluation",
        Finding="Hardware swing-up is a competition task; teams were given identified model parameters",
        Closes="First physical swing-up on the open benchmark",
        Leaves="A belt-driven channel; sampling MPC with a measured delay",
        Plant="Dual-purpose double pendulum; links 0.2 m and 0.3 m, 0.5 kg tip mass",
        GS=6, S2=6, OA=0, IEEE=None, Other=None, Retrieved=S6,
        Notes="Author list confirmed against the arXiv API on 8 Oct 2026.",
    ),
    dict(
        Ref="[6]", Group="Real-time MPC swing-up", Priority="Core",
        Authors="B. Burchard, F. Stark", Year="2025",
        Title="Real-time model predictive control for the swing-up problem of an underactuated double pendulum",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2504.05363", Link="https://arxiv.org/abs/2504.05363",
        Problem="Global swing-up and stabilization policy for the 3rd AI Olympics (ICRA 2025)",
        Method="Real-time nonlinear MPC in acados (SQP, SQP-RTI, DDP)",
        Finding="Good performance and robustness, handles disturbances; the Acrobot was slightly less reliable than the Pendubot",
        Closes="Real-time MPC swing-up of the benchmark",
        Leaves="Sampling MPC; the belt channel",
        Plant="RealAIGym Acrobot and Pendubot",
        GS=None, S2=1, OA=0, IEEE=None, Other=None, Retrieved=S6,
        Notes="Google Scholar had no record.",
    ),
    dict(
        Ref="[7]", Group="Identification", Priority="Core",
        Authors="S. Li, V. R. Konkala, X. Ning, A. A. Udupa", Year="2026 (Aug)",
        Title="System identification and acados-based NMPC for swing-up control of an underactuated double pendulum",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2608.08952", Link="https://arxiv.org/abs/2608.08952",
        Problem="Identify one physical pendulum cell well enough to track a swing-up",
        Method="Base-parameter model plus friction from free swings, multisines, and guarded chirps; acados SQP-RTI NMPC at a 400 Hz target",
        Finding="Organizer tests: assisted Acrobot mean uptime 74.61 s, zero on two of four cells, seven trials ended on safety limits. Diagnostic only: the 5 mN·m passive-joint assist is prohibited in evaluation.",
        Closes="Identifying a physical Acrobot before model-based swing-up as an empty niche",
        Leaves="Belt torque scale, backlash, compliance; torque-mode delay",
        Plant="CloudPendulum cells 201–204 (quasi-direct drive)",
        GS=None, S2=None, OA=0, IEEE=None, Other=None, Retrieved=S6,
        Notes="Closest identification prior art. Google Scholar and Semantic Scholar had no record.",
    ),
    dict(
        Ref="[8]", Group="Real-time MPC swing-up", Priority="Core",
        Authors="N. Karydakis, K. Chatzilygeroudis", Year="2026 (Aug)",
        Title="Real-time nonlinear MPC via sequential quadratic programming with structure-exploiting ADMM and interior-point methods for underactuated double-pendulum swing-up",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2608.09272", Link="https://arxiv.org/abs/2608.09272",
        Problem="Swing up a remote pendulum whose parameters are not given",
        Method="Real-time SQP NMPC; QP subproblems by stagewise ADMM or an interior-point solver (HPIPM)",
        Finding="Swing-up and stabilization in one policy; friction compensation still needed for reliable Acrobot behaviour; online identification left as future work",
        Closes="Unknown-parameter hardware swing-up as an empty niche",
        Leaves="The identifiability study itself; belt delay and torque scale; a sampling controller",
        Plant="CloudPendulum, 4th AI Olympics (finalist)",
        GS=None, S2=0, OA=0, IEEE=None, Other=None, Retrieved=S6,
        Notes="States the gap without filling it. Google Scholar had no record.",
    ),
    dict(
        Ref="[9]", Group="MPPI", Priority="Core",
        Authors="G. Williams, P. Drews, B. Goldfain, J. M. Rehg, E. A. Theodorou", Year="2018",
        Title="Information-theoretic model predictive control: Theory and applications to autonomous driving",
        Venue="IEEE Trans. Robotics 34(6):1603–1622", Type="Journal",
        Identifier="doi:10.1109/TRO.2018.2865891", Link="https://doi.org/10.1109/TRO.2018.2865891",
        Problem="Real-time nonlinear MPC by sampling trajectories",
        Method="Information-theoretic MPPI: exponentially weighted sampled trajectories, GPU implementation",
        Finding="The algorithm and a real-time GPU implementation, shown on aggressive autonomous driving",
        Closes="MPPI itself; GPU MPPI",
        Leaves="Actuator-channel selection on an underactuated arm",
        Plant="Autonomous driving",
        GS=632, S2=470, OA=338, IEEE=None, Other=None, Retrieved=S6,
        Notes="Semantic Scholar dates it 2017. IEEE Xplore showed no count.",
    ),
    dict(
        Ref="[10]", Group="MPPI on the Acrobot", Priority="Core",
        Authors="I. Alentev, L. Kozlov, I. Domrachev, S. Nedelchev, J.-H. Ryu", Year="2025",
        Title="VIMPPI: Enhancing model predictive path integral control with variational integration for underactuated systems",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2505.05507", Link="https://arxiv.org/abs/2505.05507",
        Problem="Make MPPI look far enough ahead to swing up underactuated systems",
        Method="Variational integrator in the rollouts; 0.02 s step, horizon 20, 4096 samples, λ = 50; JAX at 500–700 Hz",
        Finding="Beats other MPPI integrators and competition baselines on the Acrobot and Pendubot tasks; 20 runs per controller on an RTX 4070 Ti Super",
        Closes="MPPI for the Acrobot; a variational integrator inside MPPI",
        Leaves="Whether integrator error still matters once belt delay and torque error dominate; mounted belt hardware",
        Plant="AI Olympics double-pendulum task; mounted belt hardware not stated",
        GS=None, S2=None, OA=0, IEEE=None, Other="1 (manual lookup, index not named)", Retrieved=S6,
        Notes="Closest sampling-MPC prior art. Co-authors I. Domrachev and S. Nedelchev: IRCV, Innopolis University.",
    ),
    dict(
        Ref="[11]", Group="Robust MPPI", Priority="Core",
        Authors="M. S. Gandhi, B. Vlahov, J. Gibson, G. Williams, E. A. Theodorou", Year="2021",
        Title="Robust model predictive path integral control: Analysis and performance guarantees",
        Venue="IEEE Robotics and Automation Letters 6(2):1423–1430", Type="Journal",
        Identifier="doi:10.1109/LRA.2021.3057563", Link="https://doi.org/10.1109/LRA.2021.3057563",
        Problem="Keep MPPI reliable when the planning model is wrong",
        Method="Nominal and real dynamics, ancillary tracking controller, propagation safety logic, importance sampling",
        Finding="Robust MPPI with performance guarantees, validated on AutoRally",
        Closes="Generic robust MPPI",
        Leaves="Scenarios from a measured confidence set on a delayed actuator; identification of a belt input channel",
        Plant="AutoRally",
        GS=138, S2=102, OA=63, IEEE=122, Other=None, Retrieved=S6,
        Notes="Q1, JIF 5.3 (2025 IEEE title list).",
    ),
    dict(
        Ref="[12]", Group="Robust MPPI", Priority="Core",
        Authors="J. Yin, Z. Zhang, P. Tsiotras", Year="2023",
        Title="Risk-aware model predictive path integral control using conditional value-at-risk",
        Venue="Proc. IEEE ICRA, pp. 7937–7943", Type="Conference",
        Identifier="doi:10.1109/ICRA48891.2023.10161100", Link="https://doi.org/10.1109/ICRA48891.2023.10161100",
        Problem="Make MPPI aware of tail risk",
        Method="Conditional value-at-risk inside the MPPI cost",
        Finding="Risk-aware MPPI exists",
        Closes="CVaR-MPPI as novelty",
        Leaves="Whether CVaR means anything with only a few plant scenarios",
        Plant="Not recorded here",
        GS=77, S2=64, OA=29, IEEE=79, Other=None, Retrieved=S6,
        Notes="Authors corrected on 8 Oct 2026 from Crossref. Semantic Scholar dates it 2022.",
    ),
    dict(
        Ref="[13]", Group="Adaptive MPPI", Priority="Core",
        Authors="M. Vahs, J. Choi, N. Schmid, J. Tumova, C. Fan", Year="2026 (Jan)",
        Title="Parameter-robust MPPI for safe online learning of unknown parameters",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2601.02948", Link="https://arxiv.org/abs/2601.02948",
        Problem="Learn unknown parameters online without becoming unsafe",
        Method="Particle belief by Stein variational gradient descent; conformal prediction for safety; nominal and robust backup MPPI in parallel",
        Finding="Parameter-belief robust MPPI, in simulation and on hardware",
        Closes="First adaptive or parameter-robust MPPI; online learning inside MPPI as unstudied",
        Leaves="A small identifiable belt-drive parameter set; underactuated swing-up",
        Plant="Simulation, plus a Crazyflie 2.1 with a suspended payload of unknown length",
        GS=None, S2=None, OA=0, IEEE=None, Other="2 (manual lookup, index not named)", Retrieved=S6,
        Notes="Occupies the method family of the initial topic, adaptive robust MPPI.",
    ),
    dict(
        Ref="[14]", Group="Sampling efficiency", Priority="Core",
        Authors="C. Pinneri, S. Sawant, S. Blaes, J. Achterhold, J. Stueckler, M. Rolinek, G. Martius", Year="2021",
        Title="Sample-efficient cross-entropy method for real-time planning",
        Venue="CoRL 2020, PMLR 155:1049–1065", Type="Conference",
        Identifier="PMLR v155 pinneri21a", Link="https://proceedings.mlr.press/v155/pinneri21a.html",
        Problem="Real-time sampling-based planning with fewer samples",
        Method="Temporally correlated (coloured) action noise and elite memory in CEM",
        Finding="Reported 2.7–22× fewer samples and 1.2–10× better performance on that paper's benchmarks",
        Closes="Sample-efficient CEM; coloured noise or elite reuse as novelty",
        Leaves="Sequence-vs-scenario allocation in MPPI on delayed hardware",
        Plant="Simulated high-dimensional benchmarks",
        GS=None, S2=None, OA=None, IEEE=None, Other="202 (search snapshot 30 Sep 2026, index not recorded)", Retrieved="2026-09-30",
        Notes="OpenAlex only matches the arXiv record, so no OpenAlex count is given. Do not transfer the speedups to this Acrobot.",
    ),
    dict(
        Ref="[15]", Group="Identification", Priority="Core",
        Authors="M. Gautier, W. Khalil", Year="1990",
        Title="Direct calculation of minimum set of inertial parameters of serial robots",
        Venue="IEEE Trans. Robotics and Automation 6(3):368–373", Type="Journal",
        Identifier="doi:10.1109/70.56655", Link="https://doi.org/10.1109/70.56655",
        Problem="Which inertial parameters of a serial robot are identifiable",
        Method="Direct calculation of the base (minimum) parameter set",
        Finding="Only base parameter combinations can be estimated",
        Closes="Estimating every CAD inertial parameter",
        Leaves="The same question when delay and belt torque scale are also unknown",
        Plant="Serial robots (theory)",
        GS=553, S2=427, OA=413, IEEE=585, Other=None, Retrieved=S6,
        Notes="Reason to estimate one lumped torque scale, not motor constant and belt efficiency separately.",
    ),
    dict(
        Ref="[16]", Group="Identification", Priority="Core",
        Authors="M. Gautier, W. Khalil", Year="1992",
        Title="Exciting trajectories for the identification of base inertial parameters of robots",
        Venue="Int. J. Robotics Research 11(4):362–375", Type="Journal",
        Identifier="doi:10.1177/027836499201100408", Link="https://doi.org/10.1177/027836499201100408",
        Problem="Make base-parameter identification well-conditioned",
        Method="Design of exciting trajectories",
        Finding="Informative trajectories are required for well-conditioned identification",
        Closes="Persistent excitation as a new idea",
        Leaves="Safe excitation vs. information on a cable-wrap-limited Acrobot",
        Plant="Serial robots",
        GS=None, S2=None, OA=309, IEEE=None, Other=None, Retrieved=S8,
        Notes="Authors corrected on 8 Oct 2026 (M. Gautier, not P. Gautier).",
    ),
    dict(
        Ref="[17]", Group="Delay", Priority="Core",
        Authors="V. Léchappé, J. De Léon, E. Moulay, F. Plestan, A. Glumineau", Year="2018",
        Title="Delay and state observation for SISO nonlinear systems with input delay",
        Venue="Int. J. Robust and Nonlinear Control 28(6):2356–2368", Type="Journal",
        Identifier="doi:10.1002/rnc.4020", Link="https://doi.org/10.1002/rnc.4020",
        Problem="Observe the state and an unknown input delay together",
        Method="Joint delay and state observer for single-input nonlinear systems",
        Finding="Input-delay estimation is established",
        Closes="Delay estimation as a new concept",
        Leaves="Whether this belt torque channel behaves as a pure delay",
        Plant="SISO nonlinear systems",
        GS=31, S2=30, OA=29, IEEE=None, Other=None, Retrieved=S6,
        Notes="Second author spelled as in Crossref; check the accent on the PDF.",
    ),
    dict(
        Ref="[18]", Group="Benchmark reuse", Priority="Supporting",
        Authors="M. Calì, A. Sinigaglia, N. Turcato, R. Carli, G. A. Susto", Year="2025",
        Title="Finetuning deep reinforcement learning policies with evolutionary strategies for control of underactuated robots",
        Venue="arXiv", Type="Preprint",
        Identifier="arXiv:2507.10030", Link="https://arxiv.org/abs/2507.10030",
        Problem="Refine RL policies for underactuated robots toward the competition score",
        Method="SAC with a surrogate reward, then SNES evolutionary fine-tuning on the true score",
        Finding="Fine-tuning improves performance and keeps robustness; competitive in the 2nd AI Olympics (IROS 2024)",
        Closes="—", Leaves="—",
        Plant="AI Olympics double pendulum",
        GS=None, S2=None, OA=None, IEEE=None, Other=None, Retrieved="",
        Notes="Cited only as evidence that other groups reuse the benchmark. Counts not retrieved.",
    ),
    dict(
        Ref="[19]", Group="Benchmark reuse", Priority="Supporting",
        Authors="ICRA 2025 organizers", Year="2025",
        Title="AI Olympics with RealAIGym: Towards global policies for swing up in the real world",
        Venue="IEEE ICRA 2025 Competitions page", Type="Web page",
        Identifier="—", Link="https://ewh.ieee.org/soc/ras/conf/fullysponsored/icra/ICRA2025/2025.ieee-icra.org/competitions/index.html",
        Problem="—", Method="—",
        Finding="3rd AI Olympics at ICRA 2025, after IJCAI 2023 and IROS 2024. Motivated by the lack of standardized real-hardware benchmarks; focus on global swing-up under large disturbances.",
        Closes="—", Leaves="—", Plant="—",
        GS=None, S2=None, OA=None, IEEE=None, Other=None, Retrieved="",
        Notes="Accessed 8 Oct 2026.",
    ),
    dict(
        Ref="C1", Group="Learned dynamics", Priority="Context",
        Authors="G. Williams, N. Wagener, B. Goldfain, P. Drews, J. M. Rehg, B. Boots, E. A. Theodorou", Year="2017",
        Title="Information theoretic MPC for model-based reinforcement learning",
        Venue="Proc. IEEE ICRA, pp. 1714–1721", Type="Conference",
        Identifier="doi:10.1109/ICRA.2017.7989202", Link="https://doi.org/10.1109/ICRA.2017.7989202",
        Problem="Use MPPI with learned dynamics", Method="Information-theoretic MPC with a learned model",
        Finding="Learned dynamics and MPPI combined",
        Closes="Learned dynamics plus MPPI as a generic novelty",
        Leaves="Whether a learned model is needed at all for this plant",
        Plant="Not recorded here",
        GS=None, S2=None, OA=469, IEEE=None, Other=None, Retrieved=S8,
        Notes="Out of thesis scope. Second author corrected to Nolan Wagener.",
    ),
    dict(
        Ref="C2", Group="Learned sampling", Priority="Context",
        Authors="J. Sacks, B. Boots", Year="2023",
        Title="Learning sampling distributions for model predictive control",
        Venue="CoRL 2022, PMLR 205:1733–1742", Type="Conference",
        Identifier="PMLR v205 sacks23a", Link="https://proceedings.mlr.press/v205/sacks23a.html",
        Problem="Reduce the sample burden of sampling MPC", Method="Learned sampling distributions",
        Finding="Learned proposals can reduce the samples MPC needs",
        Closes="A learned MPPI proposal distribution as a generic novelty",
        Leaves="Training-free allocation on a small analytic plant",
        Plant="Not recorded here",
        GS=None, S2=None, OA=None, IEEE=None, Other=None, Retrieved="",
        Notes="Out of thesis scope. Authors corrected (not 'Hannah Sacks'). OpenAlex only matches the arXiv record.",
    ),
    dict(
        Ref="C3", Group="Safety", Priority="Context",
        Authors="A. D. Ames, X. Xu, J. W. Grizzle, P. Tabuada", Year="2017",
        Title="Control barrier function based quadratic programs for safety critical systems",
        Venue="IEEE Trans. Automatic Control 62(8):3861–3876", Type="Journal",
        Identifier="doi:10.1109/TAC.2016.2638961", Link="https://doi.org/10.1109/TAC.2016.2638961",
        Problem="Enforce safety constraints in real time", Method="Control barrier and Lyapunov functions unified in a quadratic program",
        Finding="CBF-QP safety filters",
        Closes="A CBF safety filter as novelty",
        Leaves="—", Plant="Not recorded here",
        GS=None, S2=None, OA=2497, IEEE=None, Other=None, Retrieved=S8,
        Notes="Out of thesis scope. OpenAlex year 2016 is early access.",
    ),
    dict(
        Ref="C4", Group="Safety", Priority="Context",
        Authors="T. Koller, F. Berkenkamp, M. Turchetta, A. Krause", Year="2018",
        Title="Learning-based model predictive control for safe exploration",
        Venue="Proc. IEEE CDC, pp. 6059–6066", Type="Conference",
        Identifier="doi:10.1109/CDC.2018.8619572", Link="https://doi.org/10.1109/CDC.2018.8619572",
        Problem="Learn a model without leaving the safe set", Method="Gaussian-process confidence intervals and a terminal safe set in MPC",
        Finding="High-probability safety during learning",
        Closes="Generic safe learning MPC as novelty",
        Leaves="—", Plant="Not recorded here",
        GS=None, S2=None, OA=327, IEEE=None, Other=None, Retrieved=S8,
        Notes="Out of thesis scope. DOI confirmed on 8 Oct 2026.",
    ),
    dict(
        Ref="C5", Group="Safety", Priority="Context",
        Authors="F. Berkenkamp, M. Turchetta, A. P. Schoellig, A. Krause", Year="2017",
        Title="Safe model-based reinforcement learning with stability guarantees",
        Venue="NeurIPS 2017", Type="Conference",
        Identifier="NeurIPS 2017", Link="https://proceedings.neurips.cc/paper/2017/hash/766ebcd59621e305170616ba3d3dac32-Abstract.html",
        Problem="Learn while keeping stability", Method="Lyapunov-based safe region with a learned model",
        Finding="Confidence-aware safe model learning with stability reasoning",
        Closes="Generic safe model learning as novelty",
        Leaves="—", Plant="Not recorded here",
        GS=None, S2=None, OA=None, IEEE=None, Other="318 (OpenAlex, arXiv record only)", Retrieved=S8,
        Notes="Out of thesis scope.",
    ),
    dict(
        Ref="C6", Group="Acrobot hardware", Priority="Context",
        Authors="X. Xin, Y. Liu", Year="2014",
        Title="Remotely driven Acrobot",
        Venue="Chapter in Control Design and Analysis for Underactuated Robotic Systems, Springer, pp. 71–93", Type="Book chapter",
        Identifier="doi:10.1007/978-1-4471-6251-3_4", Link="https://doi.org/10.1007/978-1-4471-6251-3_4",
        Problem="—", Method="—", Finding="Title only; not read",
        Closes="—", Leaves="—", Plant="Remotely driven Acrobot",
        GS=None, S2=None, OA=None, IEEE=None, Other=None, Retrieved="",
        Notes="Companion to [3]. Read before citing.",
    ),
    dict(
        Ref="C7", Group="Optimal swing-up", Priority="Context",
        Authors="T. Horibe, N. Sakamoto", Year="2019",
        Title="Nonlinear optimal control for swing up and stabilization of the Acrobot via stable manifold approach: Theory and experiment",
        Venue="IEEE Trans. Control Systems Technology 27(6):2374–2387", Type="Journal",
        Identifier="doi:10.1109/TCST.2018.2865762", Link="https://doi.org/10.1109/TCST.2018.2865762",
        Problem="Swing up and stabilize the Acrobot with one continuous controller",
        Method="Optimal feedback from Hamilton–Jacobi equations solved by the stable manifold method",
        Finding="Simulation and experiment; the authors call it the first experimental swing-up of the Acrobot with a single continuous controller",
        Closes="Optimal-feedback swing-up of a hardware Acrobot",
        Leaves="Actuator-channel modelling; sampling MPC",
        Plant="Hardware Acrobot; drive arrangement not stated in the abstract",
        GS=None, S2=None, OA=47, IEEE=None, Other=None, Retrieved=S8,
        Notes="Cites [3]. Read the experimental section before saying anything about its drive.",
    ),
    dict(
        Ref="C8", Group="Acrobot hardware", Priority="Context",
        Authors="Y. Liu, X. Xin", Year="2015",
        Title="Stable stabilizing controllers for remotely driven Acrobot: Existence and design methods",
        Venue="SICE J. Control, Measurement, and System Integration 8(6):396–403", Type="Journal",
        Identifier="doi:10.9746/jcmsi.8.396", Link="https://doi.org/10.9746/jcmsi.8.396",
        Problem="—", Method="—", Finding="Title only; not read",
        Closes="—", Leaves="—", Plant="Remotely driven Acrobot",
        GS=None, S2=None, OA=None, IEEE=None, Other=None, Retrieved="",
        Notes="Companion to [3]. Read before citing.",
    ),
]

FIELD_FOR_COLUMN = {
    "Ref": "Ref", "Group": "Group", "Priority": "Priority", "Authors": "Authors", "Year": "Year",
    "Title": "Title", "Venue": "Venue", "Type": "Type", "Identifier": "Identifier", "Link": "Link",
    "Problem": "Problem", "Method": "Method", "Key finding": "Finding",
    "Rules out (novelty claim it closes)": "Closes", "Leaves open for this thesis": "Leaves",
    "Plant / hardware": "Plant", "Google Scholar": "GS", "Semantic Scholar": "S2", "OpenAlex": "OA",
    "IEEE Xplore": "IEEE", "Other count": "Other", "Counts retrieved": "Retrieved", "Notes": "Notes",
}

NOVELTY = [
    ("Energy-based or partial-feedback-linearization swing-up", "Published", "[1], [2]", "Use as the baseline, not the claim"),
    ("Belt-driven (remotely driven) Acrobot hardware with energy-based swing-up", "Published; same mechanism as our rig", "[3]", "Do not claim the first belt-driven Acrobot; use [3] as the classical baseline"),
    ("Predictive (MPC or MPPI) swing-up of a remotely driven Acrobot", "Not found in the papers reviewed", "—", "Supports the thesis; all predictive-control work found uses directly driven Acrobots"),
    ("Open, low-cost Acrobot/Pendubot platform and hardware benchmark", "Published", "[4], [5]", "Position the rig as a belt-drive complement"),
    ("MPPI and GPU sampling MPC", "Published", "[9]", "MPPI is the tool, not the contribution"),
    ("MPPI swing-up of the Acrobot; better rollout integrators", "Published (preprint)", "[10]", "Keep MPPI out of the title as a claim"),
    ("Robust MPPI; risk-aware (CVaR) MPPI", "Published", "[11], [12]", "Drop 'robust' from the title"),
    ("Online parameter learning inside MPPI with a safe backup", "Published (preprint, quadrotor)", "[13]", "Adaptation only as an extension, for identifiable parameters"),
    ("Real-time nonlinear MPC swing-up on a physical pendulum", "Published (preprints)", "[6], [8]", "Use as comparison context"),
    ("Identifying a physical Acrobot before model-based swing-up", "Partly published: quasi-direct drive only", "[7], [15], [16]", "The belt path remains"),
    ("Estimating an unknown input delay", "Published (theory)", "[17]", "Ask which delay model the controller needs, not how to estimate delay"),
    ("Separate estimates of motor torque constant and belt efficiency", "Not identifiable as formulated", "[15]", "Estimate one lumped torque scale"),
    ("Which actuator-channel model a predictive controller needs on a belt-driven Acrobot, judged by swing-up", "Not found in the papers reviewed", "—", "Thesis claim"),
    ("Which of delay, torque scale, and friction are identifiable from safe data on such a drive", "Not found in the papers reviewed", "—", "Thesis RQ2; a negative result is still a result"),
    ("How to split a fixed real-time budget between control sequences and plant scenarios", "Partly: [10] spends budget on horizon, [14] on sample efficiency", "[10], [14]", "Paper extension only"),
]

ABOUT = [
    ("Purpose", "Reference list behind 'Literature Review and Suggested Thesis Direction' (Anas Khmais Hamrouni, 8 Oct 2026). Ref numbers [1]–[19] match the report. C1–C8 are context papers outside the thesis scope."),
    ("Columns", "Problem, Method, Key finding: what the paper did. 'Rules out': the novelty claim the paper closes. 'Leaves open': what it does not settle for this thesis."),
    ("Citation counts", "Snapshots, not live values. A blank cell means the source was not checked or had no record; it is not zero. Zero appears only where the source showed zero. 'Other count' gives counts whose index was not named."),
    ("Snapshot dates", "Google Scholar, Semantic Scholar, OpenAlex, IEEE Xplore counts: 6 Oct 2026 unless 'Counts retrieved' says otherwise. Sources disagree; OpenAlex lags on new work."),
    ("Venue metrics", "Only from the 2025 IEEE title list, so only IEEE journals carry a quartile or JIF note."),
    ("Search scope", "Initial paper database, arXiv API, OpenAlex, and citation lookups in Google Scholar, Semantic Scholar, IEEE Xplore (30 Sep – 8 Oct 2026), plus targeted OpenAlex and arXiv queries for belt-, cable-, and remotely driven Acrobots, delay, backlash, identification, and the 61 OpenAlex works citing [3] (checked by title). Not a systematic Scopus or IEEE Xplore sweep."),
    ("Metadata checks", "DOIs, authors, volume, and pages of the journal and conference papers were checked against Crossref on 8 Oct 2026; arXiv records against the arXiv API."),
    ("Google Sheets", "Upload this .xlsx to Google Drive and choose 'Open with Google Sheets', or use File → Import in a blank sheet."),
]

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
GROUP_FILL = {"Core": "FFFFFF", "Supporting": "F3F6FA", "Context": "F7F7F7"}
WRAP = Alignment(wrap_text=True, vertical="top")


def cell_value(row: dict, column: str):
    value = row[FIELD_FOR_COLUMN[column]]
    return "" if value is None else value


def write_sheet(ws, headers: list[tuple[str, int]], rows: list[list], link_col: int | None = None) -> None:
    for c, (name, width) in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=name)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = WRAP
        ws.column_dimensions[get_column_letter(c)].width = width
    for r, values in enumerate(rows, start=2):
        for c, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.alignment = WRAP
            if link_col is not None and c == link_col and isinstance(value, str) and value.startswith("http"):
                cell.hyperlink = value
                cell.font = Font(color="1155CC", underline="single")
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"


def build_sheet() -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "References"
    names = [name for name, _ in COLUMNS]
    rows = [[cell_value(ref, name) for name in names] for ref in REFS]
    write_sheet(ws, COLUMNS, rows, link_col=names.index("Link") + 1)
    for r, ref in enumerate(REFS, start=2):
        fill = PatternFill("solid", fgColor=GROUP_FILL[ref["Priority"]])
        for c in range(1, len(COLUMNS) + 1):
            if c != names.index("Link") + 1:
                ws.cell(row=r, column=c).fill = fill
    ws.freeze_panes = "C2"

    nov = wb.create_sheet("Novelty map")
    write_sheet(
        nov,
        [("Claim one might make", 60), ("Status", 34), ("Held by", 16), ("Consequence for the thesis", 52)],
        [list(row) for row in NOVELTY],
    )

    about = wb.create_sheet("About")
    write_sheet(about, [("Item", 18), ("Note", 120)], [list(row) for row in ABOUT])

    wb.save(HERE / "literature-references.xlsx")

    with open(HERE / "literature-references.csv", "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(names)
        writer.writerows(rows)


CSS = """
@page { size: A4; margin: 14mm 14mm 14mm 14mm; }
html { font-family: "Charter", "Georgia", "Times New Roman", serif; font-size: 10pt; color: #1b1b1b; }
body { max-width: 182mm; margin: 0 auto; line-height: 1.38; }
h1 { font-size: 18pt; margin: 0 0 4pt; color: #1f3a5f; }
h2 { font-size: 12.5pt; margin: 13pt 0 5pt; color: #1f3a5f; border-bottom: 1px solid #c9d3df; padding-bottom: 2pt; }
p { margin: 4pt 0 6pt; }
h2, p:has(> strong:only-child) { break-after: avoid; }
ul, ol { margin: 4pt 0 6pt 16pt; padding: 0; }
li { margin: 2pt 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-family: "Helvetica Neue", Arial, sans-serif; font-size: 8.6pt; line-height: 1.3; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #1f3a5f; color: #fff; text-align: left; font-weight: 600; padding: 4pt 5pt; }
td { border-bottom: 1px solid #dde3ea; padding: 3.5pt 5pt; vertical-align: top; }
tr:nth-child(even) td { background: #f6f8fb; }
a { color: #1155cc; text-decoration: none; }
em { color: #333; }
h2:last-of-type ~ p { font-size: 8.7pt; margin: 1.5pt 0 3pt; line-height: 1.28; }
"""


def build_report() -> None:
    md_text = (HERE / "supervisor-report.md").read_text(encoding="utf-8")
    body = markdown.markdown(md_text, extensions=["tables", "sane_lists"])
    html = (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Literature Review and Suggested Thesis Direction</title>"
        f"<style>{CSS}</style></head><body>{body}</body></html>"
    )
    html_path = HERE / "supervisor-report.html"
    html_path.write_text(html, encoding="utf-8")

    profile = HERE / ".build" / "chrome-profile"
    profile.mkdir(parents=True, exist_ok=True)
    pdf_path = HERE / "supervisor-report.pdf"
    pdf_path.unlink(missing_ok=True)
    chrome = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Headless Chrome on macOS can keep running after the PDF is complete.
    last_size, deadline = -1, time.monotonic() + 90
    try:
        while time.monotonic() < deadline and chrome.poll() is None:
            time.sleep(1)
            size = pdf_path.stat().st_size if pdf_path.exists() else -1
            if size > 0 and size == last_size:
                break
            last_size = size
    finally:
        if chrome.poll() is None:
            chrome.terminate()
            try:
                chrome.wait(timeout=10)
            except subprocess.TimeoutExpired:
                chrome.kill()
    if not pdf_path.exists() or pdf_path.stat().st_size == 0:
        raise RuntimeError("Chrome did not write supervisor-report.pdf")


if __name__ == "__main__":
    build_sheet()
    build_report()
    print("wrote", *(p.name for p in sorted(HERE.glob("literature-references.*")) + sorted(HERE.glob("supervisor-report.*"))))
