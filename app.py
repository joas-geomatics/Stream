import streamlit as st
import pandas as pd
import folium
from folium.plugins import HeatMap, MarkerCluster
from streamlit_folium import st_folium
from geopy.geocoders import Nominatim

# -------------------------------------------------
# Configuration page
# -------------------------------------------------
st.set_page_config(
    page_title="GeoViz App",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Application de Visualisation Géospatiale")

st.markdown("""
Cette application permet :

- de visualiser des points GPS
- d'appliquer des filtres
- de créer des buffers
- de géocoder des adresses
- d'exporter la carte en HTML
""")

# -------------------------------------------------
# Fonctions utilitaires
# -------------------------------------------------

def clean_coordinates(df):
    df = df.copy()
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"])
    df = df[df["latitude"].between(-90, 90)]
    df = df[df["longitude"].between(-180, 180)]
    return df
    # Filtre grossier Benin (bounding box)
    df = df[(df["latitude"].between(6.0, 12.6)) & (df["longitude"].between(0.7, 3.9))]


def create_map(center_lat, center_lon):
    return folium.Map(
        location=[center_lat, center_lon],
        zoom_start=8,
        tiles="CartoDB positron"
    )

def geocode_address(address):
    geolocator = Nominatim(user_agent="geoviz_app")
    location = geolocator.geocode(address)
    if location:
        return location.latitude, location.longitude
    return None

# -------------------------------------------------
# Sidebar
# -------------------------------------------------

with st.sidebar:
    st.header("Paramètres")

    uploaded_file = st.file_uploader("Choisir un fichier CSV", type=["csv"])

    viz_type = st.selectbox(
        "Type de visualisation",
        ["Marqueurs", "Clusters", "Heatmap"]
    )

    marker_color = st.color_picker("Couleur des marqueurs", "#FF5733")

    buffer_distance = st.slider("Distance du buffer (mètres)", 0, 5000, 0, 100)

    st.subheader("Géocodage")
    address = st.text_input("Entrer une adresse")

# -------------------------------------------------
# Traitement principal
# -------------------------------------------------

try:

    df = None

    # -----------------------------
    # Si fichier uploadé
    # -----------------------------
    if uploaded_file is not None:

        df = pd.read_csv(uploaded_file)

        if "latitude" not in df.columns or "longitude" not in df.columns:
            st.error("Le fichier doit contenir les colonnes 'latitude' et 'longitude'.")
            st.stop()

        df = clean_coordinates(df)

        if df.empty:
            st.error("Aucun point valide après nettoyage.")
            st.stop()

        # Aperçu
        st.subheader("Aperçu des données")
        st.dataframe(df.head(10), use_container_width=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Nombre de points", len(df))
        with col2:
            st.metric("Latitude moyenne", f"{df['latitude'].mean():.4f}")
        with col3:
            st.metric("Longitude moyenne", f"{df['longitude'].mean():.4f}")

        # -----------------------------
        # Filtre catégoriel
        # -----------------------------
        cat_cols = df.select_dtypes(include=["object"]).columns.tolist()
        if cat_cols:
            st.subheader("Filtre")
            filter_col = st.selectbox("Filtrer par colonne catégorielle", ["Aucun"] + cat_cols)

            if filter_col != "Aucun":
                values = sorted(df[filter_col].unique())
                selected = st.multiselect("Valeurs", values, default=values)
                df = df[df[filter_col].isin(selected)]

    # -----------------------------
    # Détermination du centre
    # -----------------------------
    center_lat, center_lon = 6.5, 2.5  # centre approximatif Bénin

    if df is not None and not df.empty:
        center_lat = df["latitude"].mean()
        center_lon = df["longitude"].mean()

    # Géocodage prioritaire
    if address:
        result = geocode_address(address)
        if result:
            center_lat, center_lon = result

    # Création carte
    m = create_map(center_lat, center_lon)

    # -----------------------------
    # Ajout des données
    # -----------------------------
    if df is not None and not df.empty:

        if viz_type == "Marqueurs":
            for idx, row in df.iterrows():
                popup_text = row.get("Nom", f"Point {idx}")
                folium.CircleMarker(
                    location=[row["latitude"], row["longitude"]],
                    radius=6,
                    color=marker_color,
                    fill=True,
                    fill_opacity=0.9,
                    popup=str(popup_text),
                ).add_to(m)

        elif viz_type == "Clusters":
            cluster = MarkerCluster().add_to(m)
            for idx, row in df.iterrows():
                popup_text = row.get("Nom", f"Point {idx}")
                folium.Marker(
                    location=[row["latitude"], row["longitude"]],
                    popup=str(popup_text),
                ).add_to(cluster)

        elif viz_type == "Heatmap":
            heat_data = df[["latitude", "longitude"]].values.tolist()

            gradient = {
                0.2: "blue",
                0.4: "cyan",
                0.6: "lime",
                0.8: "yellow",
                1.0: "red",
            }

            HeatMap(
                heat_data,
                radius=25,
                blur=18,
                min_opacity=0.2,
                gradient=gradient
            ).add_to(m)

        # Buffers
        if buffer_distance > 0:
            for _, row in df.iterrows():
                folium.Circle(
                    location=[row["latitude"], row["longitude"]],
                    radius=buffer_distance,
                    fill=False
                ).add_to(m)

    # -----------------------------
    # Marqueur géocodage
    # -----------------------------
    if address:
        result = geocode_address(address)
        if result:
            folium.Marker(
                location=[result[0], result[1]],
                popup=f"Adresse: {address}",
                icon=folium.Icon(color="blue")
            ).add_to(m)

    # -----------------------------
    # Affichage
    # -----------------------------
    st.subheader("Carte interactive")
    st_folium(m, width=None, height=550)

    # -----------------------------
    # Export HTML
    # -----------------------------
    html_data = m.get_root().render().encode("utf-8")
    st.download_button(
        "Télécharger la carte (HTML)",
        data=html_data,
        file_name="carte.html",
        mime="text/html"
    )

except Exception as e:
    st.error(f"Erreur : {e}")

# -------------------------------------------------
# Exemple CSV si rien uploadé
# -------------------------------------------------

if uploaded_file is None:
    st.subheader("Format attendu du fichier CSV")

    example = pd.DataFrame({
        "Nom": ["Forage A", "Forage B", "Forage C"],
        "Type": ["A", "B", "A"],
        "latitude": [6.4969, 6.3654, 6.3370],
        "longitude": [2.6289, 2.4183, 2.6303],
    })

    st.dataframe(example, use_container_width=True)
