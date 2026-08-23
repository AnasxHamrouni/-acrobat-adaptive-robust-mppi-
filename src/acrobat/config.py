"""Load and validate YAML bench configuration.

Nothing in this module opens a CAN bus or talks to a motor. Identifiers,
interface names, and safety limits come from the YAML file — not from
hardcoded operational defaults in Python.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping

import yaml

from acrobat.exceptions import ConfigError

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_CONFIG_CANDIDATES = (
    Path.cwd() / "configs" / "default.yaml",
    _REPO_ROOT / "configs" / "default.yaml",
)

_REQUIRED_SECTIONS = ("project", "can", "motor", "safety", "logging", "experiments")
_CAN_KEYS = (
    "interface",
    "channel",
    "bitrate",
    "timeout_s",
    "receive_own_messages",
)
_MOTOR_KEYS = (
    "name",
    "node_id",
    "command_id_base",
    "response_id",
    "encoder_resolution",
    "encoder_offset_hint",
)
_SAFETY_KEYS = (
    "voltage_min_v",
    "voltage_max_v",
    "max_incremental_angle_deg",
    "max_speed_dps",
    "min_speed_dps",
    "max_test_duration_s",
    "max_repetitions",
    "motion_countdown_s",
    "send_stop_on_exit",
)
_LOGGING_KEYS = ("data_root",)
_ENCODER_NOISE_KEYS = ("samples", "interval_s")
_PROJECT_KEYS = ("robot", "purpose", "protocol")

_CLASSICAL_CAN_MAX_ID = 0x7FF


@dataclass(frozen=True)
class ProjectConfig:
    robot: str
    purpose: str
    protocol: str


@dataclass(frozen=True)
class CanConfig:
    interface: str
    channel: str
    bitrate: int
    timeout_s: float
    receive_own_messages: bool


@dataclass(frozen=True)
class MotorConfig:
    name: str
    node_id: int
    command_id_base: int
    response_id: int
    encoder_resolution: int
    encoder_offset_hint: int | None

    @property
    def command_id(self) -> int:
        return self.command_id_base + self.node_id


@dataclass(frozen=True)
class SafetyConfig:
    voltage_min_v: float
    voltage_max_v: float
    max_incremental_angle_deg: float
    max_speed_dps: float
    min_speed_dps: float
    max_test_duration_s: float
    max_repetitions: int
    motion_countdown_s: float
    send_stop_on_exit: bool


@dataclass(frozen=True)
class LoggingConfig:
    data_root: str


@dataclass(frozen=True)
class EncoderNoiseConfig:
    samples: int
    interval_s: float


@dataclass(frozen=True)
class ExperimentsConfig:
    encoder_noise: EncoderNoiseConfig


@dataclass(frozen=True)
class BenchConfig:
    """Validated bench configuration.

    Attributes
    ----------
    source_path:
        Path the YAML was loaded from, or ``None`` if loaded from a mapping.
    raw:
        The original mapping after YAML parse, used for snapshots.
    """

    project: ProjectConfig
    can: CanConfig
    motor: MotorConfig
    safety: SafetyConfig
    logging: LoggingConfig
    experiments: ExperimentsConfig
    source_path: Path | None
    raw: dict[str, Any]

    def resolved_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dict including derived CAN IDs."""

        data = {
            "project": asdict(self.project),
            "can": asdict(self.can),
            "motor": {
                **asdict(self.motor),
                "command_id": self.motor.command_id,
            },
            "safety": asdict(self.safety),
            "logging": asdict(self.logging),
            "experiments": {
                "encoder_noise": asdict(self.experiments.encoder_noise),
            },
        }
        if self.source_path is not None:
            data["source_path"] = str(self.source_path)
        return data


def default_config_path() -> Path:
    """Return the first existing default config path, or the repo copy."""

    for candidate in _DEFAULT_CONFIG_CANDIDATES:
        if candidate.is_file():
            return candidate
    return _DEFAULT_CONFIG_CANDIDATES[-1]


def load_config(path: str | Path | None = None) -> BenchConfig:
    """Load YAML from ``path`` (or the default file) and validate it."""

    config_path = Path(path) if path is not None else default_config_path()
    if not config_path.is_file():
        raise ConfigError(f"Configuration file not found: {config_path}")
    try:
        with config_path.open("r", encoding="utf-8") as handle:
            loaded = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {config_path}: {exc}") from exc
    if not isinstance(loaded, dict):
        raise ConfigError(f"Configuration root in {config_path} must be a mapping")
    return parse_config(loaded, source_path=config_path)


def parse_config(
    raw: Mapping[str, Any],
    *,
    source_path: Path | None = None,
) -> BenchConfig:
    """Validate a mapping and return a ``BenchConfig``."""

    data = dict(raw)
    _require_keys(data, _REQUIRED_SECTIONS, where="top-level config")

    project = _parse_project(data["project"])
    can = _parse_can(data["can"])
    motor = _parse_motor(data["motor"])
    safety = _parse_safety(data["safety"])
    logging = _parse_logging(data["logging"])
    experiments = _parse_experiments(data["experiments"])
    if can.receive_own_messages:
        raise ConfigError(
            "can.receive_own_messages must be false so SocketCAN does not "
            "deliver local TX frames as if they were motor replies "
            "(required for MS12025 V3 same-ID command/response)"
        )
    return BenchConfig(
        project=project,
        can=can,
        motor=motor,
        safety=safety,
        logging=logging,
        experiments=experiments,
        source_path=source_path,
        raw=data,
    )


def _require_keys(mapping: Mapping[str, Any], keys: tuple[str, ...], *, where: str) -> None:
    missing = [key for key in keys if key not in mapping]
    if missing:
        raise ConfigError(f"Missing keys in {where}: {', '.join(missing)}")
    unknown = [key for key in mapping if key not in keys]
    if unknown:
        raise ConfigError(f"Unknown keys in {where}: {', '.join(sorted(unknown))}")


def _parse_project(raw: Any) -> ProjectConfig:
    mapping = _require_mapping(raw, "project")
    _require_keys(mapping, _PROJECT_KEYS, where="project")
    robot = _require_str(mapping["robot"], "project.robot")
    purpose = _require_str(mapping["purpose"], "project.purpose")
    protocol = _require_str(mapping["protocol"], "project.protocol")
    return ProjectConfig(robot=robot, purpose=purpose, protocol=protocol)


def _parse_can(raw: Any) -> CanConfig:
    mapping = _require_mapping(raw, "can")
    _require_keys(mapping, _CAN_KEYS, where="can")
    interface = _require_str(mapping["interface"], "can.interface")
    channel = _require_str(mapping["channel"], "can.channel")
    bitrate = _require_int(mapping["bitrate"], "can.bitrate")
    timeout_s = _require_float(mapping["timeout_s"], "can.timeout_s")
    receive_own_messages = _require_bool(
        mapping["receive_own_messages"], "can.receive_own_messages"
    )
    if bitrate <= 0:
        raise ConfigError(f"can.bitrate must be positive, got {bitrate}")
    if timeout_s <= 0:
        raise ConfigError(f"can.timeout_s must be positive, got {timeout_s}")
    return CanConfig(
        interface=interface,
        channel=channel,
        bitrate=bitrate,
        timeout_s=timeout_s,
        receive_own_messages=receive_own_messages,
    )


def _parse_motor(raw: Any) -> MotorConfig:
    mapping = _require_mapping(raw, "motor")
    _require_keys(mapping, _MOTOR_KEYS, where="motor")
    name = _require_str(mapping["name"], "motor.name")
    node_id = _require_int(mapping["node_id"], "motor.node_id")
    command_id_base = _require_int(mapping["command_id_base"], "motor.command_id_base")
    response_id = _require_int(mapping["response_id"], "motor.response_id")
    encoder_resolution = _require_int(
        mapping["encoder_resolution"], "motor.encoder_resolution"
    )
    offset_hint_raw = mapping["encoder_offset_hint"]
    encoder_offset_hint = (
        None
        if offset_hint_raw is None
        else _require_int(offset_hint_raw, "motor.encoder_offset_hint")
    )

    if not 1 <= node_id <= 32:
        raise ConfigError(f"motor.node_id must be in 1..32, got {node_id}")
    if encoder_resolution <= 1:
        raise ConfigError(
            f"motor.encoder_resolution must be > 1, got {encoder_resolution}"
        )
    if encoder_offset_hint is not None and not 0 <= encoder_offset_hint < encoder_resolution:
        raise ConfigError(
            "motor.encoder_offset_hint must be in "
            f"[0, {encoder_resolution}), got {encoder_offset_hint}"
        )

    command_id = command_id_base + node_id
    for label, can_id in (("command_id", command_id), ("response_id", response_id)):
        if not 0 <= can_id <= _CLASSICAL_CAN_MAX_ID:
            raise ConfigError(
                f"motor.{label} 0x{can_id:X} is outside 11-bit classical CAN"
            )
    return MotorConfig(
        name=name,
        node_id=node_id,
        command_id_base=command_id_base,
        response_id=response_id,
        encoder_resolution=encoder_resolution,
        encoder_offset_hint=encoder_offset_hint,
    )


def _parse_safety(raw: Any) -> SafetyConfig:
    mapping = _require_mapping(raw, "safety")
    _require_keys(mapping, _SAFETY_KEYS, where="safety")
    voltage_min_v = _require_float(mapping["voltage_min_v"], "safety.voltage_min_v")
    voltage_max_v = _require_float(mapping["voltage_max_v"], "safety.voltage_max_v")
    max_incremental_angle_deg = _require_float(
        mapping["max_incremental_angle_deg"], "safety.max_incremental_angle_deg"
    )
    max_speed_dps = _require_float(mapping["max_speed_dps"], "safety.max_speed_dps")
    min_speed_dps = _require_float(mapping["min_speed_dps"], "safety.min_speed_dps")
    max_test_duration_s = _require_float(
        mapping["max_test_duration_s"], "safety.max_test_duration_s"
    )
    max_repetitions = _require_int(mapping["max_repetitions"], "safety.max_repetitions")
    motion_countdown_s = _require_float(
        mapping["motion_countdown_s"], "safety.motion_countdown_s"
    )
    send_stop_on_exit = _require_bool(
        mapping["send_stop_on_exit"], "safety.send_stop_on_exit"
    )

    if voltage_min_v >= voltage_max_v:
        raise ConfigError(
            f"safety.voltage_min_v ({voltage_min_v}) must be < "
            f"safety.voltage_max_v ({voltage_max_v})"
        )
    if voltage_min_v <= 0 or voltage_max_v <= 0:
        raise ConfigError("safety voltage bounds must be positive")
    if max_incremental_angle_deg <= 0:
        raise ConfigError("safety.max_incremental_angle_deg must be positive")
    if min_speed_dps <= 0:
        raise ConfigError("safety.min_speed_dps must be positive")
    if max_speed_dps < min_speed_dps:
        raise ConfigError(
            f"safety.max_speed_dps ({max_speed_dps}) must be >= "
            f"safety.min_speed_dps ({min_speed_dps})"
        )
    if max_test_duration_s <= 0:
        raise ConfigError("safety.max_test_duration_s must be positive")
    if max_repetitions < 1:
        raise ConfigError("safety.max_repetitions must be >= 1")
    if motion_countdown_s < 3.0:
        raise ConfigError(
            "safety.motion_countdown_s must be >= 3 seconds so armed motion "
            "cannot skip the warning countdown"
        )
    return SafetyConfig(
        voltage_min_v=voltage_min_v,
        voltage_max_v=voltage_max_v,
        max_incremental_angle_deg=max_incremental_angle_deg,
        max_speed_dps=max_speed_dps,
        min_speed_dps=min_speed_dps,
        max_test_duration_s=max_test_duration_s,
        max_repetitions=max_repetitions,
        motion_countdown_s=motion_countdown_s,
        send_stop_on_exit=send_stop_on_exit,
    )


def _parse_logging(raw: Any) -> LoggingConfig:
    mapping = _require_mapping(raw, "logging")
    _require_keys(mapping, _LOGGING_KEYS, where="logging")
    data_root = _require_str(mapping["data_root"], "logging.data_root")
    if not data_root:
        raise ConfigError("logging.data_root must be a non-empty path")
    return LoggingConfig(data_root=data_root)


def _parse_experiments(raw: Any) -> ExperimentsConfig:
    mapping = _require_mapping(raw, "experiments")
    if "encoder_noise" not in mapping:
        raise ConfigError("Missing keys in experiments: encoder_noise")
    unknown = [key for key in mapping if key != "encoder_noise"]
    if unknown:
        raise ConfigError(f"Unknown keys in experiments: {', '.join(sorted(unknown))}")
    noise = _require_mapping(mapping["encoder_noise"], "experiments.encoder_noise")
    _require_keys(noise, _ENCODER_NOISE_KEYS, where="experiments.encoder_noise")
    samples = _require_int(noise["samples"], "experiments.encoder_noise.samples")
    interval_s = _require_float(
        noise["interval_s"], "experiments.encoder_noise.interval_s"
    )
    if samples < 1:
        raise ConfigError("experiments.encoder_noise.samples must be >= 1")
    if interval_s <= 0:
        raise ConfigError("experiments.encoder_noise.interval_s must be positive")
    return ExperimentsConfig(
        encoder_noise=EncoderNoiseConfig(samples=samples, interval_s=interval_s)
    )


def _require_mapping(value: Any, where: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be a mapping")
    return value


def _require_str(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where} must be a non-empty string")
    return value.strip()


def _require_bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{where} must be a boolean (got {type(value).__name__})")
    return value


def _require_int(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{where} must be an integer (got {type(value).__name__})")
    return value


def _require_float(value: Any, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{where} must be a number (got {type(value).__name__})")
    return float(value)
