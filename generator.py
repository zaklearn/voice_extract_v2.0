from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
from typing import List, Dict
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT


# ============= GÉNÉRATION EXCEL =============
def generate_excel(factures: List[Dict]) -> bytes:
    """
    Générer fichier Excel avec plan comptable (écritures doubles)
    """
    
    wb = Workbook()
    
    # Séparer achats et ventes
    achats = [f for f in factures if f.get('type_facture') == 'ACHAT']
    ventes = [f for f in factures if f.get('type_facture') == 'VENTE']
    
    # ============= FEUILLE 1: JOURNAL ACHATS =============
    if achats:
        ws_achats = wb.active
        ws_achats.title = "Journal Achats"
        create_journal_sheet(ws_achats, achats, "ACHAT")
    
    # ============= FEUILLE 2: JOURNAL VENTES =============
    if ventes:
        ws_ventes = wb.create_sheet("Journal Ventes")
        create_journal_sheet(ws_ventes, ventes, "VENTE")
    
    # ============= FEUILLE 3: ÉCRITURES COMPTABLES =============
    ws_ecritures = wb.create_sheet("Écritures Comptables")
    create_accounting_entries_sheet(ws_ecritures, factures)
    
    # ============= FEUILLE 4: DÉCLARATION TVA =============
    ws_tva = wb.create_sheet("Déclaration TVA")
    create_tva_declaration_sheet(ws_tva, factures)
    
    # Sauvegarder
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    return output.getvalue()


def create_journal_sheet(ws, factures: List[Dict], type_journal: str):
    """Créer feuille journal (achats ou ventes)"""
    
    # En-têtes
    headers = [
        'Date',
        'N° Pièce',
        'Tiers',
        'ICE',
        'Désignation',
        'HT',
        'TVA',
        'TTC',
        'Mode Règlement',
        'Échéance'
    ]
    
    # Styles header
    header_font = Font(name='Arial', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
    header_alignment = Alignment(horizontal='center', vertical='center')
    border_style = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # Écrire headers
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = border_style
    
    # Largeurs colonnes
    ws.column_dimensions['A'].width = 12
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 25
    ws.column_dimensions['D'].width = 16
    ws.column_dimensions['E'].width = 35
    ws.column_dimensions['F'].width = 12
    ws.column_dimensions['G'].width = 12
    ws.column_dimensions['H'].width = 12
    ws.column_dimensions['I'].width = 15
    ws.column_dimensions['J'].width = 12
    
    # Données
    for row_idx, facture in enumerate(factures, 2):
        ws.cell(row=row_idx, column=1).value = facture.get('date', '')
        ws.cell(row=row_idx, column=2).value = facture.get('numero_facture', '')
        ws.cell(row=row_idx, column=3).value = facture.get('tiers', '')
        ws.cell(row=row_idx, column=4).value = facture.get('ice', '')
        ws.cell(row=row_idx, column=5).value = facture.get('designation', '')
        
        ws.cell(row=row_idx, column=6).value = facture.get('montant_ht', 0)
        ws.cell(row=row_idx, column=6).number_format = '#,##0.00'
        
        ws.cell(row=row_idx, column=7).value = facture.get('montant_tva', 0)
        ws.cell(row=row_idx, column=7).number_format = '#,##0.00'
        
        ws.cell(row=row_idx, column=8).value = facture.get('montant_ttc', 0)
        ws.cell(row=row_idx, column=8).number_format = '#,##0.00'
        
        ws.cell(row=row_idx, column=9).value = facture.get('mode_reglement', '')
        ws.cell(row=row_idx, column=10).value = facture.get('date_reglement', '')
        
        # Bordures
        for col_idx in range(1, 11):
            ws.cell(row=row_idx, column=col_idx).border = border_style
    
    # Totaux
    total_row = len(factures) + 2
    ws.cell(row=total_row, column=5).value = "TOTAL"
    ws.cell(row=total_row, column=5).font = Font(bold=True)
    
    ws.cell(row=total_row, column=6).value = sum(f.get('montant_ht', 0) for f in factures)
    ws.cell(row=total_row, column=6).number_format = '#,##0.00'
    ws.cell(row=total_row, column=6).font = Font(bold=True)
    
    ws.cell(row=total_row, column=7).value = sum(f.get('montant_tva', 0) for f in factures)
    ws.cell(row=total_row, column=7).number_format = '#,##0.00'
    ws.cell(row=total_row, column=7).font = Font(bold=True)
    
    ws.cell(row=total_row, column=8).value = sum(f.get('montant_ttc', 0) for f in factures)
    ws.cell(row=total_row, column=8).number_format = '#,##0.00'
    ws.cell(row=total_row, column=8).font = Font(bold=True)
    
    ws.freeze_panes = 'A2'


def create_accounting_entries_sheet(ws, factures: List[Dict]):
    """Créer feuille écritures comptables (débit/crédit)"""
    
    # En-têtes
    headers = ['Date', 'N° Pièce', 'Compte', 'Libellé', 'Débit', 'Crédit']
    
    header_font = Font(name='Arial', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='366092', end_color='366092', fill_type='solid')
    border_style = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = border_style
    
    # Largeurs
    ws.column_dimensions['A'].width = 12
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 12
    ws.column_dimensions['D'].width = 40
    ws.column_dimensions['E'].width = 15
    ws.column_dimensions['F'].width = 15
    
    row_idx = 2
    total_debit = 0
    total_credit = 0
    
    # Parcourir toutes les factures et leurs écritures
    for facture in factures:
        ecritures = facture.get('ecritures_comptables', [])
        
        for ecriture in ecritures:
            ws.cell(row=row_idx, column=1).value = ecriture.get('date', '')
            ws.cell(row=row_idx, column=2).value = ecriture.get('piece', '')
            ws.cell(row=row_idx, column=3).value = ecriture.get('compte', '')
            ws.cell(row=row_idx, column=4).value = ecriture.get('libelle', '')
            
            debit = ecriture.get('debit', 0)
            credit = ecriture.get('credit', 0)
            
            ws.cell(row=row_idx, column=5).value = debit if debit > 0 else ''
            ws.cell(row=row_idx, column=5).number_format = '#,##0.00'
            
            ws.cell(row=row_idx, column=6).value = credit if credit > 0 else ''
            ws.cell(row=row_idx, column=6).number_format = '#,##0.00'
            
            total_debit += debit
            total_credit += credit
            
            for col in range(1, 7):
                ws.cell(row=row_idx, column=col).border = border_style
            
            row_idx += 1
        
        # Ligne vide entre factures
        row_idx += 1
    
    # Totaux
    ws.cell(row=row_idx, column=4).value = "TOTAL"
    ws.cell(row=row_idx, column=4).font = Font(bold=True)
    
    ws.cell(row=row_idx, column=5).value = total_debit
    ws.cell(row=row_idx, column=5).number_format = '#,##0.00'
    ws.cell(row=row_idx, column=5).font = Font(bold=True)
    
    ws.cell(row=row_idx, column=6).value = total_credit
    ws.cell(row=row_idx, column=6).number_format = '#,##0.00'
    ws.cell(row=row_idx, column=6).font = Font(bold=True)
    
    ws.freeze_panes = 'A2'


def create_tva_declaration_sheet(ws, factures: List[Dict]):
    """Créer feuille préparation déclaration TVA"""
    
    from extract import calculate_tva_summary
    
    tva_summary = calculate_tva_summary(factures)
    
    # Titre
    ws['A1'] = "PRÉPARATION DÉCLARATION TVA"
    ws['A1'].font = Font(size=14, bold=True)
    ws.merge_cells('A1:D1')
    
    # Période
    ws['A2'] = f"Période: {datetime.now().strftime('%B %Y')}"
    ws['A2'].font = Font(size=11)
    ws.merge_cells('A2:D2')
    
    # Section TVA Déductible
    row = 4
    ws[f'A{row}'] = "TVA DÉDUCTIBLE (Achats)"
    ws[f'A{row}'].font = Font(bold=True, size=12)
    ws.merge_cells(f'A{row}:D{row}')
    
    row += 1
    ws[f'A{row}'] = "Taux"
    ws[f'B{row}'] = "Base HT"
    ws[f'C{row}'] = "TVA"
    for col in ['A', 'B', 'C']:
        ws[f'{col}{row}'].font = Font(bold=True)
    
    row += 1
    for taux, data in tva_summary['repartition_taux'].items():
        if data['deductible'] > 0:
            achats_ht = [f.get('montant_ht', 0) for f in factures 
                        if f.get('type_facture') == 'ACHAT' and f.get('taux_tva') == taux]
            base_ht = sum(achats_ht)
            
            ws[f'A{row}'] = f"{taux}%"
            ws[f'B{row}'] = base_ht
            ws[f'B{row}'].number_format = '#,##0.00'
            ws[f'C{row}'] = data['deductible']
            ws[f'C{row}'].number_format = '#,##0.00'
            row += 1
    
    ws[f'A{row}'] = "TOTAL TVA DÉDUCTIBLE"
    ws[f'A{row}'].font = Font(bold=True)
    ws[f'C{row}'] = tva_summary['tva_deductible']
    ws[f'C{row}'].number_format = '#,##0.00'
    ws[f'C{row}'].font = Font(bold=True)
    
    # Section TVA Collectée
    row += 3
    ws[f'A{row}'] = "TVA COLLECTÉE (Ventes)"
    ws[f'A{row}'].font = Font(bold=True, size=12)
    ws.merge_cells(f'A{row}:D{row}')
    
    row += 1
    ws[f'A{row}'] = "Taux"
    ws[f'B{row}'] = "Base HT"
    ws[f'C{row}'] = "TVA"
    for col in ['A', 'B', 'C']:
        ws[f'{col}{row}'].font = Font(bold=True)
    
    row += 1
    for taux, data in tva_summary['repartition_taux'].items():
        if data['collectee'] > 0:
            ventes_ht = [f.get('montant_ht', 0) for f in factures 
                        if f.get('type_facture') == 'VENTE' and f.get('taux_tva') == taux]
            base_ht = sum(ventes_ht)
            
            ws[f'A{row}'] = f"{taux}%"
            ws[f'B{row}'] = base_ht
            ws[f'B{row}'].number_format = '#,##0.00'
            ws[f'C{row}'] = data['collectee']
            ws[f'C{row}'].number_format = '#,##0.00'
            row += 1
    
    ws[f'A{row}'] = "TOTAL TVA COLLECTÉE"
    ws[f'A{row}'].font = Font(bold=True)
    ws[f'C{row}'] = tva_summary['tva_collectee']
    ws[f'C{row}'].number_format = '#,##0.00'
    ws[f'C{row}'].font = Font(bold=True)
    
    # Calcul final
    row += 3
    ws[f'A{row}'] = "CALCUL TVA"
    ws[f'A{row}'].font = Font(bold=True, size=12)
    ws.merge_cells(f'A{row}:D{row}')
    
    row += 1
    ws[f'A{row}'] = "TVA Collectée"
    ws[f'C{row}'] = tva_summary['tva_collectee']
    ws[f'C{row}'].number_format = '#,##0.00'
    
    row += 1
    ws[f'A{row}'] = "TVA Déductible"
    ws[f'C{row}'] = tva_summary['tva_deductible']
    ws[f'C{row}'].number_format = '#,##0.00'
    
    row += 1
    if tva_summary['tva_a_payer'] > 0:
        ws[f'A{row}'] = "TVA À PAYER"
        ws[f'C{row}'] = tva_summary['tva_a_payer']
        ws[f'A{row}'].fill = PatternFill(start_color='FFC7CE', end_color='FFC7CE', fill_type='solid')
    else:
        ws[f'A{row}'] = "CRÉDIT TVA"
        ws[f'C{row}'] = tva_summary['credit_tva']
        ws[f'A{row}'].fill = PatternFill(start_color='C6EFCE', end_color='C6EFCE', fill_type='solid')
    
    ws[f'A{row}'].font = Font(bold=True, size=12)
    ws[f'C{row}'].number_format = '#,##0.00'
    ws[f'C{row}'].font = Font(bold=True, size=12)
    
    # Largeurs
    ws.column_dimensions['A'].width = 25
    ws.column_dimensions['B'].width = 15
    ws.column_dimensions['C'].width = 15
    ws.column_dimensions['D'].width = 15


# ============= GÉNÉRATION PDF =============
def generate_pdf_report(factures: List[Dict], metadata: Dict) -> bytes:
    """
    Générer rapport PDF avec statistiques et tableau
    
    Args:
        factures: Liste des factures
        metadata: Métadonnées de session
    
    Returns:
        bytes: Contenu du fichier PDF
    """
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    styles = getSampleStyleSheet()
    story = []
    
    # Style personnalisé titre
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor('#366092'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    # Style sous-titre
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        textColor=colors.HexColor('#666666'),
        spaceAfter=12
    )
    
    # Page 1: Page de garde
    story.append(Spacer(1, 3*cm))
    story.append(Paragraph("RAPPORT D'EXTRACTION", title_style))
    story.append(Paragraph("Factures Comptables", styles['Heading2']))
    story.append(Spacer(1, 2*cm))
    
    # Infos session
    session_data = [
        ['Date de génération:', datetime.now().strftime('%d/%m/%Y %H:%M:%S')],
        ['Nombre de factures:', str(metadata['total_factures'])],
        ['Période:', metadata.get('date_creation', 'N/A')]
    ]
    
    session_table = Table(session_data, colWidths=[6*cm, 8*cm])
    session_table.setStyle(TableStyle([
        ('FONT', (0, 0), (-1, -1), 'Helvetica', 11),
        ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 11),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.white, colors.lightgrey]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey)
    ]))
    
    story.append(session_table)
    story.append(Spacer(1, 2*cm))
    
    # Statistiques financières
    story.append(Paragraph("STATISTIQUES FINANCIÈRES", subtitle_style))
    
    stats_data = [
        ['Indicateur', 'Montant (MAD)'],
        ['Total HT', f"{metadata['montant_total_ht']:,.2f}"],
        ['Total TVA', f"{metadata['montant_total_ttc'] - metadata['montant_total_ht']:,.2f}"],
        ['Total TTC', f"{metadata['montant_total_ttc']:,.2f}"]
    ]
    
    stats_table = Table(stats_data, colWidths=[8*cm, 6*cm])
    stats_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#366092')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (1, 1), (1, -1), 'RIGHT'),
        ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 12),
        ('FONT', (0, 1), (-1, -1), 'Helvetica', 11),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ('GRID', (0, 0), (-1, -1), 1, colors.grey)
    ]))
    
    story.append(stats_table)
    story.append(PageBreak())
    
    # Page 2: Tableau des factures
    story.append(Paragraph("DÉTAIL DES FACTURES", subtitle_style))
    story.append(Spacer(1, 0.5*cm))
    
    # Préparer données tableau
    table_data = [
        ['N°', 'Date', 'Facture', 'Fournisseur', 'HT', 'TVA', 'TTC']
    ]
    
    for idx, facture in enumerate(factures, 1):
        table_data.append([
            str(idx),
            facture.get('date', '')[:10] if facture.get('date') else 'N/A',
            facture.get('numero_facture', 'N/A')[:15],
            facture.get('tiers', 'N/A')[:20],
            f"{facture.get('montant_ht', 0):,.2f}",
            f"{facture.get('montant_tva', 0):,.2f}",
            f"{facture.get('montant_ttc', 0):,.2f}"
        ])
    
    # Créer tableau
    col_widths = [1*cm, 2.5*cm, 3*cm, 4*cm, 2.5*cm, 2.5*cm, 2.5*cm]
    invoices_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    
    invoices_table.setStyle(TableStyle([
        # En-tête
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#366092')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        
        # Corps
        ('FONT', (0, 1), (-1, -1), 'Helvetica', 9),
        ('ALIGN', (0, 1), (0, -1), 'CENTER'),  # N°
        ('ALIGN', (1, 1), (3, -1), 'LEFT'),     # Date, Facture, Fournisseur
        ('ALIGN', (4, 1), (-1, -1), 'RIGHT'),   # Montants
        
        # Alternance couleurs
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        
        # Bordures
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')
    ]))
    
    story.append(invoices_table)
    
    # Footer
    story.append(Spacer(1, 2*cm))
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        alignment=TA_CENTER
    )
    story.append(Paragraph(
        "Rapport généré automatiquement par Extracteur IA - HBN Consulting",
        footer_style
    ))
    
    # Construire PDF
    doc.build(story)
    
    buffer.seek(0)
    return buffer.getvalue()


# ============= UTILITAIRES =============
def format_currency(amount: float, currency: str = 'MAD') -> str:
    """Formater montant en devise"""
    return f"{amount:,.2f} {currency}"


def calculate_totals(factures: List[Dict]) -> Dict:
    """Calculer totaux de session"""
    return {
        'total_ht': sum(f.get('montant_ht', 0) for f in factures),
        'total_tva': sum(f.get('montant_tva', 0) for f in factures),
        'total_ttc': sum(f.get('montant_ttc', 0) for f in factures),
        'count': len(factures)
    }
