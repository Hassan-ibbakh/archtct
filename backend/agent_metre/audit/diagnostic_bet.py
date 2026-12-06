"""Diagnostiquer un import BET sans inventer de quantités d'ouvrage.

Les pages analysées sont distinguées des pages effectivement lisibles.
"""
from __future__ import annotations
from collections import Counter
from agent_metre.calcul.recap_gros_oeuvre import make_recap
from agent_metre.audit.couverture_bet import couverture_postes


def resume_analyse(result, prix=None):
    result = result or {}
    pages = result.get('pages', [])
    recap = make_recap(result, prix)
    kinds = Counter(str(p.get('lecture', '')) for p in pages)
    erreurs = [p for p in pages if p.get('type') == 'ERREUR']
    illisibles = [p for p in pages if p.get('type') == 'ERREUR' or p.get('lecture') in ('', 'SCAN', 'IMAGE', 'NON_PRIS_EN_CHARGE')]
    quantities = [p for p in recap if p['quantite'] is not None]
    scancells = result.get('cellules', [])
    tables = result.get('tableaux_generaux', [])
    inferred = [x for x in result.get('semelles_general',[]) if x.get('volume_indicatif') is not None]
    known_semelles = [s for s in result.get('semelles', []) if s.get('volume_total') is not None]
    rep_candidate = [s for s in result.get('semelles', []) if s.get('repere')]
    notes = []
    if not result.get('ocr_disponible', False):
        if any(p.get('lecture') in ('SCAN', 'IMAGE') for p in pages):
            notes.append('OCR indisponible : installer Tesseract OCR (fra/eng), puis relancer l’analyse.')
    if erreurs:
        notes.append(f'{len(erreurs)} page(s) en erreur : voir les détails du diagnostic.')
    if inferred:
        notes.append(f'{len(inferred)} type(s) de semelles chiffrés de manière INDICATIVE à partir des repères imprimés sur le plan. Ne constitue PAS un métré certifié.')
    if not quantities:
        notes.append("Aucune quantité de béton/acier fiable n’a été trouvée. La lecture OCR ne suffit pas à compter les ouvrages dessinés sur les plans.")
        if scancells:
            notes.append(f'{len(scancells)} ligne(s) de nomenclature repérée(s), mais dimensions et/ou nombre d’ouvrages incomplets.')
    elif len(quantities) < len(recap):
        notes.append(f'Seulement {len(quantities)} poste(s) sur {len(recap)} avec quantité disponible : ne pas assimiler le sous-total au total du projet.')
    if len(pages) and len(illisibles) == len(pages):
        notes.append('Aucune page lisible automatiquement : vérifier les scans et la configuration OCR.')
    return {
        'pages_total':len(pages),
        'pages_lues':len(pages)-len(illisibles),
        'pages_erreur':len(erreurs),
        'quantites':len(quantities),
        'postes':len(recap),
        'semelles_dim':len(rep_candidate),
        'semelles_volume':len(known_semelles),
        'cellules':len(scancells),
        'tableaux':len(tables),
        'semelles_indicatives':len(inferred),
        'lectures':dict(kinds),
        'notes':notes,
    }


def diagnostic_texte(result, prix=None):
    d=resume_analyse(result,prix)
    lines=[
        'AGENT IA — DIAGNOSTIC DE L’ANALYSE BET',
        f"Pages examinées : {d['pages_total']}",
        f"Pages lues : {d['pages_lues']}",
        f"Pages en erreur : {d['pages_erreur']}",
        f"Postes avec quantité disponible : {d['quantites']} / {d['postes']}",
        f"Semelles avec dimensions candidates : {d['semelles_dim']}",
        f"Lignes des tableaux OCR : {d['cellules']}",
        f"Tableaux vectoriels/textuels repérés : {d['tableaux']}",
        f"Types de semelles avec volume indicatif : {d['semelles_indicatives']}",
        '',
        'LIMITES / ACTIONS :',
        *(('- '+n) for n in d['notes']),
        '',
    ]
    lines.extend(['', 'POSTES SANS QUANTITÉ ET RAISONS :'])
    infos = couverture_postes(result)
    for poste in make_recap(result,prix):
        if poste['quantite'] is None:
            lines.append(f"- {poste['designation']} ({poste['unite']}) : {infos[poste['designation']]['manque']}")
            lines.append('  ' + infos[poste['designation']]['pages_sources'])
    lines.extend(['', 'DETAIL DES PAGES :'])
    for row in result.get('pages',[]):
        lines.append(f"- {row.get('fichier','?')} p.{row.get('page','?')} | {row.get('type','?')} | {row.get('lecture','?')} | {row.get('avertissement','')}")
    return '\n'.join(lines)
