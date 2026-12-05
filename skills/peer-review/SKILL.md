---
name: peer-review
description: Simulate the peer review of a manuscript with a panel of models and an editor who decides by fixed criteria, so that the review can end. Independent reviewers (by default Claude Opus, GPT astra and Gemini Carbon, run without any personal instructions) get the same one-sentence request; every finding is fact-checked against the manuscript (file:line), false positives and points the manuscript already addresses are removed, the same points are merged, and an editor sorts what remains into required and optional items and decides Accept, Minor, Major or Reject. A revision round checks only whether the previous required items were resolved and reads only the changed text. Use for "review this manuscript", "simulate peer review", "is this ready to submit" or "did the revision address the reviews".
---

# peer-review

Ask an agent to review a manuscript and it asks for a revision every time, even for a paper that a journal has accepted. It has no notion of "enough": it counts stated limitations as defects, does not weigh the cost of what it asks, and does not know which points were settled in earlier rounds. Revising until the agents are satisfied therefore never ends. This skill does not use the reviewers' recommendations. The end is decided by the fact check and by the editor's criteria below, and later rounds look only at the previous required items.

## Rules
- Do not treat the reviewers' Major or Minor as the end condition. The editor's criteria decide, and from the second round on only the previous required items count (a full review of each revision reopens settled points every time).
- Give the reviewers only what would be submitted (manuscript, Supporting Information, data archive), in a neutral directory outside the project. No notes, history, desired outcome or other reviewers' answers.
- Compare the converted inputs with the originals before running (the counts that `prepare` prints: non-breaking hyphens, equations, figures, tables). A conversion that drops a hyphen or a space turns into a typo finding.
- Before acting on the editor's required items, check each one against the manuscript (file:line) and against the decisions already made for the work (for example, a calculation the authors have ruled out as too costly). Do not edit the manuscript until the author asks.

## Flow

| Stage | What it does | Default model | Output |
|---|---|---|---|
| prepare | Copies each file or directory as it is, in any format; converts .docx to Markdown and figures (tracked changes accepted, comments dropped); adds the text of a PDF as LABEL.txt when pdftotext or pypdf is available; unpacks a data archive into data/ | `scripts/docx2md.py` | `OUT/inputs/`, counts in `prepare.log` |
| review | Sends the same one-sentence request to each reviewer in parallel, none seeing another's answer | panel | `OUT/reviews/r<N>_<model>.md` |
| check | Splits each review into findings; for each, TRUE / FALSE / PARTLY / UNDETERMINED with file:line, whether the manuscript already addresses it, and what it asks beyond the manuscript | gpt-6.2-sol high | `OUT/checks/r<N>.md` |
| ledger | Merges findings into issues; VALID, ALREADY-ADDRESSED, FALSE-POSITIVE or OUT-OF-SCOPE; counts the reviews that raised each | gpt-6.2-sol xhigh | `OUT/ledger.md` |
| editor | Sorts the VALID issues by the criteria below and writes the decision letter | Claude Opus max | `OUT/decision.md` (ends with `DECISION:` and `REQUIRED:`) |

The prompts are in `templates/` (factcheck, ledger, editor, round2). The reviewers get one sentence from the script, for example "Please review this manuscript as a reviewer for the journal <journal>. The manuscript is manuscript.md; …", and nothing more.

## Usage

```bash
S=<skill dir>/scripts/peer_review.py
D=<work dir>/review_v1
python3 $S prepare $D manuscript=paper.docx supporting_information=si.docx [--data si_data.zip]
# compare the counts in prepare.log with the originals, then
python3 $S run $D --venue "Journal name" [--panel opus,astra,carbon] [--restricted]   # about an hour; run it in the background
python3 $S status $D        # one line: reviewers, issue counts, decision, number of required items
# second round
python3 $S round2 <work dir>/review_v2 --prev $D manuscript=revised.docx supporting_information=si_revised.docx --response response.docx --venue "Journal name"
```

- Inputs: any file (Word, LaTeX, PDF, Markdown, plain text) or a directory such as a LaTeX project, as `LABEL=path`. The review flow is the same for every format.
- `--panel`: the reviewer models. Repeat a model for independent runs (`opus,opus,astra`, `opus,opus,opus`). Names: opus, fable, sonnet, haiku (Claude), astra, sol, sol-high (Codex), carbon, neon (Gemini 4 Carbon high and Neon high, through the Antigravity CLI `agy`), or a spec `KIND:MODEL[:EFFORT]` such as `claude:claude-opus-5-5:max`.
- Only usable models are used: a reviewer that fails (out of quota, refused, empty answer) is replaced by the next model (Opus by Sonnet, then astra, then Carbon; see `FALLBACK` in the script; a spec model by another model of the panel), keeping the panel size. Fewer than two finished reviews stops the run with exit 2. The replacements are listed under `tried` in `run.json`.
- `--restricted`: Sonnet in place of Opus and Fable at every stage, for manuscripts that trip Claude's safety classifier.
- `--checker`, `--triage`, `--editor`: the models of those stages in the order to try (defaults `sol-high,opus`, `sol,opus`, `opus,sonnet,astra`). Without Codex, give for example `--checker sonnet --triage opus`.
- Each stage skips outputs that already exist. Rerun the same command to resume; `--force <stage>` redoes that stage and the later ones.
- The reviews stay in the answer files. Read the `status` line and `decision.md`, and open `ledger.md` and `checks/` only for the issues you need.

## Editor's criteria
- Required: (a) a factual error; (b) a claim beyond the evidence; (c) information missing that is needed to interpret or reproduce the results; (d) an additional analysis or control that a main conclusion needs and that the authors can feasibly do.
- (d) only when no change of wording would make the main conclusion match the evidence. If narrowing the claim or stating the limitation would do so, the issue is (b) or (c) and the remedy is that wording. Without this rule the same issue was (d) in one editor run and optional in another, and the accepted version of a paper got Major while its earlier version got Minor.
- Optional: stated limitations, constraints accepted in the field, future work, preferences, formatting.
- Not required: false positives, points the manuscript already addresses, out of scope. Several reviewers raising an issue is evidence that it is real, not a reason to require it.
- Decision: no required item gives Accept; (a) to (c) only give Minor; any (d) gives Major; a main conclusion that (a) to (d) cannot repair gives Reject.
- Second round: each previous R item is RESOLVED, PARTLY or OPEN; the changed text (`changes.diff`) is read only for (a) and (b). No new kinds of request.

## Requirements
- Python 3.9 or later (standard library only).
- The CLIs of the models you use, installed and logged in: Claude Code (`claude`), Codex (`codex`), Antigravity (`agy`). At least two reviewers must finish.
- Claude reviewers run `claude -p --safe-mode` with read-only tools; Codex reviewers run with a throwaway HOME and CODEX_HOME that hold only the login; so neither reads your personal instructions, skills or settings.

## Calibration
Tested on one accepted manuscript: the version that received the first-round reviews and the accepted version. Both got Minor revision; four of the ten real first-round review points, and part of a fifth, were among the required items of the first version. A run takes about an hour (three reviewers at maximum effort, fact check, ledger, editor). The number of required items varies between editor runs on the same ledger (9 to 17 in the test), so read the decision more than the count.
