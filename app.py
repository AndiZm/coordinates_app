import streamlit as st
import folium
from shapely.geometry import mapping
from streamlit_folium import st_folium

from src import BavariaDistricts


st.set_page_config(page_title="Random GPS Coordinate Generator", page_icon="📍", layout="wide")

st.title("Random GPS Coordinate Generator")
st.write(
    "Klicke auf die Landkreise und kreisfreien Städte Bayerns, um sie für "
    "die Zufallsgenerierung ein- oder auszuschalten."
)


@st.cache_resource
def load_district_data():
    return BavariaDistricts()


district_data = load_district_data()

# Streamlit Cloud can temporarily retain a cached BavariaDistricts instance
# created before district_map_geometries was added to src.py. Build the map-only
# geometries here as a backwards-compatible fallback if that happens.
if not hasattr(district_data, "district_map_geometries"):
    district_data.district_map_geometries = {
        key: geometry.simplify(0.001, preserve_topology=True)
        for key, geometry in district_data.district_geometries.items()
    }

all_keys = list(district_data.districts.keys())

# By default all 96 Bavarian districts are active, as in the previous version.
if "selected_districts" not in st.session_state:
    st.session_state.selected_districts = set(all_keys)
if "district_map_version" not in st.session_state:
    st.session_state.district_map_version = 0

selected_keys = st.session_state.selected_districts

# Only simplified display geometries are sent to Folium. The full-resolution
# polygons are retained in district_data for exact selection and random points.
# This avoids serializing the original ~21 MB municipality GeoJSON on every
# Streamlit rerun caused by a map click.
features = []
for key, info in district_data.districts.items():
    geometry = district_data.district_map_geometries.get(key)
    if geometry is None or geometry.is_empty:
        continue
    is_selected = key in selected_keys
    features.append({
        "type": "Feature",
        "id": key,
        "properties": {
            "key": key,
            "name": info["name"],
            "type": info["type"],
            "regierungsbezirk": info["regierungsbezirk"],
            "status": "Ausgewählt" if is_selected else "Nicht ausgewählt",
            "selected": is_selected,
        },
        "geometry": mapping(geometry),
    })
feature_collection = {"type": "FeatureCollection", "features": features}

map_col, info_col = st.columns([3.5, 1])
with map_col:
    st.subheader("Gebietsauswahl auf der Karte")
    m = folium.Map(
        location=[49.0, 11.4],
        zoom_start=7,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    def district_style(feature):
        if feature["properties"]["selected"]:
            return {
                "fillColor": "#2878B5", "color": "#174A70",
                "weight": 1.2, "fillOpacity": 0.48,
            }
        return {
            "fillColor": "#D9DEE5", "color": "#687482",
            "weight": 1.0, "fillOpacity": 0.30,
        }

    folium.GeoJson(
        feature_collection,
        name="Bayerische Kreise",
        style_function=district_style,
        highlight_function=lambda feature: {
            "weight": 3, "color": "#F39C12", "fillOpacity": 0.65,
        },
        tooltip=folium.GeoJsonTooltip(
            fields=["name", "type", "regierungsbezirk", "status"],
            aliases=["Gebiet:", "Typ:", "Regierungsbezirk:", "Auswahl:"],
            sticky=True,
        ),
    ).add_to(m)

    bounds = [g.bounds for g in district_data.district_geometries.values()]
    min_lon = min(b[0] for b in bounds)
    min_lat = min(b[1] for b in bounds)
    max_lon = max(b[2] for b in bounds)
    max_lat = max(b[3] for b in bounds)
    m.fit_bounds([[min_lat, min_lon], [max_lat, max_lon]])

    map_result = st_folium(
        m,
        use_container_width=True,
        height=650,
        key=f"district_map_{st.session_state.district_map_version}",
        returned_objects=["last_clicked"],
    )

    # st_folium returns the coordinates of a map click. Resolve that position
    # against the district polygons and toggle the containing district.
    clicked = map_result.get("last_clicked") if map_result else None
    if clicked and "lat" in clicked and "lng" in clicked:
        clicked_key = district_data.get_district_at(clicked["lng"], clicked["lat"])
        if clicked_key is not None:
            if clicked_key in st.session_state.selected_districts:
                st.session_state.selected_districts.remove(clicked_key)
            else:
                st.session_state.selected_districts.add(clicked_key)
            # New component key clears the previous click event, so it cannot
            # toggle the same district a second time on the next rerun.
            st.session_state.district_map_version += 1
            st.rerun()

with info_col:
    st.subheader("Auswahl")
    st.metric("Aktive Gebiete", f"{len(selected_keys)} / {len(all_keys)}")
    col1, col2 = st.columns(2)
    if col1.button("Alle", use_container_width=True):
        st.session_state.selected_districts = set(all_keys)
        st.session_state.district_map_version += 1
        st.rerun()
    if col2.button("Keine", use_container_width=True):
        st.session_state.selected_districts = set()
        st.session_state.district_map_version += 1
        st.rerun()

    st.markdown(
        "<span style='display:inline-block;width:12px;height:12px;"
        "background:#2878B5;border:1px solid #174A70;margin-right:6px;'></span>"
        "Ausgewählt<br>"
        "<span style='display:inline-block;width:12px;height:12px;"
        "background:#D9DEE5;border:1px solid #687482;margin-right:6px;'></span>"
        "Nicht ausgewählt",
        unsafe_allow_html=True,
    )
    st.caption("Klicke direkt auf einen Kreis, um seinen Status umzuschalten.")
    st.caption("Die Karte verwendet vereinfachte Grenzen für schnelleres Laden; die Koordinaten werden weiterhin mit den originalen Grenzen geprüft.")

    if selected_keys:
        selected_names = [district_data.districts[k]["name"] for k in all_keys if k in selected_keys]
        with st.expander(f"Ausgewählte Gebiete ({len(selected_names)})"):
            st.write(", ".join(selected_names))

st.divider()
if st.button(
    "Zufällige GPS-Koordinate generieren",
    type="primary",
    disabled=not selected_keys,
    use_container_width=True,
):
    try:
        selected_region = district_data.get_region(selected_keys)
        lat, lon = selected_region.generate_random_point()
        st.success(f"**Breitengrad:** {lat:.6f}  |  **Längengrad:** {lon:.6f}")
        st.code(f"{lat:.6f}, {lon:.6f}", language=None)
        st.map([{"lat": lat, "lon": lon}])
    except Exception as exc:
        st.error(f"Die Koordinate konnte nicht erzeugt werden: {exc}")

if not selected_keys:
    st.info("Bitte wähle mindestens einen Landkreis oder eine kreisfreie Stadt auf der Karte aus.")

with st.expander("Hinweise zu den Gebietsgrenzen"):
    st.write(
        "Die Auswahl basiert auf den in data/bavaria.geojson enthaltenen "
        "Gemeinde- und Gebietsflächen. Diese werden anhand des amtlichen "
        "Gemeindeschlüssels (AGS) zu den 96 Landkreisen und kreisfreien Städten "
        "Bayerns zusammengefasst. Die verwendeten Geodaten tragen im Repository "
        "den Quellenhinweis © GeoBasis-DE / BKG 2013 (Daten verändert); "
        "die Grenzgeometrien sind daher nicht zwingend auf dem neuesten Stand."
    )
