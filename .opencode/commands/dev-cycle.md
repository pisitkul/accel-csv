---
description: Implement a GitHub issue end-to-end (branch, code, gates, review, PR) and stop before merge
---

Orchestrate one issue from implementation to an open pull request. The owner merges — never merge yourself.

Issue: **#$ARGUMENTS**

## 0. Guardrails (apply to every step)

- Never run `git push --force`, `git reset --hard`, `git clean`, or rewrite published history.
- Never commit PDFs, generated CSV/XLSX, `gui_config.json`, `reports/`, secrets, or env files.
- Never merge, approve, close, or delete a branch/PR on your own initiative.
- Merging into `development` does not close the issue (`Closes #N` only fires for the default
  branch), so closing it belongs to the owner: report the remaining step instead of closing it.
- If any step fails in a way that changes scope (missing acceptance criteria, conflicting work, failing gate you cannot fix safely), stop and report instead of guessing.
- Follow `CONTRIBUTING.md`, and load the skills `accel-csv-dev` (always) and `pdf-transfer-parser` (if `src/trb_converter/parser.py` is involved).

## 1. Read the issue

1. If `$ARGUMENTS` is empty or not a number, ask the owner for the issue number and stop.
2. Run `gh issue view $ARGUMENTS --json number,title,body,labels,milestone,state,url`.
3. If the issue is closed, stop and report.
4. Restate in one sentence: what changes, and what proves it is done (acceptance criteria).
5. If the issue has no acceptance criteria, propose 2–4 concrete checks, then **ask the owner to confirm before writing code**.

## 2. Prepare the branch

1. Abort if `git status --porcelain` is not empty — report the dirty files and stop.
2. `git fetch origin --prune`, `git switch development`, `git pull --ff-only origin development`.
3. Pick `<type>` from labels: bug → `fix`, documentation → `docs`, enhancement → `feat`, ci/chore/deps → `chore`, testing → `test`.
4. Create branch `<type>/<slug>-$ARGUMENTS` (slug = 2–5 English kebab-case words from the title).
5. `git switch -c <branch>` and confirm the base with `git log --oneline -1`.

## 3. Implement

1. Read the relevant module(s) first — do not rewrite whole files.
2. Minimum change that satisfies the acceptance criteria; keep the existing style (`OrderedDict`, `utf-8-sig`, lazy imports, per-file error isolation).
3. For bugs: write or extend a failing test first (use `systematic-debugging`), then fix the root cause. Do not widen parser thresholds to fit one PDF.
4. Update docs, tests, and skills that the change makes stale in the same PR — use the
   "Docs & skill ที่ต้องอัปเดตเมื่อแก้" map in skill `accel-csv-dev` to check every affected file
   (`README.md`, `tests/fixtures/README.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `.opencode/skills/*`,
   and `.opencode/agents/*` if review criteria change). When writing or editing a skill, load the
   global `skill-creator` skill first.
5. Stage specific files only; review `git diff --cached` before committing.

## 4. Gates (must pass)

Run from the repo root, in this order, and keep the output:

```sh
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
```

- If pytest cannot use the default temp dir, add `--basetemp=C:\Users\pratc\AppData\Local\Temp\opencode\pt1`.
- If `tests/fixtures/TRB*.pdf` are absent, PDF-dependent tests skip — record the passed/skipped counts, never claim they ran.
- Fix failures caused by your change. If a failure is pre-existing/unrelated, report it and continue only when it does not block verification.

## 5. Review until it passes (max 2 rounds)

Do not stop while a must-have finding is open — the run is only done when review passes.

1. Self-review `git diff development...HEAD`: correctness, edge cases, tests, docs, accidental files.
2. **Round 1** — spawn the `reviewer` subagent with the issue number, `git diff development...HEAD`, and the gate output. Ask for findings split into **must-have** and **nit**, and tell it not to edit files.
3. Fix every must-have, plus any trivial nit. Re-run the gates.
4. **Round 2** — send the reviewer only the new diff (`git diff <previous-head>...HEAD`) and ask whether each must-have is resolved.
5. If a must-have is still open after round 2, stop: report the finding and ask the owner to decide. Do not open the PR.
6. Nits you choose not to fix now: do not open a GitHub issue on your own — record them in the PR under `## Follow-ups (to decide at merge)` with a one-line reason each.

Success condition: reviewer reports **no must-have**, gates pass, and every remaining nit is either fixed or listed as a follow-up.

## 6. Commit and open the PR

1. Commit with Conventional Commits in English, e.g. `fix: keep serials that continue on the next page`. Use `git commit -F <file>` if the shell mangles quotes.
2. `git push -u origin HEAD`.
3. Open the PR against `development` using `.github/PULL_REQUEST_TEMPLATE.md` as the structure. Body must include: `Closes #$ARGUMENTS` (linkage only — it does not close the issue; see the guardrails), what/why, verification output (commands + passed/skipped), notes on skipped fixture tests, risks/rollback, and either `## Follow-ups (to decide at merge)` with the deferred items or `None`.
4. Add the review verdict to the body: rounds used and confirmation that no must-have is open.
5. Print the PR URL.

## 7. Stop and report

Report, in this order:

- issue → branch → PR URL
- one-line summary of the change
- gate results (passed/skipped, formatting, lint)
- review verdict: rounds used, must-have = none, and the follow-ups left in the PR
- the manual step the owner owes after merging: `gh issue close $ARGUMENTS --reason completed`
  with a comment naming the PR and merge commit — `Closes` does not close it on `development`
- anything the owner must decide or do (including "ready for your merge")

Do **not** merge, do not mark ready/approve, do not delete the branch. Merge-time decisions (including follow-ups) are the owner's — wait for the order.
