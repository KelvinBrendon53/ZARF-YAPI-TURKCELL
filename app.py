import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
import re
import xml.etree.ElementTree as ET
import zipfile
import io

# ====================== SAYFA AYARLARI ======================
st.set_page_config(
    page_title="Zarf Yapı - Teknik Ofis",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS Dosyasını Yükle
with open("styles.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ====================== YARDIMCI FONKSİYONLAR ======================
def convert_sheets_url(url):
    if not url or "docs.google.com" not in url:
        return url
    pattern = r"/d/([a-zA-Z0-9-_]+)"
    match = re.search(pattern, url)
    if match:
        key = match.group(1)
        gid_match = re.search(r"gid=([0-9]+)", url)
        gid = gid_match.group(1) if gid_match else "0"
        return f"https://docs.google.com/spreadsheets/d/{key}/export?format=csv&gid={gid}"
    return url

@st.cache_data(ttl=300)
def load_data_from_drive(url, fallback_data):
    if not url:
        return pd.DataFrame(fallback_data)
    try:
        converted_url = convert_sheets_url(url)
        return pd.read_csv(converted_url)
    except:
        st.sidebar.error("Bağlantı Hatası: Örnek veriler gösteriliyor.")
        return pd.DataFrame(fallback_data)

# ... (parse_kml_or_kmz fonksiyonun aynı kalabilir) ...

# ====================== MOCK VERİLER (aynı) ======================
# MOCK_STOK, MOCK_KAZI, MOCK_SEVKIYAT aynı kalabilir...

# ====================== SIDEBAR ======================
st.sidebar.image("https://img.icons8.com/wired/64/10b981/satellite-transmitter.png", width=70)
st.sidebar.title("Zarf Yapı Altyapı")
st.sidebar.markdown("**Teknik Ofis Komuta Merkezi v1.0**")

stok_link = st.sidebar.text_input("📦 Depo Stok Sheets Linki", "")
kazi_link = st.sidebar.text_input("🚜 Kazı & Metraj Sheets Linki", "")
sevkiyat_link = st.sidebar.text_input("🚚 Sevkiyat Sheets Linki", "")

df_stok = load_data_from_drive(stok_link, MOCK_STOK)
df_kazi = load_data_from_drive(kazi_link, MOCK_KAZI)
df_sevkiyat = load_data_from_drive(sevkiyat_link, MOCK_SEVKIYAT)

# ====================== ANA İÇERİK ======================
col_logo, col_title = st.columns([1, 11])
with col_logo:
    st.image("https://img.icons8.com/wired/128/10b981/cable-release.png", width=80)
with col_title:
    st.title("FİBER ALTYAPI TEKNİK OFİS UYGULAMASI")

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Genel Özet", "📦 Depo & Stok", "🚜 Kazı & Metraj", 
    "🗺️ KMZ / Harita", "🚚 Malzeme Sevkiyatı"
])

# Diğer sekmeleri (with tab1:, with tab2: vs) aynı şekilde devam ettirebilirsin.
# Sadece CSS kısmını çıkardığımız için daha temiz duracak.