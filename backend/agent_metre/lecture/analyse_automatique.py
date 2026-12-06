"""Analyse locale de dossier BET: collecte de preuves, pas certification de métré.

Aucun plan d'essai ni dimension fictive n'est préchargé.
"""
from __future__ import annotations
import csv
import io
import os
import re
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path
from collections import Counter, defaultdict
import pymupdf as fitz
import numpy as np
import cv2
from agent_metre.app_paths import app_dir
from agent_metre.lecture.tableaux_scannes import extract_scanned_tables
from agent_metre.calcul.recap_gros_oeuvre import make_recap, resume_chiffrage
from agent_metre.audit.diagnostic_bet import resume_analyse
from agent_metre.lecture.quantites_bet import explicit_quantity_lines, explicit_semelle_positions
from agent_metre.lecture.moteur_bet_general import analyser_vectoriel, analyser_texte_ocr, rapprocher_semelles, nomenclature_semelles, reperes_plan_fondations, corriger_mot_ocr
from agent_metre.audit.couverture_bet import couverture_postes
from agent_metre.audit.audit_bet_local import audit_dossier
from types import SimpleNamespace
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

LABEL = re.compile(r'(?<![A-Z0-9])(?:SE|S)\s*[-.]?\s*(\d{1,2})(?![A-Z0-9])', re.I)
# Intentionally accept only explicit metre-scale rows; no cm guessing.
DIMS = re.compile(r'(?<![A-Z0-9])(?P<rep>SE?\s*\d{1,2})\s*[:;|\-]?\s+(?P<a>\d{1,2}[.,]\d{1,3})\s+(?P<b>\d{1,2}[.,]\d{1,3})\s+(?P<h>0[.,]\d{1,3})\b', re.I)
IMAGES = {'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}
# Rendu des pages PDF scannées avant OCR. Premier passage à OCR_ZOOM (la version web fixe 2,
# meilleur score du banc d'essai) ; puis relecture adaptative si les caractères sont trop petits
# (voir read_page). Tesseract lit bien vers 16 px de hauteur de mot.
OCR_ZOOM = 3
HAUTEUR_MIN_PX = 11
HAUTEUR_CIBLE_PX = 17
ZOOM_MAX = 8
PIXELS_MAX = 45_000_000


def normalize(rep):
    return re.sub(r'\s+', '', rep.upper()).replace('-', '').replace('.', '')


def find_ocr():
    # Fonctionne aussi après compilation Windows avec Tesseract embarqué.
    candidates = [
        os.environ.get('TESSERACT_CMD'),          # Tesseract embarqué (Vercel : api/index.py)
        Path(sys.executable).resolve().parent / 'Tesseract-OCR' / 'tesseract.exe',
        app_dir() / 'Tesseract-OCR' / 'tesseract.exe',
        shutil.which('tesseract'),
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def _ocr_file(filepath, exe, word_boxes=None):
    command = [exe, str(filepath), 'stdout', '-l', 'fra+eng', '--psm', '11', 'tsv']
    proc = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    if proc.returncode and 'Error opening data file' in proc.stderr:
        command[4] = 'eng'
        proc = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip()[:250] or 'Tesseract a échoué')
    rows = csv.DictReader(io.StringIO(proc.stdout), delimiter='\t')
    byline = defaultdict(list)
    for row in rows:
        if row.get('level') != '5' or not row.get('text', '').strip():
            continue
        key = (row['block_num'], row['par_num'], row['line_num'])
        word = corriger_mot_ocr(row['text'].strip())
        byline[key].append((int(row['top']), int(row['left']), word))
        if word_boxes is not None:
            try:
                x0,y0=int(row['left']),int(row['top'])
                x1,y1=x0+int(row['width']),y0+int(row['height'])
                word_boxes.append({'text':word,'x':(x0+x1)/2,'y':(y0+y1)/2,
                                   'x0':x0,'y0':y0,'x1':x1,'y1':y1})
            except (ValueError,KeyError):pass
    lines = []
    for words in byline.values():
        lines.append((min(w[0] for w in words), min(w[1] for w in words), ' '.join(w[2] for w in sorted(words, key=lambda x:x[1]))))
    return '\n'.join(x[2] for x in sorted(lines))


def _ocr_page(page, zoom, exe):
    """OCR d'une page PDF rendue au zoom donné : (texte, boîtes des mots en pixels)."""
    boxes = []
    with tempfile.TemporaryDirectory() as work:
        img = Path(work) / 'page.png'
        page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False).save(str(img))
        text = _ocr_file(img, exe, boxes)
    return text, boxes


_MOT_NOMBRE = re.compile(r'[A-Za-z0-9#x×,./]{2,14}')


def _mesure_lecture(boxes):
    """(nombre de mots contenant un chiffre, hauteur médiane de ces mots en pixels).

    Cotes, repères et sections portent des chiffres : c'est l'information utile au métré.
    """
    hauteurs = sorted(b['y1'] - b['y0'] for b in boxes
                      if _MOT_NOMBRE.fullmatch(b['text']) and any(c.isdigit() for c in b['text']))
    return len(hauteurs), (hauteurs[len(hauteurs) // 2] if hauteurs else 0)


def _zoom_relecture(page, zoom, hauteur):
    """Zoom de relecture, borné par la mémoire et par la résolution réelle du scan."""
    facteur = HAUTEUR_CIBLE_PX / hauteur if hauteur >= 3 else 3.0
    cible = zoom * min(max(facteur, 1.5), 4.0)
    surface = page.rect.width * page.rect.height
    plafond = (PIXELS_MAX / surface) ** 0.5
    try:
        largeur_image = max((img[2] for img in page.get_images(full=True)), default=0)
    except Exception:
        largeur_image = 0
    if largeur_image:
        # Au-delà de 2x la résolution du scan, l'agrandissement n'apporte plus d'information.
        plafond = min(plafond, 2 * largeur_image / page.rect.width)
    return min(cible, plafond, ZOOM_MAX)


def read_page(path, page_number, exe, word_boxes=None):
    suffix = Path(path).suffix.lower()
    if suffix == '.pdf':
        with fitz.open(path) as pdf:
            page = pdf[page_number]
            text = page.get_text('text').strip()
            if len(text) >= 30:
                return text, 'VECTORIEL', ''
            if not exe:
                return '', 'SCAN', 'Tesseract non installé'
            zoom = OCR_ZOOM
            text, boxes = _ocr_page(page, zoom, exe)
            # Zoom adaptatif : la bonne résolution dépend de la taille des caractères, pas de la
            # page (un plan A0 réduit en A4 a des cotes de 2 à 5 pt). Si les caractères lus sont
            # trop petits pour Tesseract, ou si presque aucun nombre n'est lu, on relit la page au
            # zoom qui ramène les caractères vers HAUTEUR_CIBLE_PX et on garde la meilleure lecture.
            n_nombres, hauteur = _mesure_lecture(boxes)
            if hauteur < HAUTEUR_MIN_PX or n_nombres < 5:
                zoom2 = _zoom_relecture(page, zoom, hauteur)
                if zoom2 > zoom * 1.2:
                    text2, boxes2 = _ocr_page(page, zoom2, exe)
                    if _mesure_lecture(boxes2)[0] > n_nombres:
                        text, boxes, zoom = text2, boxes2, zoom2
            if word_boxes is not None:
                # Positions ramenées en points PDF, comme la lecture vectorielle :
                # les seuils de distance (repère <-> dimensions, doublons) sont en points.
                for box in boxes:
                    for k in ('x', 'y', 'x0', 'y0', 'x1', 'y1'):
                        box[k] /= zoom
                word_boxes.extend(boxes)
            return text, 'OCR', ''
    if suffix in IMAGES:
        return (_ocr_file(path, exe, word_boxes), 'OCR', '') if exe else ('', 'IMAGE', 'Tesseract non installé')
    return '', 'NON_PRIS_EN_CHARGE', 'Format non reconnu par ce module'


def classify(text):
    u = text.upper()
    if 'ARMATURES DES SEMELLES' in u or ('SEMELLE' in u and 'DIMENSIONS' in u):
        return 'NOMENCLATURE'
    if 'FONDATION' in u or 'SEMELLES' in u:
        return 'PLAN_FONDATIONS_CANDIDAT'
    if 'COFFRAGE' in u or 'PLANCHER' in u:
        return 'COFFRAGE_CANDIDAT'
    if 'POTEAU' in u or 'POUTRE' in u:
        return 'STRUCTURE_CANDIDAT'
    return 'NON_CLASSE'


def analyse(paths, progress=None, stop=None):
    """Collect ALL pages, keep evidence and uncertainty. No inferred semelle counts."""
    pages = []
    cellules = []
    quantites_explicites = []
    positions_explicites = []
    candidates = defaultdict(list)
    tableaux_generaux = []
    nomenclatures_generales = []
    reperes_graphiques = []
    indices_techniques = []
    exe = find_ocr()
    for p in paths:
        p = str(p)
        suffix = Path(p).suffix.lower()
        if suffix == '.pdf':
            with fitz.open(p) as d:
                count = len(d)
        elif suffix in IMAGES:
            count = 1
        else:
            pages.append({'fichier':Path(p).name,'page':0,'type':'NON_PRIS_EN_CHARGE','lecture':'','reperes':'','avertissement':'Format non pris en charge'})
            continue
        for i in range(count):
            if stop is not None and stop():
                raise RuntimeError('Analyse interrompue')
            if progress:
                progress(f'Analyse : {Path(p).name}, page {i+1}/{count}')
            try:
                ocr_word_boxes=[]
                txt, source, warn = read_page(p, i, exe, ocr_word_boxes)
                # Generic positional recognition on every native PDF page.
                # No dependence on a particular file or its page numbers.
                if suffix == '.pdf' and source == 'VECTORIEL':
                    with fitz.open(p) as native:
                        general = analyser_vectoriel(native[i], Path(p).name, i+1)
                else:
                    general = analyser_texte_ocr(txt, Path(p).name, i+1)
                    # Tesseract TSV already has word bounding boxes; use the same
                    # general geometric pairing for scanned PDF and raster images.
                    if ocr_word_boxes:
                        virtual_page=SimpleNamespace(rect=SimpleNamespace(
                            width=max((w['x1'] for w in ocr_word_boxes),default=2000)+5))
                        if general['type']=='NOMENCLATURE_SEMELLES':
                            general['semelles'].extend(nomenclature_semelles(
                                virtual_page,Path(p).name,i+1,ocr_word_boxes))
                            for row in general['semelles']:
                                row['lecture']='OCR_POSITIONNEL_INCERTAIN'
                        elif general['type']=='PLAN_FONDATIONS':
                            general['reperes'].extend(reperes_plan_fondations(
                                virtual_page,Path(p).name,i+1,ocr_word_boxes))
                category = general['type']
                # Generic inventory of readable sections and steel marks.
                # A notation is NOT a metre, bar length, net section nor billable quantity.
                for pattern, kind in ((r'(?<![0-9])\d{2,3}\s*[x×X]\s*\d{2,3}(?![0-9x×X])', 'SECTION_2D_BRUTE'),
                                      (r'(?<![A-Z0-9])\d{1,3}\s*T\s*(?:6|8|10|12|14|16|20|25|32)(?![0-9])', 'ARMATURE_BRUTE')):
                    vals=[]
                    for found in re.finditer(pattern,txt,re.I):
                        val=re.sub(r'\s+','',found.group(0)).upper()
                        if val not in vals: vals.append(val)
                    if vals:
                        indices_techniques.append({'fichier':Path(p).name,'page':i+1,'type_page':category,
                                                  'nature':kind,'notations':', '.join(vals[:80]),'nombre_notations':len(vals),
                                                  'avertissement':'Indices non métrés ; longueurs, occurrences et détails à établir.'})
                tableaux_generaux.extend(general['tableaux'])
                nomenclatures_generales.extend(general['semelles'])
                reperes_graphiques.extend(general['reperes'])
                quantites_explicites.extend(explicit_quantity_lines(txt, Path(p).name, i+1, source))
                positions_explicites.extend(explicit_semelle_positions(txt, Path(p).name, i+1, source))
                # Read tabulated scans cell-by-cell; never transfer a guessed count.
                if source == 'OCR' and category == 'NOMENCLATURE_SEMELLES' and suffix == '.pdf' and exe:
                    with fitz.open(p) as document:
                        page = document[i]
                        pix = page.get_pixmap(matrix=fitz.Matrix(3,3), alpha=False)
                        image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height,pix.width,pix.n)
                        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) if pix.n >= 3 else image.copy()
                    for cell in extract_scanned_tables(gray,exe):
                        cell['fichier'] = Path(p).name
                        cell['page'] = i+1
                        cellules.append(cell)
                        if cell['repere'] and cell['dims']:
                            candidates[cell['repere']].append({'dims':cell['dims'],'fichier':Path(p).name,'page':i+1,'extrait':'Cellules OCR: '+repr(cell['cellules'])})
                reps = Counter(normalize(m.group(0)) for m in LABEL.finditer(txt))
                # For nomenclatures, OCR occurrences are not structural objects.
                for line in txt.splitlines():
                    match = DIMS.search(line)
                    if match:
                        vals = tuple(float(match.group(k).replace(',', '.')) for k in ('a','b','h'))
                        if (0.05 <= vals[0] <= 20 and 0.05 <= vals[1] <= 20 and .05 <= vals[2] <= 5):
                            candidates[normalize(match.group('rep'))].append({'dims': vals,'fichier': Path(p).name,'page':i+1,'extrait':match.group(0)})
                pages.append({'fichier':Path(p).name,'page':i+1,'type':category,'lecture':source,
                              'reperes':', '.join(f'{rep} ({ct} {"OCR" if source == "OCR" else "texte"})' for rep, ct in sorted(reps.items())),
                              'avertissement':warn,'text_excerpt':txt[:1500]})
            except Exception as exc:
                pages.append({'fichier':Path(p).name,'page':i+1,'type':'ERREUR','lecture':'',
                              'reperes':'','avertissement':str(exc)[:300]})
    semelles = []
    # An explicit count in a row is different from OCR mentions of symbols.
    explicit_by_rep = defaultdict(list)
    for pos in positions_explicites:
        explicit_by_rep[pos['repere']].append(pos)
        candidates[pos['repere']].append({'dims':(pos['a'],pos['b'],pos['h']), 'fichier':pos['fichier'], 'page':pos['page'], 'extrait':pos['preuve']})
    for rep, matches in sorted(candidates.items()):
        unique = {r['dims'] for r in matches}
        if len(unique) == 1:
            dims = matches[0]['dims']
            status = 'DIMENSIONS CANDIDATES — À VÉRIFIER'
        else:
            dims = (None,None,None)
            status = 'CONFLIT DE DIMENSIONS'
        count = None
        volume = None
        pos_items = explicit_by_rep.get(rep, [])
        if pos_items:
            unique_positions = {(p['nombre'],p['a'],p['b'],p['h']) for p in pos_items}
            if len(unique_positions) == 1 and len(unique) == 1:
                count = pos_items[0]['nombre']
                volume = round(count * dims[0] * dims[1] * dims[2],4)
                status = 'VOLUME PROVISOIRE : NOMBRE EXPLICITE OCR — À VÉRIFIER'
            else:
                status = 'CONFLIT ENTRE LIGNES DE QUANTITÉS'
        semelles.append({'repere':rep, 'a':dims[0],'b':dims[1],'h':dims[2],
                         'nombre':count,'volume_total':volume,'statut':status,
                         'source':'; '.join(f"{r['fichier']} page {r['page']}" for r in matches),
                         'preuve':matches[0]['extrait']})
    # Link schedule dimensions with plan-label occurrences. A graphical count is
    # explicitly indicative, never a quantity validated for execution.
    general = rapprocher_semelles(nomenclatures_generales, reperes_graphiques)
    byrep = {r['repere']: i for i, r in enumerate(semelles)}
    for row in general:
        if row['repere'] not in byrep:
            byrep[row['repere']] = len(semelles)
            semelles.append(row)
        elif semelles[byrep[row['repere']]]['volume_total'] is None:
            # Preserve OCR evidence, use clearer vector dimensions where present.
            semelles[byrep[row['repere']]] = row
    return {'pages':pages,'semelles':semelles,'cellules':cellules,'fichiers':len(paths),
            'tableaux_generaux':tableaux_generaux,'nomenclatures_generales':nomenclatures_generales,
            'reperes_graphiques':reperes_graphiques,'semelles_general':general,
            'quantites_explicites':quantites_explicites,'positions_explicites':positions_explicites,
            'ocr_disponible':bool(exe),'indices_techniques':indices_techniques}


def export_excel(result, path, prix=None):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Synthèse'
    ws.append(['Agent IA – Métré du gros œuvre', 'Analyse automatique locale — NON CERTIFIÉE'])
    ws.append(['Documents',result['fichiers']])
    ws.append(['Pages analysées',len(result['pages'])])
    ws.append(['OCR disponible', 'Oui' if result['ocr_disponible'] else 'Non'])
    ws.append(['Note', 'Comptages graphiques et volumes candidats = estimations PARTIELLES NON CERTIFIÉES. Aucune quantité absente ne vaut zéro.'])
    info = resume_analyse(result, prix)
    ws.append(['Pages réellement lues', info['pages_lues']])
    ws.append(['Pages en erreur', info['pages_erreur']])
    ws.append(['Postes avec quantité disponible ou indicative', f"{info['quantites']} / {info['postes']}"])
    for note in info['notes']:
        ws.append(['Diagnostic',note])
    info_fin = resume_chiffrage(make_recap(result,prix))
    ws.append(['Postes avec quantité & P.U. renseigné', f"{info_fin['n_chiffres']} / {info_fin['n_postes']}"])
    ws.append(['Postes avec quantité mais P.U. manquant', info_fin['n_pu_manquants']])
    ws.append(['Sous-total PARTIEL enregistré à l’export (DH HT)',
               info_fin['sous_total'] if info_fin['sous_total'] is not None else 'NON CALCULABLE — prix ou quantités manquants'])
    last_dqe_row = 1 + len(make_recap(result, prix))
    ws.append(['Sous-total PARTIEL recalculable dans Excel (DH HT)',
               f"=IF(COUNT('Métré et DQE'!E2:E{last_dqe_row})=0,\"NON CALCULABLE\",SUM('Métré et DQE'!E2:E{last_dqe_row}))"])
    if info_fin.get('complet'):
        ws.append(['TOTAL GROS ŒUVRE (13 postes chiffrés, DH HT)', info_fin['total_si_complet']])
    else:
        ws.append(['TOTAL GÉNÉRAL DU PROJET', 'INDÉTERMINÉ — postes sans quantité ou sans P.U. : '
                   + ', '.join(info_fin['sans_quantite'] + info_fin['sans_pu'])])
    if info_fin['sans_pu']:
        ws.append(['Prix unitaires à compléter', ', '.join(info_fin['sans_pu'])])
    recap = wb.create_sheet('Métré et DQE', 1)
    recap.append(['Désignation gros œuvre', 'Unité', 'Quantité', 'P.U. (DH)', 'Montant (DH)', 'État / contrôle', 'Source'])
    lines_dqe = make_recap(result, prix)
    for row_idx, line in enumerate(lines_dqe, start=2):
        # Recalcul automatique dans Excel si l'entreprise modifie les P.U.
        # Aucun 0 n'est inventé pour les postes sans quantité.
        recap.append([line['designation'], line['unite'], line['quantite'], line['prix_unitaire'],
                      f'=IF(AND(ISNUMBER(C{row_idx}),ISNUMBER(D{row_idx})),C{row_idx}*D{row_idx},\"\")',
                      line['etat'], line['source']])
        recap.cell(row_idx,3).number_format = '#,##0.000'
        recap.cell(row_idx,4).number_format = '#,##0.00'
        recap.cell(row_idx,5).number_format = '#,##0.00'
    last_poste_row = len(lines_dqe)+1
    subtotal_formula = f'=IF(COUNT(E2:E{last_poste_row})=0,\"\",SUM(E2:E{last_poste_row}))'
    recap.append(['SOUS-TOTAL PARTIEL (postes chiffrés)', '', '', '', subtotal_formula,
                  'NE PAS CONFONDRE AVEC LE TOTAL DU PROJET'])
    recap.cell(last_poste_row+1,5).number_format = '#,##0.00'
    recap.append(['Information', 'Modifiez les P.U. en colonne D ; les montants se recalculent dans Excel. Les quantités non déterminées restent vides.'])
    recap.column_dimensions['A'].width = 34
    recap.column_dimensions['F'].width = 48
    recap.column_dimensions['G'].width = 42
    if result.get('metre_assiste'):
        from agent_metre.calcul.metre_assiste import calculer, normaliser, PARAMETRES
        calc = calculer(result['metre_assiste'])
        md = wb.create_sheet('Métré assisté – détail', 2)
        md.append(['Poste', 'Catégorie', 'Ligne saisie', 'Ouvrage / désignation', 'Formule', 'Quantité', 'Unité'])
        for r in calc['detail']:
            md.append([r['poste'], r['categorie'], r['ligne'] or 'ratio', r['designation'], r['formule'], r['quantite'], r['unite']])
            md.cell(md.max_row, 6).number_format = '#,##0.000'
        if calc['erreurs']:
            md.append([])
            md.append(['LIGNES IGNORÉES (incomplètes ou incohérentes)'])
            for cat, i, msg in calc['erreurs']:
                md.append(['', cat, i, '', msg])
        md.column_dimensions['A'].width = 30
        md.column_dimensions['B'].width = 24
        md.column_dimensions['D'].width = 34
        md.column_dimensions['E'].width = 70
        mp = wb.create_sheet('Métré assisté – paramètres', 3)
        mp.append(['Paramètre', 'Valeur saisie'])
        params = normaliser(result['metre_assiste'])['parametres']
        for key, label, _kind, _ex in PARAMETRES:
            mp.append([label, params.get(key, '')])
        mp.append(['Postes déclarés sans objet', ', '.join(normaliser(result['metre_assiste'])['sans_objet']) or '—'])
        mp.column_dimensions['A'].width = 62
        mp.column_dimensions['B'].width = 30
    couverture = wb.create_sheet('Couverture des postes')
    couverture.append(['Poste', 'Unité', 'Quantité calculable', 'Indice documentaire',
                       'Ce qui manque pour calculer', 'Pages sources', 'Précision'])
    infos = couverture_postes(result)
    for ligne in lines_dqe:
        name = ligne['designation']
        meta = infos[name]
        couverture.append([name, ligne['unite'], ligne['quantite'],
                           'Oui, à contrôler' if meta['presence_indices'] else 'Non détecté',
                           meta['manque'], meta['pages_sources'], ligne['etat']])
    couverture.column_dimensions['A'].width = 33
    couverture.column_dimensions['E'].width = 72
    couverture.column_dimensions['F'].width = 54
    # Audit automatique : un poste peut avoir des indices sans avoir de quantité.
    audit = audit_dossier(result, prix)
    aw = wb.create_sheet('Audit IA - Manquants')
    aw.append(['Poste', 'Unité', 'Statut', 'Quantité candidate', 'P.U. DH', 'Données lues',
               'Données manquantes', 'Actions à demander au BET', 'Pages sources'])
    for r in audit['lignes']:
        aw.append([r['poste'],r['unite'],r['statut'],r['quantite'],r['prix_unitaire'],
                   r['donnees_lues'],r['manque'],r['action'],r['sources']])
    for column, width in {'A':34,'C':38,'F':60,'G':78,'H':75,'I':60}.items():
        aw.column_dimensions[column].width=width
    cw = wb.create_sheet('Calculs intermediaires')
    cw.append(['Grandeur calculable', 'Valeur indicative', 'Unité', 'Avertissement', 'Base de calcul'])
    for r in audit['intermediaires']:
        cw.append([r['nom'],r['valeur'],r['unite'],r['statut'],r['base']])
    cw.append([])
    cw.append(['Diamètre HA mm', 'Poids linéique kg/m', 'Unité', 'Avertissement', 'Note'])
    for x in audit['acier_lineique']:
        cw.append([x['diametre_mm'],x['kg_par_m'],'kg/m',
                   'Poids linéique théorique ; PAS un poids total d’acier',
                   'Longueurs et décompte des barres manquants'])
    cw.column_dimensions['A'].width=52
    cw.column_dimensions['D'].width=62
    cw.column_dimensions['E'].width=73
    scan = wb.create_sheet('Diagnostic lecture')
    scan.append(['Document','Page','Statut','Mode de lecture','Avertissement','Extrait texte lu (max 1500 caractères)'])
    for item in result['pages']:
        scan.append([item.get('fichier'),item.get('page'),item.get('type'),
                     item.get('lecture'),item.get('avertissement'),item.get('text_excerpt','')])
    scan.column_dimensions['F'].width = 85
    doc = wb.create_sheet('Documents')
    doc.append(['Fichier','Page','Catégorie candidate','Lecture','Repères OCR (non comptables)','Avertissement'])
    for row in result['pages']:
        doc.append([row.get(k,'') for k in ('fichier','page','type','lecture','reperes','avertissement')])
    et = wb.create_sheet('Tableaux détectés')
    et.append(['Fichier','Page','Type','Nombre mots observés','Extrait titre'])
    for row in result.get('tableaux_generaux', []):
        et.append([row.get(k) for k in ('fichier','page','type','observations','texte')])
    inv = wb.create_sheet('Indices béton et aciers')
    inv.append(['Document','Page','Type de page','Type indice','Sections / notations lues','Nombre de notations DISTINCTES','Avertissement'])
    for row in result.get('indices_techniques',[]):
        inv.append([row.get(k) for k in ('fichier','page','type_page','nature','notations','nombre_notations','avertissement')])
    inv.column_dimensions['E'].width = 75
    cs = wb.create_sheet('Comptage indicatif semelles')
    cs.append(['Repère','A m','B m','H m','Occurrences des repères sur plan',
               'Volume indicatif m³ - NON VALIDÉ','Statut','Documents sources','Preuve cote',
               'Emprise indicative (m²) - NON VALIDÉE', 'Surface latérale théorique (m²) - PAS UN COFFRAGE FACTURABLE'])
    total_emprise = 0.0
    total_surface = 0.0
    for r in result.get('semelles_general', []):
        a,b,h,n = (r.get(k) for k in ('a','b','h','comptage_graphique'))
        emprise = round(a*b*n, 3) if all(v is not None for v in (a,b,n)) else None
        # Une surface latérale géométrique ne prouve PAS l'emploi d'un coffrage
        # (semelles coulées contre terre, interfaces, travaux non représentés).
        surface = round(2*(a+b)*h*n,3) if all(v is not None for v in (a,b,h,n)) else None
        cs.append([r.get(k) for k in ('repere','a','b','h','comptage_graphique',
                                    'volume_indicatif','statut','source','preuve')]+[emprise,surface])
        if emprise is not None: total_emprise += emprise
        if surface is not None: total_surface += surface
    sum_indic = sum(float(x['volume_indicatif']) for x in result.get('semelles_general', [])
                    if x.get('volume_indicatif') is not None)
    count_indic = sum(x.get('volume_indicatif') is not None for x in result.get('semelles_general', []))
    cs.append(['SOUS-TOTAL INDICATIF (NON FACTURABLE TEL QUEL)', '', '', '', '',
               round(sum_indic,4) if count_indic else None,
               'Ne couvre PAS toutes les fondations et autres ouvrages.', '', '',
               round(total_emprise,3) if total_emprise else None,
               round(total_surface,3) if total_surface else None])
    sm = wb.create_sheet('Semelles candidates')
    sm.append(['Repère','A m','B m','H m','Nombre validé','Volume total m³','Statut','Source','Preuve OCR'])
    for row in result['semelles']:
        sm.append([row.get(k) for k in ('repere','a','b','h','nombre','volume_total','statut','source','preuve')])
    eq = wb.create_sheet('Quantités lues')
    eq.append(['Poste','Quantité','Unité','Fichier','Page','Lecture','Texte source'])
    for row in result.get('quantites_explicites',[]):
        eq.append([row.get(k) for k in ('poste','quantite','unite','fichier','page','lecture','preuve')])
    ep = wb.create_sheet('Positions explicites')
    ep.append(['Repère','Nombre imprimé','A m','B m','H m','Volume m³ provisoire','Fichier','Page','Lecture','Preuve'])
    for row in result.get('positions_explicites',[]):
        ep.append([row.get(k) for k in ('repere','nombre','a','b','h','volume_total','fichier','page','lecture','preuve')])
    cr = wb.create_sheet('Cellules OCR à vérifier')
    cr.append(['Fichier','Page','Repère candidat','A brut','B brut','H brut','A m proposé','B m proposé','H m proposé','Observation'])
    for r in result.get('cellules', []):
        values = r.get('cellules',['','','',''])
        dims = r.get('dims') or (None,None,None)
        cr.append([r.get('fichier'),r.get('page'),r.get('repere'),values[1],values[2],values[3],*dims,'Extraction automatique non validée'])
    for sheet in wb:
        sheet.freeze_panes = 'A2'
        for cell in sheet[1]:
            cell.fill = PatternFill('solid', fgColor='153A50')
            cell.font = Font(color='FFFFFF',bold=True)
        for col in sheet.columns:
            key = col[0].column_letter
            target = min(60, max(15, max(len(str(c.value or '')) for c in list(col)[:200])+2))
            sheet.column_dimensions[key].width = target
    # Excel recalculera les formules si les prix sont modifiés dans le classeur.
    if hasattr(wb,'calculation'):
        wb.calculation.fullCalcOnLoad = True
        wb.calculation.forceFullCalc = True
    wb.save(path)
