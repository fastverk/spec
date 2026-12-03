## ADDED Requirements

### Requirement: Bind the Console to a reviewed consumer corpus

A consumer Console build MUST validate its consumer identity and record the pinned source revision, queried input digest, adapter and query revisions, and common read point. Requirement identifiers MUST be unique and stable across builds and prose-only edits of the same source requirement.

#### Scenario: Reviewed consumer corpus loads

- **WHEN** all payloads match the configured consumer and the reviewed build provenance
- **THEN** the Console renders that corpus and exposes its verified read point

#### Scenario: Configuration or inputs disagree

- **WHEN** a consumer build has missing inputs, a foreign corpus, mixed read points, or duplicate requirement identifiers
- **THEN** the build fails with a diagnostic identifying the mismatch

### Requirement: Maintain consumer authoring isolation

A consumer Console MUST keep its sign-in policy and proposal storage isolated. It MUST distinguish unavailable authoring facets from checked empty results and reject mutation requests while running read-only.

#### Scenario: A reviewer submits against the current read point

- **WHEN** an authorized reviewer submits a valid proposal for the configured consumer against the current read point
- **THEN** the Console appends a proposal to that consumer's log and leaves source unchanged

#### Scenario: A request cannot be authorized

- **WHEN** authoring is disabled or the request has an unauthorized identity or stale read point
- **THEN** the Console rejects the request before appending a proposal
