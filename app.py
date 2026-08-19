import json
import math
import os
import sqlite3
import streamlit as st
from foundry_local_sdk import FoundryLocalManager, Configuration
from main import answer_query, get_top_chunks

# 1. Sayfa Yapılandırması (Modern ve Geniş Düzen)
st.set_page_config(
    page_title="Athena-RAG: Yerel Akademik Asistan",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium Modern CSS Entegrasyonu (Backdrop Filter, Google Fonts, Pulse Indicator, Custom Cards)
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');
    
    /* Global Font ve Arka Plan */
    .stApp {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        background: radial-gradient(circle at top right, #1e1b4b, #0f172a 60%);
        color: #f8fafc;
    }
    
    /* Yan Menü (Sidebar) Premium Görünüm */
    section[data-testid="stSidebar"] {
        background-color: #020617 !important;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    /* Başlık ve Metin Renkleri */
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        color: #f8fafc !important;
        font-weight: 700;
    }
    
    /* Neon Gradient Başlık */
    .gradient-title {
        background: linear-gradient(135deg, #06b6d4 0%, #a855f7 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 38px;
        margin-bottom: 5px;
    }
    
    /* Cam Efekti (Glassmorphism) Kartlar */
    .glass-card {
        background: rgba(30, 41, 59, 0.35);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 16px;
        padding: 16px;
        margin-bottom: 12px;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    }
    
    .glass-card:hover {
        border-color: rgba(6, 182, 212, 0.3);
        box-shadow: 0 0 25px rgba(6, 182, 212, 0.1);
        transform: translateY(-2px);
    }
    
    /* Kaynak Gösterim Badge'i */
    .citation-badge {
        background: rgba(168, 85, 247, 0.1);
        border: 1px solid rgba(168, 85, 247, 0.2);
        color: #c084fc;
        padding: 4px 10px;
        border-radius: 99px;
        font-size: 11px;
        font-weight: 600;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 10px;
    }
    
    /* Aktif/Çevrimdışı Durum Göstergesi */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.2);
        color: #34d399;
        padding: 6px 14px;
        border-radius: 99px;
        font-size: 12px;
        font-weight: 600;
        margin-bottom: 20px;
    }
    
    /* Yanıp Sönen Yeşil Nokta */
    .status-dot {
        width: 8px;
        height: 8px;
        background-color: #10b981;
        border-radius: 50%;
        display: inline-block;
        box-shadow: 0 0 10px #10b981;
        animation: pulse-green 2s infinite;
    }
    
    @keyframes pulse-green {
        0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
        70% { transform: scale(1); box-shadow: 0 0 0 6px rgba(16, 185, 129, 0); }
        100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
    }
</style>
""", unsafe_allow_html=True)

# 2. SDK ve Manager İlklendirme (Session State korumalı Cache)
@st.cache_resource
def get_foundry_manager():
    config = Configuration(app_name="LocalRAGAssistant")
    FoundryLocalManager.initialize(config)
    return FoundryLocalManager.instance

try:
    mgr = get_foundry_manager()
except Exception:
    mgr = FoundryLocalManager.instance

# Sohbet Geçmişi Başlatma
if "messages" not in st.session_state:
    st.session_state.messages = []

# Sidebar: Sistem Bilgisi ve Makaleler
with st.sidebar:
    st.markdown("### ⚡ Athena-RAG")
    
    # Canlı Güvenli Çevrimdışı Gösterge Badge
    st.markdown("""
    <div class="status-badge">
        <span class="status-dot"></span>
        Çevrimdışı ve Güvenli (Offline Mode)
    </div>
    """, unsafe_allow_html=True)
    
    st.write("---")
    
    # Teknik Sistem Durumu Grid
    st.markdown("#### ⚙️ Yerel Donanım Durumu")
    st.markdown("""
    <div class="glass-card" style="font-size: 12px; line-height: 1.6;">
        <strong>Dil Modeli:</strong> Phi-3.5-mini (3.8B Chat)<br>
        <strong>Önbellek:</strong> Sıcak (RAM'e Kilitli)<br>
        <strong>Vektör Tabanı:</strong> SQLite (250 Makale)<br>
        <strong>Eşik Değeri:</strong> 0.45 (Halüsinasyon Korumalı)<br>
        <strong>Budama Filtresi:</strong> En yakın skora göre %90
    </div>
    """, unsafe_allow_html=True)
    
    st.write("---")
    
    # SQLite Bilgi Tabanı Belgeleri
    st.markdown("#### 📂 İndekslenen ArXiv Örnekleri")
    
    docs = [
        ("Calculation of diphoton production...", "C. Balázs et al. (hep-ph)"),
        ("Sparsity-certifying graph decompositions", "I. Streinu et al. (math.CO)"),
        ("The evolution of the Earth-Moon system", "Hongjun Pan (physics.gen-ph)"),
        ("Determinant of Stirling cycle numbers", "David Callan (math.CO)"),
        ("Polymer Quantum Mechanics", "A. Corichi et al. (gr-qc)")
    ]
    
    for title, info in docs:
        st.markdown(f"""
        <div class="glass-card">
            <span style="font-size: 12px; font-weight: 600; display: block; color: #e2e8f0;">📄 {title}</span>
            <span style="font-size: 10px; color: #94a3b8; display: block; margin-top: 4px;">{info}</span>
        </div>
        """, unsafe_allow_html=True)

# Ana Panel Başlığı (Neon Tasarım)
st.markdown('<div class="gradient-title">⚡ Athena-RAG Akademik Asistanı</div>', unsafe_allow_html=True)
st.markdown("<p style='font-size: 15px; color: #94a3b8; margin-bottom: 25px;'>Yerel donanımınızda çalışan, internet bağlantısı gerektirmeyen anlamsal akademik arama ve güvenli soru-cevap platformu.</p>", unsafe_allow_html=True)

# Sohbet Geçmişini Görüntüleme
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if "source" in msg and msg["source"]:
            st.markdown(f'<div class="citation-badge">📌 {msg["source"]}</div>', unsafe_allow_html=True)

# Kullanıcıdan Soru Alma ve RAG Süreci
if user_question := st.chat_input("Akademik makaleler hakkında bir soru sorun (Örn: What algorithm is used for sparsity-certifying graph decompositions?)..."):
    # Kullanıcı mesajını çizdir ve kaydet
    with st.chat_message("user"):
        st.write(user_question)
    st.session_state.messages.append({"role": "user", "content": user_question})
    
    # Asistan Yanıtı
    with st.chat_message("assistant"):
        with st.spinner("Yerel RAG veri tabanı aranıyor ve cevap sentezleniyor..."):
            # 1. Adım: Benzerlik araması ile metaveri dosyasını bul
            top_chunks = get_top_chunks(mgr, user_question, top_k=1)
            source_file = "Genel Veri Tabanı"
            if top_chunks:
                source_file = f"{top_chunks[0]['source']} (Parça {top_chunks[0]['chunk_id']})"
                
            # 2. Adım: RAG Çıkarımı (Modeli sıcak bellekte tutuyoruz)
            answer = answer_query(mgr, user_question, unload_model=False)
            
            # Ekran Çıktıları
            st.write(answer)
            st.markdown(f'<div class="citation-badge">📌 Kaynak: {source_file}</div>', unsafe_allow_html=True)
            
            # Sohbet geçmişine kaydet
            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "source": f"Kaynak: {source_file}"
            })
