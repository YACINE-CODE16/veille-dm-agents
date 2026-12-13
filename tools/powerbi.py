"""Jeu de données lu par le rapport Power BI.

Power BI se connecte au dossier data/powerbi/ (en production : dossier synchronisé OneDrive /
SharePoint, actualisation planifiée). Deux tables :

- veille_historique.csv   : toutes les lignes propres, cycle après cycle (on n'efface jamais un cycle passé) ;
- gammes_par_marque.csv   : pour chaque cycle, la taille de la gamme connue par marque et catégorie,
                            ce qui donne la courbe « évolution des gammes » dans Power BI.

    python -m tools.powerbi --cycle 2026-12-14
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict

from tools.normalize import cle_produit
from tools.schema import CLEAN_COLUMNS, DATA

PBI = DATA / "powerbi"
HIST = PBI / "veille_historique.csv"
GAMMES = PBI / "gammes_par_marque.csv"


def _lire(path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _ecrire(path, lignes, colonnes) -> None:
    PBI.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


def mettre_a_jour(cycle: str) -> dict:
    nouvelles = _lire(DATA / f"clean_{cycle}.csv")
    # Relancer un cycle remplace ce cycle-là, jamais les précédents.
    historique = [r for r in _lire(HIST) if r["cycle"] != cycle] + nouvelles
    historique.sort(key=lambda r: (r["cycle"], r["marque"]))
    _ecrire(HIST, historique, CLEAN_COLUMNS)

    # Taille de gamme : produits distincts vus jusqu'au cycle inclus, moins ceux retirés du marché.
    vus: dict[tuple, set] = defaultdict(set)
    gammes = []
    for c in sorted({r["cycle"] for r in historique}):
        du_cycle = [r for r in historique if r["cycle"] == c]
        for r in du_cycle:
            if r["type_annonce"] != "Retrait":
                vus[(r["marque"], r["categorie"])].add(cle_produit(r["produit"]))
        for r in du_cycle:
            if r["type_annonce"] == "Retrait":
                vus[(r["marque"], r["categorie"])].discard(cle_produit(r["produit"]))
        for (marque, categorie), produits in sorted(vus.items()):
            gammes.append({"cycle": c, "marque": marque, "categorie": categorie, "nb_produits": len(produits)})
    _ecrire(GAMMES, gammes, ["cycle", "marque", "categorie", "nb_produits"])

    return {"cycle": cycle, "lignes_ajoutees": len(nouvelles), "cycles_en_historique": len({r["cycle"] for r in historique})}


def main() -> None:
    p = argparse.ArgumentParser(description="Met à jour le jeu de données Power BI")
    p.add_argument("--cycle", required=True)
    print(json.dumps(mettre_a_jour(p.parse_args().cycle), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
