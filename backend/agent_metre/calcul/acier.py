"""Moteur local de calcul des masses d'acier suivant entrées vérifiées."""
from dataclasses import dataclass
from math import pi, isfinite

DENSITE_KG_M3 = 7850.0

@dataclass(frozen=True)
class AcierResult:
    longueur_unitaire_m: float | None
    longueur_totale_m: float | None
    poids_total_kg: float | None
    erreur: str


def _pos(v):
    try:
        x=float(str(v).strip().replace(',','.'))
        return x if isfinite(x) and x>0 else None
    except (ValueError, TypeError):return None


def calc_acier(diametre_mm, nb_elements, barres_par_element, longueur_droite_m,
               ajout_façonnage_m='0', recouvrement_m='0', nombre_recouvrements='0'):
    d,n,b,l=(_pos(v) for v in (diametre_mm,nb_elements,barres_par_element,longueur_droite_m))
    try:
        fac,rec,nbr=(float(str(v).strip().replace(',','.')) for v in
                     (ajout_façonnage_m,recouvrement_m,nombre_recouvrements))
    except (ValueError,TypeError):return AcierResult(None,None,None,'Façonnage / recouvrement invalide')
    if any(v is None for v in (d,n,b,l)):
        return AcierResult(None,None,None,'Diamètre, nombre et longueur positifs requis')
    if not all(isfinite(v) and v>=0 for v in (fac,rec,nbr)):
        return AcierResult(None,None,None,'Ajouts négatifs ou non finis')
    if not all(v.is_integer() for v in (n,b,nbr)):
        return AcierResult(None,None,None,'Nombres entiers requis')
    if d>80 or n>100000 or b>100000 or l>1000 or fac>1000 or rec>1000 or nbr>1000:
        return AcierResult(None,None,None,'Valeur excessive à vérifier')
    lu=l+fac+nbr*rec
    lt=n*b*lu
    mass=lt*pi/4*(d/1000)**2*DENSITE_KG_M3
    return AcierResult(round(lu,5),round(lt,5),round(mass,5),'')
