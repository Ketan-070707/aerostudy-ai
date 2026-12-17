"""Flight lab presets and exportable, interactive flight curves."""

from aerostudy.aeronautics.curves import Curve
from aerostudy.ui.context import UiContext
from aerostudy.ui.screens.flight_forms import EXAMPLE
from aerostudy.ui.screens.plot_card import PlotCard

# Real aircraft contain only maximum takeoff mass and wing area (non-amphibious).
# Each URL is shown with its access date before loading the corresponding values.
PRESETS = {
    "Campus 1200": (EXAMPLE, ""),
    "Campus 750": (
        {
            **EXAMPLE,
            "mass": "750",
            "area": "12",
            "speed": "50",
            "chord": "1.2",
            "clMax": "1.4",
            "cd0": "0.03",
            "k": "0.05",
            "available": "45",
        },
        "",
    ),
    "Cessna Caravan": (
        {"mass": "3629", "area": "25.96"},
        "https://cessna.txtav.com/en/turboprop/caravan",
    ),
    "Cessna Grand Caravan EX-Pod": (
        {"mass": "3995", "area": "25.96"},
        "https://cessna.txtav.com/en/turboprop/grand-caravan-ex",
    ),
}


class FlightChart(PlotCard):
    def __init__(self, ctx: UiContext, name: str) -> None:
        x = "CL" if name == "polar" else "V (m/s)"
        y = {"power": "P (kW)", "thrust": "T (N)", "polar": "CD"}[name]
        super().__init__(ctx, name, ctx.t("aero.chart." + name), x, y)
        self.marker = self.graph.plot.plot([], [], pen=None, symbol="o", symbolSize=10)

    def display(self, curve: Curve) -> None:
        self.marker.setData(
            [curve.selected],
            [curve.y[curve.x.index(curve.selected)]],
            symbolBrush=self.ctx.theme.tokens.success,
        )
        self.graph.set_series(curve.x, curve.y)
        self.show()
