"""Rendu d'une page de plan en image PNG pour la visionneuse du navigateur."""
from __future__ import annotations

from pathlib import Path

import pymupdf


def nombre_pages(chemin: Path) -> int:
    with pymupdf.open(str(chemin)) as doc:
        return max(1, len(doc))


def page_png(chemin: Path, page: int, largeur: int) -> bytes:
    """page : numéro à partir de 1 ; largeur : largeur voulue en pixels (bornée)."""
    largeur = max(200, min(int(largeur), 4000))
    with pymupdf.open(str(chemin)) as doc:
        if not 1 <= page <= len(doc):
            raise IndexError(page)
        p = doc[page - 1]
        zoom = largeur / max(p.rect.width, 1)
        return p.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False).tobytes('png')
