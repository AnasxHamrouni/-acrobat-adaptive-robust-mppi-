"""Acrobat bench package.

Importing this package does not open a CAN interface, send frames, or enable
the motor. Hardware contact happens only when a CLI or caller constructs
``MotorCAN`` and uses it as a context manager.
"""

from __future__ import annotations

__version__ = "0.1.0"
