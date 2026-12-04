"""Carte Folium des véhicules, regroupés (en gris) tant que le zoom est faible."""
from __future__ import annotations

import html

import folium
import pandas as pd
from folium.plugins import FastMarkerCluster

from frontend.charts import LEVEL_COLOURS
from frontend.data import LEVEL_LABELS

PARIS_CENTRE = (48.8566, 2.3522)

CLUSTER_COLOUR = "#3f3f46"

CLUSTER_JS = f"""
function (cluster) {{
    return L.divIcon({{
        className: "",
        iconSize: L.point(36, 36),
        html: '<div style="box-sizing:border-box;width:36px;height:36px;border-radius:50%;'
            + 'display:flex;align-items:center;justify-content:center;background:{CLUSTER_COLOUR};border:2px solid #fff;color:#fff;'
            + 'font:12px sans-serif">' + cluster.getChildCount() + '</div>'
    }});
}}
"""

MARKER_JS = """
function (row) {
    var marker = L.circleMarker(new L.LatLng(row[0], row[1]), {
        radius: 7, color: "#ffffff", weight: 2, fillColor: row[2], fillOpacity: 1
    });
    marker.bindPopup(row[3]);
    return marker;
}
"""


def _shown(value: object, unit: str) -> str:
    return "n/d" if pd.isna(value) else f"{round(value, 1):g} {unit}"


def _popup(vehicle: object) -> str:
    """Le texte venant de la source externe est échappé avant d'entrer dans la page."""
    status = "disponible" if vehicle.is_available is True else "indisponible"
    return "<br>".join([
        f"<b>{html.escape(str(vehicle.bike_id))}</b>",
        f"Type : {html.escape(str(vehicle.vehicle_type_id))}",
        f"Batterie : {_shown(vehicle.battery_percent, '%')}",
        f"Niveau : {LEVEL_LABELS.get(vehicle.battery_level, 'Inconnu')}",
        f"Autonomie : {_shown(vehicle.range_km, 'km')}",
        f"Statut estimé : {status}",
    ])


def rows(frame: pd.DataFrame) -> list[list]:
    plain = frame.assign(is_available=frame["is_available"].fillna(False).astype(object))
    return [
        [
            float(v.lat), float(v.lon),
            LEVEL_COLOURS.get(v.battery_level, LEVEL_COLOURS["unknown"]),
            _popup(v),
        ]
        for v in plain.itertuples()
    ]


def build(frame: pd.DataFrame) -> folium.Map:
    fleet = folium.Map(location=PARIS_CENTRE, zoom_start=12, tiles="OpenStreetMap")
    FastMarkerCluster(
        rows(frame), callback=MARKER_JS, icon_create_function=CLUSTER_JS,
        options={"disableClusteringAtZoom": 16}
    ).add_to(fleet)
    return fleet
