"""Le « Sheet » : la table où l'agent 1 dépose les informations brutes.

- Par défaut (démo, tests) : un fichier CSV local, data/sheet_brut.csv.
- En production : un Google Sheet, si GOOGLE_SHEET_ID est défini
  (compte de service Google, bibliothèque gspread).

Utilisation par les agents :
    python -m tools.sheet append --cycle 2026-12-14 --json lignes.json
    python -m tools.sheet stats  --cycle 2026-12-14
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import Counter
from datetime import date

from tools.schema import DATA, RAW_COLUMNS, LigneInvalide, valider_brute

CSV_PATH = DATA / "sheet_brut.csv"


# --- Backends ---------------------------------------------------------------

class CsvBackend:
    def read(self) -> list[dict]:
        if not CSV_PATH.exists():
            return []
        with CSV_PATH.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def append(self, lignes: list[dict]) -> None:
        DATA.mkdir(parents=True, exist_ok=True)
        nouveau = not CSV_PATH.exists()
        with CSV_PATH.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=RAW_COLUMNS)
            if nouveau:
                w.writeheader()
            w.writerows(lignes)


class GoogleSheetBackend:
    """Même interface, branchée sur un Google Sheet (production)."""

    def __init__(self, sheet_id: str):
        import gspread  # importé seulement en production

        self.ws = gspread.service_account().open_by_key(sheet_id).sheet1
        if not self.ws.row_values(1):
            self.ws.append_row(RAW_COLUMNS)

    def read(self) -> list[dict]:
        return self.ws.get_all_records()

    def append(self, lignes: list[dict]) -> None:
        self.ws.append_rows([[l[c] for c in RAW_COLUMNS] for l in lignes])


def backend():
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    return GoogleSheetBackend(sheet_id) if sheet_id else CsvBackend()


# --- Opérations -------------------------------------------------------------

def append(cycle: str, lignes: list[dict]) -> tuple[int, list[str]]:
    ok, erreurs = [], []
    for l in lignes:
        l = {**l, "cycle": cycle, "collecte_le": l.get("collecte_le") or date.today().isoformat()}
        try:
            ok.append(valider_brute(l))
        except LigneInvalide as e:
            erreurs.append(str(e))
    if ok:
        backend().append(ok)
    return len(ok), erreurs


def lignes_du_cycle(cycle: str) -> list[dict]:
    return [l for l in backend().read() if str(l.get("cycle")) == cycle]


def stats(cycle: str) -> dict:
    lignes = lignes_du_cycle(cycle)
    return {
        "cycle": cycle,
        "lignes": len(lignes),
        "par_source": dict(Counter(l["source"] for l in lignes)),
        "par_type_source": dict(Counter(l["type_source"] for l in lignes)),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Lecture / écriture du Sheet brut")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("append")
    a.add_argument("--cycle", required=True)
    a.add_argument("--json", required=True, help="fichier JSON : liste de lignes")
    s = sub.add_parser("stats")
    s.add_argument("--cycle", required=True)
    args = p.parse_args()

    if args.cmd == "append":
        with open(args.json, encoding="utf-8") as f:
            n, erreurs = append(args.cycle, json.load(f))
        print(json.dumps({"ajoutees": n, "rejetees": erreurs}, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(stats(args.cycle), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
