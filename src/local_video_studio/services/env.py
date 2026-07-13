from __future__ import annotations

from pathlib import Path


def load_env() -> bool:
    """Charge le fichier .env du répertoire courant dans l'environnement du processus.

    Retourne True si python-dotenv a pu être utilisé. Les variables déjà définies
    dans l'environnement ne sont pas écrasées (comportement par défaut de dotenv).
    """
    try:
        from dotenv import load_dotenv
    except ModuleNotFoundError:
        return False
    load_dotenv(Path.cwd() / ".env")
    return True
