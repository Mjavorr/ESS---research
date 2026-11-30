#!/usr/bin/env python3
"""Build the workbook in which the GitHub author-association badge of every human migration
is recorded by hand (RQ4). The git-based role heuristic disagreed with these badges in the
manual check B (data/manual_validation), so RQ4 uses the badges instead.

Rows: every migration by a human author in the random sample that was not already checked in
sheet B. The order is random (fixed seed), so a partly filled sheet is still a random subset.

Usage:
  python3 scripts/make_badge_sheet.py data/sample data/manual_validation [seed]
"""
import os
import random
import sys

from openpyxl import Workbook
from openpyxl.styles import Font

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_validation_sheet import (EVENT_SK, FONT, GH, dropdown, link, pr_number, read,  # noqa: E402
                                   sheet, style_row)

BADGES = ["Owner", "Member", "Collaborator", "Contributor", "First-time contributor",
          "bez štítku", "bez PR", "neviem"]


def main(sample_dir, out_dir, seed=20261130):
    rng = random.Random(seed)
    scan = {(r["repo"], r["event"]): r for r in read(os.path.join(sample_dir, "scan_all.tsv"))}
    feats = {(r["repo"], r["event"]): r for r in read(os.path.join(sample_dir, "features.tsv"))}
    done = {(r["repo"], r["event"]) for r in read(os.path.join(out_dir, "selection.tsv"))
            if r["check"] == "B"}
    todo = sorted(k for k, f in feats.items()
                  if scan[k]["migration_commit"] and f.get("author_kind") in ("core", "external")
                  and k not in done)
    rng.shuffle(todo)

    wb = Workbook()
    guide = wb.active
    guide.title = "Navod"
    lines = [
        ("Štítky autorov migrácií (RQ4)", True),
        ("", False),
        ("Rovnaký postup ako v hárku B: otvor odkaz, nájdi pull request a zapíš štítok, ktorý GitHub ukazuje "
         "pri mene autora PR (vpravo hore v prvom komentári PR).", False),
        ("Odkaz v stĺpci 'Pull request' vedie priamo na PR, ak ho poznáme zo správy commitu. Inak otvor commit: "
         "pod správou commitu je odkaz na PR (napr. '#1234' alebo 'master (#1234)').", False),
        ("Štítky: Owner, Member, Collaborator, Contributor, First-time contributor. Ak PR nemá žiadny štítok, "
         "vyber 'bez štítku'.", False),
        ("Ak commit nemá žiadny PR (išiel priamo do hlavnej vetvy), vyber 'bez PR' a štítok nehľadaj inde.", False),
        ("Login autora PR zapíš tak, ako je na GitHube (napr. hadley).", False),
        ("Ak si nie si istý, vyber 'neviem' a napíš poznámku.", False),
        ("", False),
        ("Poradie riadkov je náhodné: ak nestihneš všetko, vyplň riadky od začiatku a zvyšok nechaj prázdny.", True),
        ("Prvé dva riadky (E00a, E00b) sú kontrola dvoch riadkov z hárku B, kde majiteľ repozitára dostal "
         "štítok Contributor.", False),
    ]
    for i, (t, bold) in enumerate(lines, 1):
        c = guide.cell(row=i, column=1, value=t)
        c.font = Font(name=FONT, bold=bold, size=12 if i == 1 else 10)
    guide.column_dimensions["A"].width = 130

    ws = sheet(wb, "E_stitky",
               "E: Otvor pull request (alebo commit a z neho PR). Zapíš štítok pri mene autora PR a jeho login. "
               "Ak PR neexistuje, vyber 'bez PR'.",
               ["ID", "Repozitár", "Udalosť", "Autor zmeny (meno v gite)", "Commit so zmenou", "Pull request",
                "Štítok autora PR", "GitHub login autora PR", "Poznámka"],
               [8, 32, 20, 26, 14, 14, 22, 22, 40])
    ws.append(["príklad", "tidyverse/dtplyr", EVENT_SK["artifact_v3"], "Hadley Wickham", "564fccceb8", "#479",
               "Member", "hadley", ""])
    link(ws.cell(row=3, column=5), f"{GH}/tidyverse/dtplyr/commit/564fccceb8", "564fccceb8")
    link(ws.cell(row=3, column=6), f"{GH}/tidyverse/dtplyr/pull/479", "#479")
    style_row(ws, 3, 9, [], example=True)

    recheck = [("E00a", ("gsantner/markor", "artifact_v3")), ("E00b", ("alexta69/metube", "set_output"))]
    rows = recheck + [(f"E{i:03d}", k) for i, k in enumerate(todo, 1)]
    selection = []
    for rid, k in rows:
        if k not in feats:
            continue
        f, r = feats[k], scan[k]
        note = "kontrola: v hárku B bol štítok Contributor" if rid in ("E00a", "E00b") else ""
        ws.append([rid, k[0], EVENT_SK[k[1]], f["author"], "", "", "", "", note])
        link(ws.cell(row=ws.max_row, column=5), f"{GH}/{k[0]}/commit/{f['change_commit']}", f["change_commit"])
        n = pr_number(r["migration_subject"])
        if n:
            link(ws.cell(row=ws.max_row, column=6), f"{GH}/{k[0]}/pull/{n}", f"#{n}")
        else:
            ws.cell(row=ws.max_row, column=6, value="(cez commit)")
        style_row(ws, ws.max_row, 9, [7, 8, 9])
        selection.append([rid, k[0], k[1], f["change_commit"]])
    dropdown(ws, "G", BADGES, 4, ws.max_row)

    path = os.path.join(out_dir, "author_badges.xlsx")
    wb.save(path)
    with open(os.path.join(out_dir, "author_badges_selection.tsv"), "w") as fh:
        fh.write("id\trepo\tevent\tcommit\n")
        for s in selection:
            fh.write("\t".join(s) + "\n")
    print(f"{len(selection)} rows -> {path}")


if __name__ == "__main__":
    main(*sys.argv[1:3], *(int(a) for a in sys.argv[3:4]))
