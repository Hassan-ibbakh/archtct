"""Plans scannés : relecture des repères, filtre par le tableau des semelles, nombres à confirmer."""
from __future__ import annotations

import numpy as np
import pytest

from agent_metre.calcul.metre_assiste import calculer, depuis_analyse, normaliser
from agent_metre.lecture.analyse_automatique import (
    _lire_groupe, _mots_par_lettres, filtrer_reperes_scannes, find_ocr, fusionner_reperes)
from tests.conftest import EXEMPLES
from tests.test_api import _deposer, _projet

OCR = find_ocr()


# ------------------------------------------------------ relecture des repères
@pytest.mark.parametrize('lu, attendu', [
    ('S7', 'S7'), ('s9', 'S9'), ('$8', 'S8'), ('$E3', 'SE3'),
    ('Sl', 'S1'), ('SI', 'S1'), ('S|', 'S1'), ('Sl2', 'S12'),   # « 1 » lu l, I ou |
    ('—S4', 'S4'), ('S3=>', 'S3'), ('S6—', 'S6'),               # restes de traits
    ('P4', None), ('SV1', None), ('514', None), ('SD', None), ('S', None), ('S123', None),
])
def test_lecture_d_un_groupe(lu, attendu):
    assert _lire_groupe(lu) == attendu


def test_mots_par_lettres_ne_fusionne_pas_un_texte_vertical():
    h = 30
    img = np.zeros((200, 300), np.uint8)
    img[50:80, 100:118] = 255          # « S »
    img[50:80, 122:140] = 255          # « 4 »
    img[20:140, 80:92] = 255           # texte vertical collé à gauche (haut de 120 px)
    img[150:180, 100:160] = 255        # autre mot, sur une autre ligne
    mots = _mots_par_lettres(img, h)
    assert (100, 50, 40, 30) in mots   # S4 réunis, sans le texte vertical
    assert (100, 150, 60, 30) in mots


def test_fusion_la_relecture_remplace_le_premier_passage():
    premier = [{'text': 'S64', 'x': 100, 'y': 100}, {'text': 's7', 'x': 300, 'y': 100}]
    relus = [{'text': 'S6', 'x': 102, 'y': 101}]
    assert [m['text'] for m in fusionner_reperes(premier, relus)] == ['s7', 'S6']


# ------------------------------------------ point 1 : filtre par la nomenclature
def test_filtre_des_reperes_absents_du_tableau():
    nomenclature = [{'repere': 'S1'}, {'repere': 'S6'}]
    reperes = [
        {'repere': 'S1', 'occurrences': 4, 'fichier': 'scan.pdf', 'page': 1, 'lecture': 'OCR'},
        {'repere': 'S64', 'occurrences': 1, 'fichier': 'scan.pdf', 'page': 1, 'lecture': 'OCR'},
        {'repere': 'S10', 'occurrences': 2, 'fichier': 'vect.pdf', 'page': 1, 'lecture': 'VECTORIEL'},
    ]
    pages = [{'fichier': 'scan.pdf', 'page': 1, 'reperes': 'S1 (4 OCR), S64 (1 OCR)', 'avertissement': ''}]
    ecartes = filtrer_reperes_scannes(reperes, nomenclature, pages)
    assert [r['repere'] for r in ecartes] == ['S64']
    # Un plan vectoriel n'est jamais filtré : un repère sans dimensions y est une vraie lacune.
    assert [r['repere'] for r in reperes] == ['S1', 'S10']
    assert pages[0]['reperes'] == 'S1 (4 OCR)'
    assert 'S64 (1)' in pages[0]['avertissement']
    # Sans tableau lu, rien n'est écarté.
    assert filtrer_reperes_scannes(reperes, [], pages) == []


# ------------------------------------------ point 3 : nombres OCR à confirmer
def test_un_nombre_ocr_n_est_pas_pre_rempli():
    analyse = {'semelles_general': [
        {'repere': 'S1', 'a': 1.4, 'b': 1.4, 'h': 0.35, 'comptage_graphique': 6, 'comptage_lecture': 'OCR',
         'statut': 'OCR INCERTAIN : NOMBRE A CONFIRMER', 'source': 'scan.pdf p.2'},
        {'repere': 'S2', 'a': 1.6, 'b': 1.6, 'h': 0.4, 'comptage_graphique': 6, 'comptage_lecture': 'VECTORIEL',
         'statut': 'QUANTITE INDICATIVE', 'source': 'vect.pdf p.2'},
    ]}
    donnees, ajout = depuis_analyse(analyse)
    s1, s2 = donnees['semelles']
    assert ajout == 2
    assert s1['nombre'] == '' and s1['nombre_lu'] == '6' and 'à confirmer' in s1['source']
    assert s2['nombre'] == '6' and 'nombre_lu' not in s2
    # Le champ survit à l'enregistrement, et la ligne reste hors calcul jusqu'à confirmation.
    donnees = normaliser(donnees)
    assert donnees['semelles'][0]['nombre_lu'] == '6'
    calcul = calculer(donnees)
    assert any('à confirmer (lu sur le plan scanné : 6)' in e[2] for e in calcul['erreurs'])
    donnees['semelles'][0]['nombre'] = donnees['semelles'][0]['nombre_lu']   # bouton « Confirmer »
    assert calculer(donnees)['erreurs'] == []


# ------------------------------------------------ parcours API sur le plan scanné
@pytest.mark.skipif(not OCR, reason='Tesseract non installé')
def test_plan_scanne_parcours_complet(client, auth):
    pid = _projet(client, auth, 'Scan')
    _deposer(client, auth, pid, EXEMPLES / 'PLANS_TEST_SCANNE.pdf')
    assert client.post(f'/api/projets/{pid}/analyses', headers=auth).status_code == 202
    res = client.get(f'/api/projets/{pid}/analyse', headers=auth).json()
    sem = {s['repere']: s for s in res['semelles']}
    assert {k: sem[k]['comptage_graphique'] for k in sem} == {'S1': 6, 'S2': 6, 'S3': 2, 'S4': 2}
    assert all(s['comptage_lecture'] == 'OCR' for s in sem.values())

    r = client.post(f'/api/projets/{pid}/metre/reprendre-semelles', headers=auth).json()
    assert r['ajoutees'] == 4
    lignes = r['donnees']['semelles']
    assert all(l['nombre'] == '' for l in lignes)                       # rien n'est compté sans confirmation
    assert {l['repere']: l['nombre_lu'] for l in lignes} == {'S1': '6', 'S2': '6', 'S3': '2', 'S4': '2'}
    assert r['calcul']['postes']['Béton semelles et radiers']['quantite'] is None

    for l in lignes:                                                    # le métreur confirme chaque ligne
        l['nombre'] = l['nombre_lu']
    r = client.put(f'/api/projets/{pid}/metre', json={'donnees': r['donnees']}, headers=auth).json()
    assert r['calcul']['postes']['Béton semelles et radiers']['quantite'] == 14.04
