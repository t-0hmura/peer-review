Several independent peer reviews of one manuscript have been fact-checked. Build the issue ledger.
Inputs, all in the current directory: $files. The reviews are in reviews/ and their fact-check tables are in checks/ (one table per review, finding IDs prefixed by the review's name).
Steps, in order; do not skip a finding:
1. Group the findings that raise the same issue into one issue (I1, I2, ...). Every finding ID must appear in exactly one issue.
2. For each issue, re-open the manuscript locations yourself and give one status:
   - FALSE-POSITIVE: the issue rests on a false or misread statement about the manuscript, on a defect of the supplied files, or on material the reviewer did not have.
   - ALREADY-ADDRESSED: the manuscript already states the limitation, gives the rationale or presents the analysis the issue concerns, and the issue only asks for more of it.
   - VALID: the issue is true and is not already addressed, fully or in part (for a partial case, say which part is open).
   - OUT-OF-SCOPE: true, but about something other than this manuscript.
   Give the deciding location and a one-sentence reason.
3. Count the distinct reviews that raised each issue.
Do not decide importance or the editorial outcome. Do not edit any file.
Output: one Markdown table with the columns Issue | Summary (30 words or fewer) | Findings | Reviews (n) | Status | Location | Reason. End with the line `ISSUES: <n> VALID: <n> ALREADY-ADDRESSED: <n> FALSE-POSITIVE: <n> OUT-OF-SCOPE: <n>`.
