"""Exception hierarchy for Acrobat bench tools."""

from __future__ import annotations


class AcrobatError(Exception):
    """Base class for all Acrobat bench errors."""


class ConfigError(AcrobatError):
    """YAML configuration is missing, malformed, or fails validation."""


class ProtocolError(AcrobatError):
    """CAN payload cannot be packed or parsed as a V2.35 frame."""


class CommunicationError(AcrobatError):
    """Timeout or bus error while talking to the motor."""


class DryRunError(AcrobatError):
    """A live bus operation was requested while dry-run is enabled."""


class SafetyError(AcrobatError):
    """A safety interlock rejected the requested operation."""


class MotorNotArmedError(SafetyError):
    """An enable or motion command was requested without an armed session."""


class MotorFaultError(SafetyError):
    """State 1 error byte is nonzero."""


class VoltageOutOfRangeError(SafetyError):
    """Reported supply voltage is outside configured bounds."""


class BlockedCommandError(SafetyError):
    """A command byte is not allowed by this software."""


class MotionNotImplementedError(SafetyError):
    """Incremental / motion commands are not exposed by MotorCAN yet."""
