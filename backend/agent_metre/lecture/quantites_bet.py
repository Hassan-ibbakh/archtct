"""Extraction prudente de *quantités explicitement écrites* dans les documents BET.

Important : n'est PAS une reconstruction géométrique des plans. Les résultats OCR
sont des indices; une quantité partielle n'est jamais présentée comme totale.
"""
from __future__ import annotations
import math
import re
from collections import defaultdict

# Small, explicitly labelled quantity summary rows only. Never infer an amount
# from a plain section size, '25x50', or an occurrence of a semelle label.
NUMBER = r'(?P<num>\d{1,8}(?:[ \u00a0]\d{3})*(?:[.,]\d{1,3})?)'
CATEGORIES = (
    ('Béton semelles et radiers', r'(?:b[eé]ton\s+(?:de\s+)?(?:semelles?|fondations?|radiers?)|semelles?\s+(?:b[eé]ton|BA))', 'm³'),
    ('Béton longrines', r'(?:b[eé]ton\s+(?:de\s+)?longrines?)', 'm³'),
    ('Béton poteaux', r'(?:b[eé]ton\s+(?:de\s+)?poteaux)', 'm³'),
    ('Béton poutres', r'(?:b[eé]ton\s+(?:de\s+)?poutres?)', 'm³'),
    ('Béton dalles et planchers', r'(?:b[eé]ton\s+(?:de\s+)?(?:dalles?|planchers?))', 'm³'),
    ('Béton voiles', r'(?:b[eé]ton\s+(?:de\s+)?voiles?)', 'm³'),
    ('Béton escaliers', r'(?:b[eé]ton\s+(?:d[’\']?\s*)?escaliers?)', 'm³'),
    ('Béton de propreté', r'(?:b[eé]ton\s+de\s+propret[eé])', 'm³'),
    ('Fouilles et terrassement', r'(?:fouilles?|terrassement)', 'm³'),
    ('Coffrage gros œuvre', r'(?:coffrage\s+(?:gros\s+[œo]uvre|total)|surface\s+(?:de\s+)?coffrage)', 'm²'),
    ('Assainissement – canalisations', r'(?:r[eé]seaux?\s+(?:d[’\']?\s*)?assainissement|assainissement\s+(?:canalisations?|r[eé]seaux?))', 'ml'),
    ('Regards assainissement', r'(?:regards?\s+(?:de\s+)?(?:visite|assainissement))', 'u'),
    ('Acier HA', r'(?:acier\s+(?:HA|total)|poids\s+(?:total\s+)?(?:des\s+)?aciers?|armatures?\s+(?:total|HA))', 'kg'),
)
UNIT = {'m³': r'(?:m3|m\s*[³^]\s*3?|m[eè]tres?\s*cubes?)',
        'm²': r'(?:m2|m\s*[²^]\s*2?|m[eè]tres?\s*carr[eé]s?)',
        'kg': r'(?:kg|kilogrammes?)',
        'ml': r'(?:ml|m\.?\s*l\.?|m[eè]tres?\s+lin[eé]aires?)',
        'u': r'(?:u|unit[eé]s?|pcs?)'}

# explicit triplet: S3 4 x 1.40 x 1.40 x 0.35 ; 4 x S3 1.40 1.40 0.35
REP = r'(?P<rep>SE?\s*[-.]?\s*\d{1,2})'
DIM = r'(\d{1,2}[.,]\d{1,3})'
Q = r'(\d{1,3})'
PATTERN_COUNT_FIRST = re.compile(r'(?<!\w)' + Q + r'\s*(?:x|×|pcs?|unit[eé]s?)\s*' + REP + r'\s*[:;\-]?\s*' + DIM + r'\s*(?:x|×|\s)\s*' + DIM + r'\s*(?:x|×|\s)\s*' + DIM + r'(?!\w)', re.I)
PATTERN_REP_FIRST = re.compile(r'(?<!\w)' + REP + r'\s*[:;\-]?\s*' + Q + r'\s*(?:x|×|pcs?|unit[eé]s?)\s*' + DIM + r'\s*(?:x|×|\s)\s*' + DIM + r'\s*(?:x|×|\s)\s*' + DIM + r'(?!\w)', re.I)


def _parse_num(s):
    try:
        val = float(s.replace(' ', '').replace('\u00a0', '').replace(',', '.'))
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def explicit_quantity_lines(text, fichier, page, source):
    """Return a shortlist of printed BPU-like quantitative statements; no sums."""
    found = []
    for line in text.splitlines():
        line = re.sub(r'\s+', ' ', line).strip()
        if not 5 <= len(line) <= 170:
            continue
        for poste, label, unit in CATEGORIES:
            lbl = re.search(r'\b'+label+r'\b', line, flags=re.I)
            if not lbl:
                continue
            # Require a visible quantity UNIT next to a value, after the name.
            rest = line[lbl.end():]
            near = re.search(r'(?:\s*[:=;\-]\s*|\s+)' + NUMBER + r'\s*' + UNIT[unit] + r'\b', rest, re.I)
            if near:
                val = _parse_num(near.group('num'))
                if val is not None and 0 < val < 1e8:
                    found.append({'poste': poste, 'quantite': val, 'unite': unit,
                                  'fichier': fichier, 'page': page, 'lecture': source,
                                  'preuve': line[:170]})
            break
    return found


def explicit_semelle_positions(text, fichier, page, source):
    """Use a printed *count* only when explicitly coupled with a dimension triplet.

    This is a published schedule quantity, not an OCR count of graphical symbols.
    """
    out = []
    for line in text.splitlines():
        line = re.sub(r'\s+', ' ', line).strip()
        for pattern in (PATTERN_COUNT_FIRST, PATTERN_REP_FIRST):
            for m in pattern.finditer(line):
                # capture groups differ in position; use named repere
                g = m.groups()
                if pattern is PATTERN_COUNT_FIRST:
                    n = int(g[0]); a,b,h = map(_parse_num,g[2:5])
                else:
                    n = int(g[1]); a,b,h = map(_parse_num,g[2:5])
                rep = re.sub(r'[^A-Z0-9]','',m.group('rep').upper())
                if 1 <= n <= 500 and all(v is not None for v in (a,b,h)) and .3 <= a <= 20 and .3 <= b <= 20 and .08 <= h <= 3:
                    out.append({'repere':rep,'nombre':n, 'a':a,'b':b,'h':h,
                                'volume_total':round(n*a*b*h, 4),'fichier':fichier,
                                'page':page,'lecture':source,'preuve':m.group(0)})
    return out


def summarize_explicit_quantities(items):
    """Duplicates/conflicts across pages are NOT silently aggregated."""
    by_poste = defaultdict(list)
    for row in items: by_poste[row['poste']].append(row)
    out = {}
    for poste, lines in by_poste.items():
        # Consistent duplicate numbers could be repeated schedules, not additive.
        uniq = {r['quantite'] for r in lines}
        if len(uniq)==1:
            out[poste] = {'quantite': next(iter(uniq)), 'etat': 'Quantité lue dans le document — À VÉRIFIER',
                          'source': '; '.join(sorted(set(f"{r['fichier']} p.{r['page']}" for r in lines)))}
        else:
            out[poste] = {'quantite': None, 'etat': 'Plusieurs quantités différentes : total indéterminé',
                          'source': '; '.join(sorted(set(f"{r['fichier']} p.{r['page']}" for r in lines)))}
    return out
