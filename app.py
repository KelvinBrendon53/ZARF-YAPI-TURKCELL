import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium
import re
import xml.etree.ElementTree as ET
import zipfile
import io
import requests

# ==============================================================================
# 1. SAYFA VE TASARIM AYARLARI
# ==============================================================================
st.set_page_config(
    page_title="Zarf Yapı - Teknik Ofis",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
        .stApp { background-color: #0b0f19; color: #f8fafc; }
        section[data-testid="stSidebar"] { background-color: #111827 !important; border-right: 1px solid #1f2937; }
        .stTabs [data-baseweb="tab-list"] { gap: 12px; background-color: #0f172a; padding: 10px; border-radius: 12px; border: 1px solid #1e293b; }
        .stTabs [data-baseweb="tab"] { background-color: #161e2e; border: 1px solid #1e293b; border-radius: 8px; color: #94a3b8; padding: 12px 24px; font-weight: 600; font-size: 16px; transition: all 0.3s; }
        .stTabs [aria-selected="true"] { background-color: #10b981 !important; color: #0b0f19 !important; font-weight: bold; box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3); }
        .metric-card { background: linear-gradient(135deg, #161e2e 0%, #0f172a 100%); border: 1px solid #1e293b; border-left: 6px solid #10b981; border-radius: 16px; padding: 24px; margin-bottom: 20px; box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3); }
        .metric-title { font-size: 14px; color: #94a3b8; text-transform: uppercase; letter-spacing: 1.5px; font-weight: 700; }
        .metric-value { font-size: 36px; font-weight: 800; color: #f8fafc; margin-top: 8px; line-height: 1; }
        .metric-sub { font-size: 14px; color: #10b981; margin-top: 8px; font-weight: 500; }
        .metric-sub-red { font-size: 14px; color: #f87171; margin-top: 8px; font-weight: 500; }
    </style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. SABİT ÖRNEK VERİLER (YEDEK PLANDIR - BAĞLANTI KOPARSA DEVREYE GİRER)
# ==============================================================================
MOCK_STOK = {"Malzeme Kodu": ["FIB-96", "HDPE-40"], "Malzeme Tanımı": ["96 FO Fiber Optik Kablo", "HDPE Boru 40/33"], "Birim": ["Metre", "Metre"], "Depo Giriş": [15000, 20000], "Saha Çıkış": [9400, 11200], "Mevcut Stok": [5600, 8800], "Kritik Sınır": [3000, 4000]}
MOCK_KAZI = {"Tarih": ["2026-06-01"], "Bölge / Mahalle": ["Antakya Merkez"], "Sokak/Hat Tanımı": ["Atatürk Cad."], "Kazı Metodu": ["Mini Trench"], "Planlanan (Metre)": [500], "Gerçekleşen Kazı (Metre)": [480], "Çekilen Kablo (Metre)": [450], "Saha Sorumlusu": ["Mehmet Çavuş"]}
MOCK_SEVKIYAT = {"Plaka": ["31 AC 123"], "Şoför": ["Ahmet Yılmaz"], "Malzeme": ["96 FO Kablo"], "Çıkış Depo": ["Merkez Depo"], "Varış Şantiyesi": ["Antakya Bölge"], "Durum": ["Yolda"]}

# ==============================================================================
# 3. ÇOKLU SEKME OKUYABİLEN GELİŞMİŞ SÜRÜCÜ MOTORU
# ==============================================================================
def get_sheet_details(url):
    """Excel linkinden döküman anahtarını çıkarır."""
    pattern = r"/d/([a-zA-Z0-9-_]+)"
    match = re.search(pattern, url)
    return match.group(1) if match else None

@st.cache_data(ttl=60) # 1 dakikada bir verileri otomatik tazeler kasmadan
def load_all_tabs_from_sheets(url):
    """Tek bir linkten tüm sekmeleri isimlerine göre ayıklayıp çeker."""
    sheets_dict = {"stok": None, "kazi": None, "sevkiyat": None}
    
    sheet_id = get_sheet_details(url)
    if not sheet_id:
        return None
        
    try:
        # Google Sheets'in alt sekmelerini ve isimlerini çeken API yapısı
        meta_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv"
        # İlk olarak ana dökümana erişim kontrolü
        res = requests.get(f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit")
        
        # Sekme isimlerini yakalamak için genel export yapısını deniyoruz
        # Emin Bey'in işini şansa bırakmamak için yaygın kullanılan sekme ID (gid) yapılarını taratıyoruz
        # Doğrudan pandas ExcelReader da kullanılabilir altyapıda openpyxl gerektirmeden csv hızıyla:
        
        # Google Sheets döküman yapısını çözme
        stok_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Depo"
        kazi_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Kazı"
        sevk_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Sevkiyat"
        
        # Alternatif Türkçe karakter/İsim varyasyonları kontrolü
        try: sheets_dict["stok"] = pd.read_csv(stok_csv)
        except: 
            try: sheets_dict["stok"] = pd.read_csv(f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Stok")
            except: sheets_dict["stok"] = pd.DataFrame(MOCK_STOK)
            
        try: sheets_dict["kazi"] = pd.read_csv(kazi_csv)
        except:
            try: sheets_dict["kazi"] = pd.read_csv(f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Metraj")
            except: sheets_dict["kazi"] = pd.DataFrame(MOCK_KAZI)
            
        try: sheets_dict["sevkiyat"] = pd.read_csv(sevk_csv)
        except:
            try: sheets_dict["sevkiyat"] = pd.read_csv(f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Araçlar")
            except: sheets_dict["sevkiyat"] = pd.DataFrame(MOCK_SEVKIYAT)
            
        return sheets_dict
    except Exception as e:
        return None

# ==============================================================================
# 4. KMZ / KML HARITA MOTORU
# ==============================================================================
def parse_kml_or_kmz(file_bytes, file_name):
    features = []
    try:
        if file_name.endswith('.kmz'):
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
                kml_files = [f for f in z.namelist() if f.endswith('.kml')]
                if not kml_files: return None
                kml_content = z.read(kml_files[0])
        else:
            kml_content = file_bytes
        root = ET.fromstring(kml_content)
        ns = {'kml': re.search(r'\{(.*?)\}', root.tag).group(1)} if re.search(r'\{(.*?)\}', root.tag) else {}
        placemarks = root.findall('.//Placemark' if not ns else './/kml:Placemark', ns)
        for pm in placemarks:
            name_elem = pm.find('name' if not ns else 'kml:name', ns)
            name = name_elem.text if name_elem is not None else "İsimsiz Lokasyon"
            point = pm.find('.//Point' if not ns else './/kml:Point', ns)
            if point is not None:
                coords_elem = point.find('coordinates' if not ns else 'kml:coordinates', ns)
                if coords_elem is not None:
                    parts = coords_elem.text.strip().split(',')
                    if len(parts) >= 2: features.append({'type': 'Point', 'name': name, 'coords': [float(parts[1]), float(parts[0])]})
            line = pm.find('.//LineString' if not ns else './/kml:LineString', ns)
            if line is not None:
                coords_elem = line.find('coordinates' if not ns else 'kml:coordinates', ns)
                if coords_elem is not None:
                    coord_list = []
                    for coord in coords_elem.text.strip().split():
                        parts = coord.split(',')
                        if len(parts) >= 2: coord_list.append([float(parts[1]), float(parts[0])])
                    if coord_list: features.append({'type': 'LineString', 'name': name, 'coords': coord_list})
        return features
    except: return None

# ==============================================================================
# 5. SIDEBAR DESIGN
# ==============================================================================
st.sidebar.image("https://img.icons8.com/wired/64/10b981/satellite-transmitter.png", width=70)
st.sidebar.title("Zarf Yapı Altyapı")
st.sidebar.markdown("**Teknik Ofis Komuta Merkezi v1.1**")
st.sidebar.write("---")

st.sidebar.subheader("🔗 Google Sheets Master Entegrasyon")
st.sidebar.info("Excel dosyanızın 'Paylaş' ayarını 'Bağlantıya sahip herkes görebilir' yapıp ana linkini yapıştırın.")

main_sheet_link = st.sidebar.text_input("📊 Ana Excel Dosya Linki", placeholder="https://docs.google.com/spreadsheets/d/...")

st.sidebar.write("---")
st.sidebar.markdown("👷 **Kullanıcı:** Emin Bey (Teknik Ofis Sorumlusu)")

# Verileri Yükleme Kombinasyonu
all_data = None
if main_sheet_link:
    all_data = load_all_tabs_from_sheets(main_sheet_link)

if all_data:
    df_stok = all_data["stok"]
    df_kazi = all_data["kazi"]
    df_sevkiyat = all_data["sevkiyat"]
else:
    df_stok = pd.DataFrame(MOCK_STOK)
    df_kazi = pd.DataFrame(MOCK_KAZI)
    df_sevkiyat = pd.DataFrame(MOCK_SEVKIYAT)

# ==============================================================================
# 6. ANA BAŞLIK
# ==============================================================================
col_logo, col_title = st.columns([1, 11])
with col_logo: st.image("https://img.icons8.com/wired/128/10b981/cable-release.png", width=80)
with col_title:
    st.title("FİBER ALTYAPI TEKNİK OFİS UYGULAMASI")
    st.markdown("<p style='color:#94a3b8; font-size:18px;'>Saha Kazıları, Depo Stokları ve Canlı KMZ Güzergah Kontrol Paneli</p>", unsafe_allow_html=True)

# Tabs
tab_dashboard, tab_stok, tab_kazi, tab_kmz, tab_sevkiyat = st.tabs(["📊 Genel Özet", "📦 Depo & Stok", "🚜 Kazı & Metraj", "🗺️ KMZ / Harita", "🚚 Malzeme Sevkiyatı"])

# TAB 1: DASHBOARD
with tab_dashboard:
    st.write("### 📡 Saha İlerleme Durumu")
    try:
        toplam_kazi_hedef = df_kazi["Planlanan (Metre)"].sum()
        toplam_kazi_yapilan = df_kazi["Gerçekleşen Kazı (Metre)"].sum()
        toplam_kablo_cekilen = df_kazi["Çekilen Kablo (Metre)"].sum()
        ilerleme_orani = (toplam_kazi_yapilan / toplam_kazi_hedef) * 100 if toplam_kazi_hedef > 0 else 0
    except:
        toplam_kazi_hedef, toplam_kazi_yapilan, toplam_kablo_cekilen, ilerleme_orani = 1, 1, 1, 100

    try:
        stok_uyari = df_stok[df_stok["Mevcut Stok"] <= df_stok["Kritik Sınır"]]
        uyari_sayisi = len(stok_uyari)
    except: uyari_sayisi = 0

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.markdown(f'<div class="metric-card"><div class="metric-title">Toplam Kazı İlerlemesi</div><div class="metric-value">{toplam_kazi_yapilan:,.0f} m / {toplam_kazi_hedef:,.0f} m</div><div class="metric-sub">✓ Proje İlerlemesi: %{ilerleme_orani:.1f}</div></div>', unsafe_allow_html=True)
    with col_m2:
        st.markdown(f'<div class="metric-card" style="border-left: 6px solid #60a5fa;"><div class="metric-title">Döşenen Fiber Kablo</div><div class="metric-value">{toplam_kablo_cekilen:,.0f} m</div><div class="metric-sub" style="color: #60a5fa;">📡 Kalan Kablolama: {(toplam_kazi_yapilan - toplam_kablo_cekilen):,.0f} m</div></div>', unsafe_allow_html=True)
    with col_m3:
        renk = "#f87171" if uyari_sayisi > 0 else "#10b981"
        st.markdown(f'<div class="metric-card" style="border-left: 6px solid {renk};"><div class="metric-title">Depo Kritik Stok Uyarısı</div><div class="metric-value" style="color: {renk};">{uyari_sayisi} Ürün</div><div class="metric-sub">🚨 Limit Altı Malzeme Kontrolü</div></div>', unsafe_allow_html=True)
    with col_m4:
        try: yoldaki_sevkiyat = len(df_sevkiyat[df_sevkiyat["Durum"] == "Yolda"])
        except: yoldaki_sevkiyat = 0
        st.markdown(f'<div class="metric-card" style="border-left: 6px solid #fbbf24;"><div class="metric-title">Aktif Sevkiyat Durumu</div><div class="metric-value">{yoldaki_sevkiyat} Araç</div><div class="metric-sub" style="color: #fbbf24;">🚚 Sahaya malzeme taşıyan araçlar</div></div>', unsafe_allow_html=True)

    col_g1, col_g2 = st.columns([2, 1])
    with col_g1:
        st.write("#### 📈 Bölgelere Göre Performans")
        try:
            bölge_df = df_kazi.groupby("Bölge / Mahalle")[["Gerçekleşen Kazı (Metre)", "Çekilen Kablo (Metre)"]].sum()
            st.bar_chart(bölge_df)
        except: st.info("Bölge grafiği için sütun isimlerini kontrol edin.")
    with col_g2:
        st.write("#### 🚨 Kritik Stok Detayları")
        if uyari_sayisi > 0:
            for idx, row in stok_uyari.iterrows(): st.warning(f"**{row['Malzeme Tanımı']}** azaldı!")
        else: st.success("Stoklar güvende!")

# TAB 2: STOK
with tab_stok:
    st.write("### 📦 Depo Stok Durumu")
    st.dataframe(df_stok, use_container_width=True, hide_index=True)

# TAB 3: KAZI
with tab_kazi:
    st.write("### 🚜 Günlük Kazı Metraj Hakediş")
    st.dataframe(df_kazi, use_container_width=True, hide_index=True)

# TAB 4: KMZ
with tab_kmz:
    st.write("### 🗺️ Google Earth KMZ Canlı Takip")
    uploaded_file = st.file_uploader("KMZ/KML Yükle", type=['kml', 'kmz'])
    start_lat, start_lon = 36.2023, 36.1613
    kml_features = []
    if uploaded_file:
        kml_features = parse_kml_or_kmz(uploaded_file.read(), uploaded_file.name)
    
    m = folium.Map(location=[start_lat, start_lon], zoom_start=14, tiles="CartoDB positron")
    if kml_features:
        for feat in kml_features:
            if feat['type'] == 'Point': folium.Marker(location=feat['coords'], popup=feat['name']).add_to(m)
            elif feat['type'] == 'LineString': folium.PolyLine(locations=feat['coords'], color="#10b981", weight=4).add_to(m)
    st_folium(m, width=1000, height=500)

# TAB 5: SEVKİYAT
with tab_sevkiyat:
    st.write("### 🚚 Sahaya Malzeme Taşıyan Araçlar")
    st.dataframe(df_sevkiyat, use_container_width=True, hide_index=True)
