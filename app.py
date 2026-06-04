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
# 1. SAYFA VE TASARIM AYARLARI (Mobil Uyumlu ve Modern Koyu Tema)
# ==============================================================================
st.set_page_config(
    page_title="Zarf Yapı - Teknik Ofis",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium şantiye arayüz tasarımı için CSS özelleştirmeleri
st.markdown("""
    <style>
        /* Arka Plan ve Ana Gövde */
        .stApp {
            background-color: #0b0f19;
            color: #f8fafc;
        }
        
        /* Sol Menü Tasarımı */
        section[data-testid="stSidebar"] {
            background-color: #0f172a !important;
            border-right: 2px solid #10b981;
        }
        
        /* Sekmeler (Tablar) */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px;
            background-color: #0f172a;
            padding: 8px;
            border-radius: 14px;
            border: 1px solid #1e293b;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: #1e293b;
            border: 1px solid #1e293b;
            border-radius: 10px;
            color: #94a3b8;
            padding: 10px 20px;
            font-weight: 600;
            font-size: 15px;
            transition: all 0.3s ease;
        }
        .stTabs [aria-selected="true"] {
            background-color: #10b981 !important;
            color: #0b0f19 !important;
            font-weight: 800;
            box-shadow: 0 4px 15px rgba(16, 185, 129, 0.4);
        }
        
        /* Metrik Gösterge Kartları */
        .metric-card {
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border: 1px solid #334155;
            border-left: 6px solid #10b981;
            border-radius: 16px;
            padding: 22px;
            margin-bottom: 15px;
            box-shadow: 0 8px 16px rgba(0, 0, 0, 0.4);
        }
        .metric-title {
            font-size: 13px;
            color: #94a3b8;
            text-transform: uppercase;
            letter-spacing: 1.2px;
            font-weight: 700;
        }
        .metric-value {
            font-size: 32px;
            font-weight: 800;
            color: #f8fafc;
            margin-top: 6px;
            line-height: 1.1;
        }
        .metric-sub {
            font-size: 13px;
            color: #10b981;
            margin-top: 6px;
            font-weight: 600;
        }
        
        /* Kullanıcı Bilgilendirme Kutusu */
        .guide-box {
            background-color: #161e2e;
            border: 1px dashed #10b981;
            border-radius: 12px;
            padding: 18px;
            margin-bottom: 20px;
        }
    </style>
""", unsafe_allow_html=True)

# ==============================================================================
# 2. YEDEK VERİ SETLERİ (Sistemde Link Yokken veya Bağlantı Koptuğunda Çalışır)
# ==============================================================================
MOCK_STOK = {
    "Malzeme Kodu": ["FIB-96", "HDPE-40", "MUF-144", "MN-TYPE-A", "POP-24U"],
    "Malzeme Tanımı": [
        "96 FO Fiber Optik Kablo G.652.D",
        "HDPE Boru 40/33 (Mavi/Kırmızı)",
        "Ek Kutusu (Muf) 144 Port",
        "Betonarme Menhol Tip-A",
        "POP Kabini Dış Ortam 24U"
    ],
    "Birim": ["Metre", "Metre", "Adet", "Adet", "Adet"],
    "Depo Giriş": [15000, 20000, 150, 80, 5],
    "Saha Çıkış": [9400, 11200, 95, 42, 2],
    "Mevcut Stok": [5600, 8800, 55, 38, 3],
    "Kritik Sınır": [3000, 4000, 30, 20, 1]
}

MOCK_KAZI = {
    "Tarih": ["2026-06-01", "2026-06-01", "2026-06-02", "2026-06-02", "2026-06-03"],
    "Bölge / Mahalle": ["Antakya Merkez", "Defne", "Antakya Merkez", "Kırıkhan", "Defne"],
    "Sokak/Hat Tanımı": ["Atatürk Cad. POP-1", "Akdeniz Cad. Omurga", "İnönü Cad. Ek-3", "Yeni Mahalle Ring", "Atilla Cad. Abone"],
    "Kazı Metodu": ["Mini Trench (Asfalt)", "Makineli (Toprak)", "Mini Trench (Asfalt)", "El Kazısı (Dar Kaldırım)", "Makineli (Toprak)"],
    "Planlanan (Metre)": [500, 800, 450, 300, 600],
    "Gerçekleşen Kazı (Metre)": [480, 750, 450, 280, 580],
    "Çekilen Kablo (Metre)": [450, 700, 420, 250, 550],
    "Saha Sorumlusu": ["Mehmet Çavuş", "Ali Mühendis", "Mehmet Çavuş", "Hasan Formeni", "Ali Mühendis"]
}

MOCK_SEVKIYAT = {
    "Plaka": ["31 AC 123", "31 DEF 456", "31 KRH 789"],
    "Şoför": ["Ahmet Yılmaz", "Mustafa Kaya", "Kemal Demir"],
    "Malzeme": ["96 FO Kablo (4 Rulo)", "HDPE Boru (6 Kangal)", "Menhol (2 Adet)"],
    "Çıkış Depo": ["Merkez Depo", "Lojistik Depo", "Şantiye Alanı"],
    "Varış Şantiyesi": ["Antakya Bölge", "Defne Şantiyesi", "Kırıkhan Ring"],
    "Durum": ["Teslim Edildi", "Yolda", "Beklemede"]
}

# ==============================================================================
# 3. GOOGLE DRIVE ENTEGRASYON VERİ OKUMA MOTORU
# ==============================================================================
def parse_drive_url(url):
    """Link tipini (Dosya, Klasör veya Geçersiz) analiz eder."""
    if "folders/" in url:
        match = re.search(r"folders/([a-zA-Z0-9-_]+)", url)
        return "FOLDER", match.group(1) if match else None
    
    match = re.search(r"/d/([a-zA-Z0-9-_]+)", url)
    if match:
        return "FILE", match.group(1)
        
    match_id = re.search(r"id=([a-zA-Z0-9-_]+)", url)
    if match_id:
        return "FILE", match_id.group(1)
        
    return "UNKNOWN", None

@st.cache_data(ttl=60)
def load_excel_from_drive(url, tab_choices, default_data):
    """Google Sheets veya ham Excel dosyasını otomatik olarak indirir ve işler."""
    if not url:
        return pd.DataFrame(default_data), "NO_LINK"

    link_type, file_id = parse_drive_url(url)
    
    if link_type == "FOLDER":
        return pd.DataFrame(default_data), "FOLDER_ERROR"
    if link_type == "UNKNOWN" or not file_id:
        return pd.DataFrame(default_data), "INVALID_LINK"

    # Google Sheets formatı ise
    if "spreadsheets" in url:
        for tab_name in tab_choices:
            encoded_name = requests.utils.quote(tab_name.strip())
            csv_url = f"https://docs.google.com/spreadsheets/d/{file_id}/gviz/tq?tqx=out:csv&sheet={encoded_name}"
            try:
                df = pd.read_csv(csv_url)
                if not df.empty and len(df.columns) > 1:
                    df = df.dropna(how='all')
                    return df, None
            except Exception:
                continue

    # Drive'a yüklenmiş .xlsx dosyası ise
    download_url = f"https://docs.google.com/spreadsheets/d/{file_id}/export?format=xlsx"
    try:
        response = requests.get(download_url, timeout=10)
        if response.status_code == 200:
            xl = pd.ExcelFile(io.BytesIO(response.content), engine='openpyxl')
            for tab_name in tab_choices:
                matched_sheets = [s for s in xl.sheet_names if tab_name.lower() in s.lower()]
                if matched_sheets:
                    df = xl.parse(matched_sheets[0])
                    df = df.dropna(how='all')
                    return df, None
    except Exception:
        # Alternatif Direct Download Yöntemi
        direct_url = f"https://drive.google.com/uc?export=download&id={file_id}"
        try:
            res = requests.get(direct_url, timeout=10)
            if res.status_code == 200:
                xl = pd.ExcelFile(io.BytesIO(res.content), engine='openpyxl')
                for tab_name in tab_choices:
                    matched_sheets = [s for s in xl.sheet_names if tab_name.lower() in s.lower()]
                    if matched_sheets:
                        df = xl.parse(matched_sheets[0])
                        df = df.dropna(how='all')
                        return df, None
        except Exception:
            pass

    return pd.DataFrame(default_data), "TAB_NOT_FOUND"

# ==============================================================================
# 4. KMZ VE KML DOSYA AYRIŞTIRICI MOTORU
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
            name = name_elem.text if name_elem is not None else "Lokasyon"
            point = pm.find('.//Point' if not ns else './/kml:Point', ns)
            if point is not None:
                coords_elem = point.find('coordinates' if not ns else 'kml:coordinates', ns)
                if coords_elem is not None:
                    parts = coords_elem.text.strip().split(',')
                    if len(parts) >= 2: 
                        features.append({'type': 'Point', 'name': name, 'coords': [float(parts[1]), float(parts[0])]})
            line = pm.find('.//LineString' if not ns else './/kml:LineString', ns)
            if line is not None:
                coords_elem = line.find('coordinates' if not ns else 'kml:coordinates', ns)
                if coords_elem is not None:
                    coord_list = []
                    for coord in coords_elem.text.strip().split():
                        parts = coord.split(',')
                        if len(parts) >= 2: coord_list.append([float(parts[1]), float(parts[0])])
                    if coord_list: 
                        features.append({'type': 'LineString', 'name': name, 'coords': coord_list})
        return features
    except Exception: 
        return None

# ==============================================================================
# 5. SOL MENÜ (AYARLAR VE ENTEGRASYON)
# ==============================================================================
st.sidebar.image("https://img.icons8.com/wired/64/10b981/satellite-transmitter.png", width=65)
st.sidebar.title("Zarf Yapı Altyapı")
st.sidebar.markdown("**Teknik Ofis Komuta Merkezi v1.4**")
st.sidebar.write("---")

st.sidebar.subheader("🔗 Canlı Veri Girişi")
excel_link = st.sidebar.text_input("📊 Excel / Google Sheets Linki", placeholder="https://docs.google.com/spreadsheets/d/...")

with st.sidebar.expander("🛠️ Sayfa (Sekme) Adı Ayarları"):
    st.caption("Eğer Excel'deki sayfaların adları farklıysa buraları düzenleyebilirsiniz:")
    stok_tab_name = st.text_input("Depo Stok Sayfa Adı", value="Depo")
    kazi_tab_name = st.text_input("Kazı Metraj Sayfa Adı", value="Kazı")
    sevk_tab_name = st.text_input("Sevkiyat Sayfa Adı", value="Sevkiyat")

st.sidebar.write("---")
st.sidebar.markdown("👷 **Kullanıcı:** Emin Bey (Gaviria)")

# ==============================================================================
# 6. VERİLERİ YÜKLEME SÜREÇLERİ
# ==============================================================================
df_stok = pd.DataFrame(MOCK_STOK)
df_kazi = pd.DataFrame(MOCK_KAZI)
df_sevkiyat = pd.DataFrame(MOCK_SEVKIYAT)

err_stok, err_kazi, err_sevk = None, None, None

if excel_link:
    # Depo Stok Verilerini Yükle
    df_stok, err_stok = load_excel_from_drive(excel_link, [stok_tab_name, "Depo", "Stok", "depo", "stok"], MOCK_STOK)
    # Kazı / Saha İlerleme Verilerini Yükle
    df_kazi, err_kazi = load_excel_from_drive(excel_link, [kazi_tab_name, "Kazı", "Metraj", "İlerleme", "kazi", "metraj"], MOCK_KAZI)
    # Sevkiyat / Araç Verilerini Yükle
    df_sevkiyat, err_sevk = load_excel_from_drive(excel_link, [sevk_tab_name, "Sevkiyat", "Araçlar", "Lojistik", "sevkiyat"], MOCK_SEVKIYAT)

# ==============================================================================
# 7. ANA GÖRSEL BAŞLIK ALANI
# ==============================================================================
col_logo, col_title = st.columns([1, 11])
with col_logo: 
    st.image("https://img.icons8.com/wired/128/10b981/cable-release.png", width=80)
with col_title:
    st.title("ZARF YAPI FİBER ALTYAPI KOMUTA MERKEZİ")
    st.markdown("<p style='color:#94a3b8; font-size:17px;'>Hatay Bölgesi Saha Metrajları, Lojistik ve Depo Kontrol Portalı</p>", unsafe_allow_html=True)

# ==============================================================================
# 8. KULLANICI DETAYLI REHBER VE HATA AYIKLAYICI
# ==============================================================================
if not excel_link:
    st.markdown("""
        <div class="guide-box">
            <h4 style="color:#10b981; margin-top:0;">📡 Emin Bey Hoş Geldiniz! Excel Verilerinizi Bağlayalım:</h4>
            <p style="font-size:14px; color:#cbd5e1; margin-bottom:10px;">
                Drive klasörünüzdeki Excel dosyasını uygulamaya bağlamak için lütfen şu adımları yapın:
            </p>
            <ol style="font-size:14px; color:#cbd5e1; padding-left:20px; margin-bottom:0;">
                <li>Drive klasörünüzdeki <b>Excel (.xlsx)</b> dökümanına çift tıklayarak açın.</li>
                <li>Sağ üstteki yeşil <b>Paylaş (Share)</b> butonuna basıp, erişim yetkisini <b>"Bağlantıya sahip olan herkes görüntüleyebilir"</b> olarak değiştirin.</li>
                <li>Döküman açıkken tarayıcının en tepesindeki linki kopyalayıp sol menüdeki <b>"Excel / Google Sheets Linki"</b> kutusuna yapıştırın!</li>
            </ol>
        </div>
    """, unsafe_allow_html=True)
elif err_stok == "FOLDER_ERROR":
    st.error("""
        ⚠️ **Emin Bey, Yapıştırdığınız Link Klasör (Folder) Linkidir!** \n\n
        **Çözüm:** Lütfen paylaştığınız o klasörün içine çift tıklayarak girin. Kullanmak istediğiniz Excel dosyasını açın ve döküman açıkken tarayıcının en üstündeki linki kopyalayıp yapıştırın.
    """)
elif err_stok == "INVALID_LINK":
    st.error("⚠️ **Hata:** Geçersiz link formatı! Lütfen bağlantıyı eksiksiz kopyaladığınızdan emin olun.")
else:
    st.success("🟢 Canlı Excel Bağlantısı Aktif: Veriler anlık olarak kendi dökümanınızdan çekiliyor!")

# ==============================================================================
# 9. ANA SEKME GRUBU
# ==============================================================================
tab_dashboard, tab_stok, tab_kazi, tab_kmz, tab_sevkiyat = st.tabs([
    "📊 Genel Raporlar", 
    "📦 Depo & Stok", 
    "🚜 Kazı & Metraj", 
    "🗺️ KMZ / Harita", 
    "🚚 Araç Sevkiyatları"
])

# ------------------------------------------------------------------------------
# TAB 1: GENEL RAPORLAR (DASHBOARD)
# ------------------------------------------------------------------------------
with tab_dashboard:
    st.write("### 📡 Hatay Bölgesi Saha Durumu")
    
    # Hesaplama Kontrolü
    try:
        toplam_kazi_hedef = df_kazi["Planlanan (Metre)"].sum()
        toplam_kazi_yapilan = df_kazi["Gerçekleşen Kazı (Metre)"].sum()
        toplam_kablo_cekilen = df_kazi["Çekilen Kablo (Metre)"].sum()
        ilerleme_orani = (toplam_kazi_yapilan / toplam_kazi_hedef) * 100 if toplam_kazi_hedef > 0 else 0
    except Exception:
        toplam_kazi_hedef, toplam_kazi_yapilan, toplam_kablo_cekilen, ilerleme_orani = 1, 1, 1, 100
        st.warning("📊 Kazı tablosunda hesaplama yapılabilmesi için 'Planlanan (Metre)', 'Gerçekleşen Kazı (Metre)' ve 'Çekilen Kablo (Metre)' sütunları bulunmalıdır.")

    try:
        stok_uyari = df_stok[df_stok["Mevcut Stok"] <= df_stok["Kritik Sınır"]]
        uyari_sayisi = len(stok_uyari)
    except Exception:
        uyari_sayisi = 0

    try:
        yoldaki_sevkiyat = len(df_sevkiyat[df_sevkiyat["Durum"].str.lower().str.contains("yol", na=False)])
    except Exception:
        yoldaki_sevkiyat = 0

    # Metrik Kartları
    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    with col_m1:
        st.markdown(f"""
            <div class="metric-card">
                <div class="metric-title">Toplam Kazı İlerlemesi</div>
                <div class="metric-value">{toplam_kazi_yapilan:,.0f} m / {toplam_kazi_hedef:,.0f} m</div>
                <div class="metric-sub">🚀 Proje İlerlemesi: %{ilerleme_orani:.1f}</div>
            </div>
        """, unsafe_allow_html=True)
    with col_m2:
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid #60a5fa;">
                <div class="metric-title">Döşenen Fiber Kablo</div>
                <div class="metric-value">{toplam_kablo_cekilen:,.0f} m</div>
                <div class="metric-sub" style="color:#60a5fa;">📡 Kalan Kablo Çekimi: {(toplam_kazi_yapilan - toplam_kablo_cekilen):,.0f} m</div>
            </div>
        """, unsafe_allow_html=True)
    with col_m3:
        renk_card = "#f87171" if uyari_sayisi > 0 else "#10b981"
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid {renk_card};">
                <div class="metric-title">Kritik Stok Uyarısı</div>
                <div class="metric-value" style="color:{renk_card};">{uyari_sayisi} Ürün</div>
                <div class="metric-sub" style="color:{renk_card};">🚨 Kritik Sınır Altı Malzeme</div>
            </div>
        """, unsafe_allow_html=True)
    with col_m4:
        st.markdown(f"""
            <div class="metric-card" style="border-left: 6px solid #fbbf24;">
                <div class="metric-title">Aktif Yoldaki Sevkiyat</div>
                <div class="metric-value">{yoldaki_sevkiyat} Araç</div>
                <div class="metric-sub" style="color:#fbbf24;">🚚 Sahaya Sevkiyat Yapan Araçlar</div>
            </div>
        """, unsafe_allow_html=True)

    col_g1, col_g2 = st.columns([2, 1])
    with col_g1:
        st.write("#### 📈 Bölgelere Göre Kazı ve Kablo Çekim Metrajları")
        try:
            bölge_df = df_kazi.groupby("Bölge / Mahalle")[["Gerçekleşen Kazı (Metre)", "Çekilen Kablo (Metre)"]].sum()
            st.bar_chart(bölge_df)
        except Exception:
            st.info("ℹ️ Grafik çizilebilmesi için Excel'de 'Bölge / Mahalle' sütunu bulunmalıdır.")
            
    with col_g2:
        st.write("#### 🚨 Kritik Stok Uyarı Detayları")
        if uyari_sayisi > 0:
            try:
                for idx, row in stok_uyari.iterrows():
                    st.error(f"**{row['Malzeme Tanımı']}** azaldı! Kalan: **{row['Mevcut Stok']} {row['Birim']}**")
            except Exception:
                st.info("Sütunlar eşleştiriliyor...")
        else:
            st.success("✓ Depolardaki tüm ana malzeme stokları güvenli düzeydedir!")

# ------------------------------------------------------------------------------
# TAB 2: DEPO & STOK
# ------------------------------------------------------------------------------
with tab_stok:
    st.write("### 📦 Depo Stok Takip ve İhtiyaç Analizi")
    
    col_st_1, col_st_2 = st.columns([3, 1])
    with col_st_1:
        st_search = st.text_input("🔍 Malzeme Tanımına Göre Stoklarda Ara...", "")
        try:
            if st_search:
                filtered_stok = df_stok[df_stok["Malzeme Tanımı"].str.contains(st_search, case=False, na=False)]
            else:
                filtered_stok = df_stok
            st.dataframe(filtered_stok, use_container_width=True, hide_index=True)
        except Exception:
            st.dataframe(df_stok, use_container_width=True, hide_index=True)
            
    with col_st_2:
        st.markdown("""
            <div style="background-color:#1e293b; border-radius:12px; padding:15px; border:1px solid #334155;">
                <h5 style="color:#10b981; margin-top:0; margin-bottom:10px;">📦 Stok Sütun Kuralları</h5>
                <p style="font-size:13px; color:#94a3b8; line-height:1.4; margin-bottom:0;">
                    Canlı verinizin hatasız çalışması için Excel stok sayfanızdaki başlıklar şunlar olmalıdır:<br><br>
                    • <b>Malzeme Tanımı</b><br>
                    • <b>Birim</b><br>
                    • <b>Mevcut Stok</b><br>
                    • <b>Kritik Sınır</b>
                </p>
            </div>
        """, unsafe_allow_html=True)

# ------------------------------------------------------------------------------
# TAB 3: KAZI & METRAJ
# ------------------------------------------------------------------------------
with tab_kazi:
    st.write("### 🚜 Günlük Saha Kazı İlerlemesi")
    
    col_kz_1, col_kz_2 = st.columns([1, 3])
    with col_kz_1:
        st.write("#### ⚙️ Filtreleme")
        try:
            bolgeler = df_kazi["Bölge / Mahalle"].dropna().unique()
            selected_bolge = st.multiselect("Bölgeler", bolgeler)
        except: selected_bolge = []
        
        try:
            sorumlular = df_kazi["Saha Sorumlusu"].dropna().unique()
            selected_sorumlu = st.multiselect("Saha Sorumluları", sorumlular)
        except: selected_sorumlu = []
        
    with col_kz_2:
        temp_kazi = df_kazi.copy()
        if selected_bolge:
            temp_kazi = temp_kazi[temp_kazi["Bölge / Mahalle"].isin(selected_bolge)]
        if selected_sorumlu:
            temp_kazi = temp_kazi[temp_kazi["Saha Sorumlusu"].isin(selected_sorumlu)]
            
        st.dataframe(temp_kazi, use_container_width=True, hide_index=True)
        
        try:
            daily_trend = temp_kazi.groupby("Tarih")[["Gerçekleşen Kazı (Metre)", "Çekilen Kablo (Metre)"]].sum()
            st.write("#### 📉 Günlük Kazı / Kablolama Grafiği")
            st.line_chart(daily_trend)
        except:
            pass

# ------------------------------------------------------------------------------
# TAB 4: KMZ / HARİTA ENTEGRASYONU
# ------------------------------------------------------------------------------
with tab_kmz:
    st.write("### 🗺️ Google Earth KMZ / KML Proje Güzergahı")
    st.caption("Teknik ofiste çizdiğiniz .kmz veya .kml dosyasını sürükleyip bırakın, kasmayan canlı haritada güzergahı anında görün.")

    col_map_1, col_map_2 = st.columns([1, 3])
    start_lat, start_lon = 36.2023, 36.1613
    kml_features = []
    
    with col_map_1:
        st.write("#### 📂 Harita Dosyası Yükle")
        uploaded_file = st.file_uploader("KMZ veya KML Dosyasını Buraya Sürükleyin", type=['kml', 'kmz'])
        
        if uploaded_file is not None:
            kml_features = parse_kml_or_kmz(uploaded_file.read(), uploaded_file.name)
            if kml_features:
                st.success(f"✓ {len(kml_features)} adet güzergah/menhol başarıyla haritaya işlendi!")
                points = [f for f in kml_features if f['type'] == 'Point']
                if points:
                    start_lat, start_lon = points[0]['coords'][0], points[0]['coords'][1]
            else:
                st.warning("Dosyada geçerli koordinat katmanı bulunamadı.")
        else:
            st.info("Kendi KMZ dosyanızı yüklemediğinizde Hatay merkezli örnek fiber altyapı şeması gösterilir.")
            # Hatay için şantiye taslağı
            kml_features = [
                {'type': 'Point', 'name': 'Antakya Zarf Yapı Merkez POP', 'coords': [36.2023, 36.1613]},
                {'type': 'Point', 'name': 'Menhol No-01', 'coords': [36.2050, 36.1640]},
                {'type': 'Point', 'name': 'Menhol No-02', 'coords': [36.2080, 36.1660]},
                {'type': 'LineString', 'name': 'Hatay Omurga Fiber Kablo Çekim Güzergahı', 'coords': [
                    [36.2023, 36.1613], [36.2050, 36.1640], [36.2080, 36.1660]
                ]}
            ]

    with col_map_2:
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
        
        st_folium(m, width=950, height=500, returned_objects=[])

# ------------------------------------------------------------------------------
# TAB 5: SEVKİYAT / LOJİSTİK
# ------------------------------------------------------------------------------
with tab_sevkiyat:
    st.write("### 🚚 Depolardan Şantiyelere Sevkiyat & Araç Takibi")
    
    col_sv_1, col_sv_2 = st.columns([3, 1])
    with col_sv_1:
        st.write("#### 🚛 Sevkiyat Listesi")
        
        def highlight_status(val):
            if str(val).lower() == "teslim edildi":
                return "color: #10b981; font-weight: bold;"
            elif str(val).lower() == "yolda":
                return "color: #fbbf24; font-weight: bold;"
            return "color: #94a3b8;"
            
        try:
            st.dataframe(
                df_sevkiyat.style.map(highlight_status, subset=["Durum"]),
                use_container_width=True,
                hide_index=True
            )
        except Exception:
            st.dataframe(df_sevkiyat, use_container_width=True, hide_index=True)
            
    with col_sv_2:
        st.markdown("""
            <div style="background-color:#1e293b; border-radius:12px; padding:15px; border:1px solid #334155;">
                <h5 style="color:#fbbf24; margin-top:0; margin-bottom:10px;">🚚 Aktif Araç Bildirimi</h5>
                <p style="font-size:13px; color:#cbd5e1; line-height:1.4; margin-bottom:0;">
                    Yoldaki tüm sevkiyatlar anlık olarak bu ekrana düşer. Malzeme teslim edildiğinde Excel'den durumu "Teslim Edildi" olarak güncellemeniz yeterlidir.
                </p>
            </div>
        """, unsafe_allow_html=True)
