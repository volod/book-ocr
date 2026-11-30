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
