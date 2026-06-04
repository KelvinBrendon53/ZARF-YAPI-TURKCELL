import streamlit as st
import pandas as pd
import numpy as np
import folium
from streamlit_folium import st_folium
import re
import xml.etree.ElementTree as ET
import zipfile
import io

# ==============================================================================
# 1. SAYFA VE TASARIM AYARLARI (Zarif Koyu Tema / Mobil Uyumlu)
# ==============================================================================
st.set_page_config(
    page_title="Zarf Yapı - Teknik Ofis",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS ile Şantiye/Teknoloji Teması (Koyu Arka Plan + Zümrüt Yeşili Detaylar)
st.markdown("""
    <style>
        .stApp {
            background-color: #0b0f19;
            color: #f8fafc;
        }
        section[data-testid="stSidebar"] {
            background-color: #111827 !important;
            border-right: 1px solid #1f2937;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 12px;
            background-color: #0f172a;
            padding: 10px;
            border-radius: 12px;
            border: 1px solid #1e293b;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: #161e2e;
            border: 1px solid #1e293b;
            border-radius: 8px;
            color: #94a3b8;
            padding: 12px 24px;
            font-weight: 600;
            font-size: 16px;
            transition: all 0.3s;
        }
        .stTabs [aria-selected="true"] {
            background-color: #10b981 !important;
            color: #0b0f19 !important;
            font-weight: bold;
            box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3);
        }
        .metric-card {
            background: linear-gradient(135deg, #161e2e 0%, #0f172a 100%);
            border: 1px solid #1e293b;
            border-left: 6px solid #10b981;
            border-radius: 16px;
            padding: 24px;
            margin-bottom: 20px;
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3);
        }
        .metric-title {
            font-size: 14px;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            font-weight: 700;
        }
        .metric-value {
            font-size: 36px;
            font-weight: 800;
            color: #f8fafc;
            margin-top: 8px;
            line-height: 1;
        }
        .metric-sub {
            font-size: 14px;
            color: #10b981;
            margin-top: 8px;
            font-weight: 500;
        }
        .metric-sub-red {
            font-size: 14px;
            color: #f87171;
            margin-top: 8px;
            font-weight: 500;
        }
    </style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. ÖRNEK (FALLBACK) ŞANTİYE VERİ SETLERİ (Hata Vermemesi İçin En Üste Alındı)
# ==============================================================================
MOCK_STOK = {
    "Malzeme Kodu": ["FIB-96", "HDPE-40", "MUF-144", "MN-TYPE-A", "POP-24U", "PT-SC-APC"],
    "Malzeme Tanımı": [
        "96 FO Fiber Optik Kablo G.652.D",
        "HDPE Boru 40/33 (Mavi/Kırmızı)",
        "Ek Kutusu (Muf) 144 Port",
        "Betonarme Menhol Tip-A",
        "POP Kabini Dış Ortam 24U",
        "Pigtail SC/APC Simplex 1.5M"
    ],
    "Birim": ["Metre", "Metre", "Adet", "Adet", "Adet", "Adet"],
    "Depo Giriş": [15000, 20000, 150, 80, 5, 1200],
    "Saha Çıkış": [9400, 11200, 95, 42, 2, 850],
    "Mevcut Stok": [5600, 8800, 55, 38, 3, 350],
    "Kritik Sınır": [3000, 4000, 30, 20, 1, 300]
}

MOCK_KAZI = {
    "Tarih": ["2026-06-01", "2026-06-01", "2026-06-02", "2026-06-02", "2026-06-03", "2026-06-03"],
    "Bölge / Mahalle": ["Antakya Merkez", "Defne", "Antakya Merkez", "Kırıkhan", "Defne", "Kırıkhan"],
    "Sokak/Hat Tanımı": ["Atatürk Cad. POP-1", "Akdeniz Cad. Omurga", "İnönü Cad. Ek-3", "Yeni Mahalle Ring", "Atilla Cad. Abone", "Kanatlı Cad."],
    "Kazı Metodu": ["Mini Trench (Asfalt)", "Makineli (Toprak)", "Mini Trench (Asfalt)", "El Kazısı (Dar Kaldırım)", "Makineli (Toprak)", "Mini Trench (Asfalt)"],
    "Planlanan (Metre)": [500, 800, 450, 300, 600, 400],
    "Gerçekleşen Kazı (Metre)": [480, 750, 450, 280, 580, 390],
    "Çekilen Kablo (Metre)": [450, 700, 420, 250, 550, 350],
    "Saha Sorumlusu": ["Mehmet Çavuş", "Ali Mühendis", "Mehmet Çavuş", "Hasan Formeni", "Ali Mühendis", "Hasan Formeni"]
}

MOCK_SEVKIYAT = {
    "Plaka": ["31 AC 123", "31 DEF 456", "31 KRH 789", "31 AGA 001"],
    "Şoför": ["Ahmet Yılmaz", "Mustafa Kaya", "Kemal Demir", "Süleyman Ak"],
    "Malzeme": ["96 FO Kablo (4 Rulo)", "HDPE Boru (6 Kangal)", "Menhol (2 Adet)", "Muf ve Ekipmanlar"],
    "Çıkış Depo": ["Merkez Depo", "Lojistik Depo", "Şantiye Alanı", "Merkez Depo"],
    "Varış Şantiyesi": ["Antakya Bölge", "Defne Şantiyesi", "Kırıkhan Ring", "Antakya Bölge"],
    "Durum": ["Teslim Edildi", "Yolda", "Beklemede", "Teslim Edildi"]
}

# ==============================================================================
# 3. YARDIMCI VERİ ENTEGRASYON FONKSİYONLARI
# ==============================================================================
def convert_sheets_url(url):
    if not url:
        return ""
    if "docs.google.com/spreadsheets" in url:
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
    except Exception as e:
        return pd.DataFrame(fallback_data)

# ==============================================================================
# 4. INTERAKTIF KMZ / KML HARITA MOTORU
# ==============================================================================
def parse_kml_or_kmz(file_bytes, file_name):
    features = []
    try:
        if file_name.endswith('.kmz'):
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as z:
                kml_files = [f for f in z.namelist() if f.endswith('.kml')]
                if not kml_files:
                    return None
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
                    coords_str = coords_elem.text.strip()
                    parts = coords_str.split(',')
                    if len(parts) >= 2:
                        features.append({
                            'type': 'Point',
                            'name': name,
                            'coords': [float(parts[1]), float(parts[0])]
                        })
            
            line = pm.find('.//LineString' if not ns else './/kml:LineString', ns)
            if line is not None:
                coords_elem = line.find('coordinates' if not ns else 'kml:coordinates', ns)
                if coords_elem is not None:
                    coords_str = coords_elem.text.strip()
                    coord_list = []
                    for coord in coords_str.split():
                        parts = coord.split(',')
                        if len(parts) >= 2:
                            coord_list.append([float(parts[1]), float(parts[0])])
                    if coord_list:
                        features.append({
                            'type': 'LineString',
                            'name': name,
                            'coords': coord_list
                        })
        return features
    except Exception as e:
        return None

# ==============================================================================
# 5. SIDEBAR (AYARLAR VE VERİ BAĞLANTILARI)
# ==============================================================================
st.sidebar.image("https://img.icons8.com/wired/64/10b981/satellite-transmitter.png", width=70)
st.sidebar.title("Zarf Yapı Altyapı")
st.sidebar.markdown("**Teknik Ofis Komuta Merkezi v1.0**")
st.sidebar.write("---")

st.sidebar.subheader("🔗 Google Drive Entegrasyonu")
st.sidebar.info("Mevcut Google Sheets dosyalarınızın linklerini aşağıya ekleyin.")

stok_link = st.sidebar.text_input("📦 Depo Stok Sheets Linki", placeholder="https://docs.google.com/spreadsheets/...")
kazi_link = st.sidebar.text_input("🚜 Kazı & Metraj Sheets Linki", placeholder="https://docs.google.com/spreadsheets/...")
sevkiyat_link = st.sidebar.text_input("🚚 Sevkiyat Sheets Linki", placeholder="https://docs.google.com/spreadsheets/...")

st.sidebar.write("---")
st.sidebar.markdown("👷 **Kullanıcı:** Emin Bey (Teknik Ofis Sorumlusu)")

# Verileri Yükle
df_stok = load_data_from_drive(stok_link, MOCK_STOK)
df_kazi = load_data_from_drive(kazi_link, MOCK_KAZI)
df_sevkiyat = load_data_from_drive(sevkiyat_link, MOCK_SEVKIYAT)

# ==============================================================================
# 6. ANA LOGO VE BAŞLIK
# ==============================================================================
col_logo, col_title = st.columns([1, 11])
with col_logo:
    st.image("https://img.icons8.com/wired/128/10b981/cable-release.png", width=80)
with col_title:
    st.title("FİBER ALTYAPI TEKNİK OFİS UYGULAMASI")
    st.markdown("<p style='color:#94a3b8; font-size:18px;'>Saha Kazıları, Depo Stokları ve Canlı KMZ Güzergah Kontrol Paneli</p>", unsafe_allow_html=True)

# ==============================================================================
# 7. ANA SEKMELER (TABS)
# ==============================================================================
tab_dashboard, tab_stok, tab_kazi, tab_kmz, tab_sevkiyat = st.tabs([
    "📊 Genel Özet", 
    "📦 Depo & Stok", 
    "🚜 Kazı & Metraj", 
    "🗺️ KMZ / Harita", 
    "🚚 Malzeme Sevkiyatı"
])

# ------------------------------------------------------------------------------
# TAB 1: GENEL ÖZET (DASHBOARD)
# ------------------------------------------------------------------------------
with tab_dashboard:
    st.write("### 📡 Saha İlerleme Durumu")
    
    toplam_kazi_hedef = df_kazi["Planlanan (Metre)"].sum()
    toplam_kazi_yapilan = df_kazi["Gerçekleşen Kazı (Metre)"].sum()
    toplam_kablo_cekilen = df_kazi["Çekilen Kablo (Metre)"].sum()
    ilerleme_orani = (toplam_kazi_yapilan / toplam_kazi_hedef) * 100 if toplam_kazi_hedef > 0 else 0
    
    stok_uyari = df_stok[df_stok["Mevcut Stok"] <= df_stok["Kritik Sınır"]]
    uyari_sayisi = len(stok_uyari)

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    
    with col_m1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">Toplam Kazı İlerlemesi</div>
                <div class="metric-value">{toplam_kazi_yapilan:,.0f} m / {toplam_kazi_hedef:,.0f} m</div>
                <div class="metric-sub">✓ Proje İlerlemesi: %{ilerleme_orani:.1f}</div>
            </div>
        """, unsafe_allow_html=True)
        
    with col_m2:
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid #60a5fa;">
                <div class="metric-title">Döşenen Fiber Kablo</div>
                <div class="metric-value">{toplam_kablo_cekilen:,.0f} m</div>
                <div class="metric-sub" style="color: #60a5fa;">📡 Kalan Kablolama: {(toplam_kazi_yapilan - toplam_kablo_cekilen):,.0f} m</div>
            </div>
        """, unsafe_allow_html=True)
        
    with col_m3:
        kart_sinif = "metric-sub-red" if uyari_sayisi > 0 else "metric-sub"
        renk = "#f87171" if uyari_sayisi > 0 else "#10b981"
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid {renk};">
                <div class="metric-title">Depo Kritik Stok Uyarısı</div>
                <div class="metric-value" style="color: {renk};">{uyari_sayisi} Ürün</div>
                <div class="{kart_sinif}">🚨 Kritik seviyenin altında malzeme!</div>
            </div>
        """, unsafe_allow_html=True)
        
    with col_m4:
        yoldaki_sevkiyat = len(df_sevkiyat[df_sevkiyat["Durum"] == "Yolda"])
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid #fbbf24;">
                <div class="metric-title">Aktif Sevkiyat Durumu</div>
                <div class="metric-value">{yoldaki_sevkiyat} Araç</div>
                <div class="metric-sub" style="color: #fbbf24;">🚚 Sahaya malzeme taşıyan araçlar</div>
            </div>
        """, unsafe_allow_html=True)

    col_g1, col_g2 = st.columns([2, 1])
    with col_g1:
        st.write("#### 📈 Bölgelere Göre Kazı ve Kablo Çekim Performansı")
        bölge_df = df_kazi.groupby("Bölge / Mahalle")[["Gerçekleşen Kazı (Metre)", "Çekilen Kablo (Metre)"]].sum()
        st.bar_chart(bölge_df)
        
    with col_g2:
        st.write("#### 🚨 Kritik Stok Durumu (Detay)")
        if uyari_sayisi > 0:
            for idx, row in stok_uyari.iterrows():
                st.warning(f"**{row['Malzeme Tanımı']}** depoda sadece **{row['Mevcut Stok']} {row['Birim']}** kaldı! (Kritik: {row['Kritik Sınır']})")
        else:
            st.success("Depolardaki tüm malzeme stokları güvenli seviyede!")

# ------------------------------------------------------------------------------
# TAB 2: DEPO & STOK MODÜLÜ
# ------------------------------------------------------------------------------
with tab_stok:
    st.write("### 📦 Depo Stok Takip ve İhtiyaç Analizi")
    
    col_s1, col_s2 = st.columns([3, 1])
    with col_s1:
        search_stok = st.text_input("🔍 Stok Listesinde Malzeme Ara...", "")
        if search_stok:
            filtered_stok = df_stok[df_stok["Malzeme Tanımı"].str.contains(search_stok, case=False)]
        else:
            filtered_stok = df_stok
            
        st.dataframe(filtered_stok, use_container_width=True, hide_index=True)
        
    with col_s2:
        st.write("#### ➕ Hızlı Depo Hareketi Simülatörü")
        sim_malzeme = st.selectbox("Malzeme Seçin", df_stok["Malzeme Tanımı"].unique())
        sim_miktar = st.number_input("Saha Çıkış Miktarı", min_value=1, value=100)
        if st.button("Depodan Çıkış Yap (Simüle Et)"):
            st.success(f"{sim_miktar} birim malzeme çıkışı Excel'e gönderildi (Simülasyon Aktif).")

# ------------------------------------------------------------------------------
# TAB 3: KAZI & METRAJ MODÜLÜ
# ------------------------------------------------------------------------------
with tab_kazi:
    st.write("### 🚜 Saha Günlük Metraj Girişleri ve Hakediş")
    
    col_k1, col_k2 = st.columns([1, 3])
    with col_k1:
        st.write("#### 🎯 Hakediş Filtreleri")
        mahalle_filtre = st.multiselect("Bölge Seç", df_kazi["Bölge / Mahalle"].unique())
        sorumlu_filtre = st.multiselect("Saha Sorumlusu", df_kazi["Saha Sorumlusu"].unique())
        
        filtered_kazi = df_kazi
        if mahalle_filtre:
            filtered_kazi = filtered_kazi[filtered_kazi["Bölge / Mahalle"].isin(mahalle_filtre)]
        if sorumlu_filtre:
            filtered_kazi = filtered_kazi[filtered_kazi["Saha Sorumlusu"].isin(sorumlu_filtre)]
            
    with col_k2:
        st.dataframe(filtered_kazi, use_container_width=True, hide_index=True)
        progress_data = filtered_kazi.groupby("Tarih")[["Gerçekleşen Kazı (Metre)", "Çekilen Kablo (Metre)"]].sum()
        st.area_chart(progress_data)

# ------------------------------------------------------------------------------
# TAB 4: KMZ / HARİTA ENTEGRASYONU (Canlı Harita)
# ------------------------------------------------------------------------------
with tab_kmz:
    st.write("### 🗺️ Google Earth KMZ / KML Canlı Harita Kontrolü")
    st.caption("Teknik ofiste çizdiğiniz .kmz veya .kml dosyasını sürükleyip bırakın, haritada güzergahı görün.")

    col_h1, col_h2 = st.columns([1, 3])
    start_lat, start_lon = 36.2023, 36.1613
    kml_features = []
    
    with col_h1:
        st.write("#### 📂 KMZ/KML Dosyası Yükle")
        uploaded_file = st.file_uploader("Dosyayı buraya bırakın...", type=['kml', 'kmz'])
        
        if uploaded_file is not None:
            file_bytes = uploaded_file.read()
            kml_features = parse_kml_or_kmz(file_bytes, uploaded_file.name)
            if kml_features:
                st.success(f"✓ {len(kml_features)} adet harita katmanı başarıyla yüklendi!")
                points = [f for f in kml_features if f['type'] == 'Point']
                if points:
                    start_lat, start_lon = points[0]['coords'][0], points[0]['coords'][1]
            else:
                st.warning("Dosyada geçerli koordinat katmanı bulunamadı.")
        else:
            st.info("Kendi KMZ dosyanızı yüklemediğinizde örnek güzergah haritada gösterilir.")
            kml_features = [
                {'type': 'Point', 'name': 'Antakya Ana POP Noktası', 'coords': [36.2023, 36.1613]},
                {'type': 'Point', 'name': 'Menhol Tip-A 01', 'coords': [36.2050, 36.1640]},
                {'type': 'Point', 'name': 'Menhol Tip-A 02', 'coords': [36.2080, 36.1660]},
                {'type': 'LineString', 'name': 'Omurga Fiber Kablo Çekim Hattı', 'coords': [
                    [36.2023, 36.1613], [36.2050, 36.1640], [36.2080, 36.1660]
                ]}
            ]

    with col_h2:
        m = folium.Map(location=[start_lat, start_lon], zoom_start=15, tiles="CartoDB positron")
        for feat in kml_features:
            if feat['type'] == 'Point':
                color = "green" if "POP" in feat['name'] else "blue"
                icon = "cloud" if "POP" in feat['name'] else "info-sign"
                folium.Marker(
                    location=feat['coords'],
                    popup=feat['name'],
                    tooltip=feat['name'],
                    icon=folium.Icon(color=color, icon=icon)
                ).add_to(m)
            elif feat['type'] == 'LineString':
                folium.PolyLine(
                    locations=feat['coords'],
                    color="#10b981",
                    weight=5,
                    opacity=0.8,
                    tooltip=feat['name']
                ).add_to(m)
        
        st_folium(m, width=900, height=500, returned_objects=[])

# ------------------------------------------------------------------------------
# TAB 5: SEVKİYAT MODÜLÜ
# ------------------------------------------------------------------------------
with tab_sevkiyat:
    st.write("### 🚚 Depodan Şantiyeye Malzeme Sevkiyat Takibi")
    
    col_sh1, col_sh2 = st.columns([2, 1])
    with col_sh1:
        st.write("#### 🚛 Sevkiyat ve Araç Durum Listesi")
        def color_status(val):
            if val == "Teslim Edildi":
                return "color: #10b981; font-weight: bold;"
            elif val == "Yolda":
                return "color: #fbbf24; font-weight: bold;"
            return "color: #94a3b8;"
            
        st.dataframe(
            df_sevkiyat.style.map(color_status, subset=["Durum"]),
            use_container_width=True,
            hide_index=True
        )
        
    with col_sh2:
        st.write("#### 📌 Yeni Sevkiyat Çıkışı Giriş Formu")
        new_plaka = st.text_input("Araç Plakası", "31 AB ...")
        new_sofor = st.text_input("Şoför İsim Soyisim")
        new_malzeme = st.text_input("Yüklenen Malzeme Tanımı")
        new_santiye = st.selectbox("Gideceği Bölge", df_kazi["Bölge / Mahalle"].unique())
        if st.button("Sevkiyat Aracını Çıkart"):
            st.success(f"✓ {new_plaka} plakalı araç {new_malzeme} yüküyle {new_santiye} şantiyesine sevk edildi.")
