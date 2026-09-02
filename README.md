# Maxwell

Maxwell is Noam's structural and mechanical experimentation environment.

Its bounded responsibility includes:

- load paths, stresses, stiffness, deflection, stability, and reactions;
- structural idealisations, loads, supports, releases, and combinations;
- connections, differential movement, tolerances, and serviceability;
- form finding and geometry/structure interaction;
- solver preparation, execution, validation, and evidence;
- sensitivity and uncertainty within declared model limits.

Maxwell does not own the shared facade definition or project-wide decisions. It
translates graph-linked facade objects into purpose-specific structural models,
returns validated observations and artefacts, and attaches them to the same
objects in Noam's knowledge graph.

## Current state

Maxwell is intentionally a blank slate. No solver, internal laboratory,
analysis schema, or implementation is part of Maxwell until the first Noam
vertical slice establishes the shared facade-object and knowledge-graph
contracts it must implement.

The first Maxwell capability will be the smallest bounded structural service
needed by that slice. Its model, evidence, validation, and API will be designed
against Noam's contracts rather than inherited from an unrelated experiment.

The shared product architecture is documented in [Noam](../noam/README.md).
