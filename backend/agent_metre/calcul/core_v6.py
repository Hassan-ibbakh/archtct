"""Calculs d'avant-métré brut par ouvrage. Aucune déduction implicite.

Dimensions conventionnelles : poteau (section A×B, hauteur H), poutre et
longrine (longueur L, largeur B, hauteur H), dalle (longueur L, largeur B,
épaisseur E), voile (longueur L, hauteur H, épaisseur E), escalier (volume
manuel issu d'un détail explicite). Toutes les unités sont en mètres.
"""
from dataclasses import dataclass
from math import isfinite

TYPES = {
    'Poteau': ('A (m)', 'B (m)', 'H (m)', 'section × hauteur'),
    'Poutre': ('L (m)', 'B (m)', 'H (m)', 'longueur × section'),
    'Longrine': ('L (m)', 'B (m)', 'H (m)', 'longueur × section'),
    'Dalle pleine': ('L (m)', 'B (m)', 'E (m)', 'surface × épaisseur'),
    'Voile': ('L (m)', 'H (m)', 'E (m)', 'longueur × hauteur × épaisseur'),
}

@dataclass(frozen=True)
class Resultat:
    volume_beton_m3: float | None
    coffrage_m2: float | None
    erreur: str


def positive_number(value):
    try:
        result = float(str(value).strip().replace(',', '.'))
        return result if isfinite(result) and result > 0 else None
    except (ValueError, TypeError):
        return None


def calc_ouvrage(kind, quantite, a, b, c, coffrage=''):
    """Calcul brut vérifiable; coffrage facultatif et selon convention explicite.

    Coffrage : '4 faces' poteau; '3 faces' poutre/longrine;
    'sous-face' dalle; '2 faces' voile. Sans choix explicite : None.
    """
    if kind not in TYPES:
        return Resultat(None, None, 'Type non pris en charge')
    n, x, y, z = [positive_number(v) for v in (quantite, a, b, c)]
    if any(v is None for v in (n, x, y, z)) or not float(n).is_integer():
        return Resultat(None, None, 'Quantité entière et 3 dimensions positives requises')
    if n > 100000 or any(v > 1000 for v in (x, y, z)):
        return Resultat(None, None, 'Valeurs excessives à vérifier')
    volume = round(n*x*y*z, 6)
    surf = None
    if coffrage:
        if kind == 'Poteau' and coffrage == '4 faces':
            surf = n * 2*(x+y)*z
        elif kind in ('Poutre', 'Longrine') and coffrage == '3 faces':
            surf = n * (x*y + 2*x*z)
        elif kind == 'Dalle pleine' and coffrage == 'sous-face':
            surf = n * x*y
        elif kind == 'Voile' and coffrage == '2 faces':
            surf = n * 2*x*y
        else:
            return Resultat(volume, None, 'Convention de coffrage incompatible')
        surf=round(surf,6)
    return Resultat(volume, surf, '')
