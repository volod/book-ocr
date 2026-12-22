# 0093 -- release-3-1-0

## Work contract

Direct request (2026-12-22) from the owner:

- move the kn-ontology pin to
  [`v3.1.0`](https://github.com/volod/kn-ontology/releases/tag/v3.1.0);
- publish the key registry manifest as a file, not only its digest;
- drop book-ocr's copy of `key_pattern`;
- write the `3.1.0` release notes and update the documentation.

The owner reviews the result, then commits, pushes, tags `v3.1.0`, and publishes the release.
Consumer pins stay in their repositories.

## Implementation and decisions

- **Registry file.** `registry/key-registry.json` holds `REGISTRY.canonical()` and nothing else, so
  its SHA-256 is the `key_registry_sha256` a package pins, and kn-ontology's `Registry.read` accepts
  it. `src/book_ocr/contracts/registry_file.py` writes and checks it from the catalog command behind
  `make generate-contracts` and `make check-contracts`.
- **Not a package member.** KN Event Horizon asked for a published snapshot file, because it could
  pin only a digest. A new member would change the fixed member set, the package schema, and its
  digest, and every consumer would have to re-pin. The snapshot is the same for every package of a
  release, so one file at the tag is enough.
- **Pattern.** `contracts/keys.py` calls `kn_ontology.keys.key_pattern` with `registry=REGISTRY`.
  The three pattern constants keep their values, so no schema file changed.
- **Version.** Minor: the file is an addition, and no key, schema, or digest moved. The removed
  function was not in the documented interface; the release notes name its replacement.
- **Lock.** uv 0.13.7 also rewrote dependency markers of CUDA packages. That rewrite is unrelated
  and was left out. `uv lock --check` accepts the lock with only the two version changes.

## Acceptance evidence

Status: accepted for the prepared release. The owner pushes the commit and tag and publishes the
release. CPU only, no model ran, 2026-12-22, on the Linux development host (Python 3.12).

- **Digests.** `sha256sum registry/key-registry.json` gives
  `3fad7d540511e53da5e533912631588a8e87617163ce9a85843bbefdd0b44745`, the digest of the 3.0.0 notes.
  `make generate-contracts` leaves `schemas/` unchanged. The published bytes load with
  `Registry.read` and derive a book-ocr key (`tests/contracts/test_keys.py`), and a missing or
  changed file fails the check (`tests/contracts/test_catalog.py`).
- **Both directions.** The planted fixture was packaged by `v3.0.0` and by this tree. Each release
  verifies the other's package. Both hold the same 30 members by name, with equal documents, keys,
  contract digests, and registry digest. The differences are the two version fields and the run id
  and capture time of each run.
- **Real book.** This tree verifies the 1,050-page handbook package that `3.0.0` wrote.
- **Consumer.** KN Event Horizon at `e782d94`, with its `3.0.0` pins unchanged, reads the new fixture
  package, and the registry file has the digest it pins.
- **Wheel.** Built from a clean copy of the tree and installed in a new environment with the locked
  runtime requirements, it reports `3.1.0` and passes `tests/wheel_smoke.py` from an empty directory.
- **Gates.** The static checks of `make ci`, Markdown lint, and both distribution builds pass. All
  1,122 tests pass, run as four parallel shards, with 92% combined coverage against the 90% floor.
  These are the parts of `make ci` and `make quality`; the two targets were not run as single
  commands.

What would overturn this: a tagged tree whose registry file or contract digests differ from the
notes, or a `3.0.0` package this release refuses.

Owner steps:

1. Review, commit, and push, then tag the release commit `v3.1.0` and push the tag.
2. Publish the GitHub release from the [release notes](../../releases/3.1.0.md).

## Handoff

The plan had no open task before or after, and no registry status changes. After the release, KN Event
Horizon and loc-lm-bench move their pins
([consumer checks](../../releases/3.1.0.md#consumer-checks)).
