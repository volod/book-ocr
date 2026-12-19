# Agent corrections and recheck

## Work contract

Complete the two-scan recovery using an agent to inspect images, correct readings and
recheck the result without interactive decisions. Refuse stale edits and incomplete
verdicts. Verify the rebuilt package.

## Implementation and decisions

Use the anchored reviewer edit and approval contracts. Preserve the baseline. An
external agent submits an attributed batch, resumes the merged run and returns verdicts
for the seeded sample plus all edited pages. Approval binds the sampled inputs and
published artifacts. Agent sessions never synthesize operator answers or accept warnings.

The initial sample omitted captions stored separately from the table grid. Include
them in sample text and honor explicit corrected captions in edited HTML. A synthetic
regression reproduced the old caption surviving an edit before the fix.

## Acceptance evidence

On 2026-12-19, Linux, RTX 4060 Ti 16 GB, 128 GB host RAM, the two aerospace scans
provided 1,067 and 1,043 pages. The merge kept 1,050 pages with printed 1 through 1,033.
MinerU standard CUDA recognition was reused throughout the correction pass.
Ollama Gemma 4 12B Q4_K_M used GPU inference on 111 pages flagged by differing table
numbers, at temperature zero and 8,192 context. The local model missed errors and
proposed unsupported readings. Codex GPT-6 compared the images and selected corrections.
This was targeted visual checking without independent transcription ground truth.

The final batch contained 40 edits on 12 pages. Comparing each original ledger byte
for byte and every resolved block against the baseline plus the proposed replacements
found no other changes. The stage report showed 6,288 cached results and 12 reruns.
The ordinary review queue alone would have missed the corrections. A new image, raw
reading, differing artifact digest or independent disagreement calls for another check.

The first corrected vault linked a table to the following footer. The inventory read
the HTML opening tag instead of its nested caption. The synthetic caption regression
failed on the absent inventory item. Sharing the leading caption parser restored five
caption entries on this run, increasing the numbered inventory from 2,358 to 2,363.
The change does not treat ordinary cell text as a caption.

After rerendering, all five restored entries named the expected page and target.
Validation reported zero findings and three warnings covering 1,745 ambiguous
references, 109 structure conflicts and 189 fallback page mappings. The local-only
package verified with 3,328 members covering all 1,050 pages and an 830-document
projection. The offline reader passed a headless Chrome navigation and content check.
Rendered PDF images matched their source selections on all pages. All pages had a
search layer. The portable archive passed its ZIP integrity check.

Seed 184 drew eight pages, four already edited. Adding the other eight edited pages
gave 16 image comparisons. The reader kept running headers and footers that the
approval text omitted. All eight computed checks passed and the agent recorded 16
matches with no operator answers. Status reported current approval. This same-agent
sample does not establish a book-wide error rate. The full CI gate passed 1,015 tests.

## Handoff

Closed `agent-recheck` under `multi-scan-recovery`. The agent lane returned from one
open task to zero. The human lane stayed empty.
