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
# 3. GELİŞMİŞ HATA AYIKLAMALI SÜRÜCÜ MOTORU
# ==============================================================================
def get_sheet_details(url):
    """Excel linkinden döküman anahtarını çıkarır."""
    pattern = r"/d/([a-zA-Z0-9-_]+)"
    match = re.search(pattern, url)
    return match.group(1) if match else None

def test_google_sheet_access(sheet_id):
    """Google Sheets erişim durumunu test eder."""
    test_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    try:
        response = requests.get(test_url, timeout=5)
        if "ServiceLogin" in response.text or "accounts.google.com" in response.text:
            return False, "Erişim Reddedildi: Lütfen Google Sheets dosyanızın paylaşım ayarını 'Bağlantıya sahip herkes görebilir' olarak güncelleyin."
        if response.status_code == 200:
            return True, "Erişim Başarılı"
        return False, f"Hata Kodu: {response.status_code}"
    except Exception as e:
        return False, f"Bağlantı Hatası: {str(e)}"

def load_tab_with_name(sheet_id, custom_names, default_data):
    """Belirtilen sekme isimlerinden birini bulup yüklemeye çalışır, bulamazsa hata döner."""
    errors = []
    for name in custom_names:
        if not name.strip():
            continue
        encoded_name = requests.utils.quote(name.strip())
        csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_name}"
        try:
            df = pd.read_csv(csv_url)
            if not df.empty and len(df.columns) > 1:
                return df, None # Başarılı, hata yok
        except Exception as e:
            errors.append(f"'{name}' sekmesi yüklenemedi: {str(e)}")
    
    # Hiçbiri yüklenemediyse mock datayı ve hata mesajını dön
    err_msg = f"Aranan sekmeler bulunamadı: {', '.join(custom_names)}. Excel dosyanızdaki sekme ismiyle birebir eşleştiğinden emin olun."
    return pd.DataFrame(default_data), err_msg

# ==============================================================================
# 5. SIDEBAR DESIGN (KONTROL PANELİ)
# ==============================================================================
st.sidebar.image("https://img.icons8.com/wired/64/10b981/satellite-transmitter.png", width=70)
st.sidebar.title("Zarf Yapı Altyapı")
st.sidebar.markdown("**Teknik Ofis Komuta Merkezi v1.3**")
st.sidebar.write("---")

st.sidebar.subheader("🔗 Google Sheets Entegrasyonu")
main_sheet_link = st.sidebar.text_input("📊 Ana Excel Dosya Linki", placeholder="https://docs.google.com/spreadsheets/d/...")

# Sekme Eşleştirme Ayarları (Akordeon Menü)
with st.sidebar.expander("🛠️ Sekme (Sayfa) İsmi Ayarları"):
    st.caption("Excel dosyanızdaki sekmelerin tam isimlerini buraya yazın:")
    stok_tab_name = st.text_input("Stok Sekme Adı", value="Depo")
    kazi_tab_name = st.text_input("Kazı Sekme Adı", value="Kazı")
    sevk_tab_name = st.text_input("Sevkiyat Sekme Adı", value="Sevkiyat")

st.sidebar.write("---")
st.sidebar.markdown("👷 **Kullanıcı:** Emin Bey")

# ==============================================================================
# 6. VERİ YÜKLEME VE DETAYLI TEŞHİS YAPISI
# ==============================================================================
df_stok = pd.DataFrame(MOCK_STOK)
df_kazi = pd.DataFrame(MOCK_KAZI)
df_sevkiyat = pd.DataFrame(MOCK_SEVKIYAT)

is_connected = False
connection_status = ""

if main_sheet_link:
    sheet_id = get_sheet_details(main_sheet_link)
    if sheet_id:
        # 1. Erişim Testi Yap
        access_ok, access_msg = test_google_sheet_access(sheet_id)
        if not access_ok:
            st.sidebar.error(access_msg)
        else:
            is_connected = True
            st.sidebar.success("✓ Google Excel bağlantısı sağlandı!")
            
            # 2. Sekmeleri Yükle ve Hata Kontrolü Yap
            # Stok Yükleme
            stok_names = [stok_tab_name, "Depo", "Stok", "depo", "stok", "Depo Stok"]
            df_stok, stok_err = load_tab_with_name(sheet_id, stok_names, MOCK_STOK)
            if stok_err:
                st.sidebar.warning(f"⚠️ Depo verisi yüklenemedi. (Aranan sekme: '{stok_tab_name}')")
            
            # Kazı Yükleme
            kazi_names = [kazi_tab_name, "Kazı", "Metraj", "İlerleme", "kazi", "metraj", "ilerleme"]
            df_kazi, kazi_err = load_tab_with_name(sheet_id, kazi_names, MOCK_KAZI)
            if kazi_err:
                st.sidebar.warning(f"⚠️ Kazı verisi yüklenemedi. (Aranan sekme: '{kazi_tab_name}')")
                
            # Sevkiyat Yükleme
            sevk_names = [sevk_tab_name, "Sevkiyat", "Araçlar", "Lojistik", "sevkiyat", "araclar", "lojistik"]
            df_sevkiyat, sevk_err = load_tab_with_name(sheet_id, sevk_names, MOCK_SEVKIYAT)
            if sevk_err:
                st.sidebar.warning(f"⚠️ Sevkiyat verisi yüklenemedi. (Aranan sekme: '{sevk_tab_name}')")

# ==============================================================================
# 7. ANA BAŞLIK
# ==============================================================================
col_logo, col_title = st.columns([1, 11])
with col_logo: st.image("https://img.icons8.com/wired/128/10b981/cable-release.png", width=80)
with col_title:
    st.title("FİBER ALTYAPI TEKNİK OFİS UYGULAMASI")
    st.markdown("<p style='color:#94a3b8; font-size:18px;'>Saha Kazıları, Depo Stokları ve Canlı KMZ Güzergah Kontrol Paneli</p>", unsafe_allow_html=True)

# Canlı Bağlantı Bildirimi
if is_connected:
    st.info("🟢 Canlı Excel Verileri Aktif: Şu an kendi Google Sheets dökümanınızdan anlık veri çekiliyor.")
else:
    st.warning("🟡 Şu an Örnek Veriler Gösteriliyor: Kendi verilerinizi görmek için sol menüye Excel linkinizi ekleyin.")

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
    except Exception as e:
        st.error(f"Grafik verisi hesaplanırken hata oluştu: Sütun başlıklarınız 'Planlanan (Metre)', 'Gerçekleşen Kazı (Metre)' şeklinde olmalıdır.")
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
        except: st.info("Grafik için Excel'inizdeki sütun isimlerinin 'Bölge / Mahalle', 'Gerçekleşen Kazı (Metre)' ve 'Çekilen Kablo (Metre)' olduğundan emin olun.")
    with col_g2:
        st.write("#### 🚨 Kritik Stok Detayları")
        if uyari_sayisi > 0:
            try:
                for idx, row in stok_uyari.iterrows(): st.warning(f"**{row['Malzeme Tanımı']}** azaldı! Kalan: {row['Mevcut Stok']}")
            except: st.info("Sütun başlıklarını kontrol edin.")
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
