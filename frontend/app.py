"""Tableau de bord : streamlit run frontend/app.py"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st
from streamlit_folium import st_folium

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend import charts, data, vehicle_map  # noqa: E402
from frontend.api_client import ApiClient, ApiError  # noqa: E402

API_URL = os.environ.get("API_URL", "http://localhost:8000")
CACHE_SECONDS = 60
AUTO_REFRESH_SECONDS = 300
PERIODS = {"6 heures": 6, "24 heures": 24, "7 jours": 168, "31 jours": 744}
DEFAULTS = {"battery_below": 100, "range_km": (0, data.MAX_RANGE_KM),
            "availability": "Tous", "vehicle_type": "Tous"}


@st.cache_data(ttl=CACHE_SECONDS, show_spinner=False)
def fetch(method: str, *args):
    return getattr(ApiClient(API_URL), method)(*args)


def apply_filters(values: dict) -> None:
    st.session_state.update(values)


def sidebar(types: list[str]) -> tuple[dict, int, bool]:
    for key, value in DEFAULTS.items():
        st.session_state.setdefault(key, value)
    with st.sidebar:
        st.header("Filtres")
        st.button("🔋 Batterie < 20 %", key="critical", type="primary",
                  on_click=apply_filters, args=({**DEFAULTS, "battery_below": 20},))
        battery = st.slider("Batterie inférieure à (%)", 1, 100, key="battery_below",
                            help="100 = aucun filtre")
        range_km = st.slider("Autonomie (km)", 0, data.MAX_RANGE_KM, key="range_km")
        availability = st.selectbox(
            "Disponibilité", ["Tous", "Disponibles", "Indisponibles"], key="availability")
        vehicle_type = st.selectbox("Type", ["Tous", *types], key="vehicle_type")
        period = st.selectbox("Période de l'historique", list(PERIODS), index=1)
        st.button("Réinitialiser", key="reset", on_click=apply_filters, args=(DEFAULTS,))
        st.divider()
        st.button("Actualiser", key="refresh", on_click=st.cache_data.clear)
        auto = st.toggle("Actualisation automatique (5 min)", value=True)
    params = data.filter_params(battery, range_km, availability, vehicle_type)
    return params, PERIODS[period], auto


def header() -> None:
    run = fetch("latest_run")
    if run is None:
        st.warning("Aucune collecte enregistrée.")
        return
    st.caption(f"Dernière ingestion : {data.local_time(run['started_at'])} (heure de Paris)")
    if run["status"] != "success":
        st.warning("La dernière collecte est incomplète : les données peuvent être anciennes.")
    weather = fetch("weather")
    if weather:
        st.caption(
            f"Météo : {weather['temperature_c']} °C · humidité {weather['humidity_percent']} % · "
            f"pluie {weather['precipitation_mm']} mm · vent {weather['wind_speed_kmh']} km/h "
            "(Open-Meteo)"
        )


def indicators(values: dict) -> None:
    def shown(value, unit):
        return "n/d" if value is None else f"{value} {unit}"

    items = [
        ("Véhicules", values["total"]),
        ("Disponibles", values["available"]),
        ("Batterie moyenne", shown(values["avg_battery"], "%")),
        ("Critiques (< 20 %)", values["critical"]),
        ("Désactivés", values["disabled"]),
        ("Réservés", values["reserved"]),
        ("Autonomie moyenne", shown(values["avg_range"], "km")),
    ]
    for row in (items[:4], items[4:]):
        for column, (label, value) in zip(st.columns(4), row):
            column.metric(label, value)
    st.caption(
        "Indicateurs de la sélection. « Disponible » est une estimation (ni désactivé "
        "ni réservé), pas une garantie commerciale."
    )


def grid(figures: list) -> None:
    for start in range(0, len(figures), 2):
        for column, figure in zip(st.columns(2), figures[start:start + 2]):
            column.plotly_chart(figure)


def content(params: dict, hours: int) -> None:
    try:
        header()
        frame = data.to_frame(fetch("vehicles", params))
        history = data.history_frame(fetch("history", hours))
    except ApiError as exc:
        st.error(str(exc))
        return

    indicators(data.kpis(frame))
    if frame.empty:
        st.info("Aucun véhicule ne correspond aux filtres.")
    else:
        st.subheader("Carte")
        st.caption("Rouge : critique · orange : faible · vert : correct · gris : inconnu. "
                   "Gris foncé chiffré : groupe de véhicules. Cliquer sur un véhicule pour sa fiche.")
        st_folium(vehicle_map.build(frame), height=520, use_container_width=True,
                  returned_objects=[])
        st.subheader("Répartitions")
        grid(charts.current(frame))
        with st.expander("Données de la sélection"):
            st.dataframe(frame, hide_index=True)

    st.subheader("Évolution (toute la flotte)")
    if history.empty:
        st.caption("Pas encore d'historique sur la période.")
    else:
        grid(charts.evolution(history))


def main() -> None:
    st.set_page_config(page_title="Mobilité urbaine — Paris", page_icon="🚲", layout="wide")
    st.title("Mobilité urbaine à Paris")
    try:
        types = fetch("vehicle_types")
    except ApiError as exc:
        st.error(str(exc))
        return
    params, hours, auto = sidebar(types)
    st.fragment(content, run_every=AUTO_REFRESH_SECONDS if auto else None)(params, hours)


main()
