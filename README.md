# 📊 Extracteur Intelligent de Factures

Application Streamlit d'extraction automatique de factures avec IA (Claude Sonnet 4 / Gemini 2.5 Pro) pour la comptabilité marocaine.

## ✨ Fonctionnalités

- ✅ **Extraction IA** : Lecture automatique des factures PDF/Images
- 📊 **Export Excel** : Génération fichier conforme aux normes comptables marocaines
- 📄 **Rapport PDF** : Statistiques détaillées de session
- 💾 **Session cumulative** : Accumulation des factures sans réinitialisation
- 🇲🇦 **Normes marocaines** : ICE, IF, codes TVA, comptes comptables

## 🚀 Installation Locale

### Prérequis
- Python 3.9+
- Clé API Claude (Anthropic) ou Gemini (Google)

### Installation
```bash
# Cloner le projet
git clone <votre-repo>
cd extracteur-factures

# Installer dépendances
pip install -r requirements.txt

# Configurer clé API
export ANTHROPIC_API_KEY="votre_clé_claude"
# OU
export GOOGLE_API_KEY="votre_clé_gemini"

# Lancer l'application
streamlit run UI.py
```

## ☁️ Déploiement Streamlit Cloud

### Étapes

1. **Push sur GitHub**
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git push origin main
   ```

2. **Streamlit Cloud**
   - Aller sur [share.streamlit.io](https://share.streamlit.io)
   - Cliquer "New app"
   - Sélectionner votre repo GitHub
   - Main file: `UI.py`
   - Advanced: Ajouter secrets

3. **Configuration Secrets** (dans Streamlit Cloud)
   ```toml
   # .streamlit/secrets.toml
   ANTHROPIC_API_KEY = "sk-ant-..."
   # OU
   GOOGLE_API_KEY = "AIza..."
   ```

4. **Deploy** 🚀

## 📁 Structure du Projet

```
├── UI.py                 # Interface Streamlit principale
├── extract.py           # Logique extraction IA
├── generator.py         # Génération Excel/PDF
├── requirements.txt     # Dépendances Python
└── README.md           # Documentation
```

## 🔧 Configuration

### API Supportées
- **Claude Sonnet 4** (recommandé) : Meilleure précision comptable
- **Gemini 2.5 Pro** : Alternative économique

### Paramètres Comptables
Configurables via sidebar :
- Compte HT par défaut : `6111000`
- Compte TVA par défaut : `3455000`
- Journal : `ACH`

### Codes TVA Marocains
| Taux | Code |
|------|------|
| 0%   | 148  |
| 7%   | 145  |
| 10%  | 146  |
| 14%  | 143  |
| 20%  | 141  |

## 📊 Format Excel Généré

**18 colonnes conformes :**
- Date, N° Facture, Tiers, IF, ICE
- Désignation
- Montants : TTC, HT, TVA
- Règlement : Mode, Date
- Comptabilité : Comptes HT/TVA/débiteur, Journal, Code TVA
- Taux Change

## 🎯 Utilisation

1. **Configurer API** (sidebar)
2. **Importer factures** (PDF/PNG/JPG)
3. **Extraire** → Traitement automatique
4. **Vérifier données** (onglet "Données")
5. **Exporter** Excel ou PDF

### Gestion Session
- ➕ **Ajouter facture** : N'initialise PAS la session
- 🗑️ **Supprimer** : Retirer une facture
- 🔄 **Nouvelle session** : Reset complet

## 🛠️ Développement

### Tests Locaux
```bash
# Lancer avec debug
streamlit run UI.py --logger.level=debug

# Tester extraction
python -c "from extract import extract_invoice_data; print('OK')"

# Tester génération
python -c "from generator import generate_excel; print('OK')"
```

### Ajouter Nouvelle API
Modifier `extract.py` :
```python
def extract_with_nouvelle_api(image_base64: str, api_key: str):
    # Votre implémentation
    pass
```

## 📝 Licences

- **Streamlit** : Apache 2.0
- **Claude API** : Anthropic
- **Gemini API** : Google

## 👨‍💻 Développeur

**HBN Consulting LTD**  
Expert en transformation digitale & EMIS  
Contact : zakaria@hbnconsulting.ma

---

**Version** : 1.0.0  
**Date** : Décembre 2024
