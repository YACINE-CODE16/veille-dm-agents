"""Contrats de données entre les agents.

Chaque agent lit et écrit des tableaux dont les colonnes sont fixées ici.
Un agent qui produit une ligne mal formée est arrêté tout de suite, au lieu de casser l'étape suivante.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
# La démo écrit dans demo_run/ pour ne jamais toucher aux vraies données.
DATA = Path(os.environ.get("VEILLE_DATA", ROOT / "data"))
OUTPUT = Path(os.environ.get("VEILLE_OUTPUT", ROOT / "output"))

# Sortie de l'agent 1 (scraper) : une ligne = une information trouvée dans une source.
RAW_COLUMNS = [
    "cycle",          # identifiant du cycle, AAAA-MM-JJ
    "collecte_le",    # date de collecte
    "source",         # nom de la source (config/sources.yaml)
    "type_source",    # magazine | site_fabricant | salon
    "url",            # lien vérifiable, obligatoire
    "marque",         # tel qu'écrit dans la source
    "produit",        # tel qu'écrit dans la source
    "categorie",      # tel qu'écrit dans la source
    "annonce",        # nature de l'annonce, en texte libre
    "date_annonce",   # format libre, normalisé par l'agent 2
    "extrait",        # phrase de la source, 300 caractères max
]

REQUIRED_RAW = ["source", "url", "marque", "produit"]

# Sortie de l'agent 2 (normaliseur) : données propres, lues par Power BI et par l'agent 3.
CLEAN_COLUMNS = [
    "cycle",
    "marque",
    "role",           # representee | concurrent
    "produit",
    "categorie",
    "type_annonce",
    "date_annonce",   # AAAA-MM-JJ
    "source",
    "url",
    "nb_sources",     # nombre de sources ayant relayé la même information
    "est_nouveau",    # produit jamais vu dans l'historique
]


class LigneInvalide(ValueError):
    pass


def valider_brute(ligne: dict) -> dict:
    """Vérifie une ligne produite par le scraper et la complète."""
    manquants = [c for c in REQUIRED_RAW if not str(ligne.get(c, "")).strip()]
    if manquants:
        raise LigneInvalide(f"champs obligatoires manquants {manquants} : {ligne}")
    if not str(ligne["url"]).startswith(("http://", "https://")):
        raise LigneInvalide(f"URL invalide : {ligne['url']}")
    propre = {c: str(ligne.get(c, "") or "").strip() for c in RAW_COLUMNS}
    propre["extrait"] = propre["extrait"][:300]
    return propre
