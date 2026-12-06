"""Synthèse du gros œuvre : prix saisis par l'entreprise, quantités avec provenance.

Les sommes partielles ne sont pas un métré intégral du projet.
"""
from __future__ import annotations
import math
from agent_metre.lecture.quantites_bet import summarize_explicit_quantities
from agent_metre.audit.couverture_bet import couverture_postes

POSTES = [
    ('Fouilles et terrassement', 'm³'),
    ('Béton de propreté', 'm³'),
    ('Béton semelles et radiers', 'm³'),
    ('Béton longrines', 'm³'),
    ('Béton poteaux', 'm³'),
    ('Béton poutres', 'm³'),
    ('Béton dalles et planchers', 'm³'),
    ('Béton voiles', 'm³'),
    ('Béton escaliers', 'm³'),
    ('Coffrage gros œuvre', 'm²'),
    ('Acier HA', 'kg'),
    ('Assainissement – canalisations', 'ml'),
    ('Regards assainissement', 'u'),
]

def make_recap(analysis, prix=None):
    prix = prix or {}
    analysis = analysis or {}
    explicit = summarize_explicit_quantities(analysis.get('quantites_explicites',[]))
    couverture = couverture_postes(analysis)
    semelles = analysis.get('semelles',[])
    metre = None
    sans_objet = set((analysis.get('metre_assiste') or {}).get('sans_objet') or [])
    if analysis.get('metre_assiste'):
        from agent_metre.calcul.metre_assiste import calculer
        metre = calculer(analysis['metre_assiste'])
    lines=[]
    for name, unit in POSTES:
        data = explicit.get(name, {})
        q = data.get('quantite')
        pu = prix.get(name)
        try:
            pu = float(pu) if pu not in ('',None) else None
            if pu is not None and (pu < 0 or not math.isfinite(pu)):
                pu = None
        except (TypeError, ValueError): pu = None
        raison = couverture[name]['manque']
        etat = data.get('etat', raison)
        source = data.get('source',couverture[name]['pages_sources'])
        if name == 'Béton semelles et radiers' and q is None and name not in explicit:
            known = [s for s in semelles if s.get('volume_total') is not None]
            if known:
                q = round(sum(float(s['volume_total']) for s in known), 4)
                other = [s for s in semelles if s.get('volume_total') is None]
                etat = ('Métré PARTIEL calculé sur %s type(s) — %s type(s) sans nombre' % (len(known),len(other)))
                source = '; '.join(str(s.get('source','')) for s in known)
        # Quantity based on positions printed on a single foundation drawing:
        # show partial estimates clearly, NEVER as a certified global total.
        if name == 'Béton semelles et radiers' and q is None and name not in explicit:
            proposed=[s for s in analysis.get('semelles_general',[]) if s.get('volume_indicatif') is not None]
            if proposed:
                q=round(sum(float(s['volume_indicatif']) for s in proposed), 4)
                missing=[s for s in analysis.get('semelles_general',[]) if s.get('volume_indicatif') is None]
                etat=(f'INDICATIF NON VALIDÉ — {len(proposed)} repères calculés ; '
                      f'{len(missing)} non mesurés. Vérifiez comptages et plans avant utilisation.')
                source='; '.join(sorted(set(s.get('source','') for s in proposed)))
        mode = 'analyse' if q is not None else ''
        # Métré assisté : quantités calculées sur données saisies/validées par
        # le métreur. Elles remplacent les valeurs indicatives de l'analyse.
        assiste = metre['postes'].get(name) if metre else None
        if assiste and assiste['quantite'] is not None:
            q = assiste['quantite']
            etat = assiste['etat']
            source = 'Saisie du métreur (onglet Métré assisté) — voir feuille « Métré assisté – détail »'
            mode = 'assiste'
        elif name in sans_objet and q is None:
            q = 0.0
            etat = 'SANS OBJET — poste déclaré absent du projet par le métreur'
            source = 'Déclaration du métreur'
            mode = 'sans_objet'
        elif assiste and assiste['manque'] and q is None:
            raison = raison + ' Métré assisté : ' + ' ; '.join(assiste['manque'][:3])
            etat = raison
        amount = round(q * pu, 2) if q is not None and pu is not None else None
        if mode == 'sans_objet':
            amount = 0.0
        lines.append({'designation':name,'unite':unit,'quantite':q,
                      'prix_unitaire':pu,'montant':amount,'etat':etat,'source':source,
                      'manque':raison, 'presence_indices':couverture[name]['presence_indices'],
                      'mode':mode})
    return lines


def resume_chiffrage(lines):
    """A monetary zero is only possible if a known quantity has a real zero P.U.

    All other cases are unknown, never EUR/MAD 0 by default.
    """
    possible = [line for line in lines if line['quantite'] is not None]
    priced = [line for line in possible if line['montant'] is not None]
    no_price = [line for line in possible if line['prix_unitaire'] is None and line.get('mode') != 'sans_objet']
    unknown = [line for line in lines if line['quantite'] is None]
    return {
        'n_postes': len(lines),
        'n_quantites': len(possible),
        'n_chiffres': len(priced),
        'n_pu_manquants': len(no_price),
        'sous_total': round(sum(x['montant'] for x in priced),2) if priced else None,
        'sans_pu': [x['designation'] for x in no_price],
        'sans_quantite': [x['designation'] for x in unknown],
        'total_projet': None,  # Jamais confondre un partiel avec un total projet.
        'complet': len(priced) == len(lines),
        'total_si_complet': round(sum(x['montant'] for x in priced), 2) if priced and len(priced) == len(lines) else None,
    }


def analyse_vide():
    """Structure minimale quand le métreur travaille sans import de PDF."""
    return {'fichiers': 0, 'pages': [], 'ocr_disponible': False, 'semelles': [],
            'semelles_general': [], 'quantites_explicites': [], 'positions_explicites': [],
            'cellules': [], 'tableaux_generaux': [], 'indices_techniques': [],
            'reperes_graphiques': [], 'metre_assiste': None}
