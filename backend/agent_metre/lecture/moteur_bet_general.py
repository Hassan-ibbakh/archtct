"""Règles génériques de lecture de plans BET (PDF vectoriels, scan OCR candidat).

Aucun repère ni dimension d'un projet d'exemple n'est codé en dur.
Les comptages graphiques sont provisoires: une répétition de symbole n'est
pas une preuve technique que tous les ouvrages ont été identifiés.
"""
from __future__ import annotations
import re
from collections import defaultdict, Counter

REPERES = re.compile(r'^S(?:E)?\s*[-.]?\s*\d{1,3}$', re.I)
TRIPLE = re.compile(r'(?<!\d)(\d{1,4}(?:[.,]\d{1,3})?)\s*[x×X]\s*(\d{1,4}(?:[.,]\d{1,3})?)\s*[x×X]\s*(\d{1,3}(?:[.,]\d{1,3})?)(?:\s*/\s*(\d{1,3}(?:[.,]\d{1,3})?))?(?!\d)')
# Intentional: only centimetre triplets with plausible geometric limits.
TYPES = (
    ('NOMENCLATURE_SEMELLES', ('TABLEAU', 'SEMELLE')),
    ('TABLEAU_ACIERS', ('TABLEAU', 'ACIER')),
    ('PLAN_FONDATIONS', ('FONDATION',)),
    ('PLAN_COFFRAGE', ('COFFRAGE',)),
    ('PLAN_PLANCHER', ('PLH',)),
)


def type_page(text):
    t = ' '.join(text.upper().split())
    if ('SEMELLE' in t and any(s in t for s in ('TABLEAU', 'NOMENCLATURE', 'ARMATURE', 'DIMENSIONS'))) or ('SEMELLE' in t and 'AX B' in t):
        return 'NOMENCLATURE_SEMELLES'
    if 'TABLEAU' in t and ('ACIER' in t or 'ARMATURE' in t):
        return 'TABLEAU_ACIERS'
    if 'TABLEAU' in t and ('POTEAU' in t or 'POUTRE' in t or 'LONGRINE' in t):
        return 'AUTRE_NOMENCLATURE'
    if 'FONDATION' in t and 'TABLEAU' not in t:
        return 'PLAN_FONDATIONS'
    if 'COFFRAGE' in t and 'TABLEAU' not in t:
        return 'PLAN_COFFRAGE'
    if any(s in t for s in ('PLH', 'PL. H.', 'PLANCHER', 'ETAGE COURANT', 'MEZZANINE', 'PL. H')) and 'TABLEAU' not in t:
        return 'PLAN_PLANCHER'
    if 'FERraillage'.upper() in t or 'ARMATURE' in t:
        return 'DETAIL_FERRAILLAGE'
    return 'AUTRE_DOCUMENT'


def corriger_mot_ocr(text):
    """Corrige la confusion OCR « $ » au lieu de « S » en tête d'un repère ($82 -> S82, $E3 -> SE3).

    « $ » n'apparaît jamais dans un repère de plan BET : seul ce caractère est
    corrigé, et seulement s'il est suivi d'un numéro. Aucune autre lettre ou
    chiffre n'est deviné (« sa2 » reste illisible, jamais transformé en S82).
    """
    return re.sub(r'^\$(?=(?:[Ee]\s*)?[-.]?\s*\d)', 'S', text)


def canonical(rep):
    return re.sub(r'[^A-Z0-9]', '', rep.upper())


def _parse_triple(v):
    raw=v.groups()
    a,b,h,h2=map(lambda z: float(z.replace(',','.')) if z else None,raw)
    # Avoid silent unit guessing: accept exclusively coherent metre or cm triplets.
    if .3<=a<=20 and .3<=b<=20 and .08<=h<=3:
        unit='m'; scale=1
    elif 30<=a<=2500 and 30<=b<=2500 and 10<=h<=200:
        unit='cm'; scale=.01
    else:
        return None
    if h2 is not None and not (.08<=h2<=3 if unit=='m' else 10<=h2<=200):
        return None
    return {'a':round(a*scale,3), 'b':round(b*scale,3),
            'h':round(h*scale,3) if h2 is None else None,
            'h_haut':round(h*scale,3), 'h_bas':round(h2*scale,3) if h2 is not None else None,
            'unite_source':unit, 'dimensions_brutes':v.group(0)}


def _words(page):
    out=[]
    for x0,y0,x1,y1,word,*_ in page.get_text('words'):
        if word.strip():out.append({'text':word.strip(), 'x':(x0+x1)/2, 'y':(y0+y1)/2,
                                    'x0':x0, 'x1':x1, 'y0':y0, 'y1':y1})
    return out


def _merge_row_tokens(words, y, x_limit, tol=9):
    """Read fragments on the same visual table row, not entire page text order."""
    return sorted((w for w in words if abs(w['y'] - y) < tol and w['x'] < x_limit),key=lambda w:w['x'])


def nomenclature_semelles(page, fichier, page_num, all_words=None):
    """Find repères next to 3D cm cell, including one-cell 100x100x35.

    Table columns are geometrical neighbours, not based on fixed page X positions.
    """
    words=all_words if all_words is not None else _words(page)
    found=[]
    rep_candidates=[w for w in words if REPERES.fullmatch(w['text'])]
    triples=[]
    for w in words:
        val = TRIPLE.fullmatch(w['text'].strip('()[];'))
        if val:
            dims=_parse_triple(val)
            if dims: triples.append((w,dims))
    # Handle cells split across several PDF word spans as a fallback.
    if not triples:
        for w in words:
            row=_merge_row_tokens(words, w['y'],page.rect.width,tol=5)
            if len(row)>1:
                joined=' '.join(item['text'] for item in row)
                for mt in TRIPLE.finditer(joined):
                    dim = _parse_triple(mt)
                    if dim:
                        nearest=min(row,key=lambda t: abs(t['x']-w['x']))
                        triples.append((nearest,dim))
    for rep in rep_candidates:
        options=[]
        for dimword, dimension in triples:
            dx=dimword['x']-rep['x']
            dy=abs(dimword['y']-rep['y'])
            if 5 <= dx < 220 and dy < 11:
                options.append((dy*4+dx/7,dimword,dimension))
        if not options:
            continue
        options.sort(key=lambda x:x[0])
        _,dimword,dims=options[0]
        # A single schedule row may be repeated from PDF word extraction; dedup later.
        found.append({'repere':canonical(rep['text']),**dims,'fichier':fichier,'page':page_num,
                      'lecture':'TEXTE_VECTORIEL_POSITIONNEL','preuve':rep['text']+' — '+dims['dimensions_brutes'],
                      'statut':'DIMENSIONS EXTRAITES — VERIFICATION NECESSAIRE',
                      'x':round(rep['x'],1),'y':round(rep['y'],1)})
    # Duplicate rep same row from PDF layers? Keep one per rep+dimension.
    unique={}
    for row in found:
        unique[(row['repere'],row['dimensions_brutes'])]=row
    return list(unique.values())


def reperes_plan_fondations(page, fichier, page_num, all_words=None, lecture='VECTORIEL'):
    """Distinct printed labels on one foundation drawing, NEVER a certified count.

    `lecture` : 'VECTORIEL' (texte du PDF) ou 'OCR' (plan scanné, comptage à confirmer).
    """
    words=all_words if all_words is not None else _words(page)
    by_rep=defaultdict(list)
    for word in words:
        if not REPERES.fullmatch(word['text']):continue
        rep=canonical(word['text'])
        point=(round(word['x'],1),round(word['y'],1))
        if any(abs(point[0]-p[0])<4 and abs(point[1]-p[1])<4 for p in by_rep[rep]):continue
        by_rep[rep].append(point)
    return [{'repere':rep,'occurrences':len(points),'fichier':fichier,'page':page_num,
             'centres':points,'type':'REPERES_GRAPHIQUES_NON_VALIDES','lecture':lecture}
            for rep,points in sorted(by_rep.items())]


def analyser_vectoriel(page, fichier, num):
    text=page.get_text('text') or ''
    category=type_page(text)
    words=_words(page)
    semelles=nomenclature_semelles(page,fichier,num,words) if category=='NOMENCLATURE_SEMELLES' else []
    reperes=reperes_plan_fondations(page,fichier,num,words) if category=='PLAN_FONDATIONS' else []
    titres=[]
    if category in ('NOMENCLATURE_SEMELLES','TABLEAU_ACIERS','AUTRE_NOMENCLATURE'):
        titres.append({'fichier':fichier,'page':num,'type':category,'observations':len(words),'texte':text[:240]})
    return {'type':category,'semelles':semelles,'reperes':reperes,'tableaux':titres,'texte_natif':len(text.strip())>=25}


def analyser_texte_ocr(text, fichier, num):
    """Fallback for scanned pages: regex on explicit complete rows, no graphical count."""
    kind=type_page(text)
    rows=[]
    if kind=='NOMENCLATURE_SEMELLES':
        pat=re.compile(r'\b(S(?:E)?\s*\d{1,3})\s*[:;|\-]?\s*'+TRIPLE.pattern, re.I)
        for line in text.splitlines():
            for m in pat.finditer(line):
                d=TRIPLE.search(m.group(0))
                dims=_parse_triple(d) if d else None
                if dims:
                    rows.append({'repere':canonical(m.group(1)),**dims,'fichier':fichier,'page':num,
                                 'lecture':'OCR_LIGNE_CANDIDATE','preuve':m.group(0),
                                 'statut':'OCR NON VALIDE','x':None,'y':None})
    titres=([{'fichier':fichier,'page':num,'type':kind,'observations':len(text.split()),'texte':text[:240]}]
            if kind in ('NOMENCLATURE_SEMELLES','TABLEAU_ACIERS','AUTRE_NOMENCLATURE') else [])
    return {'type':kind,'semelles':rows,'reperes':[],'tableaux':titres,'texte_natif':False}


def rapprocher_semelles(nomenclatures, positions):
    """One source type per repère. Multiple foundation pages: no automatic summation."""
    by_rep=defaultdict(list)
    for item in nomenclatures:by_rep[item['repere']].append(item)
    by_page=defaultdict(list)
    for item in positions:by_page[(item['fichier'],item['page'])].append(item)
    out=[]
    unique_plan=len(by_page)==1
    for rep, rows in sorted(by_rep.items()):
        unique={(r['a'],r['b'],r['h'],r.get('h_bas')) for r in rows}
        if len(unique)!=1:
            out.append({'repere':rep,'a':None,'b':None,'h':None,'nombre':None,'volume_total':None,
                        'statut':'CONFLIT DE DIMENSIONS NOMENCLATURE', 'source':'; '.join(f"{r['fichier']} p.{r['page']}" for r in rows),
                        'preuve':'; '.join(r['preuve'] for r in rows),'comptage_graphique':None})
            continue
        datum=rows[0]; hits=[p for p in positions if p['repere']==rep]
        occurrences=hits[0]['occurrences'] if unique_plan and len(hits)==1 else None
        # Comptage lu par OCR sur un plan scanné : proposé, jamais repris sans confirmation.
        comptage_ocr=occurrences is not None and hits[0].get('lecture')=='OCR'
        if not by_page:
            status='AUCUN REPERE LU SUR UN PLAN DE FONDATIONS : COMPTAGE IMPOSSIBLE'
        elif not unique_plan:
            status='PLUSIEURS PLANS FONDATIONS : COMPTAGE A CONTROLER'
        elif not hits:
            status='AUCUNE OCCURRENCE SUR PLAN FONDATION'
        elif datum['h'] is None:
            status='EPAISSEUR VARIABLE : VOLUME INDETERMINE'
        elif comptage_ocr:
            status='OCR INCERTAIN : NOMBRE A CONFIRMER'
        elif datum['lecture']!='TEXTE_VECTORIEL_POSITIONNEL':
            status='OCR INCERTAIN : COMPTAGE A VERIFIER'
        else:
            status='QUANTITE INDICATIVE, COMPTE DE REPERES NON CERTIFIE'
        # OCR errors can create plausible but incorrect bar/footing sizes.
        # We show the raw candidates, but do not bill volumes inferred solely
        # from scan OCR as if they were trustworthy.
        vol=round(occurrences*datum['a']*datum['b']*datum['h'],4) if (occurrences is not None and datum['h'] is not None and datum['lecture']=='TEXTE_VECTORIEL_POSITIONNEL' and not comptage_ocr) else None
        source='; '.join(sorted(set(f"{r['fichier']} p.{r['page']}" for r in rows+hits)))
        out.append({'repere':rep,'a':datum['a'],'b':datum['b'],'h':datum['h'],
                    'nombre':None,'volume_total':None,'comptage_graphique':occurrences,
                    'comptage_lecture':'OCR' if comptage_ocr else ('VECTORIEL' if occurrences is not None else None),
                    'volume_indicatif':vol,'statut':status,'source':source,'preuve':datum['preuve']})
    return out
