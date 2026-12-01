# Mandatory PartnerProf protocol for Quantum Force research

**Scope:** Every computational stage must explicitly consider and, where a supported bounded model exists, invoke PartnerProf – Quanntum Core. This is an integration contract / checklist, **not** a claim that Nexus has installed a hosted PartnerProf runner or that a particular run has occurred.

## Stage gates

1. **Bootstrap:** call `partnerprof_knowledge_map` for each new PartnerProf request. Confirm supported domain and limitations. Don't infer support from the app name.
2. **Choose process:** read `get_process_contract`. Publicly available processes currently: `VERIFY` (admissibility), `FIND` (one witness within bounds), `EVOLVE` (declared state evolution). `ENUMERATE` and `LOCATE` are defined but not currently publicly executable.
3. **Choose representation:** use only accepted strict forms. Structured compatibility path: read `partnerprof_task_manifest` then create exact computational reality / request declaration; file paths such as DIMACS CNF, NPZ or Reality Matrix require their respective live input contract. Never pass free prose as computation input.
4. **Research declaration:** name the scientific question; variables/units, geometry/frame, dependencies, invariants, input data, preconditions, prior realized history, tolerances, computational bounds, and precise target. Record omitted/unknown facts. Do not fabricate values, zero states, measurements, arbitrary vector dimensions, sample outcomes or expected benchmark answers.
5. **Model review / approval:** show the complete normalized declaration or exact source identity to owner. Execution permission applies only to the reviewed task; changes require reapproval.
6. **Prepare:** use the documented preparation tool; preserve returned `prepared_task_id`, accepted identity/hash, declared bounds and lifetime. Preparation is not execution.
7. **Execute when authorized:** if and only if exact prepared identity and meaning match approved input and platform confirmation permits, call `start_prepared_run` with `confirm_execution=true` and unchanged ID. Never silently rerun after an uncertain event. No service credentials are supplied to prompts or code.
8. **Inspect:** query `partnerprof_run_status`, `partnerprof_run_progress` and, when available, `partnerprof_run_result` with that run's ID. Read `partnerprof_result_interpretation_contract`. Aggregate service health is **not** evidence of a specific run.
9. **Independently compare:** benchmark against an external mathematical/physical calculation performed outside PartnerProf, with provenance, assumptions, error bars and resource use. Do not treat baseline/target values as PartnerProf discoveries.
10. **Publish:** register the actual result event, any admissible witness, direct conflict or bounded unresolved outcome, input hash, lifecycle, certificates, evidence limits and next action. Keep scientific conclusions strictly within the declared local state, constraints, geometry, tolerances and computational bounds.

## Scientific integrity gates

- `PASS_CONTROL`: external baseline reproduced, accepted input verified, actual tool result and comparison documented.
- `MODEL_FEASIBLE_WITHIN_BOUNDS`: a returned event supports stated feasibility *inside the model only*.
- `MODEL_INCONSISTENT`: demonstrated conflict of declared assumptions/constraints; not a claim about all physics.
- `UNRESOLVED`: timed out, unsupported, incomplete, uncertain or otherwise bounded; not global impossibility.
- `SPECULATIVE`: plausible mathematical construction without independent empirical support.
- `NOT_RUN`: only planning and/or read-only contract checks exist.
- `HOLD`: authorization, evidence, identity, or publication custody insufficient.

No results here establish quantum advantage, an experimentally verified force, telepathy, human-scale quantum teleportation, quantum gravity as fact, or the existence/nonexistence of God.

## Expected receipt template

```yaml
experiment_id: QF-001
claim_class: NOT_RUN
source_references: []
model_revision: null
process: null
representation: null
approved_input_identity: null
prepared_task_id: null
expires_at: null
run_id: null
run_status: null
result_event: null
input_hash: null
certificate_reference: null
bounds: null
reference_result: null
comparison_error: null
limitations: []
approval_reference: null
evidence_level: documentation_only
next_action: formalize first standard-physics benchmark and review exact inputs
```

**Security and tenancy:** OAuth/link management stays within the PartnerProf plugin. Do not place service URLs, tokens, matrix secrets or host routing metadata into experiment input. Follow Nexus `AGENTS.md` on rate/cost controls, credential barriers, provider writes and audit classification. A PartnerProf remote run is a distinct service-side computation; no general standing authority to run arbitrary future tasks is asserted.
