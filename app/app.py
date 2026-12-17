import streamlit as st

st.set_page_config(page_title="CBS Arsa Değerleme Sistemi", layout="wide")

pages = [
    st.Page("pages/0_Ana_Harita.py", title="Ana Harita ve Fiyat Endeksi"),
    st.Page("pages/1_Makul_Fiyat_Kontrolu.py", title="Makul Fiyat Kontrolü"),
    st.Page("pages/2_Arama_ve_Filtreleme.py", title="Arama ve Filtreleme"),
    st.Page("pages/3_Senaryo_Analizi.py", title="Senaryo Analizi"),
    st.Page("pages/4_Veri_Yukleme_ve_Egitim.py", title="Veri Yükleme ve Eğitim"),
]

nav = st.navigation(pages)
nav.run()
