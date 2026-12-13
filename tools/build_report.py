"""Génération du PowerPoint (outil appelé par l'agent 3).

L'agent écrit le contenu dans output/synthese_<cycle>.json ; ce module s'occupe de la forme.
Résultat : un rapport toujours identique dans sa structure, quel que soit le texte produit par le modèle.
Si config/template.pptx existe (le modèle habituel de l'entreprise), il sert de base.

    python -m tools.build_report --cycle 2026-12-14
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from tools.schema import CONFIG, DATA, OUTPUT

NAVY = RGBColor(0x0E, 0x1A, 0x2B)
AMBER = RGBColor(0xC9, 0x74, 0x1A)
BLUE = RGBColor(0x24, 0x57, 0xD6)
GREY = RGBColor(0x4A, 0x55, 0x68)
LIGHT = RGBColor(0xF6, 0xF7, 0xF4)
SERIES = [RGBColor(0x24, 0x57, 0xD6), RGBColor(0xC9, 0x74, 0x1A), RGBColor(0x1F, 0x8A, 0x70), RGBColor(0x8E, 0x44, 0xAD)]


def _lire(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _texte(slide, x, y, w, h, texte, taille=18, gras=False, couleur=NAVY, align=PP_ALIGN.LEFT):
    tf = slide.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap = True
    lignes = texte if isinstance(texte, list) else [texte]
    for i, t in enumerate(lignes):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text, p.alignment = t, align
        p.font.size, p.font.bold, p.font.color.rgb = Pt(taille), gras, couleur
        p.space_after = Pt(8)
    return tf


def _titre(slide, texte, sous_titre=None):
    _texte(slide, Inches(0.6), Inches(0.4), Inches(12), Inches(0.8), texte, 30, True)
    if sous_titre:
        _texte(slide, Inches(0.6), Inches(1.05), Inches(12), Inches(0.5), sous_titre, 14, couleur=GREY)


def construire(cycle: str) -> str:
    synthese = json.load(open(OUTPUT / f"synthese_{cycle}.json", encoding="utf-8"))
    lignes = _lire(DATA / f"clean_{cycle}.csv")
    gammes = _lire(DATA / "powerbi" / "gammes_par_marque.csv")

    template = CONFIG / "template.pptx"
    prs = Presentation(str(template)) if template.exists() else Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    vide = prs.slide_layouts[6]

    # 1. Couverture
    s = prs.slides.add_slide(vide)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = NAVY
    _texte(s, Inches(0.8), Inches(2.4), Inches(11.5), Inches(1.6), synthese["titre"], 40, True, LIGHT)
    _texte(s, Inches(0.8), Inches(4.1), Inches(11.5), Inches(0.6),
           "Rapport généré automatiquement par les agents de veille · à relire avant diffusion", 16, couleur=AMBER)

    # 2. Points clés + chiffres du cycle
    s = prs.slides.add_slide(vide)
    _titre(s, "L’essentiel du cycle")
    nouveautes, deja = [], set()
    for l in lignes:  # un produit nouveau peut apparaître sur plusieurs annonces (lancement + salon)
        k = (l["marque"], l["produit"].lower())
        if l["est_nouveau"] == "True" and k not in deja:
            deja.add(k)
            nouveautes.append(l)
    kpis = [(str(len(lignes)), "informations retenues"), (str(len(nouveautes)), "produits nouveaux"),
            (str(len({l['marque'] for l in lignes})), "marques actives")]
    for i, (val, lib) in enumerate(kpis):
        x = Inches(0.6 + i * 4.1)
        _texte(s, x, Inches(1.5), Inches(3.8), Inches(0.9), val, 44, True, BLUE)
        _texte(s, x, Inches(2.4), Inches(3.8), Inches(0.5), lib, 14, couleur=GREY)
    _texte(s, Inches(0.6), Inches(3.3), Inches(12), Inches(3.8), [f"• {p}" for p in synthese["points_cles"]], 18)

    # 3. Tableau des nouveautés
    s = prs.slides.add_slide(vide)
    _titre(s, "Nouveautés repérées", "Produits jamais vus lors des cycles précédents")
    cols = ["Marque", "Produit", "Catégorie", "Annonce", "Date", "Source"]
    rows = nouveautes[:10]
    table = s.shapes.add_table(len(rows) + 1, len(cols), Inches(0.6), Inches(1.7), Inches(12.1), Inches(0.4)).table
    for j, c in enumerate(cols):
        cell = table.cell(0, j)
        cell.text = c
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.text_frame.paragraphs[0].font.size = Pt(13)
        cell.text_frame.paragraphs[0].font.color.rgb = LIGHT
    for i, l in enumerate(rows, start=1):
        for j, v in enumerate([l["marque"], l["produit"], l["categorie"], l["type_annonce"], l["date_annonce"], l["source"]]):
            cell = table.cell(i, j)
            cell.text = v
            cell.text_frame.paragraphs[0].font.size = Pt(12)

    # 4. Évolution des gammes (le graphique que suit aussi Power BI)
    s = prs.slides.add_slide(vide)
    _titre(s, "Évolution des gammes par acteur", "Nombre de produits connus, tous segments confondus")
    par_cycle: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for g in gammes:
        par_cycle[g["cycle"]][g["marque"]] += int(g["nb_produits"])
    cycles = sorted(par_cycle)
    marques = sorted({m for c in par_cycle.values() for m in c})
    data = CategoryChartData()
    data.categories = cycles
    for m in marques:
        data.add_series(m, [par_cycle[c].get(m, 0) for c in cycles])
    chart = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.6), Inches(12.1), Inches(5.4), data).chart
    chart.has_legend, chart.legend.position, chart.legend.include_in_layout = True, XL_LEGEND_POSITION.BOTTOM, False
    for i, serie in enumerate(chart.series):
        serie.format.line.color.rgb = SERIES[i % len(SERIES)]
        serie.format.line.width = Emu(28575)
        serie.smooth = False

    # 5. Par marque
    s = prs.slides.add_slide(vide)
    _titre(s, "Ce qui a bougé, marque par marque")
    y = 1.5
    for marque, texte in synthese["par_marque"].items():
        _texte(s, Inches(0.6), Inches(y), Inches(3), Inches(0.6), marque, 18, True, BLUE)
        _texte(s, Inches(3.6), Inches(y), Inches(9.1), Inches(1.1), texte, 16)
        y += 1.3

    # 6. À surveiller + traçabilité
    s = prs.slides.add_slide(vide)
    _titre(s, "À surveiller")
    _texte(s, Inches(0.6), Inches(1.5), Inches(12), Inches(3), [f"• {p}" for p in synthese["a_surveiller"]], 18)
    sources = sorted({l["source"] for l in lignes})
    _texte(s, Inches(0.6), Inches(5.6), Inches(12), Inches(1.2),
           f"Sources du cycle ({len(sources)}) : " + ", ".join(sources) + ". Chaque information est liée à son URL dans le Power BI.",
           12, couleur=GREY)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    chemin = OUTPUT / f"rapport_veille_{cycle}.pptx"
    prs.save(chemin)
    return str(chemin)


def main() -> None:
    p = argparse.ArgumentParser(description="Génère le rapport PowerPoint d'un cycle")
    p.add_argument("--cycle", required=True)
    print(construire(p.parse_args().cycle))


if __name__ == "__main__":
    main()
