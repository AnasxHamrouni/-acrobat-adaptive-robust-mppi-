"""SocketCAN / python-can motor session.

Importing this module does not open a bus. Constructing ``MotorCAN`` does not
open a bus either. Frames are sent only after ``connect()`` / ``with MotorCAN``.

Safety rules enforced here:

* Default ``armed=False``. Enable ``0x88`` is refused unless armed.
* Incremental ``0xA8`` is refused unless the session is armed. Read-only CLIs
  leave ``armed=False``. The incremental-position CLI arms only after
  ``--confirm-motion``.
* Torque closed-loop ``0xA1`` is refused unless the session is armed **and**
  ``allow_torque_closed_loop=True``. Only ``acrobat-torque-probe`` and
  ``acrobat-backdrive-probe`` set that flag. Campaign CLIs never do. Packed
  ``|iqControl|`` is capped at ``TORQUE_PROBE_MAX_ABS_IQ`` (1024).
  ``iqControl=0`` is refused unless ``allow_torque_zero_iq=True``
  (``acrobat-backdrive-probe`` only).
* Stop ``0x81`` is always allowed and is sent on context-manager exit when
  ``safety.send_stop_on_exit`` is true (live sessions only).
* Dry-run never opens a bus and never transmits.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from types import TracebackType
from typing import Callable, Type

import can

from acrobat.config import BenchConfig
from acrobat.exceptions import (
    BlockedCommandError,
    CommunicationError,
    DryRunError,
    MotorNotArmedError,
    SafetyError,
)
from acrobat.protocol import (
    BLOCKED_COMMANDS,
    CMD_ENABLE,
    CMD_INCREMENTAL_ANGLE,
    CMD_READ_ENCODER,
    CMD_READ_MULTI_TURN,
    CMD_READ_SINGLE_TURN,
    CMD_READ_STATE1,
    CMD_READ_STATE2,
    CMD_STOP,
    CMD_TORQUE_CLOSED_LOOP,
    DLC,
    EncoderReading,
    MultiTurnAngle,
    REPLY_ACCEPTED,
    REPLY_ERROR_FRAME,
    REPLY_HOST_QUERY,
    SingleTurnAngle,
    State1,
    State2,
    TORQUE_PROBE_MAX_ABS_IQ,
    TorqueClosedLoopReply,
    build_enable,
    build_incremental_angle,
    build_read_encoder,
    build_read_multi_turn,
    build_read_single_turn,
    build_read_state1,
    build_read_state2,
    build_stop,
    build_torque_closed_loop,
    classify_reply_frame,
    parse_encoder,
    parse_multi_turn,
    parse_single_turn,
    parse_state1,
    parse_state2,
    parse_torque_closed_loop_reply,
    payload_hex,
    is_matching_reply,
    torque_closed_loop_iq,
)
from acrobat.safety import require_armed, validate_incremental_move, warn_and_countdown

logger = logging.getLogger(__name__)

_READ_COMMANDS = frozenset(
    {
        CMD_STOP,
        CMD_READ_ENCODER,
        CMD_READ_MULTI_TURN,
        CMD_READ_SINGLE_TURN,
        CMD_READ_STATE1,
        CMD_READ_STATE2,
    }
)


@dataclass(frozen=True)
class RejectedCandidate:
    """One RX frame that was not a valid matching motor reply."""

    can_id: int
    payload: bytes
    reason: str
    is_error_frame: bool = False
    is_remote_frame: bool = False


@dataclass(frozen=True)
class MultiTurnAttempt:
    """Outcome of exactly one ``0x92`` transaction (no retry send)."""

    reading: MultiTurnAngle | None
    timed_out: bool
    error_frame: bool
    latency_s: float | None
    timeout_s: float
    t_request_monotonic_s: float
    candidates: tuple[RejectedCandidate, ...]
    host_echoes: tuple[RejectedCandidate, ...] = ()

    @property
    def valid(self) -> bool:
        return self.reading is not None and not self.timed_out and not self.error_frame

    @property
    def host_echo_count(self) -> int:
        return len(self.host_echoes)


class MotorCAN:
    """One-motor SocketCAN session for the Acrobat bench.

    Parameters
    ----------
    config:
        Validated bench configuration (interface, IDs, timeouts, safety).
    armed:
        Must be True to send enable ``0x88``, incremental ``0xA8``, or torque
        ``0xA1``.
    allow_torque_closed_loop:
        Must be True to transmit ``0xA1``. Default False. Campaign sessions
        never set this.
    allow_torque_zero_iq:
        Must be True to transmit ``0xA1`` with ``iqControl=0``. Default False.
        Only ``acrobat-backdrive-probe`` sets this.
    dry_run:
        If True, no bus is opened and no frames are sent.
    """

    def __init__(
        self,
        config: BenchConfig,
        *,
        armed: bool = False,
        dry_run: bool = False,
        allow_torque_closed_loop: bool = False,
        allow_torque_zero_iq: bool = False,
    ) -> None:
        self.config = config
        self.armed = armed
        self.dry_run = dry_run
        self.allow_torque_closed_loop = allow_torque_closed_loop
        self.allow_torque_zero_iq = allow_torque_zero_iq
        self._bus: can.BusABC | None = None
        self._enabled = False
        self._stop_on_exit = config.safety.send_stop_on_exit
        self.trace: list[dict[str, object]] = []

    @property
    def command_id(self) -> int:
        return self.config.motor.command_id

    @property
    def response_id(self) -> int:
        return self.config.motor.response_id

    @property
    def connected(self) -> bool:
        return self._bus is not None

    def connect(self) -> None:
        """Open the configured CAN interface. Does not send any frame."""

        if self.dry_run:
            logger.info("Dry-run: skipping CAN connect")
            return
        if self._bus is not None:
            return
        filters = [
            {
                "can_id": self.response_id,
                "can_mask": 0x7FF,
                "extended": False,
            }
        ]
        try:
            # receive_own_messages must stay false: MS12025 V3 replies on the
            # command ID, so a kernel TX echo would look like a 0x9A/0x90/0x92
            # frame. python-can SocketCAN maps this to CAN_RAW_RECV_OWN_MSGS=0.
            # That does not suppress MCP251x on-wire self-RX of our TX: the
            # controller can enqueue the same arbitration ID we filter for.
            # Do not add a tighter CAN ID filter — it would also drop legitimate
            # motor replies. Query-shaped payloads are discarded in software.
            self._bus = can.Bus(
                interface=self.config.can.interface,
                channel=self.config.can.channel,
                bitrate=self.config.can.bitrate,
                receive_own_messages=self.config.can.receive_own_messages,
                can_filters=filters,
            )
        except Exception as exc:  # python-can raises interface-specific errors
            raise CommunicationError(
                f"Failed to open {self.config.can.interface} "
                f"{self.config.can.channel}: {exc}"
            ) from exc
        logger.info(
            "Opened %s %s bitrate=%s command=0x%03X response=0x%03X",
            self.config.can.interface,
            self.config.can.channel,
            self.config.can.bitrate,
            self.command_id,
            self.response_id,
        )

    def drain_receive_queue(
        self,
        *,
        window_s: float,
        poll_s: float = 0.01,
        monotonic_fn: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> list[tuple[int, bytes]]:
        """Non-blockingly drain leftover RX frames for ``window_s`` seconds.

        Does not transmit. Frames are returned as ``(can_id, payload)`` and are
        not recorded on ``trace`` or validated as protocol replies.
        """

        if self.dry_run:
            return []
        if self._bus is None:
            raise CommunicationError("CAN bus is not connected; call connect() first")

        frames: list[tuple[int, bytes]] = []
        deadline = monotonic_fn() + max(0.0, float(window_s))
        while True:
            message = self._bus.recv(timeout=0.0)
            if message is not None:
                if message.is_error_frame or message.is_remote_frame:
                    continue
                frames.append((int(message.arbitration_id), bytes(message.data)))
                continue
            now = monotonic_fn()
            if now >= deadline:
                return frames
            sleep_fn(min(poll_s, deadline - now))

    def disconnect(self) -> None:
        if self._bus is None:
            return
        try:
            self._bus.shutdown()
        finally:
            self._bus = None

    def __enter__(self) -> MotorCAN:
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: Type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if self._stop_on_exit and not self.dry_run:
                try:
                    self.stop()
                except Exception:
                    logger.exception("Failed to send stop 0x81 during cleanup")
        finally:
            self.disconnect()

    def stop(self) -> None:
        """Send motor stop ``0x81``. Always allowed, including unarmed sessions."""

        self._send(build_stop(), expect_reply=False)

    def enable(self, *, countdown: bool = True) -> None:
        """Send motor-on ``0x88``. Requires an armed session; prints a countdown."""

        require_armed(self.armed, action="send enable 0x88")
        if countdown:
            warn_and_countdown(
                self.config.safety.motion_countdown_s,
                message=(
                    f"About to send ENABLE 0x88 to command ID "
                    f"0x{self.command_id:03X} ({self.config.motor.name})."
                ),
            )
        self._send(build_enable(), expect_reply=False)
        self._enabled = True

    def read_encoder(self) -> EncoderReading:
        """Query encoder feedback ``0x90``."""

        payload = self._transact(build_read_encoder())
        return parse_encoder(payload)

    def read_multi_turn(self) -> MultiTurnAngle:
        """Query multi-turn angle ``0x92``. Read-only; never enables the motor."""

        payload = self._transact(build_read_multi_turn())
        return parse_multi_turn(payload)

    def observe_multi_turn(self) -> MultiTurnAttempt:
        """One ``0x92`` TX and wait until a valid reply, timeout, or error frame.

        Does not resend on timeout. Query-shaped ``92 00 00 00 00 00 00 00`` is
        never decoded as an angle. Host-query echoes are discarded and the wait
        continues until the original ``can.timeout_s`` deadline. Does not change
        ``_recv_matching``.
        """

        request = build_read_multi_turn()
        t_request = time.monotonic()
        self._send(request, expect_reply=False)
        return self._recv_observed(request, t_request=t_request)

    def read_state1(self) -> State1:
        """Query motor state 1 ``0x9A`` (voltage, error byte)."""

        payload = self._transact(build_read_state1())
        return parse_state1(payload)

    def read_state2(self) -> State2:
        """Query motor state 2 ``0x9C``. Current/speed fields are uncalibrated."""

        payload = self._transact(build_read_state2())
        return parse_state2(payload)

    def read_single_turn(self) -> SingleTurnAngle:
        """Query single-turn angle ``0x94``."""

        payload = self._transact(build_read_single_turn())
        return parse_single_turn(payload)

    def send_payload(self, payload: bytes, *, expect_reply: bool = False) -> bytes | None:
        """Low-level transmit with the allow-list applied.

        Incremental ``0xA8`` is allowed only when the session is armed.
        Torque closed-loop ``0xA1`` is allowed only when the session is armed
        and ``allow_torque_closed_loop`` is True.
        """

        return self._send(bytes(payload), expect_reply=expect_reply)

    def send_torque_closed_loop(self, iq_control: int) -> TorqueClosedLoopReply:
        """Send one tiny torque closed-loop command ``0xA1``. Requires the flag."""

        require_armed(self.armed, action="send torque closed-loop 0xA1")
        if not self.allow_torque_closed_loop:
            raise BlockedCommandError(
                "Refusing 0xA1: allow_torque_closed_loop is False "
                "(campaign CLIs never enable this)"
            )
        payload = build_torque_closed_loop(iq_control)
        reply = self._transact(payload)
        return parse_torque_closed_loop_reply(reply)

    def refresh_torque_closed_loop(
        self, iq_control: int, *, expect_reply: bool = True
    ) -> None:
        """Re-send ``0xA1``. Default waits for the reply to keep RX clean."""

        require_armed(self.armed, action="refresh torque closed-loop 0xA1")
        if not self.allow_torque_closed_loop:
            raise BlockedCommandError(
                "Refusing 0xA1 refresh: allow_torque_closed_loop is False"
            )
        payload = build_torque_closed_loop(iq_control)
        if expect_reply:
            self._transact(payload)
            return
        self._send(payload, expect_reply=False)

    def incremental_move(self, *, angle_deg: float, speed_dps: float) -> bytes:
        """Send one incremental position command ``0xA8``. Requires armed."""

        require_armed(self.armed, action="send incremental 0xA8")
        validate_incremental_move(
            angle_deg=angle_deg,
            speed_dps=speed_dps,
            safety=self.config.safety,
            armed=self.armed,
        )
        payload = build_incremental_angle(angle_deg=angle_deg, speed_dps=speed_dps)
        return self._transact(payload)

    def _transact(self, payload: bytes) -> bytes:
        reply = self._send(payload, expect_reply=True)
        if reply is None:
            raise CommunicationError("Expected a reply payload but received none")
        return reply

    def _send(self, payload: bytes, *, expect_reply: bool) -> bytes | None:
        if len(payload) != DLC:
            raise BlockedCommandError(f"Payload DLC must be {DLC}, got {len(payload)}")
        command = payload[0]
        self._assert_command_allowed(command)
        if command == CMD_TORQUE_CLOSED_LOOP:
            self._assert_torque_probe_payload(payload)

        if self.dry_run:
            logger.info(
                "Dry-run: would send id=0x%03X data=%s",
                self.command_id,
                payload_hex(payload),
            )
            if expect_reply:
                raise DryRunError(
                    "Dry-run cannot receive motor replies; omit --dry-run on the Pi"
                )
            return None

        if self._bus is None:
            raise CommunicationError("CAN bus is not connected; call connect() first")

        message = can.Message(
            arbitration_id=self.command_id,
            data=payload,
            is_extended_id=False,
        )
        self._flush_rx()
        try:
            self._bus.send(message, timeout=self.config.can.timeout_s)
        except can.CanError as exc:
            raise CommunicationError(f"CAN send failed: {exc}") from exc
        self._record(
            event="tx",
            direction="tx",
            can_id=self.command_id,
            payload=payload,
            accepted=True,
        )

        if not expect_reply:
            return None
        return self._recv_matching(payload)

    def _assert_command_allowed(self, command: int) -> None:
        if command == CMD_TORQUE_CLOSED_LOOP:
            if not self.allow_torque_closed_loop:
                raise BlockedCommandError(
                    "Command 0xA1 (torque closed-loop) is blocked unless "
                    "allow_torque_closed_loop is set (acrobat-torque-probe only)"
                )
            if not self.armed:
                raise MotorNotArmedError(
                    "Refusing to send torque 0xA1: MotorCAN is not armed"
                )
            return
        if command in BLOCKED_COMMANDS:
            raise BlockedCommandError(
                f"Command 0x{command:02X} is blocked (PID/ROM/open-loop/motion)"
            )
        if command == CMD_INCREMENTAL_ANGLE:
            if not self.armed:
                raise MotorNotArmedError(
                    "Refusing to send incremental 0xA8: MotorCAN is not armed"
                )
            return
        if command == CMD_ENABLE and not self.armed:
            raise MotorNotArmedError(
                "Refusing to send enable 0x88: MotorCAN is not armed"
            )
        if command not in _READ_COMMANDS and command != CMD_ENABLE:
            raise BlockedCommandError(
                f"Command 0x{command:02X} is not in the MotorCAN allow-list"
            )

    def _assert_torque_probe_payload(self, payload: bytes) -> None:
        if payload[1:4] != b"\x00\x00\x00" or payload[6:8] != b"\x00\x00":
            raise SafetyError(
                "Refusing 0xA1 payload that is not DATA[1:4]=0 and DATA[6:8]=0"
            )
        iq = torque_closed_loop_iq(payload)
        if iq == 0 and not self.allow_torque_zero_iq:
            raise SafetyError(
                "Refusing 0xA1 with iqControl=0 unless allow_torque_zero_iq is set "
                "(acrobat-backdrive-probe only)"
            )
        if iq != 0 and abs(iq) > TORQUE_PROBE_MAX_ABS_IQ:
            raise SafetyError(
                f"Refusing 0xA1 |iqControl|={abs(iq)} "
                f"(probe cap {TORQUE_PROBE_MAX_ABS_IQ}; vendor full-scale is ±2048)"
            )

    def _flush_rx(self) -> None:
        assert self._bus is not None
        while True:
            leftover = self._bus.recv(timeout=0)
            if leftover is None:
                return

    def _recv_matching(self, request: bytes) -> bytes:
        assert self._bus is not None
        command = request[0]
        deadline = time.monotonic() + self.config.can.timeout_s
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CommunicationError(
                    f"Timed out waiting for reply 0x{command:02X} from "
                    f"0x{self.response_id:03X} on {self.config.can.channel}"
                )
            message = self._bus.recv(timeout=remaining)
            if message is None:
                continue
            if message.is_error_frame or message.is_remote_frame:
                continue
            data = bytes(message.data)
            accepted = is_matching_reply(
                arbitration_id=message.arbitration_id,
                data=data,
                expected_id=self.response_id,
                expected_command=command,
                request=request,
            )
            self._record(
                event="rx",
                direction="rx",
                can_id=message.arbitration_id,
                payload=data,
                accepted=accepted,
            )
            if not accepted:
                logger.debug(
                    "Ignoring CAN frame id=0x%03X data=%s (not a %s reply; "
                    "query-shaped host echo is discarded and wait continues)",
                    message.arbitration_id,
                    payload_hex(data),
                    payload_hex(request[:1]),
                )
                continue
            return data

    def _recv_observed(self, request: bytes, *, t_request: float) -> MultiTurnAttempt:
        """Wait for one valid matching reply until the original timeout deadline.

        Query-shaped host echoes are recorded separately and do not count as
        motor reply candidates. They never end the wait and never decode as an
        angle. A loss is returned only if no accepted reply arrives by
        ``t_request + timeout_s``. Never resends.
        """

        assert self._bus is not None
        command = request[0]
        timeout_s = float(self.config.can.timeout_s)
        deadline = t_request + timeout_s
        candidates: list[RejectedCandidate] = []
        host_echoes: list[RejectedCandidate] = []
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return MultiTurnAttempt(
                    reading=None,
                    timed_out=True,
                    error_frame=False,
                    latency_s=None,
                    timeout_s=timeout_s,
                    t_request_monotonic_s=t_request,
                    candidates=tuple(candidates),
                    host_echoes=tuple(host_echoes),
                )
            message = self._bus.recv(timeout=remaining)
            if message is None:
                continue
            data = bytes(message.data)
            is_error = bool(getattr(message, "is_error_frame", False))
            is_remote = bool(getattr(message, "is_remote_frame", False))
            reason = classify_reply_frame(
                arbitration_id=int(message.arbitration_id),
                data=data,
                expected_id=self.response_id,
                expected_command=command,
                request=request,
                is_error_frame=is_error,
                is_remote_frame=is_remote,
            )
            accepted = reason == REPLY_ACCEPTED
            self._record(
                event="rx",
                direction="rx",
                can_id=int(message.arbitration_id),
                payload=data,
                accepted=accepted,
            )
            if accepted:
                now = time.monotonic()
                return MultiTurnAttempt(
                    reading=parse_multi_turn(data),
                    timed_out=False,
                    error_frame=False,
                    latency_s=max(0.0, now - t_request),
                    timeout_s=timeout_s,
                    t_request_monotonic_s=t_request,
                    candidates=tuple(candidates),
                    host_echoes=tuple(host_echoes),
                )
            rejected = RejectedCandidate(
                can_id=int(message.arbitration_id),
                payload=data,
                reason=reason,
                is_error_frame=is_error,
                is_remote_frame=is_remote,
            )
            if reason == REPLY_HOST_QUERY:
                host_echoes.append(rejected)
                logger.debug(
                    "Discarding query-shaped host echo id=0x%03X data=%s; "
                    "continuing until %.3fs deadline",
                    int(message.arbitration_id),
                    payload_hex(data),
                    timeout_s,
                )
                continue
            candidates.append(rejected)
            if reason == REPLY_ERROR_FRAME:
                return MultiTurnAttempt(
                    reading=None,
                    timed_out=False,
                    error_frame=True,
                    latency_s=None,
                    timeout_s=timeout_s,
                    t_request_monotonic_s=t_request,
                    candidates=tuple(candidates),
                    host_echoes=tuple(host_echoes),
                )

    def _record(
        self,
        *,
        event: str,
        direction: str,
        can_id: int,
        payload: bytes,
        accepted: bool | None,
    ) -> None:
        self.trace.append(
            {
                "event": event,
                "direction": direction,
                "can_id": can_id,
                "dlc": len(payload),
                "payload_hex": payload_hex(payload),
                "command": payload[0] if payload else None,
                "accepted": accepted,
                "monotonic_s": time.monotonic(),
            }
        )

    def interface_diagnostics(self) -> dict[str, object]:
        """Best-effort CAN interface state; never infers motor failure."""

        return can_interface_diagnostics(
            channel=self.config.can.channel,
            timeout_s=self.config.can.timeout_s,
            bus=self._bus,
        )


def can_interface_diagnostics(
    *,
    channel: str,
    timeout_s: float | None = None,
    bus: object | None = None,
) -> dict[str, object]:
    """Read SocketCAN/sysfs counters when present. Offline-safe if files missing."""

    from pathlib import Path

    out: dict[str, object] = {"channel": channel}
    if timeout_s is not None:
        out["can_timeout_s"] = float(timeout_s)
    if bus is not None:
        state = getattr(bus, "state", None)
        if state is not None:
            out["bus_state"] = str(state)
        channel_info = getattr(bus, "channel_info", None)
        if channel_info is not None:
            out["channel_info"] = str(channel_info)
    base = Path("/sys/class/net") / str(channel)
    for name in ("operstate", "carrier"):
        path = base / name
        if path.is_file():
            try:
                out[name] = path.read_text(encoding="utf-8").strip()
            except OSError:
                continue
    stats = base / "statistics"
    for name in (
        "rx_errors",
        "tx_errors",
        "rx_dropped",
        "tx_dropped",
        "rx_over_errors",
        "rx_crc_errors",
        "collisions",
    ):
        path = stats / name
        if path.is_file():
            try:
                out[name] = path.read_text(encoding="utf-8").strip()
            except OSError:
                continue
    out["note"] = (
        "Interface counters and a single 0x92 communication timeout do not "
        "establish motor failure."
    )
    return out
