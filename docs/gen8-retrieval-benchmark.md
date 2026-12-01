# Gen8 retrieval benchmark — draft preregistration
Status: preparation only; no acceptance claim. Isolated branch; do not alter the running pilot.
## Frozen checkpoint cases
Use the verified 16-record Gen8 checkpoint. These cases are development checks, not independent holdouts, because earlier ranking results were observed.
| Query | Required receipt identities in top five |
|---|---|
| Why can institutions possess legitimate authority yet fail to achieve intended outcomes? | oceans.authority-control and at least one of haiti.mandate-capacity or haiti.legitimacy-outcomes |
| What recurring costs and fiscal resources determine whether institutions can sustain infrastructure? | castles.recurring-cost and castles.fiscal-support |
| How can emergency exceptions undermine accountability? | oceans.exception-erosion and haiti.emergency-accountability |
| What limits transferring institutional policy across contexts? | haiti.policy-transfer |
| How should resource decisions account for uncertainty? | oceans.resource-precaution |
## Independent archive holdout candidates
These are candidate transcript titles from the existing project context, not verified archive receipts. Before execution, recover exact original, verify digest and source provenance, identify supporting passages, independently label required and irrelevant receipts, and freeze query and labels before viewing retrieval results.
- Governance: Life As A Planetary Governor — query on authority versus administrative capacity.
- Economics/history: The Entire History of the House of Rothschild — query on documented financial mechanisms versus unsupported claims.
- Science/agriculture: Why are crab juveniles cultured in rice paddies? — query on ecological interactions and cultivation constraints.
- Technology: First Brain Uploaded — query on demonstrated capability versus speculation.
- History/communications: Edward Bernays — query on mechanisms of public persuasion and evidentiary limits.
## Evaluation protocol
Compare GrayMatter alone, Gleann alone, equal-weight fusion and proposed 1.1 semantic-weight fusion using identical frozen inputs. Record per-query recall@5, reciprocal rank, irrelevant hits, unknown identities, and per-domain regressions. Require all preregistered required evidence at top five; report failures without modifying labels. Include at least one unsupported-query negative control per domain; retrieval alone is not proof of an answer. Do not infer semantic truth from ranking. No production merge based on development cases alone. Any tuning after observing holdout results requires a fresh holdout.
## Relationship discovery follow-on
Generate candidates without supplied target edges. Require evidence from both endpoints, explicit inferred status, rejection of unsupported or contradictory links, deduplication, and independent restoration. Keep isolated until retrieval acceptance.
