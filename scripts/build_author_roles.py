#!/usr/bin/env python3
"""Author roles for RQ4 from the GitHub author-association badges recorded by hand.

Sources: sheet B of manual_validation.xlsx (30 migrations) and author_badges.xlsx (the other
99 migrations by humans). Rows of field "badge" in adjudication.tsv replace a recorded badge
(the resolution column holds the final badge).

Roles:
  bot          the change was authored by a dependency/automation bot (by name, extract_features.py)
  maintainer   badge Owner, Member or Collaborator, or the commit was pushed directly to the
               default branch without a pull request (which requires write access)
  contributor  badge Contributor, First-time contributor or no badge. GitHub shows Contributor also
               for organisation members whose membership is private, so this is an upper bound
               on outside contributors.

Usage:
  python3 scripts/build_author_roles.py data/manual_validation data/sample
"""
import csv
import os
import sys

from openpyxl import load_workbook

MAINTAINER = {"Owner", "Member", "Collaborator", "bez PR"}
CONTRIBUTOR = {"Contributor", "First-time contributor", "bez štítku"}


def sheet_rows(path, sheet, id_col, badge_col, login_col, note_col):
    ws = load_workbook(path)[sheet]
    for r in ws.iter_rows(min_row=4, values_only=True):
        if r[0]:
            yield (str(r[id_col]).strip(), (r[badge_col] or "").strip(), (r[login_col] or "").strip(),
                   (r[note_col] or "").strip())


def main():
    vdir, sdir = sys.argv[1:3]
    read = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))  # noqa: E731
    sel = {r["id"]: (r["repo"], r["event"]) for r in read(os.path.join(vdir, "selection.tsv"))}
    sel.update({r["id"]: (r["repo"], r["event"]) for r in read(os.path.join(vdir, "author_badges_selection.tsv"))})
    adj = {r["id"]: r for r in read(os.path.join(vdir, "adjudication.tsv")) if r["field"] == "badge"}
    feats = {(r["repo"], r["event"]): r for r in read(os.path.join(sdir, "features.tsv"))}
    scan = {(r["repo"], r["event"]): r for r in read(os.path.join(sdir, "scan_all.tsv"))}

    badges = {}
    for src, path, sheet, cols in [
            ("B", os.path.join(vdir, "manual_validation.xlsx"), "B_autori", (0, 5, 6, 7)),
            ("E", os.path.join(vdir, "author_badges.xlsx"), "E_stitky", (0, 6, 7, 8))]:
        for rid, badge, login, note in sheet_rows(path, sheet, *cols):
            if rid not in sel:
                continue
            if rid in adj:
                note = (note + "; " if note else "") + "adjudicated: " + adj[rid]["reason"]
                badge = adj[rid]["resolution"]
            key = sel[rid]
            if key in badges and rid in ("E00a", "E00b"):
                continue  # re-check rows; the adjudicated B row already holds the result
            badges[key] = (rid, badge, login, note)

    out = []
    for key in sorted(k for k in feats if scan[k]["migration_commit"]):
        f = feats[key]
        if f["author_kind"] == "bot":
            out.append([*key, f["change_commit"], "", "", "", "bot", f["author_kind"], ""])
            continue
        rid, badge, login, note = badges[key]
        if badge in MAINTAINER:
            role = "maintainer"
        elif badge in CONTRIBUTOR:
            role = "contributor"
        else:
            raise SystemExit(f"{rid} {key}: unknown badge {badge!r}")
        out.append([*key, f["change_commit"], rid, badge, login, role, f["author_kind"], note])

    path = os.path.join(sdir, "author_roles.tsv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["repo", "event", "change_commit", "sheet_id", "badge", "pr_author_login", "role",
                    "heuristic_role", "note"])
        w.writerows(out)
    roles = [r[6] for r in out]
    print(f"{len(out)} migrations -> {path}: " + ", ".join(f"{k} {roles.count(k)}" for k in
                                                             ("bot", "maintainer", "contributor")))


if __name__ == "__main__":
    main()
