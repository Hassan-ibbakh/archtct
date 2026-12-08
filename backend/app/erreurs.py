"""Messages d'erreur de saisie en français (Pydantic les produit en anglais)."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

# Noms des champs de l'API, tels que l'utilisateur les voit dans l'interface.
LIBELLES = {
    'email': 'E-mail', 'mot_de_passe': 'Mot de passe', 'nom': 'Nom', 'entreprise': 'Entreprise',
    'description': 'Description', 'jeton': 'Lien de réinitialisation', 'jours': 'Durée',
    'offre': 'Offre', 'periodicite': 'Périodicité', 'paiement': 'Paiement', 'montant_ttc': 'Montant TTC',
    'mode': 'Mode de paiement', 'date_paiement': 'Date de réception', 'reference': 'Référence',
    'numero_facture': 'N° de facture', 'motif': 'Motif', 'fichiers': 'Fichiers', 'taille': 'Taille',
    'chemin': 'Fichier', 'prix': 'Prix', 'page': 'Page', 'largeur': 'Largeur',
    'actuel': 'Mot de passe actuel', 'nouveau': 'Nouveau mot de passe', 'ice': 'ICE', 'adresse': 'Adresse',
    'ville': 'Ville', 'telephone': 'Téléphone',
}
_EMPLACEMENTS = {'body', 'query', 'path', 'header', 'cookie'}


def _pluriel(n: Any, mot: str) -> str:
    return f"{n} {mot}{'s' if isinstance(n, int) and n > 1 else ''}"


def _message(e: dict) -> str:
    t, ctx = e.get('type', ''), e.get('ctx') or {}
    if t in ('value_error', 'assertion_error'):
        # Message écrit en français dans nos validateurs ; Pydantic le préfixe en anglais.
        return str(e.get('msg', '')).split(', ', 1)[-1]
    return {
        'missing': 'obligatoire',
        'string_too_short': f"{_pluriel(ctx.get('min_length'), 'caractère')} minimum",
        'string_too_long': f"{_pluriel(ctx.get('max_length'), 'caractère')} maximum",
        'too_short': f"{_pluriel(ctx.get('min_length'), 'élément')} minimum",
        'too_long': f"{_pluriel(ctx.get('max_length'), 'élément')} maximum",
        'greater_than_equal': f"doit être supérieur ou égal à {ctx.get('ge')}",
        'greater_than': f"doit être supérieur à {ctx.get('gt')}",
        'less_than_equal': f"doit être inférieur ou égal à {ctx.get('le')}",
        'less_than': f"doit être inférieur à {ctx.get('lt')}",
        'int_parsing': 'nombre entier attendu', 'int_type': 'nombre entier attendu',
        'int_from_float': 'nombre entier attendu',
        'float_parsing': 'nombre attendu', 'float_type': 'nombre attendu', 'finite_number': 'nombre attendu',
        'decimal_parsing': 'nombre attendu', 'decimal_type': 'nombre attendu',
        'date_parsing': 'date invalide (AAAA-MM-JJ)', 'date_from_datetime_parsing': 'date invalide (AAAA-MM-JJ)',
        'date_type': 'date invalide (AAAA-MM-JJ)', 'datetime_parsing': 'date invalide',
        'bool_parsing': 'oui ou non attendu', 'bool_type': 'oui ou non attendu',
        'string_type': 'texte attendu', 'string_pattern_mismatch': 'valeur non autorisée',
        'literal_error': 'valeur non autorisée', 'enum': 'valeur non autorisée',
        'list_type': 'liste attendue', 'dict_type': 'format invalide', 'model_type': 'format invalide',
        'model_attributes_type': 'format invalide', 'json_invalid': 'requête illisible (JSON invalide)',
        'json_type': 'requête illisible (JSON invalide)', 'extra_forbidden': 'champ non prévu',
    }.get(t, 'valeur invalide')


def _champ(loc: Sequence[Any]) -> str:
    noms = [str(x) for x in loc if isinstance(x, str) and x not in _EMPLACEMENTS]
    if not noms:
        return ''
    dernier = noms[-1]
    return LIBELLES.get(dernier, dernier.replace('_', ' ').capitalize())


def erreurs_de_validation(erreurs: Sequence[dict]) -> list[dict]:
    """[{champ, message}] lisibles, sans doublon, dans l'ordre des erreurs."""
    vues, sortie = set(), []
    for e in erreurs:
        item = {'champ': _champ(e.get('loc') or ()), 'message': _message(e)}
        if (item['champ'], item['message']) not in vues:
            vues.add((item['champ'], item['message']))
            sortie.append(item)
    return sortie
