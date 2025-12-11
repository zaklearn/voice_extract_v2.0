import json
import re
from datetime import datetime
from typing import Dict, Any, Optional, List
import base64
from io import BytesIO
from PIL import Image
import fitz  # PyMuPDF

# APIs
try:
    from anthropic import Anthropic
except ImportError:
    Anthropic = None


# ============= CODES COMPTABLES MAROCAINS =============
CODE_TVA_MAPPING = {
    0: "148",    # Exonéré
    7: "145",    # TVA 7%
    10: "146",   # TVA 10%
    14: "143",   # TVA 14%
    20: "141"    # TVA 20% (standard)
}

MODE_REGLEMENT_MAPPING = {
    "espèces": "CAISSE",
    "espece": "CAISSE",
    "cash": "CAISSE",
    "chèque": "BANQUE",
    "cheque": "BANQUE",
    "virement": "BANQUE",
    "traite": "EFFETS",
    "effet": "EFFETS",
    "carte": "BANQUE",
    "carte bancaire": "BANQUE"
}


# ============= PREPROCESSING =============
def preprocess_image(image: Image.Image) -> Image.Image:
    """Optimiser l'image pour OCR"""
    # Redimensionner si trop grande
    max_width = 2000
    if image.width > max_width:
        ratio = max_width / image.width
        new_size = (max_width, int(image.height * ratio))
        image = image.resize(new_size, Image.Resampling.LANCZOS)
    
    # Convertir en RGB si nécessaire
    if image.mode != 'RGB':
        image = image.convert('RGB')
    
    return image


def pdf_to_images(pdf_bytes: bytes) -> List[Image.Image]:
    """Convertir PDF en images"""
    images = []
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom pour meilleure qualité
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(img)
    
    doc.close()
    return images


def image_to_base64(image: Image.Image) -> str:
    """Convertir image en base64"""
    buffered = BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode()


# ============= PROMPTS IA =============
def get_extraction_prompt() -> str:
    """Prompt système pour extraction comptable"""
    return """Tu es un expert-comptable marocain spécialisé dans l'analyse de factures.

MISSION: Extraire TOUTES les informations de cette facture avec précision maximale.

STRUCTURE JSON À RETOURNER (strictement respecter):
{
  "type_facture": "ACHAT ou VENTE",
  "numero_facture": "string",
  "date": "YYYY-MM-DD",
  "date_echeance": "YYYY-MM-DD ou null",
  "fournisseur": {
    "nom": "string",
    "ice": "15 chiffres ou null",
    "if": "8 chiffres ou null",
    "adresse": "string ou null"
  },
  "client": {
    "nom": "string ou null",
    "ice": "string ou null"
  },
  "lignes": [
    {
      "designation": "string",
      "quantite": float,
      "prix_unitaire_ht": float,
      "montant_ht": float,
      "taux_tva": float (0, 7, 10, 14 ou 20),
      "montant_tva": float,
      "montant_ttc": float
    }
  ],
  "totaux": {
    "total_ht": float,
    "total_tva": float,
    "total_ttc": float
  },
  "reglement": {
    "mode": "string (espèces, chèque, virement, etc.)",
    "conditions": "string ou null"
  },
  "devise": "MAD ou autre",
  "taux_change": float ou null
}

RÈGLES CRITIQUES:
1. TYPE_FACTURE: "ACHAT" si document reçu d'un fournisseur, "VENTE" si émis pour client
2. Si information manquante → mettre null (pas de string vide)
3. Tous les montants en float (pas de virgules dans nombres)
4. Dates au format ISO YYYY-MM-DD
5. Taux TVA: chercher 7%, 10%, 14%, 20% - si exonéré mettre 0
6. ICE = 15 chiffres, IF = 8 chiffres (valider format)
7. Si multiple TVA → créer lignes séparées
8. Vérifier cohérence: sum(lignes.montant_ht) = totaux.total_ht

IMPORTANT: Retourner UNIQUEMENT le JSON, aucun texte avant/après.
"""


# ============= EXTRACTION CLAUDE =============
def extract_with_claude(image_base64: str, api_key: str) -> Optional[Dict]:
    """Extraction via Claude Sonnet 4"""
    if not Anthropic:
        raise ImportError("anthropic package non installé: pip install anthropic")
    
    client = Anthropic(api_key=api_key)
    
    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4000,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_base64
                            }
                        },
                        {
                            "type": "text",
                            "text": get_extraction_prompt()
                        }
                    ]
                }
            ]
        )
        
        # Parser la réponse
        response_text = message.content[0].text.strip()
        
        # Nettoyer les éventuels markdown
        response_text = response_text.replace("```json", "").replace("```", "").strip()
        
        data = json.loads(response_text)
        return data
        
    except Exception as e:
        print(f"Erreur Claude: {str(e)}")
        return None


# ============= VALIDATION =============
def validate_ice(ice: Optional[str]) -> Optional[str]:
    """Valider format ICE (15 chiffres)"""
    if not ice:
        return None
    ice = re.sub(r'\D', '', str(ice))  # Garder que chiffres
    return ice if len(ice) == 15 else None


def validate_if(if_number: Optional[str]) -> Optional[str]:
    """Valider format IF (8 chiffres)"""
    if not if_number:
        return None
    if_number = re.sub(r'\D', '', str(if_number))
    return if_number if len(if_number) == 8 else None


def validate_date(date_str: Optional[str]) -> Optional[str]:
    """Valider et normaliser date"""
    if not date_str:
        return None
    
    # Formats possibles
    formats = ['%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d']
    
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime('%Y-%m-%d')
        except:
            continue
    
    return None


def validate_amounts(data: Dict) -> bool:
    """Valider cohérence des montants"""
    try:
        lignes = data.get('lignes', []) or []
        totaux = data.get('totaux', {}) or {}
        
        if not lignes or not totaux:
            return True  # Pas assez de données pour valider
        
        # Calculer somme lignes avec gestion None
        sum_ht = sum(float(l.get('montant_ht', 0) or 0) for l in lignes)
        sum_tva = sum(float(l.get('montant_tva', 0) or 0) for l in lignes)
        sum_ttc = sum(float(l.get('montant_ttc', 0) or 0) for l in lignes)
        
        # Totaux avec gestion None
        total_ht = float(totaux.get('total_ht', 0) or 0)
        total_tva = float(totaux.get('total_tva', 0) or 0)
        total_ttc = float(totaux.get('total_ttc', 0) or 0)
        
        # Vérifier avec tolérance 1 MAD
        tolerance = 1.0
        
        ht_ok = abs(sum_ht - total_ht) < tolerance
        tva_ok = abs(sum_tva - total_tva) < tolerance
        ttc_ok = abs(sum_ttc - total_ttc) < tolerance
        
        return ht_ok and tva_ok and ttc_ok
        
    except Exception as e:
        print(f"⚠️ Erreur validation montants: {str(e)}")
        return True  # Ne pas bloquer si erreur de validation


# ============= GÉNÉRATION ÉCRITURES COMPTABLES =============
def generate_accounting_entries(facture_data: Dict) -> List[Dict]:
    """
    Générer écritures comptables selon type facture (Achat/Vente)
    
    Returns:
        List d'écritures avec structure: {date, compte, libelle, debit, credit, piece}
    """
    entries = []
    
    type_facture = facture_data.get('type_facture', 'ACHAT')
    date = facture_data.get('date')
    numero = facture_data.get('numero_facture', '')
    tiers = facture_data.get('tiers', '')
    montant_ht = facture_data.get('montant_ht', 0)
    montant_tva = facture_data.get('montant_tva', 0)
    montant_ttc = facture_data.get('montant_ttc', 0)
    code_tva = facture_data.get('code_tva', '141')
    designation = facture_data.get('designation', '')
    
    if type_facture == 'ACHAT':
        # Écriture Achat
        # Débit: Compte d'achat (6xxx)
        entries.append({
            'date': date,
            'piece': numero,
            'compte': facture_data.get('compte_ht', '6111000'),
            'libelle': f"{designation[:50]} - {tiers}",
            'debit': montant_ht,
            'credit': 0,
            'type_ecriture': 'ACHAT_HT'
        })
        
        # Débit: TVA récupérable (34551xx)
        if montant_tva > 0:
            entries.append({
                'date': date,
                'piece': numero,
                'compte': f"3455{code_tva}",
                'libelle': f"TVA récupérable - {tiers}",
                'debit': montant_tva,
                'credit': 0,
                'type_ecriture': 'TVA_DEDUCTIBLE'
            })
        
        # Crédit: Fournisseur (4411xxx)
        entries.append({
            'date': date,
            'piece': numero,
            'compte': '4411000',
            'libelle': tiers,
            'debit': 0,
            'credit': montant_ttc,
            'type_ecriture': 'FOURNISSEUR'
        })
        
    else:  # VENTE
        # Débit: Client (3421xxx)
        entries.append({
            'date': date,
            'piece': numero,
            'compte': '3421000',
            'libelle': tiers,
            'debit': montant_ttc,
            'credit': 0,
            'type_ecriture': 'CLIENT'
        })
        
        # Crédit: Ventes (7xxx)
        entries.append({
            'date': date,
            'piece': numero,
            'compte': '7111000',
            'libelle': f"{designation[:50]} - {tiers}",
            'debit': 0,
            'credit': montant_ht,
            'type_ecriture': 'VENTE_HT'
        })
        
        # Crédit: TVA collectée (4455xxx)
        if montant_tva > 0:
            entries.append({
                'date': date,
                'piece': numero,
                'compte': f"4455{code_tva}",
                'libelle': f"TVA collectée - {tiers}",
                'debit': 0,
                'credit': montant_tva,
                'type_ecriture': 'TVA_COLLECTEE'
            })
    
    return entries


def calculate_tva_summary(factures: List[Dict]) -> Dict:
    """
    Calculer récapitulatif TVA pour préparation déclaration
    
    Returns:
        Dict avec TVA déductible, collectée, et à payer/récupérer
    """
    achats = [f for f in factures if f.get('type_facture') == 'ACHAT']
    ventes = [f for f in factures if f.get('type_facture') == 'VENTE']
    
    # TVA déductible (achats)
    tva_deductible = sum(f.get('montant_tva', 0) for f in achats)
    
    # TVA collectée (ventes)
    tva_collectee = sum(f.get('montant_tva', 0) for f in ventes)
    
    # TVA à payer ou crédit
    tva_nette = tva_collectee - tva_deductible
    
    # Répartition par taux
    taux_repartition = {}
    for facture in factures:
        taux = facture.get('taux_tva', 0)
        type_f = facture.get('type_facture', 'ACHAT')
        montant = facture.get('montant_tva', 0)
        
        if taux not in taux_repartition:
            taux_repartition[taux] = {'deductible': 0, 'collectee': 0}
        
        if type_f == 'ACHAT':
            taux_repartition[taux]['deductible'] += montant
        else:
            taux_repartition[taux]['collectee'] += montant
    
    return {
        'tva_deductible': tva_deductible,
        'tva_collectee': tva_collectee,
        'tva_a_payer': max(0, tva_nette),
        'credit_tva': abs(min(0, tva_nette)),
        'repartition_taux': taux_repartition,
        'nb_achats': len(achats),
        'nb_ventes': len(ventes)
    }


# ============= MAPPING VERS MODÈLE EXCEL =============
def map_to_excel_format(raw_data: Dict, config: Dict) -> Dict:
    """Transformer données IA vers format Excel comptable"""
    
    fournisseur = raw_data.get('fournisseur', {}) or {}
    totaux = raw_data.get('totaux', {}) or {}
    reglement = raw_data.get('reglement', {}) or {}
    
    # Type facture
    type_facture = raw_data.get('type_facture', 'ACHAT')
    
    # Récupérer taux TVA principal
    lignes = raw_data.get('lignes', []) or []
    taux_tva_principal = lignes[0].get('taux_tva', 20) if lignes else 20
    
    # Mode règlement avec gestion None
    mode_reg_raw = reglement.get('mode') or ''
    mode_reg = mode_reg_raw.lower() if mode_reg_raw else ''
    journal = MODE_REGLEMENT_MAPPING.get(mode_reg, 'ACH')
    
    # Code TVA
    code_tva = CODE_TVA_MAPPING.get(int(taux_tva_principal), '141')
    
    # Désignation (concaténer ou prendre première ligne)
    if len(lignes) == 1:
        designation = lignes[0].get('designation', '')
    else:
        designation = ' | '.join(l.get('designation', '')[:30] for l in lignes[:3])
    
    # Nom tiers selon type
    if type_facture == 'ACHAT':
        tiers = fournisseur.get('nom') or ''
    else:
        client = raw_data.get('client', {}) or {}
        tiers = client.get('nom') or ''
    
    mapped = {
        # Type
        'type_facture': type_facture,
        
        # Colonnes Excel
        'date': validate_date(raw_data.get('date')),
        'numero_facture': raw_data.get('numero_facture') or '',
        'tiers': tiers,
        'identifiant_fiscal': validate_if(fournisseur.get('if')),
        'ice': validate_ice(fournisseur.get('ice')),
        'designation': designation[:100] if designation else '',
        'montant_ttc': float(totaux.get('total_ttc', 0) or 0),
        'montant_ht': float(totaux.get('total_ht', 0) or 0),
        'montant_tva': float(totaux.get('total_tva', 0) or 0),
        'mode_reglement': reglement.get('mode') or '',
        'date_reglement': validate_date(raw_data.get('date_echeance')),
        'compte_ht': '6111000' if type_facture == 'ACHAT' else '7111000',
        'compte_tva': f"3455{code_tva}" if type_facture == 'ACHAT' else f"4455{code_tva}",
        'taux_tva': float(taux_tva_principal),
        'journal_tresorerie': journal,
        'compte_debiteur': '4411000' if type_facture == 'ACHAT' else '3421000',
        'taux_change': float(raw_data.get('taux_change', 1.0) or 1.0),
        'code_tva': code_tva,
        
        # Métadonnées
        'confidence': 0.85,
        'raw_data': raw_data
    }
    
    # Générer écritures comptables
    mapped['ecritures_comptables'] = generate_accounting_entries(mapped)
    
    return mapped


# ============= FONCTION PRINCIPALE =============
def extract_invoice_data(
    file_bytes: bytes,
    filename: str,
    config: Dict
) -> Optional[Dict]:
    """
    Extraire données d'une facture avec Claude Sonnet 4
    
    Args:
        file_bytes: Contenu du fichier
        filename: Nom du fichier
        config: Configuration (api_key)
    
    Returns:
        Dict avec données extraites et mappées
    """
    
    api_key = config.get('api_key')
    
    if not api_key:
        raise ValueError("Clé API Claude manquante")
    
    try:
        # Étape 1: Convertir en image(s)
        if filename.lower().endswith('.pdf'):
            images = pdf_to_images(file_bytes)
            if not images:
                raise ValueError("PDF vide ou corrompu")
            # Prendre première page
            image = images[0]
        else:
            image = Image.open(BytesIO(file_bytes))
        
        # Étape 2: Preprocessing
        image = preprocess_image(image)
        image_base64 = image_to_base64(image)
        
        # Étape 3: Extraction Claude
        raw_data = extract_with_claude(image_base64, api_key)
        
        if not raw_data:
            raise ValueError("Échec extraction IA")
        
        # Étape 4: Validation
        if not validate_amounts(raw_data):
            print(f"⚠️ Warning: Incohérence montants détectée pour {filename}")
        
        # Étape 5: Mapping vers format Excel
        excel_data = map_to_excel_format(raw_data, config)
        excel_data['source_file'] = filename
        
        return excel_data
        
    except Exception as e:
        print(f"❌ Erreur extraction {filename}: {str(e)}")
        raise


# ============= UTILITAIRES =============
def get_code_tva(taux: float) -> str:
    """Obtenir code TVA marocain"""
    return CODE_TVA_MAPPING.get(int(taux), '141')


def parse_amount(amount_str: str) -> float:
    """Parser montant avec gestion formats variés"""
    if not amount_str:
        return 0.0
    
    # Enlever espaces et symboles
    cleaned = re.sub(r'[^\d,.-]', '', str(amount_str))
    # Remplacer virgule par point
    cleaned = cleaned.replace(',', '.')
    
    try:
        return float(cleaned)
    except:
        return 0.0
