import streamlit as st

PROJECT_TITLE = (
    "Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi"
)
TEAM_MEMBERS = [
    "Sinem Türkyılmaz",
    "Beyza Nur Eker",
    "Ayşe Beyza Kulaç",
]
ADVISOR = "Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab"
DISCLAIMER = (
    "Bu sistemde üretilen değerleme ve fiyat endeksi sonuçları yalnızca yol göstericidir; "
    "lisanslı bir değerleme uzmanının resmî ekspertizi değildir."
)


def render_header(page_subtitle: str):
    st.title(PROJECT_TITLE)
    st.caption(f"**Grup Üyeleri:** {', '.join(TEAM_MEMBERS)}  |  **{ADVISOR}**")
    st.warning(DISCLAIMER)
    st.subheader(page_subtitle)

    with st.sidebar:
        st.markdown(f"**{PROJECT_TITLE}**")
        st.caption(ADVISOR)
        st.caption("Ekip: " + ", ".join(TEAM_MEMBERS))
        st.divider()
