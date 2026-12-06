"""Audit documentaire BET, entièrement local et explicable.

Ce module n'est PAS un modèle d'IA générative et ne remplace pas un métreur.
Il exploite les résultats réellement extraits du PDF pour indiquer les pièces,
paramètres et contrôles manquants, et pour présenter les seuls calculs sûrs
comme grandeurs INTERMÉDIAIRES ou quantités INDICATIVES.

Aucun BPU, profondeur de fouille, épaisseur de propreté, longueur de barre ou
hauteur de poteau n'est extrapolé sans source.
"""
from __future__ import annotations
import csv
import re
from pathlib import Path

from agent_metre.calcul.recap_gros_oeuvre import make_recap, resume_chiffrage
from agent_metre.audit.couverture_bet import couverture_postes

# Les conseils sont des prérequis, jamais des valeurs par défaut.
ACTIONS_PAR_POSTE = {
    'Fouilles et terrassement': 'Fournir plan de terrassement, cotes TN/fond de fouille, profondeur, largeur et débords par ouvrage.',
    'Béton de propreté': 'Préciser épaisseur de propreté, débords et ouvrages concernés ; vérifier le plan de fondations.',
    'Béton semelles et radiers': 'Contrôler chaque repère sur le plan ; préciser la géométrie des épaisseurs variables et les semelles absentes.',
    'Béton longrines': 'Mesurer chaque portée et déduire les jonctions ; vérifier les sections et les niveaux.',
    'Béton poteaux': 'Fournir hauteurs de niveau et sections/occurrences par type et par étage ; vérifier les jonctions.',
    'Béton poutres': 'Relier tableaux de poutres aux plans de coffrage ; relever les longueurs nettes et les sections par niveau.',
    'Béton dalles et planchers': 'Fournir surfaces nettes par niveau, trémies et type de plancher ; séparer poutrelles-hourdis et dalle pleine.',
    'Béton voiles': 'Fournir plans/coupes cotés des voiles : longueurs, hauteurs, épaisseurs, baies et ouvertures.',
    'Béton escaliers': 'Compléter largeur de volée, giron/hauteur, longueur rampante, paillasse et paliers cotés.',
    'Coffrage gros œuvre': 'Quantifier les faces réellement coffrées par ouvrage, déduire les contacts terre, jonctions et réservations.',
    'Acier HA': 'Compléter longueurs de coupe, repères de façonnage, ancrages, crochets, recouvrements et nombres par ouvrage/niveau.',
    'Assainissement – canalisations': 'Fournir plan d’assainissement avec tracés, longueurs, diamètres, pentes, niveaux et matériaux.',
    'Regards assainissement': 'Fournir plan et nomenclature des regards : repères, types, dimensions, profondeurs et nombre.',
}


def _n(v, digits=3):
    return f'{float(v):,.{digits}f}'.replace(',', ' ').replace('.', ',')


def _unique(values):
    return list(dict.fromkeys(v for v in values if v))


def _indices_for(poste, result):
    vals, pages = [], []
    for mark in result.get('indices_techniques', []):
        typ = mark.get('nature','')
        old_count=len(vals)
        if poste == 'Acier HA' and typ == 'ARMATURE_BRUTE':
            vals.extend((mark.get('notations','') or '').split(', '))
        if poste in ('Béton poteaux', 'Béton poutres','Béton longrines','Coffrage gros œuvre') and typ == 'SECTION_2D_BRUTE':
            vals.extend((mark.get('notations','') or '').split(', '))
        if len(vals)>old_count:
            pages.append(f"{mark.get('fichier','?')} p.{mark.get('page','?')}")
    vals = _unique(vals)
    return ', '.join(vals[:10]), ', '.join(_unique(pages)[:5])


def calculs_intermediaires(result):
    """Surface calculable != volume / surface coffrée / acier facturable."""
    indic = result.get('semelles_general', [])
    emprise = 0.0
    faces = 0.0
    rep_emprise = []
    rep_faces = []
    for sem in indic:
        a,b,h,count=(sem.get(v) for v in ('a','b','h','comptage_graphique'))
        try:
            if a is None or b is None or count is None or count <= 0:
                continue
            footprint = float(a)*float(b)*float(count)
            emprise += footprint
            rep_emprise.append(sem.get('repere','?'))
            if h is not None:
                faces += 2*(float(a)+float(b))*float(h)*float(count)
                rep_faces.append(sem.get('repere','?'))
        except (TypeError,ValueError):
            continue
    ret=[]
    if rep_emprise:
        ret.append({'nom':'Emprise géométrique candidate des semelles', 'valeur':round(emprise,3),
                    'unite':'m²', 'statut':'INDICATIF — non équivalent aux fouilles ni à la propreté',
                    'base':f"{len(rep_emprise)} repère(s) avec dimensions A×B et mentions sur plan ; comptage non validé"})
    if rep_faces:
        ret.append({'nom':'Faces latérales théoriques de semelles', 'valeur':round(faces,3),
                    'unite':'m²', 'statut':'INDICATIF — PAS un coffrage facturable',
                    'base':'2×(A+B)×H×occurrences ; contact avec la terre non connu'})
    return ret


def masses_lineiques_indicatives(result):
    """Densité conventionnelle d²/162 kg/m ; pas un poids total d'armatures."""
    diam=set()
    for m in result.get('indices_techniques',[]):
        if m.get('nature')!='ARMATURE_BRUTE':
            continue
        for hit in re.finditer(r'\b\d{1,3}T(6|8|10|12|14|16|20|25|32)\b',str(m.get('notations','')),re.I):
            diam.add(int(hit.group(1)))
    return [{'diametre_mm':d,'kg_par_m':round(d*d/162,3), 'statut':'Repère d’acier lu, longueur totale inconnue'} for d in sorted(diam)]


def audit_dossier(result, prix=None):
    result=result or {}
    recap=make_recap(result, prix)
    couverture=couverture_postes(result)
    lignes=[]
    for line in recap:
        poste=line['designation']
        info=couverture[poste]
        explicit=line['quantite'] is not None
        source=line.get('source') or info.get('pages_sources') or ''
        indices, source_indices=_indices_for(poste,result)
        if line.get('mode')=='assiste':
            statut='MÉTRÉ ASSISTÉ — CALCULÉ SUR DONNÉES SAISIES PAR LE MÉTREUR'
            lue=f"{_n(line['quantite'])} {line['unite']} — {line['etat']}"
        elif line.get('mode')=='sans_objet':
            statut='SANS OBJET — DÉCLARÉ PAR LE MÉTREUR'
            lue='Poste absent du projet'
        elif explicit:
            statut='QUANTITÉ PROVISOIRE — À VÉRIFIER' if ('INDICATIF' in line['etat'] or 'PARTIEL' in line['etat'] or 'NON VALIDÉ' in line['etat']) else 'QUANTITÉ LUE — À CONTRÔLER'
            lue=f"{_n(line['quantite'])} {line['unite']} — {line['etat']}"
        elif info['presence_indices'] or indices:
            statut='DONNÉES PARTIELLES — MÉTRÉ À COMPLÉTER'
            lue=('Indices lus : '+indices) if indices else 'Présence de plans/notations détectée ; quantité non déterminée'
        else:
            statut='DOCUMENT / DONNÉES NON REPÉRÉS'
            lue='Aucun élément directement exploitable identifié'
        if not explicit and not source.strip():
            source=source_indices or 'Aucun document source identifié'
        manque=info['manque']
        if explicit and line.get('prix_unitaire') is None:
            manque += ' P.U. DH manquant pour le chiffrage.'
        lignes.append({'poste':poste,'unite':line['unite'],'statut':statut,
                       'quantite':line['quantite'],'prix_unitaire':line['prix_unitaire'],
                       'montant':line['montant'], 'donnees_lues':lue,'manque':manque,
                       'action':ACTIONS_PAR_POSTE[poste], 'sources':source,
                       'certifie':False})
    sub=resume_chiffrage(recap)
    return {'pages':len(result.get('pages', [])), 'fichiers':result.get('fichiers',0),
            'lignes':lignes, 'postes_quantifiables':sub['n_quantites'],
            'postes_non_quantifiables':len(lignes)-sub['n_quantites'],
            'sous_total_partiel':sub['sous_total'],
            'total_projet':None,
            'intermediaires':calculs_intermediaires(result),
            'acier_lineique':masses_lineiques_indicatives(result),
            'note':'Audit documentaire automatique fondé sur OCR/règles, non sur un modèle de vision entraîné. Aucune donnée manquante n’est inventée. Les mesures partielles demandent validation.'}


def texte_audit(audit):
    lines=['AGENT IA — AUDIT DES DONNÉES MANQUANTES DU DOSSIER BET',
           '='*64, f"Documents : {audit['fichiers']} | Pages examinées : {audit['pages']}",
           f"Postes avec quantité indicative/documentaire : {audit['postes_quantifiables']} / {len(audit['lignes'])}",
           'TOTAL DU PROJET : INDÉTERMINÉ (ouvrages non métrés)',
           ('Sous-total chiffré PARTIEL : '+_n(audit['sous_total_partiel'],2)+' DH HT') if audit['sous_total_partiel'] is not None else 'Sous-total chiffré PARTIEL : P.U. ou quantités manquants',
           audit['note'],'']
    for x in audit['lignes']:
        lines += [f"{x['poste']} ({x['unite']}) — {x['statut']}",
                  f"  Lu : {x['donnees_lues']}", f"  Manque : {x['manque']}",
                  f"  Action BET : {x['action']}",f"  Source : {x['sources']}", '']
    lines.append('CALCULS INTERMÉDIAIRES (NON FACTURABLES DIRECTEMENT)')
    for x in audit['intermediaires']:
        lines += [f"- {x['nom']} : {_n(x['valeur'])} {x['unite']}",f"  {x['statut']}",f"  Base : {x['base']}"]
    lines.append('')
    lines.append('POIDS LINÉIQUES INDICATIFS DE BARRES IDENTIFIÉES (PAS UN TOTAL ACIER)')
    for x in audit['acier_lineique']:
        lines.append(f"- T{x['diametre_mm']} : {_n(x['kg_par_m'])} kg/m — longueurs de coupe inconnues")
    lines.extend(['','Les pièces BET, plans de réseaux et règles du marché restent nécessaires pour métré complet.'])
    return '\n'.join(lines)


def exporter_audit_csv(audit, chemin):
    Path(chemin).parent.mkdir(parents=True,exist_ok=True)
    champs=('poste','unite','statut','quantite','prix_unitaire','montant','donnees_lues','manque','action','sources')
    with open(chemin,'w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=champs,delimiter=';')
        writer.writeheader()
        for row in audit['lignes']:
            writer.writerow({k:(row.get(k) if row.get(k) is not None else '') for k in champs})


def exporter_audit_txt(audit, chemin):
    Path(chemin).parent.mkdir(parents=True,exist_ok=True)
    Path(chemin).write_text(texte_audit(audit),encoding='utf-8-sig')
