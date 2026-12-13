"""Démo hors ligne : rejoue un cycle complet sans réseau et sans appel à Claude.

Les sorties des agents (ce que le scraper aurait trouvé, la synthèse que le reporter aurait écrite)
sont remplacées par les fichiers de demo/. Tout le reste est le vrai code du projet :
contrôle du Sheet, normalisation, historique Power BI, génération du PowerPoint.

    python scripts/demo.py            # avec un rythme lisible pendant une présentation
    python scripts/demo.py --rapide   # sans pauses
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "demo_run"
os.environ["VEILLE_DATA"] = str(RUN / "data")
os.environ["VEILLE_OUTPUT"] = str(RUN / "output")
sys.path.insert(0, str(ROOT))

from tools import build_report, normalize, powerbi, sheet  # noqa: E402

CYCLES_PASSES = ["2026-11-16", "2026-11-30"]
CYCLE = "2026-12-14"

O, B, G, D, R = "\033[38;5;214m", "\033[38;5;75m", "\033[38;5;114m", "\033[2m", "\033[0m"
PAUSE = 0.6


def dire(qui: str, texte: str, couleur: str = "") -> None:
    print(f"{couleur}{qui:<28}{R} {texte}")
    time.sleep(PAUSE)


def charger(nom: str) -> list[dict]:
    return json.load(open(ROOT / "demo" / nom, encoding="utf-8"))


def main() -> None:
    global PAUSE
    p = argparse.ArgumentParser()
    p.add_argument("--rapide", action="store_true")
    if p.parse_args().rapide:
        PAUSE = 0

    shutil.rmtree(RUN, ignore_errors=True)

    # Historique : deux cycles déjà passés, pour que l'évolution des gammes ait un sens.
    print(f"{D}Préparation : rejeu silencieux des cycles {', '.join(CYCLES_PASSES)}…{R}")
    for c in CYCLES_PASSES:
        sheet.append(c, charger(f"scraper_{c}.json"))
        normalize.normaliser(c)
        powerbi.mettre_a_jour(c)
    print()

    dire("[Tâche planifiée]", f"cron → scripts/run_cycle.sh  (cycle {CYCLE})", D)
    dire("[Orchestrateur · Opus]", "Lecture de CLAUDE.md, plan du cycle en 3 délégations", O)

    # Agent 1
    dire("[Orchestrateur · Opus]", "→ délègue au sous-agent « scraper »", O)
    brutes = charger(f"scraper_{CYCLE}.json")
    dire("[Scraper · Sonnet]", f"{len(brutes)} informations trouvées dans 6 sources", B)
    n, rejets = sheet.append(CYCLE, brutes)
    dire("[tools.sheet]", f"{n} lignes ajoutées au Sheet, {len(rejets)} rejetée(s) par le contrôle de schéma", G)
    for r in rejets:
        dire("", f"{D}↳ {r[:90]}…{R}")
    st = sheet.stats(CYCLE)
    dire("[Orchestrateur · Opus]", f"Contrôle 1 ✓  {st['lignes']} lignes, toutes les sources ont répondu", O)

    # Agent 2
    dire("[Orchestrateur · Opus]", "→ délègue au sous-agent « normaliseur »", O)
    res = normalize.normaliser(CYCLE)
    dire("[Normaliseur · Sonnet]", f"{res['lignes_brutes']} brutes → {res['lignes_propres']} propres · "
         f"{res['doublons_fusionnes']} doublons fusionnés · {res['nouveautes']} vraies nouveautés", B)
    with open(RUN / "data" / f"a_verifier_{CYCLE}.csv", encoding="utf-8") as f:
        a_verifier = list(csv.DictReader(f))
    for l in a_verifier:
        dire("[Normaliseur · Sonnet]", f"à vérifier : {l['marque']} / {l['produit']} ({l['probleme']})", B)
    dire("[Orchestrateur · Opus]", "Contrôle 2 : NeoVital Medical = nouvel entrant → proposition d'ajout au référentiel", O)
    dire("[Orchestrateur · Opus]", "Contrôle 2 : « télésurveillance » = nouvelle catégorie → question posée à l'utilisateur", O)
    pbi = powerbi.mettre_a_jour(CYCLE)
    dire("[tools.powerbi]", f"Historique Power BI : {pbi['cycles_en_historique']} cycles, +{pbi['lignes_ajoutees']} lignes", G)

    # Agent 3
    dire("[Orchestrateur · Opus]", "→ délègue au sous-agent « reporter »", O)
    (RUN / "output").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "demo" / f"synthese_{CYCLE}.json", RUN / "output" / f"synthese_{CYCLE}.json")
    dire("[Reporter · Sonnet]", "synthese.json écrite (points clés, par marque, à surveiller)", B)
    chemin = build_report.construire(CYCLE)
    dire("[tools.build_report]", f"PowerPoint généré : {Path(chemin).relative_to(ROOT)}", G)
    dire("[Orchestrateur · Opus]", "Contrôle 3 ✓  chaque nouveauté citée existe dans les données propres", O)
    dire("[Orchestrateur · Opus]", "Cycle terminé. Compte rendu prêt pour l'utilisateur.", O)


if __name__ == "__main__":
    main()
