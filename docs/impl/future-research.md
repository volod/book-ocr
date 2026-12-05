# Closed Research Register

This register records research questions that were investigated to a decision and then stopped,
with the conditions that would make each worth reopening. Check it before opening a research task.
It is not a backlog or a changelog. Open work belongs in the [forward plan](plan.md), available
behavior in [current-state documentation](current.md), and measurements in
[task records](records/README.md). Each section links that evidence instead of restating it.

Every `##` section below this header is one closed question and follows these rules:

1. **Heading.** The task id the question carried in the plan, in backticks, then ` -- ` and the
   question in a few words. The id is no longer an open task.
2. **Question.** What was asked, in operator terms.
3. **Answer.** The decision, usually "no" or "not at this scale", what was measured, and what
   closed it. Link the task record and current-state pages that hold the evidence.
4. **Reopening condition.** What would have to be true, not merely attempted, for the question to
   be worth reopening. State a number or a change in the world, never more effort. When the
   condition waits on an authorization or an input nobody has yet, an open plan task can own the
   reopening path. Name it on a `- Reopening task:` line.
5. **Do not re-run.** Each direction already shown not to work, with a one-line reason it is closed
   by measurement rather than by budget, so a reopening does not repeat it.

```markdown
## `task-id` -- the question in a few words

### Question

### Answer

### Reopening condition

- Reopening task: `open-task-id`

### Do not re-run

- A dead direction -- the measurement that closed it.
```

The [planning workflow](../guide/planning-workflow.md#closed-research) covers adding, reopening,
and removing sections. `make lint-spec-plan` checks section structure and task references.

## `book-term-candidates` -- optional named-entity proposer

### Question

Does a named-entity proposer supply planted term or entity labels missed by the book's
apparatus, printed patterns, and exact reference labels?

### Answer

The deterministic readers reached full planted recall in every type. A fake proposer supplied
four duplicate planted entities and added zero distinct typed labels. The production readers
ship without a proposer. The comparison measures the value of the hook on the planted set.
[Task record](records/0043-pdf-source-ontology-book-term-candidates.md)

### Reopening condition

A reviewed fixture demonstrates at least one useful printed named entity missed by the
deterministic sources. An isolated local proposer must find that label with an exact resolved
span to qualify for adoption.

### Do not re-run

- The same planted trial cannot add label recall because the deterministic readers already
  find every planted label.

## `book-local-pdf-recognition-evaluation` -- a general-purpose local PDF lane

### Question

Can an explicit Docling OCR configuration or either local Unstructured strategy qualify for
general PDF page reading on the frozen handbook pilot?

### Answer

None of the tested configurations cleared the synthetic reading-order and source-geometry checks
together with nonempty grounded readings on the full pilot. Docling RapidOCR remains a candidate
for table scoring against the human-verified reference. The PDF-aware region reading informs
mixed PDF recovery. [Evaluation findings](current/book-recovery/pdf-recognition.md)
[Task record](records/0033-scanned-book-recovery-book-local-pdf-recognition-evaluation.md)

### Reopening condition

An updated configuration recovers and maps all four raster-control lines in column order
and returns grounded text on all 25 frozen pages, including PDF page 4. A mixed-page layout lane
also keeps both native and both raster prose lines with their source geometry and the table grid.

### Do not re-run

- The unchanged explicit Docling Tesseract and Unstructured configurations miss the title page.
- The unchanged Docling RapidOCR settings reverse a pair of raster-control lines.
- MarkItDown's built-in text-layer converter returns no raster text.

## `book-silent-misreading-routing` -- routing MinerU silent misreadings to review

### Question

MinerU reports no confidence, so a word it misreads reaches the vault and the corpus unmarked.
Can a second local reader, with or without a local adjudicator, put those words in the review
queue so that at least one flag in ten is a real error and at least half the errors are caught?

### Answer

Not with the local readers this host has. Checked against the scan, MinerU made 11 silent
misreadings in 14,214 words on the 25 pilot pages, seven of them numbers. RapidOCR and Tesseract
read each MinerU block from its own upright crop. The best rule, a number neither reader
confirms, caught 7 of the 11 but only 1 flag in 54 was real (15 flags per page). On a seeded
20-page sample of the whole book, none of 48 adjudicated flags was real (upper bound 6%). The
readers share MinerU's blind spots: both read the same wrong word, or neither reads the curved
gutter where the index errors are. The agent adjudicating the crops cleared the precision bar,
but a frontier model cannot ship. The strongest local vision model this 8 GB host runs,
Qwen3-VL 8B, adjudicating the same flags blind, kept 147 to 186 of the 374 false flags.
[Task record](records/0062-scanned-book-recovery-book-silent-misreading-routing.md)
[Uncertainty and review](current/book-recovery/uncertainty-and-review.md#silent-misreadings)

### Reopening condition

One of these must hold, measured on the pilot with the scan-checked truth of record 0062:

- A local adjudicator, shown the crop of each pilot flag of the number-neither-confirms rule,
  keeps at least 6 of its 7 real errors and at most 54 of its 374 false flags.
- A local reader's disagreement with MinerU alone meets both gates.
- A MinerU build reports per-word confidence that does.

### Do not re-run

- RapidOCR page lines merged under MinerU's regions (the resolve spans of record 0049): 3,703
  flags, 8 of 11 errors, precision 0.2%.
- RapidOCR or Tesseract per-block disagreement, alone, either, or both: at most 3 of 11 errors,
  because the readers misread the same words.
- Keeping only disagreements whose alternative is a dictionary word: no error caught.
- A number neither reader confirms, with no adjudicator: precision 1.8% on the pilot and 0 of 48 on
  the book sample.
- Qwen3-VL 8B instruct (4-bit, Ollama) reading the hidden token from a line strip: 3 of 7 real
  and 147 of 374 false flags kept, or 6 of 7 and 186 of 374 counting unreadable. A larger
  model of the same family that fits a bigger card is the reopening path, not a new prompt.
- GLM-OCR as an adjudicator: it transcribes the crop and ignores the question.
