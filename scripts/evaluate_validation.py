#!/usr/bin/env python3
"""Compare the manually filled validation workbook with the automatic data.

  A  migrations: did the commit remove the deprecated usage? -> precision of migration detection
  B  migration authors: GitHub's author-association badge vs our core/external classification
  C  non-migrated repositories: is the deprecated usage still there? -> precision of "never migrated"
  D  RQ5 codes: agreement and Cohen's kappa per dimension (before adjudication)

Disagreements and "neviem" answers are resolved in data/manual_validation/adjudication.tsv.

Usage:
  python3 scripts/evaluate_validation.py data/manual_validation data/sample results
"""
import csv
import os
import sys
from collections import Counter

from openpyxl import load_workbook

YES = {"áno", "ano", "yes"}
WRITE_ACCESS = {"Owner", "Member", "Collaborator"}  # GitHub badges that imply a role in the project


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def rows(ws):
    """Data rows of a sheet: skip the instruction line, the header and the example row."""
    for r in ws.iter_rows(min_row=3, values_only=True):
        if r[0] and str(r[0]) != "príklad":
            yield [("" if v is None else str(v).strip()) for v in r]


def main():
    vdir, sdir, outdir = sys.argv[1:4]
    wb = load_workbook(os.path.join(vdir, "manual_validation.xlsx"))
    sel = {r["id"]: r for r in csv.DictReader(open(os.path.join(vdir, "selection.tsv")), delimiter="\t")}
    adj = {(r["id"], r["field"]): r for r in
           csv.DictReader(open(os.path.join(vdir, "adjudication.tsv")), delimiter="\t")}
    feats = {(r["repo"].lower(), r["event"]): r for r in
             csv.DictReader(open(os.path.join(sdir, "features.tsv")), delimiter="\t")}
    codes = {(r["repo"].lower(), r["event"]): r for r in
             csv.DictReader(open(os.path.join(sdir, "rq5_coding.tsv")), delimiter="\t")}
    key = lambda i: (sel[i]["repo"].lower(), sel[i]["event"])  # noqa: E731
    out = []

    # A: migration detection
    a = list(rows(wb["A_migracie"]))
    yes = sum(r[6] in YES for r in a)
    unsure = [r[0] for r in a if r[6] not in YES and r[6] != "nie"]
    no = [r[0] for r in a if r[6] == "nie"]
    resolved = sum(1 for i in unsure if adj.get((i, "removed"), {}).get("resolution") == "dataset")
    out += [["A", "migrations checked", len(a)], ["A", "confirmed by the checker", yes],
            ["A", "unsure, confirmed in adjudication", resolved], ["A", "wrong", len(no)],
            ["A", "precision", f"{(yes + resolved) / len(a):.2f}"]]

    # B: author roles
    b = list(rows(wb["B_autori"]))
    pairs = []
    for r in b:
        badge = r[5]
        ours = feats[key(r[0])]["author_kind"]
        pairs.append((badge, ours))
    wa = [(bd, o) for bd, o in pairs if bd in WRITE_ACCESS]
    co = [(bd, o) for bd, o in pairs if bd == "Contributor"]
    truth = ["core" if bd in WRITE_ACCESS else "external" for bd, _ in pairs]
    ours = [o for _, o in pairs]
    out += [["B", "authors checked", len(b)],
            ["B", "badge Owner/Member/Collaborator", len(wa)],
            ["B", "... classified core by us", sum(o == "core" for _, o in wa)],
            ["B", "badge Contributor", len(co)],
            ["B", "... classified external by us", sum(o == "external" for _, o in co)],
            ["B", "agreement (badge with write role = core)",
             f"{sum(t == o for t, o in zip(truth, ours)) / len(b):.2f}"],
            ["B", "kappa", f"{kappa(truth, ours):.2f}"]]
    # after the badges of all human migrations were recorded and adjudicated (author_roles.tsv)
    roles_path = os.path.join(sdir, "author_roles.tsv")
    if os.path.exists(roles_path):
        rr = [r for r in csv.DictReader(open(roles_path, encoding="utf-8"), delimiter="\t")
              if r["role"] != "bot"]
        t = ["core" if r["role"] == "maintainer" else "external" for r in rr]
        o = [r["heuristic_role"] for r in rr]
        out += [["B+E", "human migrations with a recorded badge", len(rr)],
                ["B+E", "maintainer by badge / classified core", f"{t.count('core')} / {o.count('core')}"],
                ["B+E", "agreement of the git heuristic with the badges",
                 f"{sum(a == b for a, b in zip(t, o)) / len(rr):.2f}"],
                ["B+E", "kappa", f"{kappa(t, o):.2f}"]]

    # C: non-migrated repositories
    c = list(rows(wb["C_nemigrovane"]))
    cy = sum(r[5] in YES for r in c)
    out += [["C", "non-migrated pairs checked", len(c)], ["C", "deprecated usage present", cy],
            ["C", "precision", f"{cy / len(c):.2f}"]]

    # D: RQ5 codes, before adjudication
    d = list(rows(wb["D_RQ5"]))
    norm = lambda v: v.lower() if v else "-"  # noqa: E731
    for col, field, label in [(4, "change_type", "change type"), (5, "trigger", "trigger"),
                              (6, "problems", "problem")]:
        man, dat = [], []
        for r in d:
            ours = codes[key(r[0])][field]
            if field == "problems":
                ours = ours.split(";")[0]
            if (r[0], field) in adj:  # compare with the code as it was before adjudication
                ours = adj[(r[0], field)]["dataset"]
            if field == "trigger" and codes[key(r[0])]["change_type"] == "none":
                continue  # no trigger for pairs that never migrated
            man.append(norm(r[col]))
            dat.append(norm(ours))
        agree = sum(x == y for x, y in zip(man, dat))
        out += [["D", f"{label}: agreement", f"{agree}/{len(man)}"],
                ["D", f"{label}: kappa", f"{kappa(man, dat):.2f}"]]
    fixed = [k for k, v in adj.items() if k[0].startswith("D") and v["resolution"] == "manual"]
    out += [["D", "dataset codes corrected after adjudication", len(fixed)]]

    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "validation_summary.tsv"), "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["check", "measure", "value"])
        w.writerows(out)
    for r in out:
        print("\t".join(map(str, r)))


if __name__ == "__main__":
    main()
