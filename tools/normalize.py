"""Normalisation des lignes brutes (outil piloté par l'agent 2).

Ce que fait l'outil, de façon déterministe :
  1. rattache chaque marque et chaque catégorie au référentiel (alias, accents, casse) ;
  2. classe l'annonce (lancement, mise à jour, autorisation, salon, retrait) ;
  3. met toutes les dates au format AAAA-MM-JJ ;
  4. fusionne les doublons (même produit, même annonce relayée par plusieurs sources) ;
  5. repère les vraies nouveautés par rapport à l'historique Power BI.

Ce qu'il ne sait pas rattacher part dans data/a_verifier_<cycle>.csv : c'est là que l'agent
(puis l'orchestrateur) intervient. Le LLM ne traite que les cas ambigus.

    python -m tools.normalize --cycle 2026-12-14
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from datetime import date, datetime

import yaml

from tools import sheet
from tools.schema import CLEAN_COLUMNS, CONFIG, DATA

MOIS = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
}


def cle(texte: str) -> str:
    """Forme de comparaison : minuscules, sans accents, sans ponctuation."""
    t = unicodedata.normalize("NFKD", str(texte)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def cle_produit(texte: str) -> str:
    return cle(texte).replace(" ", "")


class Referentiel:
    def __init__(self, path=CONFIG / "referentiel.yaml"):
        ref = yaml.safe_load(open(path, encoding="utf-8"))
        self.roles = {m: v.get("role", "concurrent") for m, v in ref["marques"].items()}
        self.marques = self._index(ref["marques"])
        self.categories = self._index(ref["categories"])
        self.types = {t: [cle(a) for a in alias] for t, alias in ref["types_annonce"].items()}

    @staticmethod
    def _index(bloc: dict) -> dict[str, str]:
        index = {}
        for canon, v in bloc.items():
            index[cle(canon)] = canon
            for a in v.get("alias", []):
                index[cle(a)] = canon
        return index

    @staticmethod
    def _chercher(index: dict[str, str], valeur: str) -> str | None:
        k = cle(valeur)
        if k in index:
            return index[k]
        # alias contenu dans le texte (« Medivia Healthcare France » → Medivia)
        candidats = [canon for alias, canon in index.items() if alias and re.search(rf"\b{alias}\b", k)]
        return candidats[0] if len(set(candidats)) == 1 else None

    def marque(self, v: str) -> str | None:
        return self._chercher(self.marques, v)

    def categorie(self, v: str) -> str | None:
        return self._chercher(self.categories, v)

    def type_annonce(self, v: str) -> str:
        k = cle(v)
        for t, alias in self.types.items():
            if any(re.search(rf"\b{a}\b", k) for a in alias):
                return t
        return "Autre"


def date_iso(v: str, defaut: str) -> str:
    v = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(v, fmt).date().isoformat()
        except ValueError:
            pass
    m = re.match(r"(\d{1,2})?\s*([a-zA-Zéû]+)\s+(\d{4})", cle(v))
    if m and m.group(2) in MOIS:
        return date(int(m.group(3)), MOIS[m.group(2)], int(m.group(1) or 1)).isoformat()
    return defaut


def produits_connus(sauf_cycle: str) -> set[tuple[str, str]]:
    """Produits déjà vus lors des cycles précédents (le cycle en cours est exclu, pour pouvoir le relancer)."""
    hist = DATA / "powerbi" / "veille_historique.csv"
    if not hist.exists():
        return set()
    with hist.open(newline="", encoding="utf-8") as f:
        return {(r["marque"], cle_produit(r["produit"])) for r in csv.DictReader(f) if r["cycle"] != sauf_cycle}


def normaliser(cycle: str) -> dict:
    ref = Referentiel()
    brutes = sheet.lignes_du_cycle(cycle)
    deja_vus = produits_connus(sauf_cycle=cycle)

    groupes: dict[tuple, dict] = {}
    a_verifier = []
    for l in brutes:
        marque, categorie = ref.marque(l["marque"]), ref.categorie(l["categorie"])
        if not marque or not categorie:
            a_verifier.append({**l, "probleme": "marque inconnue" if not marque else "catégorie inconnue"})
            continue
        type_annonce = ref.type_annonce(l["annonce"])
        k = (marque, cle_produit(l["produit"]), type_annonce)
        d = date_iso(l["date_annonce"], defaut=l["collecte_le"])
        if k in groupes:  # même information relayée par une autre source
            g = groupes[k]
            g["nb_sources"] += 1
            if d < g["date_annonce"]:
                g.update(date_annonce=d, source=l["source"], url=l["url"])
            continue
        groupes[k] = {
            "cycle": cycle, "marque": marque, "role": ref.roles[marque],
            "produit": l["produit"].strip(), "categorie": categorie, "type_annonce": type_annonce,
            "date_annonce": d, "source": l["source"], "url": l["url"], "nb_sources": 1,
            "est_nouveau": (marque, cle_produit(l["produit"])) not in deja_vus,
        }

    propres = sorted(groupes.values(), key=lambda r: (r["marque"], r["date_annonce"]))
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / f"clean_{cycle}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CLEAN_COLUMNS)
        w.writeheader()
        w.writerows(propres)
    with (DATA / f"a_verifier_{cycle}.csv").open("w", newline="", encoding="utf-8") as f:
        cols = ["probleme", "source", "marque", "produit", "categorie", "url"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(a_verifier)

    return {
        "cycle": cycle,
        "lignes_brutes": len(brutes),
        "lignes_propres": len(propres),
        "doublons_fusionnes": len(brutes) - len(propres) - len(a_verifier),
        "nouveautes": len({(r["marque"], cle_produit(r["produit"])) for r in propres if r["est_nouveau"]}),
        "a_verifier": len(a_verifier),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Normalise les lignes brutes d'un cycle")
    p.add_argument("--cycle", required=True)
    print(json.dumps(normaliser(p.parse_args().cycle), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
