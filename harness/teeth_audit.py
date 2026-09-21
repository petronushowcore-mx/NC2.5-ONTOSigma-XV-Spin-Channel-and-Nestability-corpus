"""teeth_audit.py -- mutation gate for the ONTO-Sigma XV harness.

Each REGISTRY row names a target module, mutation, expected verdict, and failure
signature. RED requires the registered exception type, source file, function and
message prefix at the first uncaught target-selftest failure. Unrelated target failures
return ERROR; setup failures abort the run. SURVIVE rows are positive
controls for transformations preserving the tested invariants on these fixtures.

run() first executes all target selftests unmutated, then reloads dependencies
and applies each mutation separately. selftest() and the CLI share this path.
Classifier checks and their counter-mutants are reported separately from the
80 registered mutations and the nine modules' 81 check groups. This is bounded
mutation coverage, not a proof that every assertion or possible defect is tested.

Stdlib only, -O-safe; corpus_gate contributes its own synthetic-fixture checks.
"""

import importlib
import inspect
from pathlib import Path
from types import FunctionType


def check(cond, msg="check failed"):
    if not cond:
        raise AssertionError(msg)


# Modules defining the check wrappers used by the mutation targets and controls.
# Imported graph_hodge.check may legitimately have a different source from its caller.
_CHECK_SOURCES = frozenset(Path(__file__).with_name(name).resolve() for name in (
    "teeth_audit.py", "graph_hodge.py", "nestability.py", "bridge_falsifier.py",
    "pilot_entrainment.py", "fano_channel.py"))


def _failure_signature(exc):
    # Unwrap known check sources only; a foreign function named check keeps its source.
    frames = []
    tb = exc.__traceback__
    while tb is not None:
        frames.append(tb.tb_frame.f_code)
        tb = tb.tb_next
    site = frames[-1]
    if (len(frames) > 1 and site.co_name == "check"
            and Path(site.co_filename).resolve() in _CHECK_SOURCES):
        site = frames[-2]
    return (type(exc), str(Path(site.co_filename).resolve()), site.co_name, str(exc))


def _matches_failure(actual, expected):
    if expected is None:
        return False
    kind, filename, function, prefix = expected
    return (actual[0] is kind
            and actual[1] == str(Path(__file__).with_name(filename).resolve())
            and actual[2] == function
            and actual[3].startswith(prefix))


def _call_result(test, failure, matcher=None):
    matcher = _matches_failure if matcher is None else matcher
    try:
        test()
    except Exception as exc:
        actual = _failure_signature(exc)
        verdict = "RED" if matcher(actual, failure) else "ERROR"
        detail = "%s at %s:%s: %s" % (actual[0].__name__, Path(actual[1]).name,
                                      actual[2], actual[3])
        return verdict, detail
    return "SURVIVE", ""


def _classifier_fixture(kind):
    raise kind("fixture: declared failure")


def _classifier_wrapper_fixture(foreign=False):
    wrapper = check
    if foreign:
        code = check.__code__.replace(co_filename=str(Path(__file__).with_name("foreign_check.py")))
        wrapper = FunctionType(code, globals())
    wrapper(False, "fixture: declared failure")


def _classifier_checks(classify):
    sig = (AssertionError, "teeth_audit.py", "_classifier_fixture", "fixture:")
    cases = [
        ("A1 named assertion", lambda: _classifier_fixture(AssertionError), sig, "RED"),
        ("A2 named rejection sentinel", lambda: _classifier_fixture(RuntimeError),
         (RuntimeError, *sig[1:]), "RED"),
        ("A3 unrelated exception", lambda: _classifier_fixture(NameError), sig, "ERROR"),
        ("A4 foreign source file", lambda: _classifier_fixture(AssertionError),
         (sig[0], "foreign.py", *sig[2:]), "ERROR"),
        ("A5 foreign function", lambda: _classifier_fixture(AssertionError),
         (*sig[:2], "foreign_function", sig[3]), "ERROR"),
        ("A6 different named check", lambda: _classifier_fixture(AssertionError),
         (*sig[:3], "other check:"), "ERROR"),
        ("A7 positive control crashes", lambda: _classifier_fixture(AssertionError), None, "ERROR"),
        ("A8 positive control passes", lambda: None, None, "SURVIVE"),
        ("A9 known check wrapper", _classifier_wrapper_fixture,
         (*sig[:2], "_classifier_wrapper_fixture", sig[3]), "RED"),
        ("A10 foreign check wrapper", lambda: _classifier_wrapper_fixture(True),
         (*sig[:2], "_classifier_wrapper_fixture", sig[3]), "ERROR"),
    ]
    for name, call, failure, want in cases:
        got, detail = classify(call, failure)
        check(got == want, "%s: expected %s, got %s (%s)" % (name, want, got, detail))
    return [name for name, _, _, _ in cases]


def classifier_selftest():
    names = _classifier_checks(_call_result)
    # Counter-mutants remove one matching condition, or wrongly reject valid work.
    # Each must fail first at its own named check, including the positive controls.
    def omit(index):
        def match(actual, expected):
            if expected is None:
                return False
            wanted = (expected[0], str(Path(__file__).with_name(expected[1]).resolve()),
                      expected[2], expected[3])
            return all((actual[i] == wanted[i] if i != 3 else actual[i].startswith(wanted[i]))
                       for i in range(4) if i != index)
        return match
    mutants = [
        ("A1 named assertion", lambda a, e: False),
        ("A2 named rejection sentinel", lambda a, e: a[0] is not RuntimeError and _matches_failure(a, e)),
        ("A3 unrelated exception", omit(0)),
        ("A4 foreign source file", omit(1)),
        ("A5 foreign function", omit(2)),
        ("A6 different named check", omit(3)),
        ("A7 positive control crashes", lambda a, e: e is None or _matches_failure(a, e)),
    ]
    classifiers = [(name, lambda call, sig, match=match: _call_result(call, sig, match))
                   for name, match in mutants]
    def reject_pass(call, sig):
        got, detail = _call_result(call, sig)
        return ("ERROR" if got == "SURVIVE" else got), detail
    classifiers.append(("A8 positive control passes", reject_pass))
    def with_sources(sources):
        def classify(call, sig):
            global _CHECK_SOURCES
            original = _CHECK_SOURCES
            _CHECK_SOURCES = sources
            try:
                return _call_result(call, sig)
            finally:
                _CHECK_SOURCES = original
        return classify
    classifiers.extend([
        ("A9 known check wrapper", with_sources(frozenset())),
        ("A10 foreign check wrapper", with_sources(
            _CHECK_SOURCES | {Path(__file__).with_name("foreign_check.py").resolve()})),
    ])
    for name, classify in classifiers:
        try:
            _classifier_checks(classify)
        except AssertionError as exc:
            check(str(exc).startswith(name + ":"),
                  "classifier counter-mutant failed at a foreign check: %s" % exc)
        else:
            raise AssertionError("classifier counter-mutant survived: " + name)
    return "classifier: %d checks and %d counter-mutants PASS (separate from model checks)" % (len(names), len(classifiers))


def _run_one(module_name, patch, failure=None):
    # Isolation: reload the shared dependencies FIRST (wipes any mutation a prior row
    # left on them), THEN reload the target so its `from <dep> import ...` names
    # re-bind to the fresh objects. The order is load-bearing. graph_hodge is imported
    # by most modules; bridge_falsifier is imported by pilot_entrainment.
    importlib.reload(importlib.import_module("graph_hodge"))
    for dep in ("nestability", "core_reduction", "boundary_witness",
                "bridge_falsifier", "pilot_entrainment"):
        if module_name != dep:
            importlib.reload(importlib.import_module(dep))
    mod = importlib.import_module(module_name)
    if module_name != "graph_hodge":
        importlib.reload(mod)
    patch(mod)
    return _call_result(mod.selftest, failure)


# ---- graph_hodge mutators ----------------------------------------------
def _gh_components(m):
    m.Graph.components = lambda self: 1

def _gh_pushforward_collapse(m):
    orig = m.induced_pushforward
    m.induced_pushforward = lambda em, cy: {k: (1 if v else 0) for k, v in orig(em, cy).items()}

def _gh_period_zero(m):
    m.period = lambda omega, cycle: m.Fraction(0)

def _gh_period_abs(m):
    m.period = lambda omega, cycle: sum((omega.get(ei, m.Fraction(0)) * abs(c)
                                         for ei, c in cycle.items()), m.Fraction(0))

def _gh_fundcycles_empty(m):
    m.Graph.fundamental_cycles = lambda self: []

def _gh_pullback_drop_sign(m):
    def bad(emap, omega_prime):
        return {e: sum((omega_prime.get(ep, m.Fraction(0)) for (ep, sgn) in se), m.Fraction(0))
                for e, se in emap.items()}
    m.induced_pullback = bad

def _gh_treepath_flip(m):
    orig = m.Graph._tree_path
    m.Graph._tree_path = lambda self, f, s, d: [(ei, -sg) for (ei, sg) in orig(self, f, s, d)]

def _gh_cgm_noop(m):
    m.Graph.check_graph_map = lambda self, gp, vm, em: True

def _gh_ccc_norecon(m):
    def bad(gp, chain):
        forest = gp.spanning_forest()
        chords = [i for i in range(len(gp.E)) if i not in forest]
        return {j: chain.get(ch, 0) for j, ch in enumerate(chords)}
    m.cycle_class_coeffs = bad

def _gh_coboundary_flip(m):
    orig = m.coboundary
    m.coboundary = lambda g, f: {k: -v for k, v in orig(g, f).items()}  # -df is still a coboundary

def _gh_rank_ignores_dependence(m):
    # rank pinned to the COUNT of chains (independence ignored). RED via P14/T11:
    # multiples of one petal must have rank 1, not 3.
    m.rank_of_cycles = lambda graph, chains: len(chains)

def _gh_harmonic_ignores_weights(m):
    # Drop the measure datum (always counting measure). P13w first rejects the
    # unweighted harmonic (2,2,2) against the expected weighted representative.
    orig = m.harmonic_representative
    m.harmonic_representative = lambda graph, omega, weights=None: orig(graph, omega, None)

def _gh_harmonic_skip_projection(m):
    # Skip the projection: return the input unchanged. P13 first rejects its values
    # against the constant harmonic representative with period/3 = 2.
    m.harmonic_representative = lambda graph, omega, weights=None: {
        i: m.Fraction(omega.get(i, m.Fraction(0))) for i in range(len(graph.E))}

def _gh_norm_as_period(m):
    # collapse the local channel into the homological one. RED via P11: the norm
    # must be gauge-SENSITIVE; the period is gauge-invariant.
    m.cycle_norm = lambda omega, cycle, weights=None: m.period(omega, cycle)


# ---- boundary_witness mutators (Proposition 3.7) -------------------------
def _bw_H_a_noop(m):
    m.check_H_a = lambda M, emap, Gamma, gamma_i: None

def _bw_H_b_noop(m):
    m.check_H_b = lambda U, emap, eta, ot: None

def _bw_cohomologous_true(m):
    m.cohomologous = lambda U, a, b: True

def _bw_noncontractible_true(m):
    m.is_noncontractible_cycle = lambda U, Gamma: True

def _bw_strict_H_b(m):
    # regress H-b from cohomological to POINTWISE equality. RED via Q6: the
    # coboundary-shifted realisation (cohomologous, not equal) must PASS -- strict
    # equality wrongly rejects it.
    def strict(U, emap, eta, ot):
        pulled = m.induced_pullback(emap, eta)
        m.check(ot == pulled, "H-b fails: strict equality")
    m.check_H_b = strict

def _bw_gamma_guard_removed(m):
    # remove the gamma_i non-zero + witness-bearing guard. RED via Q5: the zero
    # gamma_i / collapsed-rho declaration then passes H-a/H-b vacuously (0 = 0).
    def sig(M, U, rho_vmap, rho_emap, Gamma, gamma_i, eta, omega_tilde):
        U.check_graph_map(M, rho_vmap, rho_emap)
        m.check(m.is_noncontractible_cycle(U, Gamma), "not boundary-layer-admissible")
        m.check_H_a(M, rho_emap, Gamma, gamma_i)
        m.check_H_b(U, rho_emap, eta, omega_tilde)
        sigma = m.period(omega_tilde, Gamma)
        m.check(sigma == m.period(eta, gamma_i), "identity")
        return sigma
    m.boundary_witness_sigma = sig

def _bw_identity_removed(m):
    # Drop the final "sigma == transported witness period" assertion. This must
    # SURVIVE: Proposition 3.7 makes the identity a CONSEQUENCE of H-a + H-b + Lemma 3.6,
    # so on hypothesis-satisfying inputs it holds automatically -- the assertion is a
    # consistency belt, not independent teeth. It checks these fixtures, not a theorem proof.
    # NOTE: the gamma_i guard is KEPT -- this mutator removes ONLY the identity assert.
    def sig(M, U, rho_vmap, rho_emap, Gamma, gamma_i, eta, omega_tilde):
        U.check_graph_map(M, rho_vmap, rho_emap)
        m.check(m.is_noncontractible_cycle(U, Gamma), "not boundary-layer-admissible")
        cls_g = m.cycle_class_coeffs(M, gamma_i)
        m.check(any(c != 0 for c in cls_g.values()), "gamma_i must be a NON-ZERO class")
        m.check(m.period(eta, gamma_i) != 0, "gamma_i must be witness-bearing")
        m.check_H_a(M, rho_emap, Gamma, gamma_i)
        m.check_H_b(U, rho_emap, eta, omega_tilde)
        return m.period(omega_tilde, Gamma)          # identity assertion removed
    m.boundary_witness_sigma = sig


# ---- core_reduction mutators (Proposition 4.3) -------------------------
def _cr_survives_always(m):
    def bad(M, Mp, vmap, emap, recurrence, eta, eta_p):
        M.check_graph_map(Mp, vmap, emap)
        return ("PRESERVING", [True] * len(recurrence))
    m.transport_classify = bad

def _cr_h1flag_false(m):
    m.h1_trivial_target_annihilates = lambda Mp: False

def _cr_retention_always_full(m):
    # retention ratio pinned to 1 regardless of survival. RED via T9 (ANNIHILATING
    # must give 0, PARTIAL must give 1/2).
    def bad(M, Mp, vmap, emap, recurrence, eta, eta_p):
        v, s = m.transport_classify(M, Mp, vmap, emap, recurrence, eta, eta_p)
        return v, s, m.Fraction(1)
    m.witness_retention = bad

def _cr_precond_removed(m):
    # Remove ONLY the witness-bearing check, KEEP the cycle-validity check. RED via T6:
    # a non-witness-bearing GENUINE cycle now passes and the "must raise" tooth fails.
    def relaxed(M, Mp, vmap, emap, recurrence, eta, eta_p):
        M.check_graph_map(Mp, vmap, emap)
        m.check(len(recurrence) >= 1, "need cycle")
        survives = []
        for g in recurrence:
            m.gh.cycle_class_coeffs(M, g)                       # cycle-validity KEPT
            survives.append(m.period(eta_p, m.induced_pushforward(emap, g)) != 0)
        v = "PRESERVING" if all(survives) else ("ANNIHILATING" if not any(survives) else "PARTIAL")
        return v, survives
    m.transport_classify = relaxed

def _cr_cyclecheck_removed(m):
    # Remove ONLY the cycle-validity check, KEEP the witness-bearing check. RED via T5:
    # a NON-cycle (witness-bearing) now passes and the "must raise" tooth fails.
    def relaxed(M, Mp, vmap, emap, recurrence, eta, eta_p):
        M.check_graph_map(Mp, vmap, emap)
        m.check(len(recurrence) >= 1, "need cycle")
        survives = []
        for g in recurrence:
            m.check(m.period(eta, g) != 0, "witness-bearing")  # witness-check KEPT
            survives.append(m.period(eta_p, m.induced_pushforward(emap, g)) != 0)
        v = "PRESERVING" if all(survives) else ("ANNIHILATING" if not any(survives) else "PARTIAL")
        return v, survives
    m.transport_classify = relaxed


# ---- nestability mutators (Proposition 2.4) ----------------------------
def _nest_min_to_max(m):
    def bad(self):
        adm = self.admissible_edges()
        return None if not adm else max(self.phi[i] for i in adm)  # max, not min
    m.Sub.min_nonempty_burden = bad

def _nest_isnestable_true(m):
    m.is_nestable = lambda S: True

def _nest_edges_reversed(m):
    # reordering the admissible edges leaves the MIN unchanged -> must SURVIVE
    orig = m.Sub.admissible_edges
    m.Sub.admissible_edges = lambda self: list(reversed(orig(self)))

def _nest_drift_band_ignored(m):
    # drift-class membership stops checking the LOWER band: sub-band streams pass
    # as members. RED at N11 (the sub-band fixture then reads "in class"; the
    # malformed-rejection sub-checks also stop raising).
    from fractions import Fraction as _F
    def bad(low_inc, up_inc, a, eps, C_i, C_S):
        return all(_F(x) <= _F(eps) * _F(C_S) for x in up_inc)
    m.in_drift_class = bad

def _nest_upper_drift_band_ignored(m):
    # Keep malformed-input checks but drop the UPPER membership band. The late
    # violation in N11 is outside the crossing prefix, so its own check fails first.
    from fractions import Fraction as _F
    original = m.in_drift_class
    def bad(low_inc, up_inc, a, eps, C_i, C_S):
        original(low_inc, up_inc, a, eps, C_i, C_S)
        return all(_F(x) >= _F(a) * _F(C_i) for x in low_inc)
    m.in_drift_class = bad

def _nest_windows_permuted(m):
    # consistent reversal of BOTH window lists: membership and the horizon bound
    # are order-invariant on the fixtures (telescoping sums; the N10 steeper
    # fixture is non-constant and its crossing index is unchanged) -> SURVIVE.
    orig_in, orig_fc = m.in_drift_class, m.forced_crossing
    def rev(xs):
        return list(reversed(list(xs)))
    m.in_drift_class = lambda l, u, a, e, ci, cs: orig_in(rev(l), rev(u), a, e, ci, cs)
    m.forced_crossing = lambda l, u, a, e, ci, cs: orig_fc(rev(l), rev(u), a, e, ci, cs)


# ---- tower_transport mutators (Defs 4.8/4.10, Lemma 4.9, Prop 4.11) ----
def _tw_derived_as_identity(m):
    # derived restriction pinned to the identity regardless of the upper map.
    # RED at W1 first (the non-image-preserving rejection tooth no longer raises);
    # W3's constant-map check would also red if execution reached it.
    m.derived_restriction = lambda phi_u, nu, nu_prime: {lo: lo for lo in nu}

def _tw_carrier_map_noop(m):
    # carrier-coherence check bypassed: identity carrier data regardless of phi_l.
    # First rejection: W3 reaches Graph.check_graph_map, whose vertex-image check
    # rejects these unchanged vertices because they do not belong to the target.
    m.induced_carrier_map = lambda M, Mp, phi_l: (
        {v: v for v in M.V}, {i: [(i, 1)] for i in range(len(M.E))})

def _tw_reversed_iteration(m):
    # rebuild derived_restriction iterating keys in reverse -- the derived map is
    # a dict, order-free, so every fixture must SURVIVE (invariant-preserving).
    def rev(phi_u, nu, nu_prime):
        m.check(len(set(nu.values())) == len(nu), "nu must be injective")
        m.check(len(set(nu_prime.values())) == len(nu_prime), "nu' must be injective")
        inv = {up: lo for lo, up in nu_prime.items()}
        phi_l = {}
        for lo in reversed(list(nu)):
            target = phi_u[nu[lo]]
            m.check(target in inv, "not image-preserving at this level")
            phi_l[lo] = inv[target]
        return phi_l
    m.derived_restriction = rev


# ---- pilot_entrainment mutators (OP 7.6 demonstrator) ------------------
def _pilot_effort_zeroed(m):
    # Dynamics-side measurement pinned to zero. N2 must reject nonpositive effort
    # before its relative convergence comparison divides by that reading.
    m.hold_station_work = lambda u, n_steps=None: 0.0

def _pilot_sigma_zeroed(m):
    # field-side circulation pinned to zero while norm/energy stay live. RED via N3:
    # the uniform profile can no longer attain a zero energy floor.
    orig = m.field_readings
    def bad(u, R=None, n=None):
        _, lam, en = orig(u, R, n)
        return 0.0, lam, en
    m.field_readings = bad


# ---- bridge_falsifier mutators (Proposition 3.8) -----------------------
def _bf_drop_zerospin(m):
    def bad(events, eps):
        lo = m.Fraction(0); hi = None
        for e in events:
            M, s = m._MS(e)
            if s == 0:
                continue                      # DROPPED the zero-spin control
            c_lo = (M - m.Fraction(eps)) / s; c_hi = (M + m.Fraction(eps)) / s
            lo = max(lo, c_lo); hi = c_hi if hi is None else min(hi, c_hi)
        if hi is None or lo > hi or hi <= 0:
            return None
        return (lo, hi)
    m.feasible_c_interval = bad

def _bf_interval_hull(m):
    def bad(events, eps):
        lo = None; hi = None
        for e in events:
            M, s = m._MS(e)
            if s == 0:
                if M > m.Fraction(eps): return None
                continue
            c_lo = (M - m.Fraction(eps)) / s; c_hi = (M + m.Fraction(eps)) / s
            lo = c_lo if lo is None else min(lo, c_lo)   # interval hull: minimum lower bound, not intersection maximum
            hi = c_hi if hi is None else max(hi, c_hi)   # interval hull: maximum upper bound, not intersection minimum
        if hi is None or lo > hi or hi <= 0:
            return None
        return (lo, hi)
    m.feasible_c_interval = bad

def _bf_drop_multievent_guard(m):
    m.falsified_over_class = lambda events, eps: m.feasible_c_interval(events, eps) is None

def _bf_events_reordered(m):
    # feasibility is order-independent -> must SURVIVE
    orig = m.falsified_over_class
    m.falsified_over_class = lambda events, eps: orig(list(reversed(events)), eps)

def _bf_eps_guard_removed(m):
    # remove the eps >= 0 guard. RED via B8: a negative tolerance must be rejected.
    m._eps = lambda eps: m.Fraction(eps)

def _bf_lattice_floor_dropped(m):
    # accept k = 0 on the lattice (drop the positive floor). RED via B9's NEAR-ZERO
    # tooth: M = 0.05, c = 2, eps = 0.1 -> k = 0, |0.05 - 0| <= eps, so the floorless
    # mutant wrongly PASSES a maintenance-free reading (M = 1 would NOT discriminate:
    # |1 - 0| > eps falsifies under both).
    def bad(Ms, c, eps):
        c = m.Fraction(c); eps = m._eps(eps)
        m.check(eps < c / 2, "vacuous")
        for M in Ms:
            M = m.Fraction(M)
            k = round(M / c)
            if abs(M - c * k) > eps:      # floor k >= 1 DROPPED
                return False
        return True
    m.quantised_consistent = bad

def _gh_floors_zeroed(m):
    # Zero out the derived floors. P15 first rejects the floor values against
    # the C4 reference values 6 and 9, before the attainment checks.
    m.entrainment_floors = lambda sigma, cycle, weights=None: (m.Fraction(0), m.Fraction(0))

def _gh_floor_divides_by_multiplicity(m):
    # regress the norm-floor constant to min(w/|z|) (the pre-fix bug). RED via P15's
    # doubled-cycle fixture: it under-floors to 3 while concentration reads 6.
    orig = m.entrainment_floors
    def bad(sigma, cycle, weights=None):
        _, l2 = orig(sigma, cycle, weights)
        sigma = m.Fraction(sigma)
        c1 = None
        for ei, coeff in cycle.items():
            if coeff == 0:
                continue
            w = m.Fraction(1) if weights is None else m.Fraction(weights[ei])
            cand = w / abs(coeff)
            c1 = cand if c1 is None else min(c1, cand)
        return (c1 * abs(sigma), l2)
    m.entrainment_floors = bad

def _bf_floor_gate_noop(m):
    # derived-floor gate pinned to True. RED via B10: the impossible sub-floor
    # reading (Lambda < c1*|sigma| - eps) must FAIL the gate, not pass it.
    m.floor_consistent = lambda readings, c1, eps: True

def _bf_unbounded_as_falsified(m):
    # regress the unbounded-branch bug: treat the 'not a test' branch (lo, None) as
    # infeasible None -> an all-zero-sigma set wrongly reads FALSIFIED. Must RED (B7).
    orig = m.feasible_c_interval
    def bad(events, eps):
        r = orig(events, eps)
        return None if (r is not None and r[1] is None) else r
    m.feasible_c_interval = bad


def _bf_2ch_positivity_dropped(m):
    # the quadrant constraints erased from the two-channel system: the negative-solve
    # fixture (B12) wrongly becomes feasible. RED.
    orig = m._two_channel_constraints
    m._two_channel_constraints = lambda ev3, eps: [
        (a, b, c) for (a, b, c) in orig(ev3, eps)
        if not ((a, b) == (m.Fraction(-1), m.Fraction(0))
                or (a, b) == (m.Fraction(0), m.Fraction(-1)))]

def _bf_2ch_bands_onesided(m):
    # Drop each event's LOWER band edge (keep M <= M_j + eps and the quadrant).
    # B11 first rejects the returned witness against the full two-sided event bands.
    orig = m._two_channel_constraints
    POS = ((m.Fraction(-1), m.Fraction(0)), (m.Fraction(0), m.Fraction(-1)))
    m._two_channel_constraints = lambda ev3, eps: [
        (a, b, c) for (a, b, c) in orig(ev3, eps)
        if (a, b) in POS or a > 0 or b > 0]

def _bf_2ch_constraints_permuted(m):
    # constraint order reversed: elimination is order-independent -> must SURVIVE.
    orig = m._two_channel_constraints
    m._two_channel_constraints = lambda ev3, eps: list(reversed(orig(ev3, eps)))


# ---- funnel_channels mutators --------------------------------------------
def _fc_face_dropped(m):
    # a declared 2-cell silently lost: the Stokes consistency sum loses one face's
    # curl and the identity breaks on the non-closed cochain. Must RED (W1).
    orig = m.make_faces
    m.make_faces = lambda n: orig(n)[1:]

def _fc_tariff_flattened(m):
    # substrate-dependence of the tariff erased (one c for every mu): pooling then
    # WRONGLY fits a single constant and the pooled-class rejection goes dark. RED (W2).
    m.C_OF_MU = {mu: m.Fraction(1) for mu in m.C_OF_MU}

def _fc_death_witness_zeroed(m):
    # the pre-carrier witness silently zeroed: the live-period precondition of the
    # W-death fixture must catch it (and transport_classify's own witness-bearing
    # guard backs it up). RED (W3).
    orig = m.death_fixture
    def bad():
        pre, post, gamma, eta, vmap, emap, eta_post = orig()
        return pre, post, gamma, {k: m.Fraction(0) for k in eta}, vmap, emap, eta_post
    m.death_fixture = bad

def _fc_spokes_reoriented(m):
    # consistent reorientation of the radial spokes (edge directions flipped AND the
    # declared face multiplicities flipped with them): a pure orientation convention;
    # every reading is invariant -- must SURVIVE.
    orig_ann, orig_faces = m.make_annulus, m.make_faces
    def ann(n):
        g, z_in, z_out = orig_ann(n)
        edges = list(g.E)
        for k in range(2 * n, 3 * n):
            t, h = edges[k]
            edges[k] = (h, t)
        return m.Graph(g.V, edges), z_in, z_out
    def faces(n):
        return [{ei: (-c if ei >= 2 * n else c) for ei, c in f.items()}
                for f in orig_faces(n)]
    m.make_annulus = ann
    m.make_faces = faces


# ---- fano_channel mutators (Definition 5.3 / Proposition 5.4) ----
def _fa_log2_slack_dropped(m):
    # the floor's binary-entropy slack (log 2) is dropped: the "floor" then
    # OVERSHOOTS the exact MAP error on the useless channel -- FA2 must go red.
    def bad(prior, P):
        p, rows = m.validate_channel(prior, P)
        return ((m.entropy_prior(p) - m.mutual_information(p, rows))
                / m.math.log(len(p)))
    m.fano_floor = bad

def _fa_labels_permuted(m):
    # consistent relabelling of the source alphabet (prior and rows reversed
    # together): MAP error and mutual information are label-invariant -> SURVIVE.
    orig_me, orig_mi = m.map_error, m.mutual_information
    def perm(prior, P):
        p, rows = list(prior), list(P)
        if len(rows) != len(p):
            return p, rows      # malformed shape: hand through for the validator to reject
        idx = list(range(len(p)))[::-1]
        return [p[i] for i in idx], [rows[i] for i in idx]
    m.map_error = lambda prior, P: orig_me(*perm(prior, P))
    m.mutual_information = lambda prior, P: orig_mi(*perm(prior, P))


# ---- norm, edge-lift and quadrature controls --------------------------
def _gh_norm_allow_zero(m):
    orig=m.cycle_norm
    def bad(omega, cycle, weights=None):
        if weights is not None:
            weights={e:(1 if v == 0 else v) for e,v in weights.items()}
        return orig(omega,cycle,weights)
    m.cycle_norm=bad


def _gh_norm_allow_negative(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: orig(omega,cycle,None if weights is None else {e:abs(v) for e,v in weights.items()})


def _gh_norm_fill_missing(m):
    orig=m.cycle_norm
    def bad(omega,cycle,weights=None):
        if weights is not None: weights={**{e:1 for e,c in cycle.items() if c},**weights}
        return orig(omega,cycle,weights)
    m.cycle_norm=bad


def _gh_norm_skip_zero_field_admission(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: m.Fraction(0) if not omega else orig(omega,cycle,weights)


def _gh_norm_reject_subunit(m):
    orig=m.cycle_norm
    def bad(omega,cycle,weights=None):
        if weights is not None and any(0 < weights[e] < 1 for e,c in cycle.items() if c and e in weights):
            raise AssertionError('subunit weights rejected')
        return orig(omega,cycle,weights)
    m.cycle_norm=bad


def _gh_norm_reject_zero_coeff(m):
    orig=m.cycle_norm
    def bad(omega,cycle,weights=None):
        if any(c == 0 for c in cycle.values()): raise AssertionError('zero coefficients rejected')
        return orig(omega,cycle,weights)
    m.cycle_norm=bad


def _gh_norm_read_zero_coeff(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: orig(omega,cycle,weights)+sum(abs(omega.get(e,0)) for e,c in cycle.items() if c == 0)


def _gh_norm_signed_stored_sum(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: abs(sum(omega.get(e,0)*abs(c) for e,c in cycle.items())) if weights is None and any(c < 0 for c in cycle.values()) else orig(omega,cycle,weights)


def _gh_norm_signed_period(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: abs(m.period(omega,cycle)) if weights is None and any(c < 0 for c in cycle.values()) else orig(omega,cycle,weights)


def _gh_norm_drop_reversed_multiplicity(m):
    orig=m.cycle_norm
    def bad(omega,cycle,weights=None):
        if weights is None and any(c < -1 for c in cycle.values()):
            cycle={e:1 if c>0 else -1 if c<0 else 0 for e,c in cycle.items()}
        return orig(omega,cycle,weights)
    m.cycle_norm=bad


def _gh_norm_empty_signed_nonzero(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: m.Fraction(1) if not omega and any(c<0 for c in cycle.values()) else orig(omega,cycle,weights)


def _gh_norm_wrong_weight_reason(m):
    orig=m.cycle_norm
    def bad(omega,cycle,weights=None):
        try: return orig(omega,cycle,weights)
        except AssertionError as exc:
            if str(exc).startswith('cycle_norm: weights must'):
                raise AssertionError('unrelated declaration failure') from exc
            raise
    m.cycle_norm=bad


def _gh_norm_reordered(m):
    orig=m.cycle_norm
    m.cycle_norm=lambda omega,cycle,weights=None: orig(omega,dict(reversed(list(cycle.items()))),weights)


def pilot_norm_as_net(m):
    original = m.field_readings
    def bad(u, R=None, n=None):
        sigma, _, energy = original(u, R, n)
        return sigma, abs(sigma), energy
    m.field_readings = bad


def pilot_refined_quadrature(m):
    original = m.field_readings
    def refined(u, R=None, n=None):
        return original(u, R, 2 * (m.PARAMS["N_SEG"] if n is None else n))
    m.field_readings = refined


def tower_candidates(m, shape):
    # Corrupt the candidate DATA before the intact ambiguity guard.
    conditions = {
        "parallel-direct": "ia != ib and len(candidates) > 1 and all(sign == 1 for _, sign in candidates)",
        "parallel-reverse": "ia != ib and len(candidates) > 1 and all(sign == -1 for _, sign in candidates)",
        "opposite-orientations": "{sign for _, sign in candidates} == {-1, 1}",
        "parallel-loops": "ia == ib and len(candidates) > 1",
    }
    source = inspect.getsource(m.induced_carrier_map)
    anchor = "        check(len(candidates) <= 1,"
    if source.count(anchor) != 1:
        raise RuntimeError("tower candidate-mutation anchor must be unique")
    source = source.replace(anchor, "        if " + conditions[shape] + ":\n            candidates = candidates[:1]\n" + anchor)
    exec(compile(source, m.__file__, "exec"), m.__dict__)


def tower_overrefusal(m, shape):
    original = m.induced_carrier_map
    def bad(M, Mp, phi):
        # Only reject the corresponding valid single-source-edge class. This
        # leaves the earlier multi-edge fixtures to test the new control itself.
        if len(M.E) == 1:
            a, b = (phi[v] for v in M.E[0])
            direct = [(j, 1) for j, e in enumerate(Mp.E) if e == (a, b)]
            reverse = [(j, -1) for j, e in enumerate(Mp.E) if e == (b, a)] if a != b else []
            hit = {
                "direct": a != b and len(Mp.E) == 1 and len(direct) == 1,
                "reverse": a != b and len(Mp.E) == 1 and len(reverse) == 1,
                "loop": a == b and len(Mp.E) == 1 and len(direct) == 1,
                "collapse": a == b and not Mp.E,
                "unrelated-parallels": len(direct + reverse) == 1 and len(set(Mp.E)) < len(Mp.E),
            }[shape]
            if hit:
                raise AssertionError("carrier-coherence ambiguous: overbroad refusal")
        return original(M, Mp, phi)
    m.induced_carrier_map = bad



REGISTRY = [
    # (module, name, mutator, expected, failure signature or None)
    ('graph_hodge', 'components->1', _gh_components, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'two triangles: comp=2, b1=2')),
    ('graph_hodge', 'pushforward collapse (lose m)', _gh_pushforward_collapse, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'Lemma 3.6 adjunction <phi^* a,z> = <a,phi_* z> must hold:')),
    ('graph_hodge', 'period->0', _gh_period_zero, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'period self-test must be non-vacuous')),
    ('graph_hodge', 'period->abs(cycle coeff)', _gh_period_abs, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'reversed-edge pullback must carry the -1 sign:')),
    ('graph_hodge', 'fundamental_cycles->[]', _gh_fundcycles_empty, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'period self-test must be non-vacuous')),
    ('graph_hodge', 'pullback drop sign', _gh_pullback_drop_sign, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'reversed-edge pullback must carry the -1 sign:')),
    ('graph_hodge', '_tree_path flip sign', _gh_treepath_flip, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'coboundary must have zero period around every cycle')),
    ('graph_hodge', 'check_graph_map -> no-op', _gh_cgm_noop, 'RED',
     (RuntimeError, 'graph_hodge.py', 'selftest', 'check_graph_map should have rejected an inconsistent emap')),
    ('graph_hodge', 'cycle_class_coeffs -> no reconstruct', _gh_ccc_norecon, 'RED',
     (RuntimeError, 'graph_hodge.py', 'selftest', 'cycle_class_coeffs should have rejected a non-cycle')),
    ('graph_hodge', 'rank ignores dependence', _gh_rank_ignores_dependence, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P14: multiples of one petal have rank 1')),
    ('graph_hodge', 'harmonic skips projection', _gh_harmonic_skip_projection, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P13: C_3 harmonic must be constant period/3 = 2, got')),
    ('graph_hodge', 'harmonic ignores weights', _gh_harmonic_ignores_weights, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P13w: weighted harmonic must be (8/3, 8/3, 2/3), got')),
    ('graph_hodge', 'norm collapsed into period', _gh_norm_as_period, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11: norm must be gauge-sensitive')),
    ('graph_hodge', 'entrainment floors zeroed', _gh_floors_zeroed, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P15: C4 floors must be |sigma| = 6 and sigma^2/4 = 9')),
    ('graph_hodge', 'norm floor divides by |z|', _gh_floor_divides_by_multiplicity, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P15: doubled-cycle floors must be (min w)*|sigma| = 6')),
    ('graph_hodge', 'coboundary sign flip (-df)', _gh_coboundary_flip, 'SURVIVE',
     None),
    ('boundary_witness', 'check_H_a -> no-op', _bw_H_a_noop, 'RED',
     (AssertionError, 'boundary_witness.py', 'selftest', 'Q2 must fail at H-a, got:')),
    ('boundary_witness', 'check_H_b -> no-op', _bw_H_b_noop, 'RED',
     (AssertionError, 'boundary_witness.py', 'selftest', 'Q3 must fail at H-b, got:')),
    ('boundary_witness', 'cohomologous -> always True', _bw_cohomologous_true, 'RED',
     (AssertionError, 'boundary_witness.py', 'selftest', 'Q3 must fail at H-b, got:')),
    ('boundary_witness', 'is_noncontractible -> always True', _bw_noncontractible_true, 'RED',
     (AssertionError, 'boundary_witness.py', 'selftest', 'Q4a: tree envelope must be rejected')),
    ('boundary_witness', 'H-b -> strict pointwise equality', _bw_strict_H_b, 'RED',
     (AssertionError, 'teeth_audit.py', 'strict', 'H-b fails: strict equality')),
    ('boundary_witness', 'gamma_i guard removed', _bw_gamma_guard_removed, 'RED',
     (RuntimeError, 'boundary_witness.py', 'selftest', 'zero gamma_i with collapsing rho must be rejected')),
    ('boundary_witness', 'Prop-3.7 identity check removed', _bw_identity_removed, 'SURVIVE',
     None),
    ('core_reduction', 'transport always-survives', _cr_survives_always, 'RED',
     (AssertionError, 'core_reduction.py', 'selftest', 'T2: contractible core must annihilate, got')),
    ('core_reduction', 'h1-trivial-flag always False', _cr_h1flag_false, 'RED',
     (AssertionError, 'core_reduction.py', 'selftest', 'T2: tree target must be flagged H^1-trivial')),
    ('core_reduction', 'retention pinned to 1', _cr_retention_always_full, 'RED',
     (AssertionError, 'core_reduction.py', 'selftest', 'T9: ANNIHILATING retention must be 0, got')),
    ('core_reduction', 'cycle-validity check removed', _cr_cyclecheck_removed, 'RED',
     (RuntimeError, 'core_reduction.py', 'selftest', 'non-cycle recurrence must be rejected (cycle-validity)')),
    ('core_reduction', 'witness-bearing precond removed', _cr_precond_removed, 'RED',
     (RuntimeError, 'core_reduction.py', 'selftest', 'non-witness-bearing recurrence must be rejected (witness precond)')),
    ('nestability', 'min-burden -> max-burden', _nest_min_to_max, 'RED',
     (AssertionError, 'nestability.py', 'selftest', 'N9 setup: mu*C = 5 - 1 = 4')),
    ('nestability', 'is_nestable -> always True', _nest_isnestable_true, 'RED',
     (AssertionError, 'nestability.py', 'selftest', 'N1: sealed core must be NOT nestable')),
    ('nestability', 'admissible-edges reversed', _nest_edges_reversed, 'SURVIVE',
     None),
    ('nestability', 'drift lower band ignored', _nest_drift_band_ignored, 'RED',
     (AssertionError, 'nestability.py', 'selftest', 'N11: one lower window below a*C_i leaves the class')),
    ('nestability', 'drift upper band ignored', _nest_upper_drift_band_ignored, 'RED',
     (AssertionError, 'nestability.py', 'selftest', 'N11: an upper window above eps*C_S leaves the class even after crossing')),
    ('nestability', 'drift windows consistently reversed', _nest_windows_permuted, 'SURVIVE',
     None),
    ('bridge_falsifier', 'zero-spin control dropped', _bf_drop_zerospin, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B3: |sigma|=0 & M>0 must falsify')),
    ('bridge_falsifier', 'c-interval hull not intersection', _bf_interval_hull, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B2: no common c -> must be FALSIFIED')),
    ('bridge_falsifier', 'multi-event (>=2) guard dropped', _bf_drop_multievent_guard, 'RED',
     (RuntimeError, 'bridge_falsifier.py', 'selftest', 'class falsifier API must reject a single event')),
    ('bridge_falsifier', 'unbounded treated as falsified', _bf_unbounded_as_falsified, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B7: all-zero-sigma within tolerance must NOT be falsified')),
    ('bridge_falsifier', 'eps >= 0 guard removed', _bf_eps_guard_removed, 'RED',
     (RuntimeError, 'bridge_falsifier.py', 'selftest', 'negative eps must be rejected')),
    ('bridge_falsifier', 'lattice floor (k>=1) dropped', _bf_lattice_floor_dropped, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B9: a NEAR-ZERO cost')),
    ('bridge_falsifier', 'derived-floor gate -> no-op', _bf_floor_gate_noop, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B10: a norm reading BELOW c1*|sigma|')),
    ('bridge_falsifier', 'events reordered', _bf_events_reordered, 'SURVIVE',
     None),
    ('bridge_falsifier', '2ch quadrant constraints dropped', _bf_2ch_positivity_dropped, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B12: a negative exact solve at small eps must falsify THROUGH POSITIVITY')),
    ('bridge_falsifier', '2ch lower band edges dropped', _bf_2ch_bands_onesided, 'RED',
     (AssertionError, 'bridge_falsifier.py', 'selftest', 'B11: the returned witness must fit every event')),
    ('bridge_falsifier', '2ch constraint order reversed', _bf_2ch_constraints_permuted, 'SURVIVE',
     None),
    ('pilot_entrainment', 'dynamics effort pinned to 0', _pilot_effort_zeroed, 'RED',
     (AssertionError, 'pilot_entrainment.py', 'selftest', 'N2: effort readings must be finite and strictly positive')),
    ('pilot_entrainment', 'field circulation pinned to 0', _pilot_sigma_zeroed, 'RED',
     (AssertionError, 'pilot_entrainment.py', 'selftest', 'N3: the uniform field must ATTAIN the energy floor')),
    ('tower_transport', 'derived restriction -> identity', _tw_derived_as_identity, 'RED',
     (RuntimeError, 'tower_transport.py', 'selftest', 'W1: a non-image-preserving map must be rejected')),
    ('tower_transport', 'carrier map -> unchecked no-op', _tw_carrier_map_noop, 'RED',
     (AssertionError, 'graph_hodge.py', 'check_graph_map', "graph map: vmap image of 'u0' is 'u0', not a vertex of the target")),
    ('tower_transport', 'derived map built in reverse order', _tw_reversed_iteration, 'SURVIVE',
     None),
    ('funnel_channels', 'declared face dropped from complex', _fc_face_dropped, 'RED',
     (AssertionError, 'funnel_channels.py', 'selftest', 'W1: discrete Stokes identity broken on solid cochain')),
    ('funnel_channels', 'tariff flattened across substrates', _fc_tariff_flattened, 'RED',
     (AssertionError, 'funnel_channels.py', 'selftest', 'W2: pooling three substrates into one class must be REJECTED')),
    ('funnel_channels', 'death witness zeroed (precondition)', _fc_death_witness_zeroed, 'RED',
     (AssertionError, 'funnel_channels.py', 'selftest', 'W3: pre-carrier must be b1=1 with a live period')),
    ('funnel_channels', 'radial spokes consistently reoriented', _fc_spokes_reoriented, 'SURVIVE',
     None),
    ('fano_channel', 'floor log-2 slack dropped', _fa_log2_slack_dropped, 'RED',
     (AssertionError, 'fano_channel.py', 'selftest', 'FA2: the exact MAP error must sit on or above the floor')),
    ('fano_channel', 'source labels consistently permuted', _fa_labels_permuted, 'SURVIVE',
     None),
    ('graph_hodge', 'wrong weight reason', _gh_norm_wrong_weight_reason, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: zero weight must have its named rejection')),
    ('graph_hodge', 'allow zero', _gh_norm_allow_zero, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: zero weight must be rejected')),
    ('graph_hodge', 'allow negative', _gh_norm_allow_negative, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: negative weight must be rejected')),
    ('graph_hodge', 'fill missing', _gh_norm_fill_missing, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: missing weight must be rejected')),
    ('graph_hodge', 'skip zero field admission', _gh_norm_skip_zero_field_admission, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: zero weight must be rejected')),
    ('graph_hodge', 'reject subunit', _gh_norm_reject_subunit, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: positive weights on active support must be accepted')),
    ('graph_hodge', 'reject zero coeff', _gh_norm_reject_zero_coeff, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: positive weights on active support must be accepted')),
    ('graph_hodge', 'read zero coeff', _gh_norm_read_zero_coeff, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P11w: weighted norm reads only the active cycle support')),
    ('graph_hodge', 'signed stored sum', _gh_norm_signed_stored_sum, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P12s: same-sign oriented contributions attain equality')),
    ('graph_hodge', 'signed period', _gh_norm_signed_period, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P12s: mixed oriented contributions give strict inequality')),
    ('graph_hodge', 'drop reversed multiplicity', _gh_norm_drop_reversed_multiplicity, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P12s: equality iff nonzero oriented contributions share one sign (w=1)')),
    ('graph_hodge', 'empty signed nonzero', _gh_norm_empty_signed_nonzero, 'RED',
     (AssertionError, 'graph_hodge.py', 'selftest', 'P12s: equality iff nonzero oriented contributions share one sign (w=1)')),
    ('graph_hodge', 'cycle terms reordered', _gh_norm_reordered, 'SURVIVE', None),
    ('pilot_entrainment', 'norm incorrectly replaced by absolute net', pilot_norm_as_net, 'RED',
     (AssertionError, 'pilot_entrainment.py', 'selftest', 'N6: gradient norm must equal 12*R')),
    ('pilot_entrainment', 'quadrature consistently refined', pilot_refined_quadrature, 'SURVIVE', None),
    ('tower_transport', 'parallel-direct edge candidates shortened', lambda m: tower_candidates(m, 'parallel-direct'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: ambiguous parallel-direct lift must be refused explicitly')),
    ('tower_transport', 'parallel-reverse edge candidates shortened', lambda m: tower_candidates(m, 'parallel-reverse'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: ambiguous parallel-reverse lift must be refused explicitly')),
    ('tower_transport', 'opposite-orientations edge candidates shortened', lambda m: tower_candidates(m, 'opposite-orientations'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: ambiguous opposite-orientations lift must be refused explicitly')),
    ('tower_transport', 'parallel-loops edge candidates shortened', lambda m: tower_candidates(m, 'parallel-loops'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: ambiguous parallel-loops lift must be refused explicitly')),
    ('tower_transport', 'overrefusal on unique direct', lambda m: tower_overrefusal(m, 'direct'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: unique direct lift must keep its declared edge data')),
    ('tower_transport', 'overrefusal on unique reverse', lambda m: tower_overrefusal(m, 'reverse'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: unique reverse lift must keep its declared edge data')),
    ('tower_transport', 'overrefusal on unique loop', lambda m: tower_overrefusal(m, 'loop'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: unique loop lift must keep its declared edge data')),
    ('tower_transport', 'overrefusal on unique collapse', lambda m: tower_overrefusal(m, 'collapse'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: unique collapse lift must keep its declared edge data')),
    ('tower_transport', 'overrefusal on unique unrelated-parallels', lambda m: tower_overrefusal(m, 'unrelated-parallels'), 'RED',
     (AssertionError, 'tower_transport.py', 'selftest', 'W7: unique unrelated-parallels lift must keep its declared edge data')),
]


def run(verbose=True):
    """Run clean baselines, then return (module, name, expected, actual, ok) rows."""
    for module in dict.fromkeys(row[0] for row in REGISTRY):
        actual, detail = _run_one(module, lambda mod: None)
        check(actual == "SURVIVE", "baseline FAILED for %s: %s" % (module, detail))
    if verbose:
        print("baseline: all target selftests passed unmutated")
    rows = []
    for module, name, mut, expected, failure in REGISTRY:
        actual, detail = _run_one(module, mut, failure)
        ok = (actual == expected)
        rows.append((module, name, expected, actual, ok))
        if verbose:
            tag = "ok" if ok else "*** MISMATCH ***"
            print("  %-12s %-38s expect %-8s got %-8s %s  %s"
                  % (module, name, expected, actual, tag, detail))
    return rows


def selftest(verbose=False):
    classification = classifier_selftest()
    rows = run(verbose=verbose)
    bad = [(mo, n, e, a) for (mo, n, e, a, ok) in rows if not ok]
    check(not bad, "teeth_audit: %d mutation(s) deviated from expected: %r" % (len(bad), bad))
    # The corpus gate contributes its own synthetic-fixture mutation checks.
    import corpus_gate
    check(corpus_gate.run_teeth(verbose=False), "corpus_gate teeth FAILED")
    reds = sum(1 for r in rows if r[3] == "RED")
    survives = sum(1 for r in rows if r[3] == "SURVIVE")
    return [classification,
            "teeth_audit: %d rows, %d RED (named failures) + %d SURVIVE (positive controls), "
            "all as predicted; corpus_gate teeth folded in: PASS" % (len(rows), reds, survives)]


if __name__ == "__main__":
    for line in selftest(verbose=True):
        print(line)
    print("teeth_audit: PASS (all as predicted)")
