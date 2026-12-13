# Document citation in knowledge views

## Work contract

```markdown
#### document-citation-knowledge-views

The knowledge notes, the SKOS scheme, and the cross-source hub notes do not name the book they
come from, although kn-ontology 2.0.0 now carries a producer's citation in its views.

- Serves: `document-citation` -- [Document citation](../design/spec.md#document-citation)
- Agent status: CLEAR
- Dependencies: The locked kn-ontology `v2.0.0` source citations
  ([kn-ontology record 0007](https://github.com/volod/kn-ontology/blob/v2.0.0/docs/impl/records/0007-source-citation-stage-2-carry-source-citations.md)).
  That record leaves this rollout and its package acceptance to book-ocr.
- User-visible outcome: Every ontology-profile note that has properties carries the result's
  `citation` and `extended_name`. The native SKOS scheme in the vault and the package names the
  citation as `dcterms:bibliographicCitation`, and each cross-source hub note lists its member
  books' citations.
- Scope boundary: Passing the published identity's citation to `apply_profile`, `skos_turtle`,
  `book_publication`, and the profile check's `RenderedVault`; the package check that the SKOS
  member names the manifest's citation; the current docs and the 2.0.0 release notes. No
  `kn-ontology.*` record, concept ID, locator, or grouping changes, and the concepts hub keeps
  no properties.
- Data and artifact paths: The knowledge notes and Turtle under `<run>/vault/<folder name>/`, the
  package's SKOS member, and the corpus-graph vault.
- Execution path: `src/book_ocr/knowledge/vault/publication.py`, `knowledge/vault/findings.py`,
  `knowledge/graph/build.py`, `knowledge/corpus/publication.py`, and
  `src/book_ocr/knowledge_package/`, with tests over the planted book in all four ontology
  profiles and a two-book corpus.
- Acceptance gates: In every profile each knowledge note with properties carries the citation
  and an extended name holding it, and the profile check reports a changed and a missing
  citation. The Turtle parses and names the citation in the vault and the package. The
  ontology, mapping, and graph records equal those written without a citation byte for byte, and
  the vault re-renders byte for byte. A 2.1.0 package whose SKOS citation differs from its
  identity block is refused. Two books with equal citations stay separate hubs. `make ci`
  passes.
- Documentation target: [Document citation](current/book-recovery/citation.md#published-citation).
```

## Implementation and decisions

The installed and locked kn-ontology 2.0.0 supplies the profile citation fields, the SKOS
predicate, and the citation list for cross-source hubs. The vault renderer and validator use
those functions with the run's identity. The reading-note check covers the generated reading
and navigation notes because their extended names include pages. The profile check covers the
knowledge notes with the profile's page-free name format.

The standalone graph CLI passes the citation from the same publication load as its graph.
The Python writer accepts an optional citation for callers that already hold a graph record.
The package writer uses the identity copied into the package and used for its manifest. The
reader checks the citation on the same SKOS scheme where it checks access rights, using the
already parsed Turtle. The 2.0.0 fixture still verifies under its original contracts.

The corpus reads each citation from the rendered contents note in the same vault as its ontology
and mappings. The hub's `citations` property has one entry per member source digest in member
order. Validation regenerates the hub from its nested books and checks the reading vaults.
The JSON records, concept IDs, locators, and grouping rules retain their existing representation.

## Acceptance evidence

Accepted. `make ci` passed all 990 tests, formatting, lint, typing, complexity, shell lint,
documentation links, spec-plan integrity, and the checks over 37 contract families.
`make lint-md` and `git diff --check` also passed. The sandboxed CI attempt passed 987
tests and blocked three local-server tests at socket creation. The successful full rerun
had loopback access.

The 15 focused checks failed before implementation. The following run passed 237 tests. The
final CI gate includes the subsequent vault Turtle and hub citation removal checks.

```sh
.venv/bin/python -m pytest -o addopts='' -q \
  tests/knowledge tests/knowledge_package tests/recovery/publication --tb=short --show-capture=no
```

- The four synthetic six-page profile vaults carry the identity citation in every note with
  properties. Each validates and re-renders byte for byte after resume. Removing or changing a
  concept note citation gives the appropriate profile finding. Removing the Open Ontologies
  scheme citation gives a Turtle citation finding.
- The plain and profiled vaults have identical ontology and mapping bytes. Standalone exports of
  the same graph with and without a cited Turtle have identical graph JSON. Parsed vault,
  standalone, and package Turtle each carry the identity citation on the native concept scheme.
- A package comparison ran `write_package` on the same planted run with the current code and
  with the source from `git archive e4c931c`, both using `local-only` and language `en`.
  The ontology, mappings, and graph members were byte-identical. The Turtle and its manifest
  digest and size were the only changes to the package.
- Package reads reject a changed, missing, additional, or misplaced scheme citation even after
  the SKOS member digest and size have been updated. Bypassing the scheme citation check in
  memory made all four rejection cases fail. The original 2.0.0 ZIP verifies.
- The two planted PDFs have different source hashes and a shared citation with an accented
  title. Two reference hubs each retain both distinct memberships and both citation entries.
  Reversed input order yields identical corpus bytes. The validator refuses a reviewer hub
  whose citations were removed.

## Handoff

`make plan-status` went from four tasks (three agent, one human) to three (two agent, one
human). The capability registry marks `document-citation` as shipped. `multi-scan-target-run`
is now the next agent task and still owns the comparison, merge, and approval of the development
scans. It remains a prerequisite of `stage-5-implementation-audit` and
`book-ocr-2-release-finalization`.
