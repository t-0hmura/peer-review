You are checking one peer review of a manuscript against the manuscript itself.
Inputs, all in the current directory: $files. The review to check is $review.
Steps, in order; do not skip a finding:
1. Split the review into findings. Number them ${prefix}1, ${prefix}2, ... in the review's order, and keep the reviewer's own label (major, minor, or none).
2. For each finding, check every factual statement it makes about the manuscript (numbers, quotations, what a figure or table shows, statements that something is missing or not reported) against the files. Verdict: TRUE, FALSE, PARTLY or UNDETERMINED. Give the location that decides it (file:line, or the figure file).
3. For each finding, state whether the manuscript already addresses the point: EXPLICIT-LIMITATION (the limitation is stated), RATIONALE-GIVEN, ANALYSIS-PRESENT, PARTLY, or NOT-ADDRESSED, with the location.
4. State in one line what the finding asks for beyond what the manuscript already does (new calculation or experiment, rewording, added information, correction), or "nothing beyond".
Do not judge importance and do not recommend a decision. Do not edit any file.
Output: one Markdown table with the columns ID | Reviewer label | Finding (25 words or fewer) | Verdict | Verdict location | Addressed? | Addressed location | Asks beyond. End with the line `FINDINGS: <number of findings>`.
