"""Chemins de l'application, identiques en mode Python et en mode .exe (PyInstaller)."""
from __future__ import annotations
import sys
from pathlib import Path


def app_dir() -> Path:
    """Dossier du programme : à côté de main.py, ou à côté de AI_METRE_MAROC.exe."""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    # Ce fichier est dans agent_metre/ : le dossier du programme est le parent.
    return Path(__file__).resolve().parent.parent


def user_dir() -> Path:
    """Dossier de données de l'utilisateur (prix, projets, exports), toujours accessible en écriture."""
    root = Path.home() / 'Documents' / 'Agent IA Metre Gros Oeuvre'
    root.mkdir(parents=True, exist_ok=True)
    return root


def exports_dir() -> Path:
    folder = user_dir() / 'exports'
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def tesseract_candidates() -> list[str]:
    base = app_dir()
    return [str(base / 'Tesseract-OCR' / 'tesseract.exe'),
            str(base / '_internal' / 'Tesseract-OCR' / 'tesseract.exe')]
