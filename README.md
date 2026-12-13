# Warn or Break? How Open-Source Projects Respond to Platform-Enforced Deprecations in GitHub Actions

Mining software repositories study (ESS course project). GitHub periodically deprecates
platform components that workflows depend on (official action versions, workflow commands,
JavaScript runtimes, runner images), under different regimes: some deprecations end with a
hard cutoff that makes outdated workflows fail, some cutoffs are announced and then withdrawn,
and some are handled by silently forcing a newer runtime. We treat these events as natural
experiments and mine the workflow histories of public repositories to see whether projects
migrate in response to warnings or only once their CI breaks.

## Research questions

- **RQ1:** When do projects migrate away from deprecated GitHub Actions components: during the warning period, after the enforcement date, or never?
- **RQ2:** How does the deprecation regime (hard cutoff, withdrawn cutoff, automatic runtime shim) affect the speed and extent of migration?
- **RQ3:** Which project characteristics (e.g., activity, number of maintainers, use of Dependabot or Renovate) are associated with timely migration?
- **RQ4:** Who performs the migrations: dependency bots, core maintainers, or external contributors?
- **RQ5:** What problems do developers encounter when migrating?

The events studied, their dates and the detection rules are in [`docs/events.md`](docs/events.md).

## Repository layout

```
scripts/
  patterns.py           shared detection patterns (tags, minor tags and commit pins of v1-v3)
  sample_repos.py       reproducible random order of the SEART sampling frame
  clone_repos.sh        blobless full-history clones of the repositories in a list
  scan_migrations.py    exposure at T_warn and migration commit per repository and event
  collect_evidence.py   diff + commit message of each migration, for manual validation
  analyze_timing.py     RQ1/RQ2: phases, Kaplan-Meier curves, log-rank test, figures
  extract_features.py   RQ3/RQ4: project characteristics at T_warn, author of each migration
  analyze_factors.py    RQ3/RQ4: timely vs late comparison, Cox model, authorship shares
  collect_rq5.py        RQ5: evidence and automatic flags for coding each exposed pair
  analyze_rq5.py        RQ5: frequencies of change types, triggers and problems
  robustness.py         proportional-hazards check, Holm correction, alternative censoring
  drop_duplicates.py    removes the repositories in duplicates.tsv from the data files
  make_validation_sheet.py  workbook for the independent manual validation
results/                tables and figures of the analysis scripts (sample_* and handpicked_*)
data/
  deprecated_action_commits.tsv    commits of every official v1-v3 tag (to recognise commit pins)
data/sample/            the study sample (random)
  seart_export_2026-10-28.csv.gz   SEART GitHub Search export (sampling frame, 22,608 repos)
  frame_shuffled.tsv    frame without archived repos (22,215), shuffled with seed 20261028
  batch1.txt            first 500 repos of the shuffled frame (the sample)
  unavailable.tsv       sampled repos that could not be cloned
  duplicates.tsv        sampled names that are the same repository as another sampled name
  scan_all.tsv          scanner output for the 498 distinct cloned repos
  exposed.tsv           the 124 repos exposed to at least one event
  validation_subsample.tsv  manual validation of 50 random exposed cases (25 per event)
  features.tsv          RQ3/RQ4 variables per exposed (repository, event) pair
  rq5_coding.tsv        RQ5 codes (change type, trigger, problems) of all 147 exposed pairs
  rq5_spotcheck.tsv     blind re-coding of 20 random pairs, compared with rq5_coding.tsv
data/manual_validation/ workbook for the independent human validation (A: migrations, B: author roles,
                        C: non-migrated, D: RQ5 codes) and the selected cases, without answers
data/handpicked/        hand-picked set of 90 popular repos used to develop and validate the detection rules
  repos.txt, scan_all.tsv, exposed.tsv
  validation.tsv        manual validation of every exposed case in this set
docs/
  events.md             event catalogue, detection rules, brownouts, changelog sources
  rq5_codebook.md       RQ5 codebook
paper/                  the paper (to come)
```

## Sample

Sampling frame: [SEART GitHub Search](https://seart-ghs.si.usi.ch), exported on 2026-10-28 with

| Filter | Value |
| --- | --- |
| Created | before 2022-01-01 (exists through every event) |
| Last commit | on or after 2025-02-01 (active after the latest cutoff) |
| Stars | ≥ 500 |
| Contributors | ≥ 10 |
| Commits | ≥ 500 |
| Forks | excluded |

The export holds 22,608 repositories; 393 archived ones are dropped. `scripts/sample_repos.py`
shuffles the rest with a fixed seed, and the sample is a prefix of that order, so a later batch
extends the sample instead of replacing it. The first 500 were cloned: 1 no longer exists and 1 is a
renamed repository listed under its old and new name (`duplicates.tsv`), leaving 498 distinct repositories.

## Reproducing

Requirements: `git` (tested with 2.43) and Python 3.10+. The collection scripts use only the
standard library; the analysis needs `pip install -r requirements.txt`.

```bash
python3 scripts/sample_repos.py data/sample/seart_export_2026-10-28.csv.gz frame.tsv   # = data/sample/frame_shuffled.tsv
tail -n +2 frame.tsv | head -500 | cut -f2 > batch1.txt                                # = data/sample/batch1.txt
scripts/clone_repos.sh batch1.txt clones 12
python3 scripts/scan_migrations.py clones scan.tsv
python3 scripts/drop_duplicates.py data/sample/duplicates.tsv scan.tsv                 # = data/sample/scan_all.tsv
python3 scripts/collect_evidence.py clones data/sample/exposed.tsv > evidence.txt
python3 scripts/extract_features.py clones data/sample/scan_all.tsv features.tsv data/sample/frame_shuffled.tsv
python3 scripts/collect_rq5.py clones data/sample/scan_all.tsv data/sample/features.tsv rq5_evidence.txt rq5_flags.tsv
python3 scripts/analyze_timing.py  data/sample/scan_all.tsv results sample 2026-10-28
python3 scripts/analyze_factors.py data/sample/scan_all.tsv data/sample/features.tsv results sample 2026-10-28
python3 scripts/analyze_rq5.py     data/sample/scan_all.tsv data/sample/rq5_coding.tsv results sample 2026-10-28
python3 scripts/robustness.py      data/sample/scan_all.tsv data/sample/features.tsv results sample 2026-10-28
```

Results depend on the state of the repositories at collection time: the sample was cloned and
scanned on 2026-10-28. The scanner only reads history up to each clone's `HEAD`, so re-running on
fresh clones may add later migrations. Two consecutive scans of the same clones gave identical output,
and every table in `results/` is reproduced exactly by the analysis scripts from the committed data.

## Status (2026-11-10)

Random sample, 498 repositories, 124 exposed to at least one event (90 to the artifact deprecation,
57 to `set-output`, 23 to both). Time is measured from each deprecation notice; repositories that never
migrated are censored at their last commit or at data collection, whichever is earlier.

**RQ1, phases** (`results/sample_phases.tsv`):

| Artifact actions v1–v3 (n = 90) | | `set-output` (n = 57) | |
| --- | --- | --- | --- |
| before any breakage | 30 (33%) | before the announced cutoff | 25 (44%) |
| during the v3 brownouts | 4 (4%) | between cutoff date and postponement | 1 (2%) |
| after the cutoff (CI broken) | 51 (57%) | after the postponement | 22 (39%) |
| not migrated | 5 (6%) | not migrated | 9 (16%) |

**RQ2, survival** (`results/sample_survival.tsv`, `results/sample_km.pdf`):

- Kaplan-Meier median time to migration: 224 days (artifact) vs 384 days (`set-output`); unchanged
  when non-migrants are censored at the collection date instead of their last commit (log-rank p < 0.001).
- Migrated within one year: 85% (artifact) vs 49% (`set-output`); log-rank χ² = 12.8, p < 0.001.
- `set-output` migrates faster at first (19% within 30 days vs 7%), then flattens after the cutoff is
  postponed; artifact migrations pile up when v1/v2 workflows start failing (September 2024) and around
  the v3 brownouts and cutoff, not at the announced dates (`results/sample_weekly.pdf`).
- v1/v2 were announced for 2024-06-30 but jobs failed only from early September 2024 (first public reports
  2024-09-06; see `docs/events.md`). Of the 35 repositories that dropped v1/v2: 3 before the announced
  date, 4 in the ten weeks after it while the old versions still worked, 11 within two weeks of the
  first failures, 17 later (`results/sample_v12_windows.tsv`). RQ1 phases use the actual breakage dates.
- The 18 repositories that migrated away from both took less time for the artifact actions
  (median difference 296 days, Wilcoxon signed-rank p = 0.021).

Manual validation of 50 random exposed cases: detection correct in all 50. Two of them revealed that
repositories mixing v2 and v3 were judged by the v3 cutoff only; the scanner now applies each version
group's own cutoff. Detection also covers minor tags (`@v3.1.3`) and commit pins of v1–v3.

Independent manual check on new random cases (`data/manual_validation/`, summary in
`results/validation_summary.tsv`, `python3 scripts/evaluate_validation.py data/manual_validation data/sample results`):
30/30 migrations correct (3 merge commits confirmed in the history), 14/14 non-migrated pairs still
contain the deprecated use, RQ5 re-coding of 20 pairs: κ = 0.78 (change type), 0.71 (trigger),
1.00 (problem); two triggers corrected after adjudication (`adjudication.tsv`). The git-based author
roles agreed with GitHub's author-association badges in only 15 of 30 cases (κ = 0.00), so the badges
were then recorded for all human migrations (RQ4).

**RQ3, which projects migrate in time** (`results/sample_rq3_*.tsv`; "in time" = before anything broke):

- No project characteristic robustly predicts timely migration. Two associations are suggestive but
  do not survive a Holm correction (`results/sample_robustness.tsv`):
  - artifact actions: projects that migrated in time more often had Dependabot or Renovate (17% vs 3%,
    Fisher p = 0.039, Holm 0.66) and were somewhat more active before the warning (median 96 vs 62
    commits in the preceding 6 months; Mann-Whitney p = 0.060; Cox HR 1.14 per e-fold increase,
    95% CI 1.02–1.28, Holm p = 0.18);
  - `set-output`: projects with Dependabot or Renovate configured migrated faster (Cox HR 2.39, 95% CI
    1.21–4.72, Holm p = 0.096), although no `set-output` migration was made by a bot.
- Stars, contributors, age and the number of occurrences show no effect.
- The Dependabot/Renovate covariate violates the proportional-hazards assumption in both models
  (Schoenfeld residuals correlate with time, ρ ≈ 0.5), so its hazard ratio is only an average over time.
- Only 5 of the 90 artifact-exposed repositories had Dependabot for Actions at the warning, which
  suggests that projects with it had mostly moved to v4 before the deprecation (not checked on the
  repositories that were not exposed).

**RQ4, who migrates** (`results/sample_rq4_authors.tsv`):

| | bot | maintainer | contributor |
| --- | --- | --- | --- |
| Artifact actions (85 migrations) | 4 (5%) | 67 (79%) | 14 (16%) |
| … before any breakage (30) | 4 | 20 | 6 |
| … after the cutoff (51) | 0 | 45 | 6 |
| `set-output` (48 migrations) | 0 | 36 (75%) | 12 (25%) |
| … before the announced cutoff (25) | 0 | 17 | 8 |

Roles come from the author-association badge GitHub shows on the pull request, recorded by hand for
all 129 human migrations (`data/manual_validation/manual_validation.xlsx` sheet B and
`author_badges.xlsx`, adjudications in `adjudication.tsv`, combined by
`python3 scripts/build_author_roles.py data/manual_validation data/sample` into
`data/sample/author_roles.tsv`): maintainer = Owner/Member/Collaborator or a direct push without a PR
(41 of 129); contributor = Contributor/First-time contributor (an upper bound: private organisation
members also show as Contributor). Bots by name. The git-history heuristic of `extract_features.py`
(`author_kind`) agreed with the badges in only 74% of the cases (κ = 0.14) and is not used.

**RQ5, how projects migrate and what goes wrong** (`results/sample_rq5_*.tsv`, codebook in `docs/rq5_codebook.md`):

| Change type | Artifact actions (n = 90) | `set-output` (n = 57) |
| --- | --- | --- |
| one-to-one replacement (`bump`) | 66 (73%) | 34 (60%) |
| replacement plus required adaptations (`adapt`) | 12 (13%) | 0 |
| step or workflow removed (`remove`) | 4 (4%) | 5 (9%) |
| other mechanism (`replace`) | 3 (3%) | 9 (16%) |
| not migrated | 5 (6%) | 9 (16%) |

- Problems were visible in 18% of the artifact pairs (mostly v4 incompatibilities: unique artifact
  names, merging, hidden files) and 11% of the `set-output` pairs (regressions, multi-line outputs).
- A blind re-coding of 20 random pairs agreed with the coding in 20/20 change types (κ = 1.00),
  16/17 triggers (κ = 0.92) and 18/20 problem codes (κ = 0.72) (`data/sample/rq5_spotcheck.tsv`);
  both coders are the same tool, so an independent human coder is still needed.
- Triggers: 42% of `set-output` migrations cite the deprecation and 42% are incidental to other work;
  for the artifact actions 15% report a broken build, all of them during the brownouts or after the cutoff.

The hand-picked set of 90 popular repositories behaves differently: 13 of its 20 artifact-exposed repositories (65%) migrated
before any breakage and the `set-output` median is 51 days (`results/handpicked_*`).

## Known limitations

- The frame (≥ 500 stars, ≥ 10 contributors, ≥ 500 commits) covers established, collaborative
  projects only; results may not hold for small or personal repositories.
- "Default branch" is approximated by the first-parent history of today's `HEAD`. When a project
  later switched its default branch (e.g. expressjs/express from 4.x to 5.x), the migration date
  can be too late; in the hand-picked set such cases are corrected manually in `data/handpicked/validation.tsv`.
- A fix authored on a development or maintenance branch counts only once it reaches the default branch.
- Author roles rely on GitHub's author-association badge, which shows Contributor also for private
  organisation members; the contributor share is an upper bound.
- `set-output` is only detected when used directly in workflow files, not inside third-party actions.
- Repositories that never migrated are censored at collection time, not treated as non-migrants.
- The v3 brownouts lasted 1 to 8 hours each; a migration on a brownout day may still predate the failure.
- The v1/v2 breakage date (2024-09-06) is the first public failure report we found, not an announced
  date; enforcement may have started a few days earlier or rolled out gradually.
- Exposure to the artifact deprecation is measured at the v3 notice (2024-04-16); repositories that
  dropped v1/v2 between the v1/v2 notice (2024-02-13) and then, and used no v3, are not counted.
