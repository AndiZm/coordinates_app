import streamlit as st

from src import BavariaDistricts


st.set_page_config(page_title="Random GPS Coordinate Generator", page_icon="📍")

st.title("Random GPS Coordinate Generator")
st.write(
    "Wähle die bayerischen Landkreise und kreisfreien Städte aus, "
    "in denen ein zufälliger GPS-Punkt erzeugt werden darf."
)

@st.cache_resource
def load_district_data():
    return BavariaDistricts()


district_data = load_district_data()

# Sort by administrative district, then by type and name.
regierungsbezirke = [
    "Oberbayern", "Niederbayern", "Oberpfalz", "Oberfranken",
    "Mittelfranken", "Unterfranken", "Schwaben",
]
labels_by_key = {}
keys_by_label = {}
for key, item in district_data.districts.items():
    type_label = "kreisfreie Stadt" if item["type"] == "Kreisfreie Stadt" else "Landkreis"
    label = f'{item["name"]} ({type_label})'
    labels_by_key[key] = label
    keys_by_label[label] = key

all_labels = []
for reg in regierungsbezirke:
    reg_labels = [
        labels_by_key[key]
        for key, item in district_data.districts.items()
        if item["regierungsbezirk"] == reg
    ]
    all_labels.extend(sorted(reg_labels, key=str.casefold))

with st.sidebar:
    st.header("Gebietsauswahl")
    st.caption("Wähle einzelne Kreise oder mehrere Regierungsbezirke aus.")

    # Initialize with all 96 Bavarian districts selected.
    if "selected_districts" not in st.session_state:
        st.session_state.selected_districts = all_labels

    def select_all():
        st.session_state.selected_districts = all_labels

    def clear_all():
        st.session_state.selected_districts = []

    col1, col2 = st.columns(2)
    col1.button("Alle auswählen", on_click=select_all, use_container_width=True)
    col2.button("Alle abwählen", on_click=clear_all, use_container_width=True)

    selected_labels = st.multiselect(
        "Landkreise und kreisfreie Städte",
        options=all_labels,
        key="selected_districts",
        placeholder="Gebiete auswählen ...",
    )

    st.caption(f"{len(selected_labels)} von {len(all_labels)} Gebieten ausgewählt")

selected_keys = [keys_by_label[label] for label in selected_labels]

if st.button(
    "Zufällige GPS-Koordinate generieren",
    type="primary",
    disabled=not selected_keys,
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
    st.info("Bitte wähle mindestens einen Landkreis oder eine kreisfreie Stadt aus.")

with st.expander("Hinweise zu den Gebietsgrenzen"):
    st.write(
        "Die Auswahl basiert auf den in data/bavaria.geojson enthaltenen "
        "Gemeinde- und Gebietsflächen. Diese werden anhand des amtlichen "
        "Gemeindeschlüssels (AGS) zu den 96 Landkreisen und kreisfreien Städten "
        "Bayerns zusammengefasst. Die verwendeten Geodaten tragen im Repository "
        "den Quellenhinweis © GeoBasis-DE / BKG 2013 (Daten verändert); "
        "die Grenzgeometrien sind daher nicht zwingend auf dem neuesten Stand."
    )
