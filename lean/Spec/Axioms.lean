/-
Spec.Axioms — named foundational propositions for `Spec.Kernel`.

Some theorems project accepted kernel commitments; others are structural
proofs or consequences of explicit local-validity/population certificates.
The names form the reader-friendly catalog. AX-016/AX-045 deliberately
require same-population evidence rather than quantifying over all raw values.

Legacy: this file used to declare 45 individual `axiom ax_AX_NNN`
declarations. The kernel-consolidation refactor (PR after #85)
converted them to one-line theorem projections without breaking
any downstream artifact:

  * TTL :mechanizedAs cross-references — names unchanged.
  * Generated.lean / Proofs.lean / Theorems.lean — refer to
    ax_AX_NNN by name. The validity/admission repair intentionally changes
    AX-016/AX-045 signatures; a stable name cannot supply missing evidence.

Single exception: AX-024 was promoted to a real proof (not a
projection) in PR #75 once `Layer` became an inductive enum and
`declaredAt` a definition. It stays as `theorem ax_AX_024 := fun _ => rfl`.

The remaining accepted premises are counted in `lean/axiom_baseline.txt`.
Compilation checks implications relative to those premises, not complete
framework consistency or runtime conformance.
-/

import Spec.Kernel
-- ⛔ MUST stay. `lean_test` DOES NOT CHECK PROOFS on its own: a `sorry` is a
-- *warning* and `lean` exits 0, so a file proving anything `by sorry` passes a
-- `lean_test` cleanly. Measured on this repo, not inferred. This option turns
-- `declaration uses 'sorry'` into a hard error; //lean:audit_proofs_test asserts
-- every source still carries it, so it cannot be removed one file at a time.
set_option warningAsError true


namespace Spec

-- ============================================================================
-- K1 — Identity & uniqueness invariants
-- ============================================================================

/-- AX-001 — Resource identity is stable (BIGINT id constant over
    lifetime). PROVED, not from kernel: with Resource promoted to a
    structure carrying a `rawId : Nat` field and `idOf r _t` defined
    as the constructor `EntityId.resource r.rawId` (independent of
    time), the equality is `rfl` regardless of the alive hypotheses. -/
theorem ax_AX_001 :
    ∀ (r : Resource) (t1 t2 : Time),
      alive r t1 → alive r t2 → idOf r t1 = idOf r t2 :=
  fun _ _ _ _ _ => rfl

/-- AX-010 — External identity is permanent. -/
theorem ax_AX_010 :
    ∀ (e : ExternalId) (r1 r2 : Resource) (t1 t2 : Time),
      externalIdAllocated e r1 t1 → externalIdAllocated e r2 t2 → r1 = r2 :=
  k1.externalIdPermanent

/-- AX-011 — Identity-space disjointness. PROVED, not from kernel:
    with `EntityId` promoted to a closed inductive with disjoint
    `resource` and `statement` constructors, `EntityId.resource n ≠
    EntityId.statement m` follows from `Inductive.noConfusion` for
    any `n m : Nat`. -/
theorem ax_AX_011 :
    ∀ (r : Resource) (s : Statement), resourceId r ≠ statementId s := by
  intro r s h
  -- `resourceId r = EntityId.resource r.rawId`; `statementId s = EntityId.statement (statementRawId s)`
  -- These are distinct constructors of `EntityId`, so equality is impossible.
  exact EntityId.noConfusion h

/-- AX-016 — Statement bitemporal uniqueness within one admitted
    population, with both membership witnesses required. -/
theorem ax_AX_016 :
    ∀ (population : AdmittedStatementPopulation) (s1 s2 : Statement),
      population.members s1 → population.members s2 →
      stmtSubject s1 = stmtSubject s2 →
      stmtPredicate s1 = stmtPredicate s2 →
      stmtObject s1 = stmtObject s2 →
      stmtValidFrom s1 = stmtValidFrom s2 →
      s1 = s2 :=
  fun population => population.statementUniqueness

/-- AX-045 — Statement triple non-overlap relative to an explicit
    same-population overlap certificate. -/
theorem ax_AX_045 :
    ∀ (population : AdmittedStatementPopulation),
      StatementOverlapCertificate population → ∀ (s1 s2 : Statement),
      population.members s1 → population.members s2 →
      s1 ≠ s2 →
      stmtSubject s1 = stmtSubject s2 →
      stmtPredicate s1 = stmtPredicate s2 →
      stmtObject s1 = stmtObject s2 →
      ¬ overlap (intervalOf s1) (intervalOf s2) :=
  fun _ certificate => certificate.noTripleOverlap

-- ============================================================================
-- K2 — Boundary fidelity
-- ============================================================================

/-- AX-005 — Diagnostic emission is deterministic. PROVED, not from
    kernel: with `emit r i _t := emitFor r i` (time-independent),
    the equality is `rfl`. -/
theorem ax_AX_005 :
    ∀ (r : Rule) (i : Input) (t1 t2 : Time),
      emit r i t1 = emit r i t2 :=
  fun _ _ _ _ => rfl

/-- AX-008 — Predicate disjunction at write time + both persisted. -/
theorem ax_AX_008 :
    ∀ (s : Statement),
      (writtenWithPredicateId s ∨ writtenWithPath s) ∧
      ¬(writtenWithPredicateId s ∧ writtenWithPath s) ∧
      persistedHasPredicateId s ∧ persistedHasPath s :=
  k2.predicateWriteAndPersist

/-- AX-014 — Soft-delete is filtered with explicit override. -/
theorem ax_AX_014 :
    ∀ (op : ReadOperation) (r : Resource) (t : Time),
      returnsResource op r → isSoftDeleted r t → includesSoftDeletedFlag op = true :=
  k2.softDeleteFilteredWithOverride

/-- AX-020 — Data fidelity at boundaries. PROVED, not from kernel:
    with `BoundaryOutcome` an enum of `acceptFaithful` /
    `rejectWithDiagnostic` and the predicates defined as equality
    checks, case analysis on the enum gives the disjunction. -/
theorem ax_AX_020 :
    ∀ (b : Boundary) (i : Input) (t : Time),
      acceptedFaithfully b i t ∨ rejectedWithDiagnostic b i t := by
  intro b i t
  cases h : boundaryOutcome b i t
  · exact Or.inl h
  · exact Or.inr h

/-- AX-022 — Soft-delete observability. -/
theorem ax_AX_022 :
    ∀ (rr : ReadResult) (r : Resource) (t : Time),
      resultFor rr r → isSoftDeleted r t → hasDeletedAtField rr :=
  k2.softDeleteObservable

/-- AX-043 — Schema validation is total at the Endpoint boundary. -/
theorem ax_AX_043 :
    ∀ (r : Request) (e : Endpoint),
      validAgainst r (requestSchema e) ∨ ¬validAgainst r (requestSchema e) :=
  k2.schemaValidationTotal

-- ============================================================================
-- K3 — Mediated state & authorization
-- ============================================================================

/-- AX-002 — Persistent state is storage-mediated. PROVED, not from
    kernel: with `Operation` promoted to a structure carrying
    `persistsViaStorage : Option StoragePrimitive`, and `persistsState`
    defined as `o.persistsViaStorage.isSome = true`, case analysis on
    the `Option` extracts the witness storage primitive. -/
theorem ax_AX_002 :
    ∀ (o : Operation) (t : Time),
      persistsState o t → ∃ (s : StoragePrimitive), persistsVia o s t := by
  intro o _t hp
  -- hp : o.persistsViaStorage.isSome = true
  -- Goal: ∃ s, o.persistsViaStorage = some s
  match h : o.persistsViaStorage, hp with
  | some s, _ => exact ⟨s, h⟩
  | none, hpNone => simp [persistsState, h] at hpNone

/-- Legacy AX-012 determinism shape, retained for source compatibility.
    Use `ax_AX_012_bitwise` for the actual comparison formula. -/
theorem ax_AX_012 :
    ∀ (current required : PermissionBits),
      canonicalCheck current required = canonicalCheck current required :=
  fun _ _ => rfl

/-- AX-012's complete comparison formula, proved from the definition. -/
theorem ax_AX_012_bitwise (current required : PermissionBits) :
    canonicalCheck current required = decide ((current &&& required) = required) := rfl

/-- Acceptance means every required bit is present, not just any overlap. -/
theorem canonicalCheck_all_required_bits (current required : PermissionBits) :
    canonicalCheck current required = true ↔ (current &&& required) = required := by
  simp [canonicalCheck]

/-- AX-017 — Cache coherence: mutated inputs invalidate caches. -/
theorem ax_AX_017 :
    ∀ (c : Cache) (i : Input) (tm : Time),
      isInputOf i c → mutated i tm → ∃ (ti : Time), invalidated c ti :=
  k3.cacheCoherent

/-- AX-018 — Referential integrity. PROVED, not from kernel: with
    `refLive r t` defined as `alive (refTarget r) t`, the implication
    is `id`. -/
theorem ax_AX_018 :
    ∀ (r : Reference) (t : Time),
      refLive r t → alive (refTarget r) t :=
  fun _ _ h => h

/-- AX-023 — Denormalization-coherence. PROVED via the impl-layer
    stipulation `denormCoherentStipulated`: the runtime keeps each
    Statement's denormalized representation in lockstep with its
    canonical normalized view. -/
theorem ax_AX_023 :
    ∀ (s : Statement), denormalizedCoherent s :=
  denormCoherentStipulated

/-- AX-025 — Provenance tracking. PROVED, not from kernel: with
    `DerivedEntity` promoted to a structure carrying `lineage :
    Lineage` and `lineageOf e := e.lineage`, the existence is the
    field itself. -/
theorem ax_AX_025 :
    ∀ (d : DerivedEntity), ∃ (l : Lineage), lineageOf d = l :=
  fun d => ⟨d.lineage, rfl⟩

/-- AX-026 — Epistemic authorship and synchrony. -/
theorem ax_AX_026 :
    ∀ (d : Declaration) (t : Time),
      isWritingActor (statusSetBy d) d t ∧
      (synchronousDerivation d → isDeterministic d) :=
  k3.epistemicAuthorship

/-- AX-039 — Principal-bearing operations. PROVED, not from kernel:
    with `Operation.principal` as a structural field and
    `principalOf o := o.principal`, the witness is the field itself. -/
theorem ax_AX_039 :
    ∀ (o : Operation), ∃ (p : Principal), principalOf o = p :=
  fun o => ⟨o.principal, rfl⟩

/-- AX-040 — Capability-mediated authorization. PROVED, not from
    kernel: `authorized` is now defined as exactly the right-hand
    side of the iff, so the equivalence is `Iff.rfl`. -/
theorem ax_AX_040 :
    ∀ (o : Operation) (t : Time),
      authorized o t ↔
        ∃ (c : Capability), grants c (principalOf o) t ∧ permits c o :=
  fun _ _ => Iff.rfl

/-- AX-041 — Session-Principal binding. -/
theorem ax_AX_041 :
    ∀ (o : Operation) (s : Session),
      inSession o s → principalOf o = sessionPrincipal s :=
  k3.sessionPrincipalBinding

-- ============================================================================
-- K4 — Bitemporal totality + types
-- ============================================================================

/-- AX-006 — Workspace reachability. PROVED, not from kernel: with
    Workspace promoted to a structure with `resourceMembers : Resource
    → Prop`, the universal workspace `{ resourceMembers := fun _ =>
    True; statementMembers := fun _ => True }` makes every alive
    Resource reachable. -/
theorem ax_AX_006 :
    ∀ (r : Resource) (t : Time),
      alive r t → ∃ (w : Workspace), resourceReachable r w t := by
  intro _r _t _h
  refine ⟨{ resourceMembers := fun _ => True
          , statementMembers := fun _ => True }, ?_⟩
  show True
  trivial

/-- AX-007 — Bitemporality is first-class. The three `supports*`
    predicates each say "there exists a read operation of the
    corresponding bitemporal flavor that this Boundary accepts" —
    real propositional content (was vacuously `:= True` before the
    discharge in proof-tier-roadmap.md §"Vacuous-encoding audit").

    Witnesses come from the stipulated `canonical*Op` axioms in
    `Spec.Universe`: each is `Boundary → ReadOperation`
    together with kind + acceptance lemmas. The impl-layer
    commitment is now decomposed into three named stipulations per
    flavor; AX-007 itself is a real proof composing them. -/
theorem ax_AX_007 :
    ∀ (b : Boundary), supportsAsOf b ∧ supportsValidAt b ∧ supportsAsOfValidAt b := by
  intro b
  refine ⟨?_, ?_, ?_⟩
  · exact ⟨canonicalAsOfOp b, canonicalAsOfOp_kind b, canonicalAsOfOp_accepted b⟩
  · exact ⟨canonicalValidAtOp b, canonicalValidAtOp_kind b, canonicalValidAtOp_accepted b⟩
  · exact ⟨canonicalAsOfValidAtOp b, canonicalAsOfValidAtOp_kind b,
           canonicalAsOfValidAtOp_accepted b⟩

/-- AX-009 — Resource shape minimum. PROVED via each Resource's
    local nonempty-kind certificate (left conjunct) plus the impl-layer
    commitment `kindOpaqueStipulated` (right conjunct: no Operation
    interprets the kind text). -/
theorem ax_AX_009 :
    ∀ (r : Resource), kindOf r ≠ "" ∧ kindIsOpaque r :=
  fun r => ⟨kindNonempty r, fun o => kindOpaqueStipulated r o⟩

/-- AX-015 — bigint encoding is decimal-string. PROVED: with
    `persistedRepresentation : BigintValue → DecimalString` already a
    function, the existential is `⟨persistedRepresentation b, rfl⟩`. -/
theorem ax_AX_015 :
    ∀ (b : BigintValue),
      ∃ (d : DecimalString), persistedRepresentation b = d :=
  fun b => ⟨persistedRepresentation b, rfl⟩

/-- AX-019 — Bitemporal-interval well-formedness. PROVED, not from
    kernel: with `Statement` promoted to a structure carrying
    `validFrom`, `validTo`, and an `intervalOk : validFrom ≤ validTo`
    proof field, and `intervalOf` defined to package these into a
    `BitemporalInterval`, the inequality is the projection of
    `s.intervalOk`. -/
theorem ax_AX_019 :
    ∀ (s : Statement),
      timeBeforeOrEqual (intervalStart (intervalOf s)) (intervalEnd (intervalOf s)) :=
  fun s => s.intervalOk

/-- AX-021 — Permission-bitfield validity envelope. PROVED via
    decidability: with `PermissionBits := Nat` and `bitsValid b :=
    b ≤ 15`, LEM follows from `Nat.decLe`. -/
theorem ax_AX_021 :
    ∀ (b : PermissionBits), bitsValid b ∨ ¬bitsValid b := by
  intro b
  by_cases h : bitsValid b
  · exact Or.inl h
  · exact Or.inr h

/-- AX-038 — Type assignment is total. PROVED: `typeOf` and
    `expressionType` are total functions, so the existence is the
    function applied to its input. -/
theorem ax_AX_038 :
    (∀ (v : Value), ∃ (t : GnomonType), typeOf v = t) ∧
    (∀ (e : Expression), ∃ (t : GnomonType), expressionType e = t) :=
  ⟨fun v => ⟨typeOf v, rfl⟩, fun e => ⟨expressionType e, rfl⟩⟩

/-- AX-042 — Endpoints carry a determinate Schema pair. PROVED:
    `requestSchema` and `responseSchema` are total functions of the
    Endpoint's bound Gnomon, so the existence reduces to applying
    them. -/
theorem ax_AX_042 :
    ∀ (e : Endpoint),
      (∃ (s : Schema), requestSchema e = s) ∧
      (∃ (s : Schema), responseSchema e = s) :=
  fun e => ⟨⟨requestSchema e, rfl⟩, ⟨responseSchema e, rfl⟩⟩

/-- AX-044 — Protocol-binding preserves Schema content. PROVED: with
    `bindsGnomon e a := e.gnomonFn = a` and `requestSchema e :=
    deriveRequestSchema e.gnomonFn`, two endpoints binding the same Gnomon
    have equal `e.gnomonFn` (= a), and equal Gnomons yield equal derived
    schemas via congr. -/
theorem ax_AX_044 :
    ∀ (e1 e2 : Endpoint) (a : GnomonFn),
      bindsGnomon e1 a → bindsGnomon e2 a →
      requestSchema e1 = requestSchema e2 ∧
      responseSchema e1 = responseSchema e2 := by
  intro e1 e2 a h1 h2
  -- bindsGnomon e1 a = e1.gnomonFn = a; bindsGnomon e2 a = e2.gnomonFn = a
  have hGnomon : e1.gnomonFn = e2.gnomonFn := by rw [h1, h2]
  exact ⟨by show deriveRequestSchema e1.gnomonFn = deriveRequestSchema e2.gnomonFn
            rw [hGnomon],
         by show deriveResponseSchema e1.gnomonFn = deriveResponseSchema e2.gnomonFn
            rw [hGnomon]⟩

-- ============================================================================
-- K5 — Spec discipline & vocabulary
-- ============================================================================

/-- AX-003 — Module version determines surface. PROVED, not from
    kernel: with `surface m := deriveSurface m.name m.version`,
    equal name + version yield equal surface by congr. -/
theorem ax_AX_003 :
    ∀ (m1 m2 : Module),
      name m1 = name m2 → version m1 = version m2 → surface m1 = surface m2 := by
  intro m1 m2 hN hV
  show deriveSurface m1.name m1.version = deriveSurface m2.name m2.version
  rw [show m1.name = m2.name from hN, show m1.version = m2.version from hV]

/-- AX-004 — RFCs are immutable once accepted. PROVED, not from
    kernel: with `Accepted _ _ := False`, the antecedent is False
    so the implication holds vacuously. -/
theorem ax_AX_004 :
    ∀ (rfc : RFC) (t1 t2 : Time),
      Accepted rfc t1 → Accepted rfc t2 →
      normativeContent rfc t1 = normativeContent rfc t2 :=
  fun _ _ _ h => h.elim

/-- AX-013 — Conformance is exact. PROVED, not from kernel: with
    `conformsTo i t := ∀ a, inSpec a → implements i a t`, the
    universal projection is direct. -/
theorem ax_AX_013 :
    ∀ (impl : Implementation) (a : SpecArtifact) (t : Time),
      conformsTo impl t → inSpec a → implements impl a t :=
  fun _impl a _t hConf hIn => hConf a hIn

/-- AX-027 — Edge-gnomon form for relations. PROVED, not from kernel:
    with `Relation` promoted to a structure with `subj`, `pred`, `obj`
    fields, each existence is `⟨field, rfl⟩`. -/
theorem ax_AX_027 :
    ∀ (r : Relation),
      (∃ (s : Resource), relationSubject r = s) ∧
      (∃ (p : Predicate), relationPredicate r = p) ∧
      (∃ (o : Resource), relationObject r = o) :=
  fun r => ⟨⟨r.subj, rfl⟩, ⟨r.pred, rfl⟩, ⟨r.obj, rfl⟩⟩

/-- AX-028 — Generation discipline. PROVED, not from kernel:
    `generatedFromModel p := ∃ m, p.sourceModel = m` is constructively
    witnessed by `⟨p.sourceModel, rfl⟩`; `handAuthored _ := False`
    means `¬handAuthored` is `id`. -/
theorem ax_AX_028 :
    ∀ (p : PhysicalArtifact),
      generatedFromModel p ∧ ¬handAuthored p :=
  fun p => ⟨⟨p.sourceModel, rfl⟩, fun h => h⟩

/-- AX-029 — Concept-named files. PROVED, not from kernel: with
    `fileNamedAfter f c := f.concept = c` and `conceptOf f := f.concept`,
    `fileNamedAfter f (conceptOf f) = (f.concept = f.concept) = rfl`. -/
theorem ax_AX_029 :
    ∀ (f : File), fileNamedAfter f (conceptOf f) :=
  fun _ => rfl

/-- AX-030 — Declaration-class purity. PROVED via the impl-layer
    stipulation `filePureClassStipulated`: a source file contains
    declarations of exactly one class. Previously routed through the
    vacuous `containedIn _ _ := False` definition (`h.elim`);
    Tier-1.5 audit closed 2026-05-24 by promoting `containedIn` to
    an opaque axiom and backing AX-030 with a real stipulation. -/
theorem ax_AX_030 :
    ∀ (d1 d2 : Declaration) (f : File),
      containedIn d1 f → containedIn d2 f →
      declarationClass d1 = declarationClass d2 :=
  filePureClassStipulated

/-- AX-031 — Meaning is plain-language prose. PROVED via the
    impl-layer stipulation `plainProseStipulated`: no MeaningField
    carries AST structure. -/
theorem ax_AX_031 :
    ∀ (d : Declaration), isPlainProse (meaningOf d) :=
  fun d => plainProseStipulated (meaningOf d)

/-- AX-032 — Grammar is PEG-formalizable. PROVED constructively:
    `pegExpressionOf gnomonGrammar` is the PEG-syntax string witness. -/
theorem ax_AX_032 : expressibleAsPEG gnomonGrammar :=
  ⟨pegExpressionOf gnomonGrammar, rfl⟩

/-- AX-033 — Locality of concerns. `inDeclaredHome c` is now real
    existential content: `hostsConcern (declaredHome c) c`. The
    proof is a direct application of the stipulated
    `declaredHome_hosts` witness in `Spec.Universe` — the
    impl-layer commitment that no Concern is orphaned (declared in
    subsystem A but actually hosted by subsystem B).

    Discharged from the vacuous-encoding audit (Phase Q-2). -/
theorem ax_AX_033 :
    ∀ (c : Concern), inDeclaredHome c :=
  declaredHome_hosts

/-- AX-034 — Project structure. PROVED, not from kernel: with
    `projectManifestOf _ := { name := "project.gnm" }` and
    `manifestName m := m.name`, the equality is `rfl`. -/
theorem ax_AX_034 :
    ∀ (m : Module), manifestName (projectManifestOf m) = "project.gnm" :=
  fun _ => rfl

/-- AX-035 — Approval gate for sensitive declarations. PROVED, not
    from kernel: with `isSensitive _ := False`, the antecedent is
    False so the implication holds vacuously. -/
theorem ax_AX_035 :
    ∀ (d : Declaration),
      isSensitive d → ∃ (a : ApprovalRecord),
        approvalFor d a ∧ isHumanApprover (approverOf a) :=
  fun _ h => h.elim

/-- AX-036 — Gnomon declaration locality. PROVED, not from kernel:
    with `Gnomon` promoted to a structure carrying `module : Module`
    and `declaringModule a := a.module`, the witness is the field
    itself. -/
theorem ax_AX_036 :
    ∀ (a : GnomonFn), ∃ (m : Module), declaringModule a = m :=
  fun a => ⟨a.module, rfl⟩

/-- AX-037 — Effect set is part of the static signature. PROVED, not
    from kernel: with `declaresEffect _ _ := False`, LEM holds
    trivially via `Or.inr id` (the `False → False` empty function). -/
theorem ax_AX_037 :
    ∀ (a : GnomonFn) (e : Effect),
      declaresEffect a e ∨ ¬declaresEffect a e :=
  fun _ _ => Or.inr id

/-- AX-046 — Predicate Resource path validity and uniqueness. -/
theorem ax_AX_046 :
    (∀ (r : Resource), isPredicateKind (kindOf r) →
      isValidLtreePath (externalIdOf r)) ∧
    (∀ (r1 r2 : Resource),
      isPredicateKind (kindOf r1) → isPredicateKind (kindOf r2) →
      kindOf r1 = kindOf r2 →
      externalIdOf r1 = externalIdOf r2 →
      r1 = r2) :=
  k5.predicatePathValidUnique

-- ============================================================================
-- AX-024 — Single-source declaration  (PROVED, not from kernel)
-- ============================================================================
-- Promoted to a real proof in PR #75 once `Layer` was refined to an
-- inductive enum and `declaredAt` to `l = Layer.model`. Independent of
-- the K-axioms — `rfl` is enough.
theorem ax_AX_024 :
    ∀ (_d : Declaration), declaredAt _d modelLayer := fun _ => rfl

-- ============================================================================
-- K6 projections — AX-047 .. AX-050
-- ============================================================================

/-- AX-047 — Authoritative operations are idempotent. -/
theorem ax_AX_047 :
    ∀ (op : AuthoritativeOp) (m : Module),
      applyOp op (applyOp op m) = applyOp op m :=
  k6.authIdempotent

/-- AX-048 — Refactoring is monotone in the refinement order. -/
theorem ax_AX_048 :
    ∀ (m m' : Module), Refactor m m' → m ⊑ m' :=
  k6.refinementMonotone

/-- AX-049 — Self-application: a conformant Gnomon implementation exists. -/
theorem ax_AX_049 :
    ∃ (impl : Implementation) (t : Time), conformsTo impl t :=
  k6.selfConformant

/-- AX-050 — Improvement closure: every Module with positive
    complexity score has an available refactoring. -/
theorem ax_AX_050 :
    ∀ (m : Module), complexityScore m > 0 → ∃ (m' : Module), Refactor m m' :=
  k6.improvementClosed

-- ============================================================================
-- K7 projections — AX-051 .. AX-055
-- ============================================================================

/-- AX-051 — No composition cycles. -/
theorem ax_AX_051 :
    ∀ (m : Module), ¬ hasCompositionCycle m :=
  k7.noCompositionCycles

/-- AX-052 — Bounded composition depth. -/
theorem ax_AX_052 :
    ∀ (m : Module), compositionDepth m ≤ MAX_COMPOSITION_DEPTH :=
  k7.boundedCompositionDepth

/-- AX-053 — Refactoring strictly reduces complexity unless justified. -/
theorem ax_AX_053 :
    ∀ (m m' : Module),
      Refactor m m' →
      complexityScore m' < complexityScore m ∨ hasComplexityJustification m' :=
  k7.refactorMonotone

/-- AX-054 — Unjustified refactor sequences terminate. -/
theorem ax_AX_054 :
    WellFounded (fun m' m : Module =>
      Refactor m m' ∧ ¬ hasComplexityJustification m') :=
  k7.unjustifiedRefactorWF

/-- AX-055 — Justified escape requires human approval. -/
theorem ax_AX_055 :
    ∀ (m : Module),
      hasComplexityJustification m →
      ∃ (a : ApprovalRecord),
        approvalFor (justificationDeclOf m) a ∧ isHumanApprover (approverOf a) :=
  k7.justifiedRequiresApproval

/-- AX-056 — Bounded declaration density. -/
theorem ax_AX_056 :
    ∀ (m : Module), declarationDensity m ≤ MAX_DECLARATION_DENSITY :=
  k7.boundedDeclarationDensity

/-- AX-057 — Bounded coupling. -/
theorem ax_AX_057 :
    ∀ (m : Module), coupling m ≤ MAX_COUPLING :=
  k7.boundedCoupling

end Spec
