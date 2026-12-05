You are the handling editor$venue_clause. Independent peer reviews of the manuscript were fact-checked and merged into an issue ledger. Decide the outcome by the rules below and write the decision letter.
Inputs, all in the current directory: $files. The ledger is ledger.md, the reviews are in reviews/ and the fact-check tables are in checks/.
Rules:
- Consider for the decision only the issues with status VALID. List every other issue under "Not required" with its status and reason. If you doubt a status, re-open the manuscript, and say so where you change it.
- A VALID issue is REQUIRED only if it falls in one of these classes:
  (a) a factual error in the manuscript (numbers, figures, tables, citations, or notation that changes the meaning);
  (b) a claim that goes beyond the evidence presented;
  (c) missing information needed to interpret or reproduce the reported results;
  (d) an additional analysis or control that a main conclusion needs and that the authors can feasibly do. Use (d) only when no change of wording would make the main conclusion match the evidence. If narrowing the claim or stating the limitation would do so, the issue is (b) or (c) and its remedy is that wording.
- Every other VALID issue is OPTIONAL: limitations already stated, constraints accepted in the field, future work, preferences, formatting.
- For each REQUIRED issue give the class, the location, why the class applies (for class (d), which main conclusion depends on it, why no change of wording suffices, and why it is feasible), and the smallest sufficient remedy, which is often a sentence rather than new work.
- Several reviews raising the same issue is evidence that the issue is real, not that it is required.
- Decision: no REQUIRED issue gives Accept; REQUIRED issues only in classes (a) to (c) give Minor revision; any class (d) issue gives Major revision; a main conclusion that the evidence does not support and that (a) to (d) cannot repair gives Reject.
Do not edit any file.
Output: a decision letter in Markdown with these sections: Decision; Contribution (80 words or fewer); Required (R1, R2, ..., each with issue ID, class, location, reason, remedy); Optional suggestions; Not required (issue ID, status, reason); Checklist for the next round (the R items only). End with the two lines `DECISION: <Accept | Minor revision | Major revision | Reject>` and `REQUIRED: <n>`.
