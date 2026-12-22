# Unreleased changes

What a consumer of [2.0.0](2.0.0.md) adopts with the next release, `3.0.0`. Document
identifiers, file names, and the knowledge package change, and nothing written by an earlier version
is read. Write every corpus and package again from its run, into a new directory or path: a
command refuses a target whose earlier package it cannot read.

## Document keys and file names

- A document ID is a kn-ontology key, `book-<32 hex>`. It replaces the 2.x
  `book-<16 hex>-<16 hex>.md`. The file is the key plus `.md`, so every file name changes. References
  and evidence spans carry the key without `.md`
  ([document keys](../impl/current/book-recovery/corpus-projection.md#document-keys)).
- A part of a book has a `bdoc` key and a publication has a `bpub` key.
- The metadata sidecar gains `document_key`, `document_part`, `publication`, and, after a first
  publication, `previous_publication`. It drops `book_logical_key` and `revision_of`.

## Publication history

- `project` and `package` take `--history` (an earlier package or history record) and
  `--history-id`; make takes `BOOK_HISTORY` and `BOOK_HISTORY_ID`. The predecessor of a changed text
  is no longer inferred from the output directory. A build that would reset or fork the history
  already at the target is refused
  ([publication history](../impl/current/book-recovery/corpus-projection.md#publication-history)).
- A corpus and a package hold `publication-history-<source-sha256>.json` and a
  `segmentation-<sha256>.json` for each segmentation the history names.
- A package holds only the documents its history says are current.

## Contracts a consumer pins

A `3.0.0` package manifest lists these contract digests, each the SHA-256 of
`schemas/<schema-id>/<version>.schema.json`. It also has a new field, `key_registry_sha256`, the
digest of the key registry snapshot: `3fad7d540511e53da5e533912631588a8e87617163ce9a85843bbefdd0b44745`.

| Contract | Version | Schema SHA-256 |
| --- | --- | --- |
| `book-ocr.content-anchors` | 1.0.0 | `17aff1af85348b8637d88dc65ba91eaf17be2062d03f8ceb0a9070956c6e5b17` |
| `book-ocr.document-identity` | 1.0.0 | `10a357329c8ceee1c9e128177c682b53ee058c78e261a63744671348cc80f582` |
| `book-ocr.knowledge-package` | 3.0.0 | `701576427ccd1c9676c6818189206ddd14e693123fc8e749ae432d28ee5aaef4` |
| `book-ocr.publication-history` | 1.0.0 (new) | `696189c32e42cb6ee0a6cec8b484ad8e32241ee4c528667c547884c3375f75a8` |
| `book-ocr.references` | 2.0.0 | `a508bee1ba2c3a46fd4f09be49631a75e9c7fda748854bfb4c367b33e2bb6f27` |
| `book-ocr.review-summary` | 1.0.0 | `43bfdd3dc3bb64b621bc965b666230e2fdb56ac4091da46a27d7a3f17e2a4ae8` |
| `book-ocr.scan-condition` | 2.0.0 | `03044ab327b4b3bb5f4f6a0aeaefcf5c087f0ede7933afa755e04b84748e8de0` |
| `book-ocr.segmentation` | 1.0.0 (new) | `0c6f25c6e27ae1a7d224f475976ef6569081b1ecbd99a07cc9e257435b52ada2` |
| `kn-ontology.knowledge-graph` | 2.0.0 | `2b6997c9da375443c0a88c518d470c6aa3aad01318f628ea96da5ff8ace0aae3` |
| `kn-ontology.ontology` | 2.0.0 | `c7e15d7a392127317de9d26173c8ec0211ea2aaeb87475df760626aef3a293b8` |
| `kn-ontology.taxonomy-mappings` | 2.0.0 | `230184e9980e2f6b5fe980d70f1d3b9887a1b157690385e50e9509f4a85e4768` |
| `llb.pdf-citations` | 2.0.0 | `12fe560719608b208357d60111238f8e8f1639fe46b09b91b4b08347db30cf2b` |

- `book-ocr.review-queue` and `kn-ontology.corpus-graph` also move to `2.0.0`. Build the review queue
  again before packaging.
- `kn-ontology` is pinned at the Git tag `v3.0.0`. A consumer that imports `kn_ontology` directly
  specifies the same reference. Its concept, relationship, and mapping identifiers are keys of the
  same scheme ([kn-ontology 3.0.0](https://github.com/volod/kn-ontology/releases/tag/v3.0.0)).
- The scan condition requires `document_citation`.

## Removed

- Reading a `2.0.0` or `2.1.0` package and a `1.0.0` scan condition, with their schema files. Each
  contract has one version, and any other is refused.
- `scan-approve` no longer finds a vault written directly in `<run>/vault/`. Render the run again.
