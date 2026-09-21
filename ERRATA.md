# Errata and qualifications to the XV formal companion

These notes concern [Spin-Channel Bridge and Core-Reduction: A Categorical Foundation](Spin-Channel%20Bridge%20and%20Core-Reduction%20%E2%80%94%20A%20Categorical%20Foundation.md), deposited with ONTOΣ XV, DOI [10.17605/OSF.IO/EAUD5](https://doi.org/10.17605/OSF.IO/EAUD5).

## Proposition 2.3: direction labels

The two direction labels in its proof are interchanged. Let N mean nestable and S mean having more than one state.

- The sealed core has S and lacks N. It refutes S ⇒ N, so nestability is **not necessary** for having more than one state. The first label should read “Not necessary”.
- The one-state subcritical self-loop has N and lacks S. It refutes N ⇒ S, so nestability is **not sufficient** for having more than one state. The second label should read “Not sufficient”.

The proposition and both counterexamples remain valid. This correction concerns the proof labels. The deposited source is preserved.


## Definition 3.1: zero magnitude readings

For a nonnegative integrand under a positive measure, a zero integral establishes that the integrand vanishes almost everywhere. The pointwise zero statements for the norm and vorticity-flux readings require additional support and regularity conditions: a continuous magnitude integrand and a measure with full support on the declared locus suffice. This concerns the field restriction or derivative read by the chosen functional, not the entire ambient field.

In the finite reading, counting measure satisfies this condition. A weighted reading requires strictly positive weight on every edge or face in the active support; zero-weight elements cannot support a pointwise conclusion, and negative weights do not define the stated magnitude integral. The graph implementation now rejects missing or nonpositive weights on active cycle edges. An edge with zero cycle coefficient is outside that support.

## Proposition 3.8: single-event boundary

For a positive reading, the opening observation that an unsealed positive constant can fit one event exactly also requires positive cost. If both cost and reading are zero, every positive constant fits exactly and the event constrains nothing. With zero cost, positive reading and zero tolerance, the formal fit would be c = 0, excluded by c > 0; any positive tolerance instead admits sufficiently small positive c. A zero reading with cost above tolerance is infeasible even for one event, as clause (c) already states. A previously sealed constant can likewise fail on a single event, as clause (a) states.

The implementation's free-c class API retains the declared minimum of two events from clause (b). Its interval helper accepts a singleton and handles these boundary cases; the minimum is an API contract, not a claim that every singleton fits. The deposited source and its valid sealed-c and zero-reading clauses are preserved.


## Imported XIV witness and monitor claims

The descriptions in §0, the imports in §1.3 and Theorem 4 are subject to the XIV repository corrections in `ERRATA.md`: the witness projection needs explicitly chosen carrier/class/map data, and a class-annihilating carrier event is not a class-exact TopWit arrow. Equal complete observations force equal monitor decisions; a normal verdict additionally requires a normal baseline. The carrier-level zero-pullback calculation of Definition 4.1 and Theorem 3 does not by itself establish every full Regime W or monitor-preservation premise. In particular, the §0 description of Theorems 3 and 4 as unconditional on TopWit is qualified: Theorem 3 concerns declared carrier maps under its stated hypotheses; the full conclusion of Theorem 4 additionally needs independently established same-event preservation and complete-observation premises, including the corrected normal-baseline condition when a normal verdict is claimed.

The relevant existing refinements are *The Double Fibre of Verification*, v1.1, Theorem 3.2, Corollary 3.3 and Proposition 3.4 ([Z9E5N](https://doi.org/10.17605/OSF.IO/Z9E5N)), and *Two Channels, Three Readouts*, §§4–5 ([69FE2](https://doi.org/10.17605/OSF.IO/69FE2)). The former supplies the finite target-relative verification criterion; the latter supplies an amplitude-only collision and separates structural channels, scalar readouts and the dynamic residual. Neither identifies a transported zero pairing with global class zero or identity death.

## Theorem 1: reduce the initial witness to a finite window

In the existence direction, the selected subcritical trajectory may initially be infinite: finite state space does not imply finite trajectory length. Before setting lower capacity to its step count, take an admissible one-edge window delta of that trajectory. Pre-safety admits delta and monotonicity gives Phi_S(delta) <= Phi_S(gamma) < C_S. Apply the stated construction to delta, with k=1. Its lower capacity is then finite, its lower burden reaches one on the final edge, and its upper image remains subcritical. A self-loop is still one traversal.

This is the single-edge argument already given in Proposition 2.4, inserted before the construction in Theorem 1. It repairs that proof step without changing the iff conclusion or asserting infinite continuation. The executable integration accepts a supplied finite witness and therefore does not need to materialise an infinite trajectory.
