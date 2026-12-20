"""Discrete schematic geometry and conductor connectivity shared by the grid and netlist."""

import re
from dataclasses import dataclass, field, replace
from itertools import pairwise

from aerostudy.electronics.dc import CircuitError

type Point = tuple[int, int]
WIDTH, HEIGHT = 16, 10
KINDS = ("R", "V", "I", "C", "L", "D", "Z", "W")


@dataclass(frozen=True)
class Element:
    name: str
    a: Point
    b: Point
    value: str = ""

    @property
    def kind(self) -> str:
        return self.name[0]

    def points(self) -> set[Point]:
        x, y = self.a
        u, v = self.b
        if (x == u) == (y == v) or not all(
            0 <= i <= WIDTH and 0 <= j <= HEIGHT for i, j in (self.a, self.b)
        ):
            raise CircuitError("Invalid endpoints", message_key="grid.straight")
        if self.kind != "W" and abs(x - u) + abs(y - v) < 3:
            raise CircuitError("Short symbol", message_key="grid.spacing")
        return {
            (i, j) for i in range(min(x, u), max(x, u) + 1) for j in range(min(y, v), max(y, v) + 1)
        }


@dataclass(frozen=True)
class Drawing:
    elements: tuple[Element, ...] = ()
    labels: dict[Point, str] = field(default_factory=dict[Point, str])

    def __post_init__(self) -> None:
        if len(self.elements) > 64 or sum(e.kind != "W" for e in self.elements) > 32:
            raise CircuitError("Drawing too large", message_key="grid.limit")
        occupied: set[Point] = set()
        bodies: set[Point] = set()
        edges: set[tuple[Point, Point]] = set()
        for e in self.elements:
            pts = e.points()
            middle: set[Point] = pts - {e.a, e.b} if e.kind != "W" else set()
            ordered = sorted(pts)
            spans = set(pairwise(ordered))
            if middle & occupied or pts & bodies or edges & spans:
                raise CircuitError("Overlapping symbols", message_key="grid.overlap")
            occupied.update(pts)
            bodies.update(middle)
            edges.update(spans)
        if not self.labels.keys() <= occupied - bodies:
            raise CircuitError("Not a terminal", message_key="grid.terminal")
        if any(not re.fullmatch(r"[a-zA-Z0-9_]{1,16}", name) for name in self.labels.values()):
            raise CircuitError("Invalid label", message_key="grid.labelError")

    def added(self, kind: str, a: Point, b: Point, value: str) -> "Drawing":
        names = {e.name for e in self.elements}
        name = next(f"{kind}{i}" for i in range(1, len(names) + 2) if f"{kind}{i}" not in names)
        return Drawing(
            (*self.elements, Element(name, a, b, "" if kind == "W" else value)), self.labels
        )

    def named(self, point: Point, name: str) -> "Drawing":
        labels = self.labels.copy()
        if name:
            labels[point] = name
        else:
            labels.pop(point, None)
        return Drawing(self.elements, labels)

    def changed(self, index: int, value: str | None) -> "Drawing":
        elements = list(self.elements)
        if value is None:
            elements.pop(index)
        else:
            elements[index] = replace(elements[index], value=value)
        labels = {p: n for p, n in self.labels.items() if any(p in e.points() for e in elements)}
        return Drawing(tuple(elements), labels)

    def nets(self) -> dict[Point, str]:
        # Only endpoints and explicit labels make junctions at wire crossings.
        terminals = {p for e in self.elements for p in (e.a, e.b)} | self.labels.keys()
        roots = {p: p for p in terminals}
        for e in self.elements:
            if e.kind == "W":
                merged = {roots[p] for p in terminals & e.points()}
                roots = {p: min(merged) if r in merged else r for p, r in roots.items()}
        names: dict[Point, str] = {}
        for p, name in self.labels.items():
            root = roots[p]
            if (root in names and names[root] != name) or (
                name != "0" and name in names.values() and names.get(root) != name
            ):
                raise CircuitError("Conflicting net names", message_key="grid.conflict")
            names[root] = name
        generated = (
            f"n{i}" for i in range(1, len(roots) + len(names) + 1) if f"n{i}" not in names.values()
        )
        for root in sorted(set(roots.values()) - names.keys()):
            names[root] = next(generated)
        return {p: names[root] for p, root in roots.items()}

    def netlist(self) -> str:
        nets = self.nets()
        return "\n".join(
            f"{e.name} {nets[e.a]} {nets[e.b]} {e.value}" for e in self.elements if e.kind != "W"
        )


DIVIDER = Drawing(
    (
        Element("V1", (3, 2), (3, 8), "12 V"),
        Element("W1", (3, 2), (6, 2)),
        Element("R1", (6, 2), (12, 2), "1 kΩ"),
        Element("R2", (12, 2), (12, 8), "2 kΩ"),
        Element("W2", (12, 8), (3, 8)),
    ),
    {(3, 8): "0", (3, 2): "in", (12, 2): "out"},
)
