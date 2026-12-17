import streamlit as st

CUSTOM_CSS = """
<style>
    [data-testid="stAppDeployButton"] {
        display: none;
    }
    .block-container {
        padding-top: 1.25rem;
        padding-bottom: 2.5rem;
    }
    [data-testid="stSidebar"] {
        background-color: #DCEAE4;
        border-right: 1px solid #B5D0C5;
    }
    [data-testid="stSidebarHeader"] {
        padding-top: 0.6rem;
        padding-bottom: 0.2rem;
        height: auto;
    }
    [data-testid="stSidebarNav"] {
        padding-top: 0.2rem;
    }
    [data-testid="stSidebarNav"]::before {
        content: "Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi";
        display: block;
        color: #064E3B;
        font-size: 1rem;
        font-weight: 700;
        line-height: 1.35;
        padding: 0 1rem 0.75rem 1rem;
        margin-bottom: 0.5rem;
        border-bottom: 1.5px solid #B5D2C6;
    }
    [data-testid="stSidebarNavLink"] span {
        font-size: 0.92rem;
        font-weight: 500;
        color: #064E3B;
    }
    .stSelectbox > div > div,
    .stSelectbox > div > div > div,
    .stMultiSelect > div > div,
    .stMultiSelect > div > div > div,
    [data-baseweb="select"],
    [data-baseweb="select"] > div,
    [data-baseweb="select"] > div > div,
    [data-baseweb="select"] input,
    [data-baseweb="input"] > div,
    [data-testid="stNumberInputContainer"],
    [data-testid="stNumberInputContainer"] input,
    [data-testid="stNumberInputStepDown"],
    [data-testid="stNumberInputStepUp"],
    [data-testid="stFileUploaderDropzone"] {
        background: #CFE2DA !important;
        background-color: #CFE2DA !important;
        border-color: #9FC2B4 !important;
        color: #064E3B !important;
    }
    [data-baseweb="tag"],
    [data-baseweb="tag"] * {
        background: #047857 !important;
        background-color: #047857 !important;
        color: #F8FAF9 !important;
    }
    [data-testid="stFileUploaderDropzone"] button,
    [data-testid="stBaseButton-secondary"],
    [data-testid="stDownloadButton"] button {
        background-color: #047857 !important;
        color: #F8FAF9 !important;
        border: 1px solid #065F46 !important;
        border-radius: 7px !important;
        font-weight: 500 !important;
    }
    [data-testid="stFileUploaderDropzone"] button:hover,
    [data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stDownloadButton"] button:hover {
        background-color: #065F46 !important;
        color: #FFFFFF !important;
    }
    [data-testid="stAlert"],
    [data-testid="stAlert"] > div,
    [data-testid="stAlertContainer"],
    div[role="alert"] {
        background-color: #CFE2DA !important;
        border-color: #9FC2B4 !important;
        color: #064E3B !important;
        border-radius: 8px !important;
    }
    [data-testid="stAlert"] {
        border-left: 4px solid #047857 !important;
    }
    [data-testid="stAlert"] p,
    [data-testid="stAlert"] div {
        color: #064E3B !important;
    }
    .cbs-page-hero {
        background: linear-gradient(135deg, #065F46 0%, #047857 100%);
        border-radius: 10px;
        padding: 1.3rem 1.6rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 4px 12px rgba(4, 120, 87, 0.14);
    }
    .cbs-page-hero h1 {
        font-size: 1.95rem;
        font-weight: 700;
        color: #F8FAF9;
        margin: 0;
        line-height: 1.25;
        letter-spacing: -0.01em;
    }
    [data-testid="stMetric"] {
        background-color: #CFE2DA;
        border: 1px solid #9FC2B4;
        border-top: 3px solid #047857;
        border-radius: 8px;
        padding: 0.9rem 1rem;
        box-shadow: 0 1px 3px rgba(6, 78, 59, 0.06);
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.82rem;
        color: #27473C;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.4rem;
        color: #064E3B;
    }
    [data-testid="stMainBlockContainer"]::after {
        content: "Karabük Üniversitesi BSM419  |  Sinem Türkyılmaz, Beyza Nur Eker, Ayşe Beyza Kulaç  |  Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab  •  Sonuçlar yalnızca yol göstericidir; resmî ekspertiz değildir.";
        display: block;
        margin-top: 3rem;
        padding-top: 0.9rem;
        border-top: 1px solid #C6DFD6;
        font-size: 0.76rem;
        color: #527065;
        text-align: center;
    }
</style>
"""


def render_header(page_subtitle: str):
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="cbs-page-hero">
            <h1>{page_subtitle}</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )
