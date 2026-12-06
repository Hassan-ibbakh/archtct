"""Couverture documentaire par poste, générique (aucun repère de projet codé en dur).

Des titres/repères lus montrent une présence d'information, pas une quantité.
Cette table explique pourquoi un poste ne peut PAS être chiffré avec les seules
preuves actuellement extraites.
"""
from __future__ import annotations
import re
from collections import defaultdict

POSTE_BESOINS = {
    'Fouilles et terrassement': 'Profondeurs de fouille, largeur/excédents et nature des terrassements non établis ; le plan de fondation ne suffit pas.',
    'Béton de propreté': 'Épaisseur et emprise réelle de propreté sous les ouvrages non établies ; aucun dosage/usage présumé.',
    'Béton semelles et radiers': 'Repères graphiques provisoires ; contrôler le nombre réel, les épaisseurs variables et les semelles non reconnues.',
    'Béton longrines': 'Sections trouvées possibles, mais longueurs nettes et jonctions déduites non établies pour toutes les longrines.',
    'Béton poteaux': 'Sections candidates possibles ; hauteurs par niveau et occurrences consolidées non établies.',
    'Béton poutres': 'Sections candidates possibles ; longueurs nettes, trémies et jonctions non métrées.',
    'Béton dalles et planchers': 'Surfaces nettes et nature du plancher insuffisantes ; « 20+5 » ne se traite pas comme une dalle pleine de 25 cm.',
    'Béton voiles': 'Longueurs, épaisseurs, hauteurs et déductions des ouvertures non établies.',
    'Béton escaliers': 'Emmarchement, largeur, géométrie complète des volées et paillasses non établis.',
    'Coffrage gros œuvre': 'Faces réellement coffrées, réservations, jonctions et règles du marché non établies.',
    'Acier HA': 'Diamètres et nombres de barres lus ne donnent pas les kg sans longueurs de coupe, ancrages, crochets, recouvrements et dédoublonnage.',
    'Assainissement – canalisations': 'Longueurs, diamètres et tracés des réseaux non déterminés ; fournir le plan assainissement et les regards.',
    'Regards assainissement': 'Nombre, dimensions et types des regards non déterminés sur les documents analysés.',
}

INDICES_PAR_POSTE = {
    'Fouilles et terrassement': ('FONDATION', 'FOUILLE', 'TERRASSEMENT'),
    'Béton de propreté': ('PROPRET', 'SEMELLE', 'FONDATION'),
    'Béton semelles et radiers': ('SEMELLE', 'FONDATION', 'RADIER'),
    'Béton longrines': ('LONGRINE', 'LG(', 'LG1('),
    'Béton poteaux': ('POTEAU', 'POTEAUX'),
    'Béton poutres': ('POUTRE', 'POUTRES', 'PLH', 'PLANCHER'),
    'Béton dalles et planchers': ('DALLE', 'DALLAGE', 'PLH', 'PLANCHER', 'MEZZANINE'),
    'Béton voiles': ('VOILE', 'VOILES', 'SV1'),
    'Béton escaliers': ('ESCALIER', 'ESCALIERS'),
    'Coffrage gros œuvre': ('COFFRAGE', 'PLH', 'PLANCHER'),
    'Acier HA': ('ACIER', 'ACIERS', 'FERraillage'.upper(), 'ARMATURE', 'T12', 'T14'),
    'Assainissement – canalisations': ('ASSAINISSEMENT', 'CANALISATION', 'EAUX USÉES', 'EAUX USEES'),
    'Regards assainissement': ('REGARD', 'ASSAINISSEMENT'),
}


def couverture_postes(analysis):
    analysis = analysis or {}
    docs = []
    for row in analysis.get('pages', []):
        text = f"{row.get('type', '')} {row.get('text_excerpt','')}".upper()
        docs.append((row, text))
    out = {}
    for poste, motif in INDICES_PAR_POSTE.items():
        seen = []
        for row, text in docs:
            if any(key in text for key in motif):
                label = f"{row.get('fichier','?')} p.{row.get('page','?')}"
                if label not in seen:
                    seen.append(label)
        out[poste] = {
            'postes': poste,
            'pages_sources': ', '.join(seen[:8]) if seen else 'Aucun document spécifique détecté',
            'presence_indices': bool(seen),
            'manque': POSTE_BESOINS[poste],
        }
    return out
