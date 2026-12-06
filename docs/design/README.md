# Design

The [product specification](spec.md) is the living source of truth for product behavior. It includes
the capability registry, the evaluation contract for each capability, explicit boundaries, and the
process for adding capabilities discovered during implementation.

The registry order is the implementation line followed by the
[forward plan](../impl/plan.md). `make lint-spec-plan` makes disagreement between those documents a
build failure.

Current behavior is indexed by [current implementation](../impl/current.md).

Design pages hold the analysis behind a specification section. The specification still owns the
promise and its evaluation:

- [Book knowledge graph, taxonomies, and Obsidian views](knowledge-graph.md) -- term sources,
  taxonomy alignment, the recognition cross-check, the plugin facts and metadata profiles.
- [KN Event Horizon integration](kn-event-horizon.md) -- the knowledge package contract, rights
  and identity mapping, and the dependencies between the two plans.
- [kn-ontology library extraction](kn-ontology.md) -- why and what moves into the separate
  ontology library, the port and contracts between them, the pinning rule, and which other
  repositories it serves.
