"""Constant-drop DC diodes. A is the anode, B the cathode.

D specifies forward voltage in V. Z specifies positive reverse breakdown
voltage in V with a fixed 0.7 V forward drop. No dynamic resistance or leakage.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import product

from aerostudy.electronics.dc import Branch, CircuitError, OperatingPoint, solve


@dataclass(frozen=True)
class Bias(OperatingPoint):
    states: dict[str, str]


def _forward(device: Branch) -> float:
    return device.value if device.kind == "D" else 0.7


def _consistent(device: Branch, state: str, drop: float, current: float) -> bool:
    # At zero current assign the boundary to the off state only.
    if state == "forward":
        return current > 0
    if state == "reverse":
        return current < 0
    return drop <= _forward(device) and (device.kind == "D" or drop >= -device.value)


def bias(parts: Sequence[Branch], check: Callable[[], None] | None = None) -> Bias:
    """Iterate all states (at most 81) and require a unique consistent solution."""
    devices = [p for p in parts if p.kind in ("D", "Z")]
    if not 1 <= len(devices) <= 4:
        raise CircuitError("Too many diodes", message_key="diode.count")
    if len(set(p.name for p in parts)) != len(parts) or len(parts) > 32:
        raise CircuitError("Invalid circuit size or duplicate identifier")
    if any(
        not re.fullmatch(r"[DdZz][a-zA-Z0-9_]{0,15}", p.name) or not 1e-12 <= p.value <= 1e12
        for p in devices
    ):
        raise CircuitError("Invalid threshold", message_key="diode.threshold")
    linear = [p for p in parts if p.kind not in ("D", "Z")]
    choices = [
        ("off", "forward", "reverse") if p.kind == "Z" else ("off", "forward") for p in devices
    ]
    found = None
    for states in product(*choices):
        if check:
            check()
        trial = linear.copy()
        names: dict[str, str] = {}
        for index, (device, state) in enumerate(zip(devices, states, strict=True)):
            prefix = "I" if state == "off" else "V"
            reserved = {p.name for p in trial}
            alias = next(
                f"{prefix}_bias_{j}"
                for j in range(index, index + 33)
                if f"{prefix}_bias_{j}" not in reserved
            )
            names[alias] = device.name
            drop = {"off": 0.0, "forward": _forward(device), "reverse": -device.value}[state]
            trial.append(Branch(alias, device.a, device.b, drop))
        try:
            dc = solve(trial)
        except CircuitError as exc:
            if exc.message_key not in ("dc.loop", "dc.short", "dc.floating"):
                raise
            if exc.message_key in ("dc.loop", "dc.short") and not any(s != "off" for s in states):
                raise
            continue
        if not all(
            _consistent(p, state, dc.drops[key], dc.amps[key])
            for p, state, key in zip(devices, states, names, strict=True)
        ):
            continue
        if found is not None:
            raise CircuitError("Multiple solutions", message_key="diode.ambiguous")

        def restore(data: dict[str, float], names: dict[str, str] = names) -> dict[str, float]:
            return {names.get(k, k): v for k, v in data.items()}

        found = Bias(
            dc.volts,
            restore(dc.amps),
            restore(dc.watts),
            None,
            restore(dc.drops),
            dict(zip(names.values(), states, strict=True)),
        )
    if found is None:
        raise CircuitError("No definite conduction state", message_key="diode.none")
    return found
