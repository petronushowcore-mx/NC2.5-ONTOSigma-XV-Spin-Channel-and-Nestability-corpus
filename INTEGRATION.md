# Executable XIV/XV integration

## Scope and limits

This optional runner imports the actual finite-state and robustness code from the XIV checkout, and the nestability, graph and transport code from this XV checkout. It implements the forward construction of XV Theorem 1 on finite-capacity substrates with at most one directed edge for each ordered pair of states. Lower admissibility is the explicitly declared, subtrajectory-closed family of windows of a selected upper trajectory.

The result is a formal Independent-Exhaustion witness. It does not establish physical hostability, epistemic independence, or autonomous lower dynamics. Its lower margin is exactly zero, so it does not certify a robust positive-margin witness. XV.2 remains a declared structural law; this integration does not prove it or identify it with XIV.2.

For transport, the runner distinguishes annihilation of the transported recurrence pairing from vanishing of the entire post-event cohomology class. It does not evaluate the full Regime W conjunction: the remaining preservation and same-event conditions are not supplied.

## Imported admissibility and observation premises

The lower construction instantiates the finite-trajectory fragment of *Domenoid of Admissibility*, v2, Definition `def:admdyn` and Lemma `lem:pre-safety` ([3ESN4](https://doi.org/10.17605/OSF.IO/3ESN4)). Its implications are one-sided: an admitted trajectory has admitted defined shifts and windows; an admitted concatenation has admitted pieces. The converse concatenation implication is not required. A window of an admitted window is again a window of the selected trajectory, and any defined decomposition of such a window has admitted pieces. Every visited state also occurs as an admitted singleton. The state inclusion sends these windows to admissible upper paths. This supplies finite pre-safety, not a full infinite-trajectory implementation, limit-closure or infinite continuability.

For observation, *The Double Fibre of Verification*, v1.1, §2, Theorem 3.2, Corollary 3.3 and Proposition 3.4 ([Z9E5N](https://doi.org/10.17605/OSF.IO/Z9E5N)) supplies the existing finite criterion: a declared target is exactly verifiable through the complete visible channel precisely when it is constant on every compatible fibre. A mixed binary-target fibre supports the sound partial answer “?”, not an inferred normal verdict. The chosen worlds, compatibility relation and all visible coordinates must be supplied before using that result. Its §6 separately distinguishes verification from enforcement and gives safety guarantees only with a correct predicate, authoritative state and complete mediation; safety does not establish live continuations. This runner implements neither an enforcer nor that complete-monitor architecture.

*Two Channels, Three Readouts*, §§4–5 ([69FE2](https://doi.org/10.17605/OSF.IO/69FE2)), separates structural classes and differential forms from their scalar probe readouts and from a dynamic residual. Its amplitude-only collision uses A_γ(ω) on the carrier, while the topological readout uses the harmonic η; equal carrier amplitudes do not imply equal |η| or equality of the full XIV monitor channel. In this integration a transported period, the whole graph cohomology class, and a full Regime W verdict are likewise distinct targets. Graph cycle calculations alone supply no continuum vorticity model, calibrated cost law or identity-witness bridge.

If these diagnostics later feed a semantic-persistence or gate interface, C1–C4 of *Cross-Temporal Coherence*, §2.3 ([UQ4AW](https://doi.org/10.17605/OSF.IO/UQ4AW)), are additional requirements: admissibility evaluation must not modify persistence dynamics; persistence outputs must be categorical or threshold-based and confined to gate/audit consumption outside the acting optimizer; observation must not intervene in structural evolution; and the gate decision must remain separate from persistence. The runner reports numeric slack and margin as mathematical diagnostics. It does not certify those deployment or information-flow conditions.

## Run against two checkouts

Keep the repository layouts intact. With sibling directories named `XIV` and `XV`, run from the XV root:

```bash
python harness/xiv_stitch.py --xiv-root ../XIV --teeth
python -O harness/xiv_stitch.py --xiv-root ../XIV --teeth
```

For another layout, pass the actual XIV repository root to `--xiv-root`. Only use trusted checkouts: these commands execute their Python modules. No package installation or network access is needed by the runner.

The standalone XV command `python harness/check_bundle.py` runs the local XV battery. The optional integration needs both repositories and must be run separately. Its scenarios and mutation controls are reported separately from the nine XV modules' 81 check groups.

The integration prints the loaded module paths and source hashes. Those hashes identify the bytes executed; they are not an allowlist of certified versions. A missing module, incompatible API or conflicting already-loaded module is a failure, not a skipped success.

## Construction and imported checks

The original existence proof may start from an infinite subcritical trajectory. Its one-edge admissible window supplies a finite witness by pre-safety and monotonicity, as clarified in [ERRATA.md](ERRATA.md). The runner requires that finite input explicitly.

Given an upper trajectory with `k >= 1` transitions, all its states must lie in the upper admissibility region and its total upper burden must be strictly below the upper capacity. The construction takes its visited states and edges as the lower graph, gives each lower edge unit burden, sets lower capacity to `k`, and declares every nonempty contiguous window of that trajectory admissible.

The state inclusion is the vertical monomorphism in the admissible-dynamics category. It is not required to be a burden-respecting horizontal Sub morphism. Repeated vertices and self-loops are allowed: burden counts traversals, not distinct edges. Parallel edges with the same endpoints are rejected by the adapter because the XIV representation would merge them.

The runner checks the lower data, admissible-window images and first crossing, then calls XIV's actual `m_IE` and `ie_verdict`. At the selected event, the lower burden equals its capacity, every earlier prefix has smaller burden, and the upper image remains subcritical. Thus the imported result is `NESTED-BOUNDARY` with `m_IE = 0`.

A sealed-core example is rejected; subcritical one-state loops, repeated-edge trajectories and zero-cost upper motion are positive examples. The negative controls alter model data and require the named first rejection. Unexpected exceptions are reported as errors.

For transport, a figure-eight target has a nonzero class on a cycle outside the transported family while every transported pairing vanishes. This is the separating case: `ANNIHILATING` alone does not imply global class zero. The global check evaluates periods on a full cycle basis of the post-event graph. A contractible target has no such remaining cycle.

## Sources

- XIV formal companion, Definitions 2.1–2.2 and 3.1: substrates, admissible-dynamics nesting and Independent Exhaustion.
- XIV robustness companion, Definition 2.1: the IE margin and its boundary.
- XV formal companion, Theorem 1: forward construction of formal nestability; Theorem 3 and Proposition 4.3: core reduction and transport-relative pairings.
- [Errata](ERRATA.md): the finite-window step in Theorem 1, qualifications to Propositions 2.3 and 3.8, Definition 3.1, and the imported XIV witness/monitor claims.
- XIV repository `ERRATA.md`: supplied witness data, carrier maps, conditional Theorem 10, consistent BC universes and the corrected finite-reduction premises. The runner computes its declared finite window universe directly; it does not invoke the general reduction certificate.
- The four corpus imports named above provide the admissibility, observation, readout and interface premises; they do not replace the particular hypotheses of the XIV/XV construction.

The deposited scientific texts are preserved. This executable integration and the errata document the current repository additions.
