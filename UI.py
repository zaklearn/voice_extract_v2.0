import streamlit as st
import pandas as pd
from datetime import datetime
import base64
from io import BytesIO
from PIL import Image
import os

from extract import extract_invoice_data
from generator import generate_excel, generate_pdf_report

# Configuration page
st.set_page_config(
    page_title="📊 Extracteur Factures Comptables",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personnalisé
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .stats-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .stats-value {
        font-size: 2rem;
        font-weight: bold;
    }
    .stats-label {
        font-size: 0.9rem;
        opacity: 0.9;
    }
    .success-box {
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        border-radius: 5px;
        padding: 1rem;
        color: #155724;
    }
    .warning-box {
        background-color: #fff3cd;
        border: 1px solid #ffeeba;
        border-radius: 5px;
        padding: 1rem;
        color: #856404;
    }
</style>
""", unsafe_allow_html=True)

# Initialisation session state
if 'factures' not in st.session_state:
    st.session_state.factures = []
    st.session_state.metadata = {
        'total_factures': 0,
        'montant_total_ht': 0.0,
        'montant_total_ttc': 0.0,
        'date_creation': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }

if 'processing' not in st.session_state:
    st.session_state.processing = False

def reset_session():
    """Réinitialiser la session complète"""
    st.session_state.factures = []
    st.session_state.metadata = {
        'total_factures': 0,
        'montant_total_ht': 0.0,
        'montant_total_ttc': 0.0,
        'date_creation': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    st.success("✅ Session réinitialisée avec succès!")

def delete_facture(index):
    """Supprimer une facture spécifique"""
    if 0 <= index < len(st.session_state.factures):
        deleted = st.session_state.factures.pop(index)
        st.session_state.metadata['total_factures'] -= 1
        st.session_state.metadata['montant_total_ht'] -= deleted.get('montant_ht', 0)
        st.session_state.metadata['montant_total_ttc'] -= deleted.get('montant_ttc', 0)
        st.rerun()

def update_metadata():
    """Mettre à jour les métadonnées de session"""
    st.session_state.metadata['total_factures'] = len(st.session_state.factures)
    st.session_state.metadata['montant_total_ht'] = sum(
        f.get('montant_ht', 0) for f in st.session_state.factures
    )
    st.session_state.metadata['montant_total_ttc'] = sum(
        f.get('montant_ttc', 0) for f in st.session_state.factures
    )

# Header
st.markdown('<div class="main-header">📊 Extracteur Intelligent de Factures</div>', unsafe_allow_html=True)
st.markdown("**Application d'extraction automatique avec IA pour comptabilité marocaine**")

# Sidebar - Configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # API Key Claude uniquement
    api_key = st.text_input(
        "🔑 Clé API Anthropic (Claude)",
        type="password",
        value=os.getenv("ANTHROPIC_API_KEY", ""),
        help="Entrez votre clé API Claude Sonnet 4"
    )
    
    st.divider()
    
    if st.button("🔄 Nouvelle Session", type="secondary", use_container_width=True):
        reset_session()

# Main content
tab1, tab2, tab3 = st.tabs(["📤 Import", "📋 Données", "📊 Statistiques"])

with tab1:
    st.subheader("📤 Importer des factures")
    
    if not api_key:
        st.warning("⚠️ Veuillez configurer votre clé API dans la barre latérale")
        st.stop()
    
    uploaded_files = st.file_uploader(
        "Choisissez des factures (PDF, PNG, JPG, WEBP)",
        type=['pdf', 'png', 'jpg', 'jpeg', 'webp'],
        accept_multiple_files=True,
        help="Vous pouvez uploader plusieurs fichiers en même temps"
    )
    
    col1, col2 = st.columns([3, 1])
    with col1:
        if uploaded_files and st.button("🚀 Extraire les données", type="primary", use_container_width=True):
            st.session_state.processing = True
    
    if st.session_state.processing and uploaded_files:
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        for idx, uploaded_file in enumerate(uploaded_files):
            try:
                status_text.text(f"🔄 Traitement de {uploaded_file.name}...")
                progress_bar.progress((idx) / len(uploaded_files))
                
                # Extraction
                file_bytes = uploaded_file.read()
                
                config = {
                    'api_key': api_key
                }
                
                extracted_data = extract_invoice_data(
                    file_bytes,
                    uploaded_file.name,
                    config
                )
                
                if extracted_data:
                    st.session_state.factures.append(extracted_data)
                    update_metadata()
                    st.success(f"✅ {uploaded_file.name} extrait avec succès!")
                else:
                    st.error(f"❌ Échec extraction de {uploaded_file.name}")
                    
            except Exception as e:
                st.error(f"❌ Erreur {uploaded_file.name}: {str(e)}")
        
        progress_bar.progress(1.0)
        status_text.text("✅ Traitement terminé!")
        st.session_state.processing = False
        st.rerun()

with tab2:
    st.subheader("📋 Données extraites")
    
    if not st.session_state.factures:
        st.info("ℹ️ Aucune facture dans la session. Importez des factures via l'onglet 'Import'.")
    else:
        # Séparer achats et ventes
        achats = [f for f in st.session_state.factures if f.get('type_facture') == 'ACHAT']
        ventes = [f for f in st.session_state.factures if f.get('type_facture') == 'VENTE']
        
        # Statistiques rapides
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("📥 Achats", len(achats))
        with col2:
            st.metric("📤 Ventes", len(ventes))
        with col3:
            tva_deductible = sum(f.get('montant_tva', 0) for f in achats)
            st.metric("TVA Déductible", f"{tva_deductible:,.2f} MAD")
        with col4:
            tva_collectee = sum(f.get('montant_tva', 0) for f in ventes)
            st.metric("TVA Collectée", f"{tva_collectee:,.2f} MAD")
        
        st.divider()
        
        # Onglets Achats/Ventes
        tab_achats, tab_ventes = st.tabs(["📥 Achats", "📤 Ventes"])
        
        with tab_achats:
            if achats:
                df_achats = pd.DataFrame(achats)
                display_cols = [
                    'date', 'numero_facture', 'tiers', 'ice', 'designation',
                    'montant_ttc', 'montant_ht', 'montant_tva', 'taux_tva'
                ]
                available_cols = [col for col in display_cols if col in df_achats.columns]
                df_display = df_achats[available_cols].copy()
                
                for col in ['montant_ttc', 'montant_ht', 'montant_tva']:
                    if col in df_display.columns:
                        df_display[col] = df_display[col].apply(lambda x: f"{x:,.2f}" if pd.notna(x) else "")
                
                st.dataframe(df_display, use_container_width=True, height=300)
            else:
                st.info("Aucune facture d'achat")
        
        with tab_ventes:
            if ventes:
                df_ventes = pd.DataFrame(ventes)
                display_cols = [
                    'date', 'numero_facture', 'tiers', 'ice', 'designation',
                    'montant_ttc', 'montant_ht', 'montant_tva', 'taux_tva'
                ]
                available_cols = [col for col in display_cols if col in df_ventes.columns]
                df_display = df_ventes[available_cols].copy()
                
                for col in ['montant_ttc', 'montant_ht', 'montant_tva']:
                    if col in df_display.columns:
                        df_display[col] = df_display[col].apply(lambda x: f"{x:,.2f}" if pd.notna(x) else "")
                
                st.dataframe(df_display, use_container_width=True, height=300)
            else:
                st.info("Aucune facture de vente")
        
        st.divider()
        
        # Actions
        st.subheader("Actions")
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            facture_to_delete = st.selectbox(
                "Supprimer facture",
                range(len(st.session_state.factures)),
                format_func=lambda x: f"#{x+1} - {st.session_state.factures[x].get('numero_facture', 'N/A')}"
            )
            if st.button("🗑️ Supprimer", type="secondary"):
                delete_facture(facture_to_delete)
        
        with col2:
            if st.button("📥 Export Excel", type="primary"):
                try:
                    excel_data = generate_excel(st.session_state.factures)
                    st.download_button(
                        label="⬇️ Télécharger Excel",
                        data=excel_data,
                        file_name=f"comptabilite_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )
                    st.success("✅ Fichier Excel généré!")
                except Exception as e:
                    st.error(f"❌ Erreur génération Excel: {str(e)}")
        
        with col3:
            if st.button("📄 Export PDF", type="primary"):
                try:
                    pdf_data = generate_pdf_report(
                        st.session_state.factures,
                        st.session_state.metadata
                    )
                    st.download_button(
                        label="⬇️ Télécharger PDF",
                        data=pdf_data,
                        file_name=f"rapport_factures_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                        mime="application/pdf"
                    )
                    st.success("✅ Rapport PDF généré!")
                except Exception as e:
                    st.error(f"❌ Erreur génération PDF: {str(e)}")

with tab3:
    st.subheader("📊 Statistiques détaillées")
    
    if not st.session_state.factures:
        st.info("ℹ️ Aucune donnée à afficher")
    else:
        df = pd.DataFrame(st.session_state.factures)
        
        # Cartes statistiques
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.markdown(f"""
            <div class="stats-card">
                <div class="stats-value">{len(st.session_state.factures)}</div>
                <div class="stats-label">Factures</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            total_ht = st.session_state.metadata['montant_total_ht']
            st.markdown(f"""
            <div class="stats-card">
                <div class="stats-value">{total_ht:,.0f}</div>
                <div class="stats-label">Total HT (MAD)</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            total_ttc = st.session_state.metadata['montant_total_ttc']
            st.markdown(f"""
            <div class="stats-card">
                <div class="stats-value">{total_ttc:,.0f}</div>
                <div class="stats-label">Total TTC (MAD)</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            avg_amount = total_ttc / len(st.session_state.factures) if st.session_state.factures else 0
            st.markdown(f"""
            <div class="stats-card">
                <div class="stats-value">{avg_amount:,.0f}</div>
                <div class="stats-label">Montant Moyen (MAD)</div>
            </div>
            """, unsafe_allow_html=True)
        
        st.divider()
        
        # Graphiques
        col1, col2 = st.columns(2)
        
        with col1:
            if 'tiers' in df.columns:
                st.subheader("📈 Répartition par Fournisseur")
                fournisseur_stats = df.groupby('tiers')['montant_ttc'].sum().sort_values(ascending=False)
                st.bar_chart(fournisseur_stats)
        
        with col2:
            if 'taux_tva' in df.columns:
                st.subheader("🔢 Répartition TVA")
                tva_stats = df.groupby('taux_tva')['montant_tva'].sum()
                st.bar_chart(tva_stats)

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: #666; font-size: 0.9rem;'>
    Développé par HBN Consulting | Extraction IA avec Claude Sonnet 4 & Gemini 2.5 Pro
</div>
""", unsafe_allow_html=True)
