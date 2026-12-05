# `peer-review` skill v1.1.0

[![License](https://img.shields.io/github/license/t-0hmura/peer-review)](LICENSE)

English | [日本語](README.ja.md)

This **skill** plugin lets **AI agents** run the **peer review of a manuscript** with a panel of reviewer models and an editor who decides by fixed criteria, so that the review can end instead of asking for a revision every time. From a manuscript and its Supporting Information in any format (Word, LaTeX, PDF, Markdown and so on), the agent writes a decision letter whose required items are each checked against the manuscript, and in a revision round it checks only whether those items were resolved.

The design draws on the meta-review of independent reviews in [The AI Scientist](https://arxiv.org/abs/2408.06292) and the removal of invalid weaknesses in [DIAGPaper](https://arxiv.org/abs/2601.07611).


## Example

> Review manuscript.md with the peer-review skill as reviewers for Software: Practice and Experience.

The agent reports the decision and writes the decision letter `decision.md`, for example:

```text
## Required

**R1 · I1 · Class (a) · Abstract, line 4, and Table 1.** The abstract’s 3.1× figure conflicts with the reported maximum of 2.4×. State that the largest observed speed-up was 2.4× for the random-swap family at 0.1% out of place.

**R2 · I2 · Class (b) · Abstract, line 4.** The claim that Run-Merge is the fastest general-purpose sort exceeds a comparison with one baseline. Replace it with a statement about the observed performance against the tested `std::sort` implementation on the specified workloads.

...

DECISION: Minor revision
REQUIRED: 17
```


## Installation

Ask your AI agent to "install the skill from https://github.com/t-0hmura/peer-review". You can install it in one of the ways in [this document](docs/install.md) that fits your environment.


## Usage

Ask the agent, for example:

> Review the manuscript and the Supporting Information in this folder with the peer-review skill as reviewers for [journal].

The agent converts the files, has three reviewers from different model families review them independently, checks every finding against the manuscript, removes false positives and points the manuscript already addresses, and writes the decision. A run takes about an hour. The output is `decision.md` (the decision letter), with `ledger.md` (the merged issues and their status), `checks/` and `reviews/`.

After revising, ask:

> Check the revised manuscript and our response against the previous decision with the peer-review skill.

The agent then reads only the previous required items, the response and the changed text, and does not review the whole manuscript again.


## Tested models

The skill was tested on one accepted manuscript, using the version that received the first-round reviews and the accepted version. With Sonnet 5.5 max, Astra 6.2 max and Gemini 4 Neon high as reviewers, Sol 6.2 for the fact check and the ledger, and Sonnet 5.5 max as the editor, both versions got Minor revision, and the required items of the first version included four of the ten points that the journal's reviewers raised, and part of a fifth. The number of required items varied from 9 to 17 between editor runs on the same issues.


## Limitations

The required items are suggestions from models. Check each one against the manuscript before acting on it.

The decision can be severe. AI reviews, especially by Claude and Codex, generally seem stricter than reviews by people, so keep this in mind when you read the decision.


## License

The `peer-review` skill is distributed under the Apache License 2.0. See `LICENSE` for details.


## Help

If you have questions, bug reports or feature requests, please post them in [Issues](https://github.com/t-0hmura/peer-review/issues).
