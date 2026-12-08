"""Métré assisté du gros œuvre : règles de calcul des 13 postes du DQE.

Principe : l'analyse automatique propose ce qu'elle a lu sur les plans BET ;
le métreur complète et valide les dimensions, nombres et paramètres.
Ce module calcule ensuite chaque poste avec une formule explicite et traçable.

Règles :
- toutes les dimensions en mètres, surfaces en m², volumes en m³ ;
- une ligne incomplète est ignorée et signalée, jamais comptée à zéro ;
- un paramètre absent (épaisseur de propreté, profondeur de fouille, ratio)
  empêche le calcul du poste concerné au lieu d'être deviné ;
- aucune valeur par défaut n'est inventée : les exemples affichés dans
  l'interface ne sont que des aides à la saisie.
"""
from __future__ import annotations

import math
from agent_metre.calcul.acier import calc_acier

# Noms identiques à recap_gros_oeuvre.POSTES (ne pas renommer).
P_FOUILLES = 'Fouilles et terrassement'
P_PROPRETE = 'Béton de propreté'
P_SEMELLES = 'Béton semelles et radiers'
P_LONGRINES = 'Béton longrines'
P_POTEAUX = 'Béton poteaux'
P_POUTRES = 'Béton poutres'
P_DALLES = 'Béton dalles et planchers'
P_VOILES = 'Béton voiles'
P_ESCALIERS = 'Béton escaliers'
P_COFFRAGE = 'Coffrage gros œuvre'
P_ACIER = 'Acier HA'
P_RESEAUX = 'Assainissement – canalisations'
P_REGARDS = 'Regards assainissement'

TOUS_POSTES = [P_FOUILLES, P_PROPRETE, P_SEMELLES, P_LONGRINES, P_POTEAUX, P_POUTRES,
               P_DALLES, P_VOILES, P_ESCALIERS, P_COFFRAGE, P_ACIER, P_RESEAUX, P_REGARDS]

# --------------------------------------------------------------------------
# Description des tableaux de saisie (utilisée par l'interface et l'Excel).
# type : 'txt' texte libre, 'int' entier >= 1, 'num' réel > 0,
#        'num0' réel >= 0 (facultatif, vide = 0), 'choix:<a>|<b>' liste.
# --------------------------------------------------------------------------
CATEGORIES = {
    'semelles': {
        'titre': 'Semelles / radiers', 'poste': P_SEMELLES,
        'colonnes': [('repere', 'Repère', 'txt'), ('nombre', 'Nombre', 'int'),
                     ('a', 'A (m)', 'num'), ('b', 'B (m)', 'num'), ('h', 'H (m)', 'num'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = Nombre × A × B × H. Radier : Nombre = 1, A × B = dimensions, H = épaisseur.',
    },
    'longrines': {
        'titre': 'Longrines', 'poste': P_LONGRINES,
        'colonnes': [('repere', 'Repère', 'txt'), ('nombre', 'Nombre', 'int'),
                     ('longueur', 'Longueur nette (m)', 'num'), ('b', 'Largeur b (m)', 'num'),
                     ('h', 'Hauteur h (m)', 'num'), ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = Nombre × L × b × h. L = longueur NETTE entre semelles/poteaux (pas d\'axe à axe).',
    },
    'poteaux': {
        'titre': 'Poteaux', 'poste': P_POTEAUX,
        'colonnes': [('repere', 'Repère', 'txt'), ('niveau', 'Niveau', 'txt'),
                     ('nombre', 'Nombre', 'int'), ('a', 'a (m)', 'num'), ('b', 'b (m)', 'num'),
                     ('hauteur', 'Hauteur nette (m)', 'num'), ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = Nombre × a × b × H. H = hauteur nette sous poutre/dalle (jonctions comptées une seule fois, dans les poutres).',
    },
    'poutres': {
        'titre': 'Poutres', 'poste': P_POUTRES,
        'colonnes': [('repere', 'Repère', 'txt'), ('niveau', 'Niveau', 'txt'),
                     ('nombre', 'Nombre', 'int'), ('longueur', 'Longueur nette (m)', 'num'),
                     ('b', 'Largeur b (m)', 'num'), ('h', 'Retombée h (m)', 'num'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = Nombre × L × b × h. L = longueur nette entre poteaux ; h = retombée sous la dalle si la dalle est comptée à part.',
    },
    'dalles': {
        'titre': 'Dalles / planchers', 'poste': P_DALLES,
        'colonnes': [('niveau', 'Niveau', 'txt'), ('type', 'Type', 'choix:Dalle pleine|Hourdis'),
                     ('surface', 'Surface brute (m²)', 'num'), ('tremies', 'Trémies à déduire (m²)', 'num0'),
                     ('epaisseur', 'Épaisseur dalle pleine (m)', 'num0'),
                     ('beton_m2', 'Béton hourdis (m³/m²)', 'num0'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Dalle pleine : (S − trémies) × épaisseur. Hourdis (ex. 16+4, 20+5) : (S − trémies) × consommation béton m³/m² '
                'de la fiche technique du système (dalle de compression + nervures), à saisir.',
    },
    'voiles': {
        'titre': 'Voiles', 'poste': P_VOILES,
        'colonnes': [('repere', 'Repère', 'txt'), ('niveau', 'Niveau', 'txt'),
                     ('nombre', 'Nombre', 'int'), ('longueur', 'Longueur (m)', 'num'),
                     ('hauteur', 'Hauteur (m)', 'num'), ('epaisseur', 'Épaisseur (m)', 'num'),
                     ('ouvertures', 'Ouvertures (m², total)', 'num0'), ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = (Nombre × L × H − ouvertures) × épaisseur.',
    },
    'escaliers': {
        'titre': 'Escaliers', 'poste': P_ESCALIERS,
        'colonnes': [('repere', 'Repère', 'txt'), ('nombre', 'Nombre de volées', 'int'),
                     ('largeur', 'Emmarchement (m)', 'num'), ('longueur', 'Longueur rampante paillasse (m)', 'num'),
                     ('epaisseur', 'Épaisseur paillasse (m)', 'num'), ('marches', 'Marches par volée', 'int'),
                     ('hauteur_marche', 'Hauteur marche (m)', 'num'), ('giron', 'Giron (m)', 'num'),
                     ('paliers', 'Surface paliers (m²)', 'num0'), ('epaisseur_palier', 'Épaisseur palier (m)', 'num0'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Par volée : paillasse (E × L × e) + marches (n × h × g / 2 × E). Paliers : surface × épaisseur palier.',
    },
    'aciers': {
        'titre': 'Acier (nomenclature)', 'poste': P_ACIER,
        'colonnes': [('element', 'Élément / repère', 'txt'), ('diametre', 'Ø (mm)', 'num'),
                     ('nb_elements', 'Nombre d\'éléments', 'int'), ('barres', 'Barres par élément', 'int'),
                     ('longueur', 'Longueur d\'une barre façonnée (m)', 'num'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Poids = nb éléments × barres × longueur × π/4 × Ø² × 7 850 kg/m³. '
                'Pour les ouvrages sans nomenclature, utiliser les ratios kg/m³ de l\'onglet Paramètres.',
    },
    'reseaux': {
        'titre': 'Assainissement – réseaux', 'poste': P_RESEAUX,
        'colonnes': [('designation', 'Tronçon / désignation', 'txt'), ('diametre', 'Ø (mm)', 'txt'),
                     ('longueur', 'Longueur (ml)', 'num'), ('source', 'Source / commentaire', 'txt')],
        'aide': 'Quantité = somme des longueurs de canalisation (ml).',
    },
    'regards': {
        'titre': 'Assainissement – regards', 'poste': P_REGARDS,
        'colonnes': [('designation', 'Type de regard', 'txt'), ('nombre', 'Nombre', 'int'),
                     ('source', 'Source / commentaire', 'txt')],
        'aide': 'Quantité = nombre de regards (u).',
    },
    'terrassements': {
        'titre': 'Terrassements complémentaires', 'poste': P_FOUILLES,
        'colonnes': [('designation', 'Désignation (décapage, rigole…)', 'txt'), ('nombre', 'Nombre', 'int'),
                     ('longueur', 'Longueur (m)', 'num'), ('largeur', 'Largeur (m)', 'num'),
                     ('profondeur', 'Profondeur (m)', 'num'), ('source', 'Source / commentaire', 'txt')],
        'aide': 'Volume = Nombre × L × l × p. S\'ajoute aux fouilles calculées pour les semelles et longrines.',
    },
}
ORDRE_CATEGORIES = ['semelles', 'longrines', 'poteaux', 'poutres', 'dalles', 'voiles',
                    'escaliers', 'aciers', 'reseaux', 'regards', 'terrassements']

# Champs conservés sur une ligne sans être des colonnes de saisie ni entrer dans le calcul.
# nombre_lu : nombre compté par OCR sur un plan scanné, proposé au métreur qui doit le confirmer.
CHAMPS_INFORMATIFS = {'semelles': ('nombre_lu',)}

# Paramètres généraux : (clé, libellé, type, exemple affiché seulement en aide)
PARAMETRES = [
    ('fouille_profondeur_semelles', 'Profondeur des fouilles en puits sous semelles (m)', 'num', 'ex. 1,20 (TN → fond de fouille)'),
    ('fouille_profondeur_longrines', 'Profondeur des fouilles en rigole sous longrines (m)', 'num', 'ex. 0,60 — vide = rigoles non comptées'),
    ('fouille_surlargeur', 'Surlargeur de fouille de chaque côté (m)', 'num0', 'ex. 0,20 — 0 si fouille aux dimensions'),
    ('proprete_epaisseur', 'Épaisseur du béton de propreté (m)', 'num', 'ex. 0,05 ou 0,10 selon CPS'),
    ('proprete_debord', 'Débord du béton de propreté de chaque côté (m)', 'num0', 'ex. 0,05 — 0 si sans débord'),
    ('proprete_sous_longrines', 'Propreté aussi sous les longrines (oui/non)', 'bool', 'oui / non'),
    ('coffrer_semelles', 'Coffrer les faces latérales des semelles (oui/non)', 'bool', 'non si coulées pleine fouille'),
    ('coffrer_longrines', 'Coffrer les 2 faces des longrines (oui/non)', 'bool', 'oui en général'),
    ('ratio_acier_semelles', 'Ratio acier semelles (kg/m³) si pas de nomenclature', 'num0', 'ex. 40 à 60 — vide = non utilisé'),
    ('ratio_acier_longrines', 'Ratio acier longrines (kg/m³)', 'num0', 'ex. 80 à 110'),
    ('ratio_acier_poteaux', 'Ratio acier poteaux (kg/m³)', 'num0', 'ex. 120 à 180'),
    ('ratio_acier_poutres', 'Ratio acier poutres (kg/m³)', 'num0', 'ex. 100 à 150'),
    ('ratio_acier_dalles', 'Ratio acier dalles / planchers (kg/m³)', 'num0', 'ex. 60 à 90'),
    ('ratio_acier_voiles', 'Ratio acier voiles (kg/m³)', 'num0', 'ex. 40 à 70'),
    ('ratio_acier_escaliers', 'Ratio acier escaliers (kg/m³)', 'num0', 'ex. 80 à 110'),
]
CATEGORIES_RATIO = ['semelles', 'longrines', 'poteaux', 'poutres', 'dalles', 'voiles', 'escaliers']

LIMITE_DIM_M = 500.0
# Limites de vraisemblance par champ (détecte les saisies en cm au lieu de m).
LIMITES = {
    ('semelles', 'h'): 3.0, ('longrines', 'b'): 2.0, ('longrines', 'h'): 3.0,
    ('poteaux', 'a'): 3.0, ('poteaux', 'b'): 3.0, ('poteaux', 'hauteur'): 30.0,
    ('poutres', 'b'): 2.0, ('poutres', 'h'): 3.0, ('dalles', 'epaisseur'): 1.5,
    ('voiles', 'epaisseur'): 2.0, ('voiles', 'hauteur'): 60.0, ('escaliers', 'largeur'): 10.0,
    ('escaliers', 'epaisseur'): 1.0, ('escaliers', 'hauteur_marche'): 0.30,
    ('escaliers', 'giron'): 0.60, ('escaliers', 'epaisseur_palier'): 1.0,
    ('terrassements', 'profondeur'): 30.0,
}
LIMITE_SURFACE_M2 = 200000.0
LIMITE_NOMBRE = 100000


def donnees_vides():
    return {'version': 1, 'parametres': {}, 'sans_objet': [], **{c: [] for c in ORDRE_CATEGORIES}}


def normaliser(data):
    """Garde uniquement une structure valide (protection des projets JSON ouverts)."""
    out = donnees_vides()
    if not isinstance(data, dict):
        return out
    params = data.get('parametres')
    if isinstance(params, dict):
        cles = {p[0] for p in PARAMETRES}
        out['parametres'] = {k: str(v) for k, v in params.items() if k in cles and v is not None}
    so = data.get('sans_objet')
    if isinstance(so, list):
        out['sans_objet'] = [p for p in so if p in TOUS_POSTES]
    for cat in ORDRE_CATEGORIES:
        rows = data.get(cat)
        if isinstance(rows, list):
            cles = {c[0] for c in CATEGORIES[cat]['colonnes']} | set(CHAMPS_INFORMATIFS.get(cat, ()))
            out[cat] = [{k: ('' if v is None else str(v)) for k, v in r.items() if k in cles}
                        for r in rows[:5000] if isinstance(r, dict)]
    return out


def est_vide(data):
    data = normaliser(data)
    return not any(data[c] for c in ORDRE_CATEGORIES) and not data['sans_objet']


# ------------------------------- lecture des nombres -----------------------
def _texte(v):
    return '' if v is None else str(v).strip()


def nombre(v):
    """'0,30' → 0.3 ; vide → None ; texte invalide → ValueError."""
    t = _texte(v).replace(' ', '').replace(' ', '').replace(',', '.')
    if not t:
        return None
    x = float(t)
    if not math.isfinite(x):
        raise ValueError('valeur non finie')
    return x


def oui(v):
    return _texte(v).lower() in ('oui', 'o', 'yes', 'y', '1', 'true', 'vrai', 'x')


class LigneInvalide(ValueError):
    pass


def _lire_ligne(cat, row):
    """Contrôle une ligne ; renvoie un dict de valeurs ou lève LigneInvalide."""
    vals = {}
    for key, label, kind in CATEGORIES[cat]['colonnes']:
        raw = row.get(key, '')
        if kind == 'txt' or kind.startswith('choix:'):
            vals[key] = _texte(raw)
            continue
        try:
            x = nombre(raw)
        except ValueError:
            raise LigneInvalide(f'{label} : « {_texte(raw)} » n\'est pas un nombre') from None
        if kind == 'num0':
            x = 0.0 if x is None else x
            if x < 0:
                raise LigneInvalide(f'{label} négatif')
        elif x is None:
            if key == 'nombre' and _texte(row.get('nombre_lu')):
                raise LigneInvalide(f"{label} à confirmer (lu sur le plan scanné : {_texte(row.get('nombre_lu'))})")
            raise LigneInvalide(f'{label} manquant')
        elif kind == 'int':
            if x < 1 or not float(x).is_integer():
                raise LigneInvalide(f'{label} : entier ≥ 1 requis')
            if x > LIMITE_NOMBRE:
                raise LigneInvalide(f'{label} excessif ({x:g})')
            x = int(x)
        elif x <= 0:
            raise LigneInvalide(f'{label} doit être > 0')
        if kind in ('num', 'num0'):
            limite = LIMITE_SURFACE_M2 if 'm²' in label or 'ml' in label else LIMITE_DIM_M
            if 'Ø' in label:
                limite = 80
            if 'm³/m²' in label:
                limite = 1.0
            limite = LIMITES.get((cat, key), limite)
            if x > limite:
                raise LigneInvalide(f'{label} = {x:g} semble excessif (unité en mètres ?)')
        vals[key] = x
    return vals


def _ligne_vide(row):
    return not any(_texte(v) for k, v in row.items() if k != 'nombre_lu')


def _f(x, d=3):
    return f'{x:,.{d}f}'.replace(',', ' ').replace('.', ',')


# ------------------------------- calcul principal --------------------------
def calculer(data):
    """Calcule les 13 postes. Renvoie postes, détail ligne par ligne et erreurs."""
    data = normaliser(data)
    P = data['parametres']
    erreurs = []          # (catégorie, n° ligne 1-based, message)
    detail = []           # lignes de calcul pour l'Excel
    acc = {p: 0.0 for p in TOUS_POSTES}
    compte = {p: 0 for p in TOUS_POSTES}
    manque = {p: [] for p in TOUS_POSTES}
    beton_par_cat = {c: 0.0 for c in CATEGORIES_RATIO}

    def param(cle, obligatoire=True):
        lib = next(p[1] for p in PARAMETRES if p[0] == cle)
        try:
            x = nombre(P.get(cle, ''))
        except ValueError:
            return None, f'paramètre « {lib} » invalide'
        if x is None:
            return None, (f'paramètre « {lib} » non renseigné' if obligatoire else None)
        if x < 0 or x > LIMITE_DIM_M:
            return None, f'paramètre « {lib} » hors limites'
        return x, None

    def ajouter(poste, valeur, cat, idx, desig, formule, unite):
        acc[poste] += valeur
        compte[poste] += 1
        detail.append({'poste': poste, 'categorie': CATEGORIES[cat]['titre'] if cat in CATEGORIES else cat,
                       'ligne': idx, 'designation': desig, 'formule': formule,
                       'quantite': round(valeur, 4), 'unite': unite})

    lignes_ok = {}
    for cat in ORDRE_CATEGORIES:
        ok = []
        for i, row in enumerate(data[cat], start=1):
            if _ligne_vide(row):
                continue
            try:
                ok.append((i, _lire_ligne(cat, row)))
            except LigneInvalide as exc:
                erreurs.append((CATEGORIES[cat]['titre'], i, str(exc)))
                manque[CATEGORIES[cat]['poste']].append(f'ligne {i} ignorée ({exc})')
        lignes_ok[cat] = ok

    # --- Semelles ----------------------------------------------------------
    for i, v in lignes_ok['semelles']:
        vol = v['nombre'] * v['a'] * v['b'] * v['h']
        ajouter(P_SEMELLES, vol, 'semelles', i, v['repere'] or f'Semelle {i}',
                f"{v['nombre']} × {_f(v['a'],2)} × {_f(v['b'],2)} × {_f(v['h'],2)}", 'm³')
        beton_par_cat['semelles'] += vol
    # --- Longrines ---------------------------------------------------------
    for i, v in lignes_ok['longrines']:
        vol = v['nombre'] * v['longueur'] * v['b'] * v['h']
        ajouter(P_LONGRINES, vol, 'longrines', i, v['repere'] or f'Longrine {i}',
                f"{v['nombre']} × {_f(v['longueur'],2)} × {_f(v['b'],2)} × {_f(v['h'],2)}", 'm³')
        beton_par_cat['longrines'] += vol
    # --- Poteaux -----------------------------------------------------------
    for i, v in lignes_ok['poteaux']:
        vol = v['nombre'] * v['a'] * v['b'] * v['hauteur']
        ajouter(P_POTEAUX, vol, 'poteaux', i, ' '.join(x for x in (v['repere'], v['niveau']) if x) or f'Poteau {i}',
                f"{v['nombre']} × {_f(v['a'],2)} × {_f(v['b'],2)} × {_f(v['hauteur'],2)}", 'm³')
        beton_par_cat['poteaux'] += vol
    # --- Poutres -----------------------------------------------------------
    for i, v in lignes_ok['poutres']:
        vol = v['nombre'] * v['longueur'] * v['b'] * v['h']
        ajouter(P_POUTRES, vol, 'poutres', i, ' '.join(x for x in (v['repere'], v['niveau']) if x) or f'Poutre {i}',
                f"{v['nombre']} × {_f(v['longueur'],2)} × {_f(v['b'],2)} × {_f(v['h'],2)}", 'm³')
        beton_par_cat['poutres'] += vol
    # --- Dalles ------------------------------------------------------------
    for i, v in lignes_ok['dalles']:
        nette = v['surface'] - v['tremies']
        if nette <= 0:
            erreurs.append(('Dalles / planchers', i, 'trémies ≥ surface'))
            manque[P_DALLES].append(f'ligne {i} ignorée (trémies ≥ surface)')
            continue
        typ = (v['type'] or 'Dalle pleine').lower()
        if typ.startswith('hourdis'):
            if v['beton_m2'] <= 0:
                erreurs.append(('Dalles / planchers', i, 'consommation béton hourdis (m³/m²) manquante'))
                manque[P_DALLES].append(f'ligne {i} : consommation béton du plancher hourdis (m³/m²) à saisir')
                continue
            vol = nette * v['beton_m2']
            formule = f"({_f(v['surface'],2)} − {_f(v['tremies'],2)}) × {_f(v['beton_m2'],3)} m³/m²"
        else:
            if v['epaisseur'] <= 0:
                erreurs.append(('Dalles / planchers', i, 'épaisseur de dalle pleine manquante'))
                manque[P_DALLES].append(f'ligne {i} : épaisseur de dalle pleine à saisir')
                continue
            vol = nette * v['epaisseur']
            formule = f"({_f(v['surface'],2)} − {_f(v['tremies'],2)}) × {_f(v['epaisseur'],2)}"
        ajouter(P_DALLES, vol, 'dalles', i, f"{v['type'] or 'Dalle pleine'} {v['niveau']}".strip(), formule, 'm³')
        beton_par_cat['dalles'] += vol
        v['_nette'] = nette
    # --- Voiles ------------------------------------------------------------
    for i, v in lignes_ok['voiles']:
        brute = v['nombre'] * v['longueur'] * v['hauteur']
        if v['ouvertures'] >= brute:
            erreurs.append(('Voiles', i, 'ouvertures ≥ surface du voile'))
            manque[P_VOILES].append(f'ligne {i} ignorée (ouvertures ≥ surface)')
            continue
        vol = (brute - v['ouvertures']) * v['epaisseur']
        ajouter(P_VOILES, vol, 'voiles', i, ' '.join(x for x in (v['repere'], v['niveau']) if x) or f'Voile {i}',
                f"({v['nombre']} × {_f(v['longueur'],2)} × {_f(v['hauteur'],2)} − {_f(v['ouvertures'],2)}) × {_f(v['epaisseur'],2)}", 'm³')
        beton_par_cat['voiles'] += vol
    # --- Escaliers ---------------------------------------------------------
    for i, v in lignes_ok['escaliers']:
        paillasse = v['largeur'] * v['longueur'] * v['epaisseur']
        marches = v['marches'] * v['hauteur_marche'] * v['giron'] / 2 * v['largeur']
        paliers = v['paliers'] * v['epaisseur_palier']
        if v['paliers'] > 0 and v['epaisseur_palier'] <= 0:
            manque[P_ESCALIERS].append(f'ligne {i} : épaisseur des paliers manquante, paliers non comptés')
            paliers = 0.0
        vol = v['nombre'] * (paillasse + marches) + paliers
        ajouter(P_ESCALIERS, vol, 'escaliers', i, v['repere'] or f'Escalier {i}',
                f"{v['nombre']} × ({_f(paillasse,4)} paillasse + {_f(marches,4)} marches) + {_f(paliers,4)} paliers", 'm³')
        beton_par_cat['escaliers'] += vol

    # --- Béton de propreté ------------------------------------------------
    sem, lon = lignes_ok['semelles'], lignes_ok['longrines']
    if sem or (lon and oui(P.get('proprete_sous_longrines'))):
        ep, err1 = param('proprete_epaisseur')
        deb, err2 = param('proprete_debord', obligatoire=False)
        deb = deb or 0.0
        if err1 or err2:
            manque[P_PROPRETE] += [e for e in (err1, err2) if e]
        else:
            for i, v in sem:
                s = v['nombre'] * (v['a'] + 2 * deb) * (v['b'] + 2 * deb) * ep
                ajouter(P_PROPRETE, s, 'semelles', i, f"Sous {v['repere'] or 'semelle'}",
                        f"{v['nombre']} × ({_f(v['a'],2)} + 2×{_f(deb,2)}) × ({_f(v['b'],2)} + 2×{_f(deb,2)}) × {_f(ep,2)}", 'm³')
            if oui(P.get('proprete_sous_longrines')):
                for i, v in lon:
                    s = v['nombre'] * v['longueur'] * (v['b'] + 2 * deb) * ep
                    ajouter(P_PROPRETE, s, 'longrines', i, f"Sous {v['repere'] or 'longrine'}",
                            f"{v['nombre']} × {_f(v['longueur'],2)} × ({_f(v['b'],2)} + 2×{_f(deb,2)}) × {_f(ep,2)}", 'm³')

    # --- Fouilles ---------------------------------------------------------
    sl, err_s = param('fouille_surlargeur', obligatoire=False)
    sl = sl or 0.0
    if err_s:
        manque[P_FOUILLES].append(err_s)
    if sem:
        prof, err = param('fouille_profondeur_semelles')
        if err:
            manque[P_FOUILLES].append(err + ' (fouilles des semelles non calculées)')
        elif not err_s:
            for i, v in sem:
                vol = v['nombre'] * (v['a'] + 2 * sl) * (v['b'] + 2 * sl) * prof
                ajouter(P_FOUILLES, vol, 'semelles', i, f"Fouille {v['repere'] or 'semelle'}",
                        f"{v['nombre']} × ({_f(v['a'],2)} + 2×{_f(sl,2)}) × ({_f(v['b'],2)} + 2×{_f(sl,2)}) × {_f(prof,2)}", 'm³')
    if lon:
        prof_l, err = param('fouille_profondeur_longrines', obligatoire=False)
        if err:
            manque[P_FOUILLES].append(err)
        elif prof_l and not err_s:
            for i, v in lon:
                vol = v['nombre'] * v['longueur'] * (v['b'] + 2 * sl) * prof_l
                ajouter(P_FOUILLES, vol, 'longrines', i, f"Rigole {v['repere'] or 'longrine'}",
                        f"{v['nombre']} × {_f(v['longueur'],2)} × ({_f(v['b'],2)} + 2×{_f(sl,2)}) × {_f(prof_l,2)}", 'm³')
    for i, v in lignes_ok['terrassements']:
        vol = v['nombre'] * v['longueur'] * v['largeur'] * v['profondeur']
        ajouter(P_FOUILLES, vol, 'terrassements', i, v['designation'] or f'Terrassement {i}',
                f"{v['nombre']} × {_f(v['longueur'],2)} × {_f(v['largeur'],2)} × {_f(v['profondeur'],2)}", 'm³')

    # --- Coffrage ---------------------------------------------------------
    if oui(P.get('coffrer_semelles')):
        for i, v in sem:
            s = v['nombre'] * 2 * (v['a'] + v['b']) * v['h']
            ajouter(P_COFFRAGE, s, 'semelles', i, f"Semelle {v['repere']}", f"{v['nombre']} × 2 × ({_f(v['a'],2)} + {_f(v['b'],2)}) × {_f(v['h'],2)}", 'm²')
    if oui(P.get('coffrer_longrines')):
        for i, v in lon:
            s = v['nombre'] * 2 * v['h'] * v['longueur']
            ajouter(P_COFFRAGE, s, 'longrines', i, f"Longrine {v['repere']}", f"{v['nombre']} × 2 × {_f(v['h'],2)} × {_f(v['longueur'],2)}", 'm²')
    for i, v in lignes_ok['poteaux']:
        s = v['nombre'] * 2 * (v['a'] + v['b']) * v['hauteur']
        ajouter(P_COFFRAGE, s, 'poteaux', i, f"Poteau {v['repere']} {v['niveau']}".strip(),
                f"{v['nombre']} × 2 × ({_f(v['a'],2)} + {_f(v['b'],2)}) × {_f(v['hauteur'],2)}", 'm²')
    for i, v in lignes_ok['poutres']:
        s = v['nombre'] * v['longueur'] * (v['b'] + 2 * v['h'])
        ajouter(P_COFFRAGE, s, 'poutres', i, f"Poutre {v['repere']} {v['niveau']}".strip(),
                f"{v['nombre']} × {_f(v['longueur'],2)} × ({_f(v['b'],2)} + 2×{_f(v['h'],2)})", 'm²')
    for i, v in lignes_ok['dalles']:
        if '_nette' in v and not (v['type'] or '').lower().startswith('hourdis'):
            ajouter(P_COFFRAGE, v['_nette'], 'dalles', i, f"Sous-face dalle {v['niveau']}".strip(),
                    f"{_f(v['surface'],2)} − {_f(v['tremies'],2)}", 'm²')
    for i, v in lignes_ok['voiles']:
        brute = v['nombre'] * v['longueur'] * v['hauteur']
        if v['ouvertures'] < brute:
            s = 2 * (brute - v['ouvertures'])
            ajouter(P_COFFRAGE, s, 'voiles', i, f"Voile {v['repere']} (2 faces)",
                    f"2 × ({v['nombre']} × {_f(v['longueur'],2)} × {_f(v['hauteur'],2)} − {_f(v['ouvertures'],2)})", 'm²')
    for i, v in lignes_ok['escaliers']:
        s = v['nombre'] * (v['largeur'] * v['longueur'] + v['marches'] * v['hauteur_marche'] * v['largeur']) + v['paliers']
        ajouter(P_COFFRAGE, s, 'escaliers', i, f"Escalier {v['repere']}",
                f"{v['nombre']} × ({_f(v['largeur'],2)} × {_f(v['longueur'],2)} + {v['marches']} × {_f(v['hauteur_marche'],2)} × {_f(v['largeur'],2)}) + {_f(v['paliers'],2)}", 'm²')

    # --- Acier ------------------------------------------------------------
    for i, v in lignes_ok['aciers']:
        r = calc_acier(v['diametre'], v['nb_elements'], v['barres'], v['longueur'])
        if r.poids_total_kg is None:
            erreurs.append(('Acier (nomenclature)', i, r.erreur))
            manque[P_ACIER].append(f'ligne {i} ignorée ({r.erreur})')
            continue
        ajouter(P_ACIER, r.poids_total_kg, 'aciers', i, f"{v['element']} HA{v['diametre']:g}".strip(),
                f"{v['nb_elements']} × {v['barres']} × {_f(v['longueur'],2)} m × {_f(math.pi/4*(v['diametre']/1000)**2*7850,3)} kg/m", 'kg')
    for cat in CATEGORIES_RATIO:
        ratio, err = param('ratio_acier_' + cat, obligatoire=False)
        if err:
            manque[P_ACIER].append(err)
        elif ratio and beton_par_cat[cat] > 0:
            ajouter(P_ACIER, ratio * beton_par_cat[cat], cat, 0, f"{CATEGORIES[cat]['titre']} (ratio)",
                    f"{_f(beton_par_cat[cat],3)} m³ × {_f(ratio,1)} kg/m³", 'kg')

    # --- Assainissement ---------------------------------------------------
    for i, v in lignes_ok['reseaux']:
        ajouter(P_RESEAUX, v['longueur'], 'reseaux', i, f"{v['designation']} Ø{v['diametre']}".strip(' Ø'),
                f"{_f(v['longueur'],2)} ml", 'ml')
    for i, v in lignes_ok['regards']:
        ajouter(P_REGARDS, v['nombre'], 'regards', i, v['designation'] or f'Regard {i}', f"{v['nombre']} u", 'u')

    postes = {}
    for p in TOUS_POSTES:
        if compte[p]:
            q = round(acc[p], 3 if p != P_REGARDS else 0)
            etat = f'MÉTRÉ ASSISTÉ — {compte[p]} ligne(s) de calcul sur données saisies/validées'
            if manque[p]:
                etat += ' ; ATTENTION : ' + ' ; '.join(manque[p][:3])
            postes[p] = {'quantite': q, 'etat': etat, 'lignes': compte[p], 'manque': manque[p]}
        else:
            postes[p] = {'quantite': None, 'etat': '', 'lignes': 0, 'manque': manque[p]}
    return {'postes': postes, 'detail': detail, 'erreurs': erreurs,
            'beton_par_categorie': {k: round(v, 3) for k, v in beton_par_cat.items()}}


# ------------------------- reprise des données lues ------------------------
def depuis_analyse(analysis, existant=None):
    """Pré-remplit les semelles à partir de l'analyse automatique (à vérifier).

    Seules les semelles dont les dimensions ont été lues sont reprises ; le
    nombre lu sur plan est indicatif et doit être contrôlé par le métreur.
    Un nombre lu par OCR (plan ou tableau scanné) n'est pas pré-rempli : il est
    proposé dans `nombre_lu` et la ligne reste incomplète jusqu'à confirmation.
    Les repères déjà saisis ne sont pas écrasés.
    """
    data = normaliser(existant)
    deja = {_texte(r.get('repere')).upper() for r in data['semelles']}
    ajout = 0
    analysis = analysis or {}
    fusion = {}
    ordre = []
    for r in (analysis.get('semelles', []) or []) + (analysis.get('semelles_general', []) or []):
        rep = _texte(r.get('repere'))
        if not rep:
            continue
        key = rep.upper()
        if key not in fusion:
            fusion[key] = {'repere': rep, 'a': None, 'b': None, 'h': None, 'n': None, 'n_lu': None,
                           'nature': '', 'source': '', 'statut': ''}
            ordre.append(key)
        f = fusion[key]
        for k in ('a', 'b', 'h'):
            if f[k] is None and r.get(k) is not None:
                f[k] = r.get(k)
        for champ, lecture, nature, nature_ocr in (
                ('nombre', 'nombre_lecture', 'nombre lu', 'nombre lu par OCR : {n}, à confirmer'),
                ('comptage_graphique', 'comptage_lecture', 'comptage plan indicatif',
                 'compté sur le plan scanné : {n}, à confirmer')):
            if f['n'] is not None or f['n_lu'] is not None or r.get(champ) in (None, ''):
                continue
            if r.get(lecture) == 'OCR':
                f['n_lu'], f['nature'] = r.get(champ), nature_ocr.format(n=r.get(champ))
            else:
                f['n'], f['nature'] = r.get(champ), nature
        f['source'] = f['source'] or _texte(r.get('source'))
        if 'VARIABLE' in _texte(r.get('statut')).upper():
            f['statut'] = 'épaisseur variable : saisir H moyenne'
    for key in ordre:
        f = fusion[key]
        if key in deja or f['a'] is None or f['b'] is None:
            continue

        def fmt(x):
            return '' if x is None else f'{float(x):g}'
        note = ' ; '.join(x for x in (f['nature'] or 'nombre à compter', f['statut']) if x)
        ligne = {'repere': f['repere'], 'nombre': fmt(f['n']), 'a': fmt(f['a']),
                 'b': fmt(f['b']), 'h': fmt(f['h']),
                 'source': f"Lu sur plan ({note}) — À VÉRIFIER — {f['source']}"[:240]}
        if f['n'] is None and f['n_lu'] is not None:
            ligne['nombre_lu'] = fmt(f['n_lu'])
        data['semelles'].append(ligne)
        ajout += 1
    return data, ajout


def indices_lus(analysis):
    """Sections et armatures lues sur les plans, affichées comme aide (non affectées)."""
    out = {}
    pages = {'fond': [], 'plancher': [], 'arm': []}
    for x in (analysis or {}).get('indices_techniques', []) or []:
        lab = f"p.{x.get('page')} : {x.get('notations')}"
        if x.get('nature') == 'ARMATURE_BRUTE':
            pages['arm'].append(lab)
        elif x.get('type_page') == 'PLAN_PLANCHER':
            pages['plancher'].append(lab)
        elif x.get('type_page') in ('PLAN_FONDATIONS', 'AUTRE_NOMENCLATURE'):
            pages['fond'].append(lab)
    if pages['fond']:
        out['longrines'] = out['poteaux'] = 'Sections lues sur plans de fondations (cm, à affecter) — ' + ' | '.join(pages['fond'])
    if pages['plancher']:
        out['poutres'] = 'Sections lues sur plans de plancher (cm, à affecter) — ' + ' | '.join(pages['plancher'])
    if pages['arm']:
        out['aciers'] = 'Armatures lues (nombre × Ø, longueurs à relever) — ' + ' | '.join(pages['arm'][:8])
    return out
