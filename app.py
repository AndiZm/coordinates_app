import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

from src import BavariaDistricts


st.set_page_config(
    page_title="Random GPS Coordinate Generator",
    page_icon="📍",
    layout="wide",
)

st.title("Random GPS Coordinate Generator")
st.write(
    "Klicke auf die Landkreise und kreisfreien Städte Bayerns, um sie für "
    "die Zufallsgenerierung ein- oder auszuschalten. Die Auswahl erfolgt "
    "direkt in der Karte und wird erst bei der Generierung an Python übertragen."
)


@st.cache_resource
def load_district_data():
    return BavariaDistricts()


@st.cache_resource
def load_map_geojson():
    """Create the lightweight GeoJSON used only by the browser map."""
    data = load_district_data()
    features = []

    for key, info in data.districts.items():
        geometry = data.district_map_geometries.get(key)
        if geometry is None or geometry.is_empty:
            continue

        features.append(
            {
                "type": "Feature",
                "id": key,
                "properties": {
                    "key": key,
                    "name": info["name"],
                    "type": info["type"],
                    "regierungsbezirk": info["regierungsbezirk"],
                },
                "geometry": geometry.__geo_interface__,
            }
        )

    return {"type": "FeatureCollection", "features": features}


district_data = load_district_data()
all_keys = list(district_data.districts.keys())

if "selected_districts" not in st.session_state:
    st.session_state.selected_districts = set(all_keys)
if "picker_version" not in st.session_state:
    st.session_state.picker_version = 0
if "generated_coordinate" not in st.session_state:
    st.session_state.generated_coordinate = None

component_dir = Path(__file__).parent / "district_picker"
district_picker = components.declare_component(
    "bavaria_district_picker",
    path=str(component_dir),
)

st.subheader("Gebietsauswahl auf der Karte")
st.caption(
    "Gebiete lassen sich ohne Neuladen der Streamlit-App ein- und ausschalten. "
    "Die Zufallsberechnung verwendet weiterhin die originalen, nicht "
    "vereinfachten Gebietsgrenzen."
)

picker_result = district_picker(
    geojson=load_map_geojson(),
    selected_keys=sorted(st.session_state.selected_districts),
    key=f"district_picker_{st.session_state.picker_version}",
    default=None,
    height=760,
)

# The component sends a value only when its own Generate button is pressed.
# Ordinary polygon clicks and the All/None buttons stay entirely in the browser.
if isinstance(picker_result, dict) and picker_result.get("action") == "generate":
    selected = set(picker_result.get("selected_keys", [])) & set(all_keys)
    st.session_state.selected_districts = selected

    if selected:
        try:
            selected_region = district_data.get_region(selected)
            lat, lon = selected_region.generate_random_point()
            st.session_state.generated_coordinate = (lat, lon, None)
        except Exception as exc:
            st.session_state.generated_coordinate = (None, None, str(exc))
    else:
        st.session_state.generated_coordinate = (
            None,
            None,
            "Bitte wähle mindestens einen Landkreis oder eine kreisfreie Stadt aus.",
        )

    # Remount the browser component after generation so the submitted event
    # cannot be processed a second time. The selection is passed back in.
    st.session_state.picker_version += 1
    st.rerun()


result = st.session_state.generated_coordinate
if result is not None:
    lat, lon, error = result
    if error:
        st.warning(error)
    else:
        st.success(f"**Breitengrad:** {lat:.6f}  |  **Längengrad:** {lon:.6f}")
        st.code(f"{lat:.6f}, {lon:.6f}", language=None)
        st.map([{"lat": lat, "lon": lon}])

with st.expander("Hinweise zu den Gebietsgrenzen"):
    st.write(
        "Die Auswahl basiert auf den in data/bavaria.geojson enthaltenen "
        "Gemeinde- und Gebietsflächen. Diese werden anhand des amtlichen "
        "Gemeindeschlüssels (AGS) zu den 96 Landkreisen und kreisfreien Städten "
        "Bayerns zusammengefasst. Die verwendeten Geodaten tragen im Repository "
        "den Quellenhinweis © GeoBasis-DE / BKG 2013 (Daten verändert); "
        "die Grenzgeometrien sind daher nicht zwingend auf dem neuesten Stand."
    )
