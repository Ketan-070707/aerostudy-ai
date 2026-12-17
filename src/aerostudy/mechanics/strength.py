"""Centroidal properties and separate small-strain load cases.

Homogeneous straight prismatic members, linear isotropic elasticity. Lengths
in m, forces in N, torques in N·m, moduli and stresses in Pa, angles in rad.
No stress concentrations, buckling, plasticity or combined load checks.
"""

from dataclasses import dataclass
from math import isfinite, pi

from aerostudy.core.errors import AeroStudyError


class StrengthError(AeroStudyError):
    default_message_key = "strength.invalid"


def _check(*values: float, positive: bool = False) -> None:
    for v in values:
        if not isfinite(v) or (positive and v <= 0) or (v and not 1e-12 <= abs(v) <= 1e12):
            raise StrengthError("Invalid dimension, modulus or load")


@dataclass(frozen=True)
class Section:
    """Area (m²), second moments (m⁴), centroid above base and total height (m)."""

    area: float
    ix: float
    iy: float
    center: float
    height: float
    bore_radius: float | None = None

    def axial(self, force: float, length: float, young: float) -> tuple[float, float]:
        _check(force)
        _check(length, young, positive=True)
        stress = force / self.area
        return stress, stress * length / young

    def shear(self, force: float) -> float:
        """Mean shear, not the peak local shear."""
        _check(force)
        return force / self.area

    def bending(self, moment: float, y: float) -> float:
        """Bending about the horizontal centroidal axis, signed offset from centroid."""
        _check(moment, y)
        if not -self.center <= y <= self.height - self.center:
            raise StrengthError("Outside section height", message_key="strength.outside")
        return moment * y / self.ix

    def torsion(
        self, torque: float, length: float, shear_modulus: float, radius: float
    ) -> tuple[float, float]:
        _check(torque, radius)
        _check(length, shear_modulus, positive=True)
        if self.bore_radius is None:
            raise StrengthError("Noncircular section", message_key="strength.circular")
        if not self.bore_radius <= radius <= self.height / 2:
            raise StrengthError("Outside shaft material", message_key="strength.radius")
        polar = self.ix + self.iy
        return torque * radius / polar, torque * length / (shear_modulus * polar)


def rectangle(width: float, height: float) -> Section:
    _check(width, height, positive=True)
    return Section(
        width * height, width * height**3 / 12, height * width**3 / 12, height / 2, height
    )


def circle(outer: float, inner: float = 0) -> Section:
    """Outer and inner diameters. Factor differences to retain thin-wall precision."""
    _check(outer, positive=True)
    _check(inner)
    if not 0 <= inner < outer:
        raise StrengthError("Invalid bore", message_key="strength.bore")
    area = pi * (outer - inner) * (outer + inner) / 4
    inertia = area * (outer**2 + inner**2) / 16
    return Section(area, inertia, inertia, outer / 2, outer, inner / 2)


def flanged(width: float, height: float, web: float, flange: float, *, dual: bool) -> Section:
    """Centred web, top flange (T) or identical top and bottom flanges (I)."""
    _check(width, height, web, flange, positive=True)
    depth = height - (2 if dual else 1) * flange
    if depth <= 0 or web >= width:
        raise StrengthError("Invalid flanges or web", message_key="strength.fit")
    parts = [
        (width, flange, height - flange / 2),
        (web, depth, depth / 2 + (flange if dual else 0)),
    ]
    if dual:
        parts.append((width, flange, flange / 2))
    area = sum(w * h for w, h, _ in parts)
    center = height / 2 if dual else sum(w * h * y for w, h, y in parts) / area
    ix = sum(w * h**3 / 12 + w * h * (y - center) ** 2 for w, h, y in parts)
    iy = sum(h * w**3 / 12 for w, h, _ in parts)
    return Section(area, ix, iy, center, height)
