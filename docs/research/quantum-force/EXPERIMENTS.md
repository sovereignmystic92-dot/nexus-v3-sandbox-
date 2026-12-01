# Experimental backlog and phase gates

All proposals are **NOT_RUN** as of initial charter. A model becoming representable does not prove it is physically correct. Begin with a controllable example and gain confidence before high-dimensional or speculative models.

| ID | Track | Scientific question / candidate | PartnerProf role | Independent control | Status |
| --- | --- | --- | --- | --- | --- |
| QF-001 | QF | Does a specified one-qubit Hamiltonian evolve a prepared state consistently over a declared interval? | `VERIFY` or `EVOLVE` if supported by selected quantum-time-evolution profile | analytic unitary evolution; normalization and probability conservation | NOT_RUN |
| QE-001 | QE | Are declared CHSH correlations consistent with a selected quantum two-qubit experiment? | `VERIFY` if the live CHSH contract can encode exact settings/state | independent matrix calculations; classical bound 2 / quantum bound 2 sqrt(2) | NOT_RUN |
| QE-002 | QE | Can local marginals remain no-signaling under an entanglement model? | `VERIFY` on supported declared representation | independently computed reduced density matrices | NOT_RUN |
| QG-001 | QG | Does a toy entanglement–geometry correspondence meet its own selected assumptions? | `VERIFY` or `FIND` **only if** expressible; otherwise report unsupported | derivation for named model; peer-reviewed literature | NOT_RUN |
| FA-001 | FA | Can a real electromagnetic / acoustic actuator produce a named Force-like effect within an explicit energy budget? | `VERIFY` if supported under mechanics/electromagnetism | classical force/energy/momentum calculation plus device limits | NOT_RUN |
| HX-001 | HX | Can a hypothetical extra field satisfy conservation, causality, coupling and detector constraints? | `FIND` within explicitly stated hypothesis and bounds | dimensional analysis, no-signal controls and falsifiable measurement criteria | NOT_RUN |
| HX-002 | HX | Could a specified neural signal drive a field-manipulation device? | `VERIFY` candidate mechanism, **not** consciousness-causes-collapse assertion | established neural-sensor/actuator chain and power requirements | NOT_RUN |

## First recommended benchmark: QF-001

**Question:** For a fully specified two-level quantum Hamiltonian, initial state and time interval, does the candidate evolution satisfy norm conservation and a declared measurement-probability tolerance? This is a *quantum mechanics calibration/control*, **not** a quantum gravity or psychokinesis test.

Proposed independent calculation:
- Define `H = (hbar * omega / 2) * sigma_z` and `|psi(0)> = (|0> + |1>) / sqrt(2)`.
- Exact solution: `|psi(t)> = (exp(-i omega t/2)|0> + exp(+i omega t/2)|1>) / sqrt(2)`.
- Expected probabilities in the computational basis: `P(0)=P(1)=1/2` at all times.
- Choose explicit numeric `omega`, `t`, units, numeric tolerance, declared geometry and relevant catalog variables only after reviewing the live supported input representation. The symbolic values above are reference checks, **not** approved PartnerProf inputs.
- Record the exact accepted model, hash, external calculation and returned events separately. A software-calibrated control does not measure new physics.

**Stop conditions:** unsupported fields or units; inability to express the state or Hamiltonian faithfully; ambiguous normalization; missing source or approval; mismatch between reviewed and accepted inputs; contradictory results; authentication failure; unforeseen charges.

## Escalation order

Complete at least one independently reproducible control before claiming qualification to use PartnerProf for QE-001. QE-001 and QE-002 precede QG-001; known-force physics FA-001 precedes hypothetical coupling HX-001 and HX-002. A blocked branch does not stop unrelated eligible research.

## Required question per experiment

What candidate state was actually tested? What dependencies and invariants were declared? What was the finite computation slice? What **actual PartnerProf event** was returned? Which independent reference or measurement supports interpretation? What rival model or counterexample remains possible?
