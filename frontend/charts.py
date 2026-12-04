"""Les sept graphiques Plotly. Le thème clair/sombre vient de Streamlit."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
from plotly.graph_objects import Figure

from frontend import data

# Une seule teinte pour les séries uniques ; les couleurs d'état sont réservées
# aux niveaux de batterie et toujours accompagnées d'un libellé.
SERIES_COLOUR = "#2a78d6"
LEVEL_COLOURS = {
    "critical": "#d03b3b",
    "low": "#ec835a",
    "ok": "#0ca30c",
    "unknown": "#898781",
}


def _style(figure: Figure, x_title: str, y_title: str) -> Figure:
    figure.update_layout(
        xaxis_title=x_title, yaxis_title=y_title, showlegend=False,
        height=320, margin={"l": 10, "r": 10, "t": 50, "b": 10},
    )
    return figure


def _bars(frame: pd.DataFrame, x: str, title: str) -> Figure:
    figure = px.bar(frame, x=x, y="count", title=title, color_discrete_sequence=[SERIES_COLOUR])
    return _style(figure, "", "Véhicules")


def _levels(frame: pd.DataFrame) -> Figure:
    counts = data.level_counts(frame)
    figure = px.bar(counts, x="label", y="count", text="count", title="Niveaux de batterie")
    figure.update_traces(marker_color=[LEVEL_COLOURS[level] for level in counts["level"]])
    return _style(figure, "", "Véhicules")


def _ranges(frame: pd.DataFrame) -> Figure:
    figure = px.histogram(
        frame, x="range_km", nbins=30, title="Distribution des autonomies",
        color_discrete_sequence=[SERIES_COLOUR],
    )
    figure.update_layout(bargap=0.05)
    return _style(figure, "Autonomie (km)", "Véhicules")


def current(frame: pd.DataFrame) -> list[Figure]:
    """Graphiques de la sélection courante."""
    return [
        _levels(frame),
        _ranges(frame),
        _bars(data.status_counts(frame), "status", "Répartition des statuts"),
        _bars(data.type_counts(frame), "type", "Types de véhicules"),
    ]


def _line(history: pd.DataFrame, column: str, title: str, y_title: str) -> Figure:
    figure = px.line(
        history, x="snapshot_ts", y=column, title=title, markers=True,
        color_discrete_sequence=[SERIES_COLOUR],
    )
    return _style(figure, "", y_title)


def evolution(history: pd.DataFrame) -> list[Figure]:
    """Évolutions sur la période, calculées sur toute la flotte."""
    return [
        _line(history, "avg_battery_percent", "Batterie moyenne", "%"),
        _line(history, "critical", "Véhicules critiques", "Véhicules"),
        _line(history, "avg_range_km", "Autonomie moyenne", "km"),
    ]
