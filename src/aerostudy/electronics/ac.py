"""RMS phasors with the exp(+jωt) convention and loaded voltage transfer."""

from cmath import rect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import degrees, isfinite, log10, pi, radians, sqrt

import numpy as np

from aerostudy.electronics.dc import Branch, CircuitError, validate


@dataclass(frozen=True)
class Bode:
    hz: list[float]
    gain: list[float]
    phase: list[float]


@dataclass(frozen=True)
class AC:
    hz: float
    volts: dict[str, complex]
    amps: dict[str, complex]
    bode: Bode | None


def resonance(henry: float, farad: float) -> float:
    """Ideal LC natural frequency in Hz, not necessarily a gain peak."""
    if not all(1e-12 <= x <= 1e12 for x in (henry, farad)):
        raise CircuitError("Invalid L or C")
    return 1 / (2 * pi * sqrt(henry * farad))


def analyze(
    parts: Sequence[Branch],
    hz: float,
    port: tuple[str, str] | None = None,
    phases: Mapping[str, float] | None = None,
) -> AC:
    """Solve at hz and optionally sweep two decades on each side of hz."""
    nodes = validate(parts, ac=True)
    if not 1e-6 <= hz <= 1e12:
        raise CircuitError("Invalid frequency", message_key="ac.frequencyError")
    angles = phases or {}
    sources = {p.name for p in parts if p.kind in "VI"}
    if any(
        n not in sources or not isfinite(angle) or abs(angle) > 360 for n, angle in angles.items()
    ):
        raise CircuitError("Invalid phase", message_key="ac.phaseError")
    index = {node: i for i, node in enumerate(nodes)}
    extra = {p.name: i for i, p in enumerate((p for p in parts if p.kind in "VW"), len(nodes))}
    size = len(nodes) + len(extra)
    if not size:
        raise CircuitError("No potential to solve", message_key="ac.floating")
    drives = {
        p.name: rect(p.value, radians(angles.get(p.name, 0))) for p in parts if p.kind in "VI"
    }
    active = [p for p in parts if p.kind in "VI" and p.value]
    if port:
        if port[0] == port[1] or any(n not in index and n != "0" for n in port):
            raise CircuitError("Invalid port", message_key="dc.port")
        if len(active) != 1 or active[0].kind != "V":
            raise CircuitError("Expected one voltage input", message_key="ac.source")

    def point(f: float) -> tuple[dict[str, complex], dict[str, complex]]:
        matrix = np.zeros((size, size), dtype=complex)
        rhs = np.zeros(size, dtype=complex)
        jw = 2j * pi * f
        admittance: dict[str, complex] = {}
        for p in parts:
            ends = [(index[n], s) for n, s in ((p.a, 1), (p.b, -1)) if n != "0"]
            if p.kind in "RLC":
                y = (
                    1 / p.value
                    if p.kind == "R"
                    else jw * p.value
                    if p.kind == "C"
                    else 1 / (jw * p.value)
                )
                if p.a == p.b:
                    admittance[p.name] = 0j
                    continue
                admittance[p.name] = y
                for i, si in ends:
                    for j, sj in ends:
                        matrix[i, j] += si * sj * y
            elif p.kind == "I":
                for i, si in ends:
                    rhs[i] -= si * drives[p.name]
            else:
                k = extra[p.name]
                for i, si in ends:
                    matrix[i, k] += si
                    matrix[k, i] += si
                rhs[k] = drives.get(p.name, 0j)
        try:
            # A single floating LC node at resonance can have condition number
            # one despite cancellation of both stamps down to roundoff.
            singular = np.linalg.svd(matrix, compute_uv=False)
            largest_stamp = max(map(abs, admittance.values()), default=0.0)
            if singular[-1] <= max(singular[0], largest_stamp) * 1e-12:
                raise CircuitError("Ill-conditioned AC system", message_key="ac.singular")
            sol = np.linalg.solve(matrix, rhs)
        except np.linalg.LinAlgError as exc:
            raise CircuitError("Singular AC system", message_key="ac.singular") from exc
        volts = {"0": 0j, **{n: complex(sol[i]) for n, i in index.items()}}
        amps: dict[str, complex] = {}
        for p in parts:
            if p.name in extra:
                amps[p.name] = complex(sol[extra[p.name]])
            elif p.kind == "I":
                amps[p.name] = drives[p.name]
            else:
                amps[p.name] = (volts[p.a] - volts[p.b]) * admittance[p.name]
        return volts, amps

    v, i = point(hz)
    if not port:
        return AC(hz, v, i, None)
    a, b = port
    frequencies = [hz * 10 ** (step / 40) for step in range(-80, 81)]
    response: list[complex] = []
    for f in frequencies:
        potentials = v if f == hz else point(f)[0]
        transfer = (potentials[a] - potentials[b]) / drives[active[0].name]
        if not abs(transfer) > 0 or not isfinite(abs(transfer)):
            raise CircuitError("Undefined logarithmic gain", message_key="ac.zero")
        response.append(transfer)
    phase = [degrees(float(x)) for x in np.unwrap(np.angle(response))]
    return AC(hz, v, i, Bode(frequencies, [20 * log10(abs(x)) for x in response], phase))
