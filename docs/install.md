# Installation

Choose one method below, then verify your environment once ([Requirements](#requirements)).

## skills CLI

```bash
npx skills add t-0hmura/peer-review
```

Update:

```bash
npx skills update
```

## GitHub CLI

```bash
gh skill install t-0hmura/peer-review peer-review
```

Update:

```bash
gh skill update
```

## Claude Code plugin

```bash
claude plugin marketplace add t-0hmura/peer-review
claude plugin install peer-review@t-0hmura
```

Update:

```bash
claude plugin marketplace update t-0hmura
claude plugin update peer-review@t-0hmura
```

## Codex plugin

```bash
codex plugin marketplace add t-0hmura/peer-review
codex plugin add peer-review@t-0hmura
```

Update:

```bash
codex plugin marketplace upgrade t-0hmura
codex plugin add peer-review@t-0hmura
```

## Antigravity plugin

```bash
agy plugin install https://github.com/t-0hmura/peer-review
```

Update: Re-run the same command.

## Manual clone

```bash
git clone https://github.com/t-0hmura/peer-review ~/peer-review
mkdir -p ~/.claude/skills && ln -s ~/peer-review/skills/peer-review ~/.claude/skills/peer-review                  # Claude Code
mkdir -p ~/.agents/skills && ln -s ~/peer-review/skills/peer-review ~/.agents/skills/peer-review                  # Codex
mkdir -p ~/.gemini/config/skills && ln -s ~/peer-review/skills/peer-review ~/.gemini/config/skills/peer-review    # Antigravity
```

Update:

```bash
git -C ~/peer-review pull
```

## Requirements

Requires Python 3.9+ (standard library only) and the command-line tools of the models you use, installed and logged in: Claude Code (`claude`), Codex (`codex`) and Antigravity (`agy`). At least two reviewers must finish, so two of the three tools are enough. To give a PDF, have pdftotext (poppler) or the Python package pypdf, so that reviewers that read only text (Gemini) also get the manuscript. From the installed skill directory (containing `SKILL.md`), run:

```bash
python scripts/peer_review.py --help
```

The help shows the subcommands and the model names.
