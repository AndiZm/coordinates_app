import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src import BavariaDistricts


st.set_page_config(
    page_title="Random GPS Coordinate Generator",
    page_icon="📍",
    layout="wide",
)

st.title("Random GPS Coordinate Generator")
st.write(
    "Wähle die Landkreise und kreisfreien Städte direkt auf der Karte aus. "
    "Die Auswahl wird erst beim Generieren an Python übergeben."
)


@st.cache_resource
def load_district_data():
    return BavariaDistricts()


@st.cache_resource
def load_map_geojson():
    """Create the simplified GeoJSON used only for browser-side rendering."""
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


@st.cache_data
def load_selection_presets():
    """Build local browser presets for the seven Regierungsbezirke and VGN."""
    data = load_district_data()
    by_region = {}

    for key, info in data.districts.items():
        by_region.setdefault(info["regierungsbezirk"], []).append(key)

    # vgn.geojson contains municipality AGS values. Their first five digits
    # identify the district. Selecting VGN therefore selects every full
    # district represented in the VGN dataset (not only the VGN sub-area).
    vgn_path = Path("data") / "vgn.geojson"
    vgn_keys = set()
    if vgn_path.exists():
        with vgn_path.open(encoding="utf-8") as f:
            vgn_data = json.load(f)
        for feature in vgn_data.get("features", []):
            ags = str(feature.get("properties", {}).get("AGS", ""))
            district_key = ags[:5]
            if district_key in data.districts:
                vgn_keys.add(district_key)

    # The current VGN membership also includes the city of Weiden i.d.OPf.
    # and Landkreis Neustadt a.d.Waldnaab. Keep these explicit additions so
    # the preset remains current even if the bundled VGN GeoJSON is older.
    vgn_keys.update({"09363", "09374"})
    vgn_keys.intersection_update(data.districts.keys())

    return {
        "regierungsbezirke": {
            name: sorted(keys) for name, keys in sorted(by_region.items())
        },
        "vgn": sorted(vgn_keys),
    }


district_data = load_district_data()
all_keys = list(district_data.districts.keys())
presets = load_selection_presets()

if "selected_districts" not in st.session_state:
    st.session_state.selected_districts = set(all_keys)
if "picker_version" not in st.session_state:
    st.session_state.picker_version = 0
if "generated_coordinate" not in st.session_state:
    st.session_state.generated_coordinate = None
if "debug_mode" not in st.session_state:
    st.session_state.debug_mode = False

debug_label = "Debug Mode: EIN" if st.session_state.debug_mode else "Debug Mode: AUS"
if st.button(debug_label, help="Zeigt die Karte mit dem gewürfelten Punkt nur im Debug Mode."):
    st.session_state.debug_mode = not st.session_state.debug_mode
    st.rerun()

component_dir = Path(__file__).parent / "district_picker"
district_picker = components.declare_component(
    "bavaria_district_picker",
    path=str(component_dir),
)

st.subheader("Gebietsauswahl")
st.caption(
    "Einzelne Gebiete sowie ganze Regierungsbezirke und das VGN lassen sich "
    "direkt im Browser ein- und ausschalten. Die Karte wird dabei nicht neu geladen."
)

picker_result = district_picker(
    geojson=load_map_geojson(),
    selected_keys=sorted(st.session_state.selected_districts),
    presets=presets,
    key=f"district_picker_{st.session_state.picker_version}",
    default=None,
    height=760,
)

# Python is contacted only when the Generate button inside the component is pressed.
if isinstance(picker_result, dict) and picker_result.get("action") == "generate":
    selected = set(picker_result.get("selected_keys", [])) & set(all_keys)
    st.session_state.selected_districts = selected

    if selected:
        try:
            selected_region = district_data.get_region(selected)
            lat, lon = selected_region.generate_random_point()
            # Round the generated WGS84 coordinates to four decimal places
            # for display and the optional debug map alike.
            lat, lon = round(lat, 4), round(lon, 4)
            st.session_state.generated_coordinate = (lat, lon, None)
        except Exception as exc:
            st.session_state.generated_coordinate = (None, None, str(exc))
    else:
        st.session_state.generated_coordinate = (
            None,
            None,
            "Bitte wähle mindestens einen Landkreis oder eine kreisfreie Stadt aus.",
        )

    # Recreate the component with the submitted selection, preventing the same
    # component event from being processed again on a later Streamlit rerun.
    st.session_state.picker_version += 1
    st.rerun()


result = st.session_state.generated_coordinate
if result is not None:
    lat, lon, error = result
    if error:
        st.warning(error)
    else:
        st.success("Eine zufällige GPS-Koordinate wurde generiert.")
        st.code(f"{lat:.4f}, {lon:.4f}", language=None)

        if st.session_state.debug_mode:
            st.subheader("Debug-Ansicht: Position der generierten Koordinate")
            st.map([{"lat": lat, "lon": lon}])

with st.expander("Hinweise zur Gebietsauswahl"):
    st.write(
        "Die Zufallsberechnung verwendet weiterhin die originalen, nicht "
        "vereinfachten Geometrien aus data/bavaria.geojson. Die Auswahl über "
        "einen Regierungsbezirk aktiviert bzw. deaktiviert dessen vollständige "
        "Landkreise und kreisfreien Städte. Die VGN-Schaltfläche arbeitet "
        "entsprechend mit den vollständigen Landkreisen, in denen laut "
        "data/vgn.geojson VGN-Gemeinden liegen. Bei Landkreisen, die nur "
        "teilweise zum VGN gehören, wird also der gesamte Landkreis ausgewählt."
    )
