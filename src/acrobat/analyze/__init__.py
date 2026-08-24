"""Offline benchmark analysis for Acrobat motor characterization runs.

Importing this package does not open CAN or contact the motor. It only reads
existing run directories under ``data/`` and writes derived artifacts.
"""

from __future__ import annotations

from acrobat.analyze.metrics import retained_fraction, retained_increment_deg
from acrobat.analyze.pipeline import run_benchmark_analysis

__all__ = [
    "run_benchmark_analysis",
    "retained_increment_deg",
    "retained_fraction",
]
