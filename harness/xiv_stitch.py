"""Finite executable witnesses linking XV Theorem 1 to XIV's actual IE API.

Run from an intact XV clone:
    python harness/xiv_stitch.py --xiv-root /path/to/XIV
    python -O harness/xiv_stitch.py --xiv-root /path/to/XIV --teeth

A scratch copy also needs --xv-root. Only finite capacity, unique ordered edge
pairs and XV's stay-in-K upper substrates are adapted. The constructed lower
uses explicit window admissibility. Results concern supplied finite witnesses,
not universal theorem certification or physical independence. Enumeration of
long branching trajectories can be expensive: the supplied fixtures are small.

Transported pairing loss and zero global target class are separate facts. Full
Regime W is NOT_EVALUATED because HF and sigma-rotation are not executable here.
The source hashes identify the bytes used; they are not an allowlist.
"""
import argparse
import hashlib
import importlib.util
import json
from fractions import Fraction as F
from pathlib import Path
import sys
from types import SimpleNamespace


class Refusal(Exception):
    """Named model or adapter-domain refusal, separate from infrastructure failure."""
    def __init__(self, marker):
        self.marker = marker
        super().__init__(marker)


class InfrastructureError(Exception):
    pass


def require(condition, marker):
    if not condition:
        raise Refusal(marker)


def _load(name, path):
    path = path.resolve()
    if not path.is_file():
        raise InfrastructureError("SOURCE_MISSING: " + str(path))
    source_bytes = path.read_bytes()
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    if name in sys.modules:
        module = sys.modules[name]
        if Path(getattr(module, "__file__", "")).resolve() != path:
            raise InfrastructureError("IMPORT_ORIGIN_CONFLICT: " + name)
        if getattr(module, "_xiv_stitch_source_sha256", None) != source_hash:
            raise InfrastructureError("PRELOADED_SOURCE_UNVERIFIED_OR_CHANGED: " + name)
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise InfrastructureError("SOURCE_UNLOADABLE: " + str(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        # Execute the exact bytes whose digest is reported, not a potentially
        # stale bytecode cache or a file reread after concurrent source changes.
        exec(compile(source_bytes, str(path), "exec"), module.__dict__)
        module._xiv_stitch_source_sha256 = source_hash
    except Exception:
        del sys.modules[name]
        raise
    return module


def load_sources(xiv_root, xv_root):
    """Load exact paths and reject foreign same-name imports or missing API."""
    xiv, xv = Path(xiv_root).resolve(), Path(xv_root).resolve()
    specs = [
        ("finite", "finite_state_harness", xiv / "harness/finite_state_harness.py",
         ("Sub", "push", "is_path", "is_injective")),
        # Transitive import for robustness: record origin/hash, require no BC API.
        ("bc", "beck_chevalley_check", xiv / "harness/beck_chevalley_check.py", ()),
        ("robust", "robustness_harness", xiv / "robustness-companion/harness/robustness_harness.py",
         ("ie_witnesses", "m_IE", "ie_verdict")),
        ("graph", "graph_hodge", xv / "harness/graph_hodge.py", ("Graph", "period", "coboundary")),
        ("nest", "nestability", xv / "harness/nestability.py", ("Sub", "is_nestable")),
        ("core", "core_reduction", xv / "harness/core_reduction.py", ("transport_classify",)),
    ]
    loaded, provenance = {}, {}
    for alias, name, path, members in specs:
        try:
            module = _load(name, path)
        except InfrastructureError:
            raise
        except Exception as exc:
            raise InfrastructureError("SOURCE_IMPORT_FAILED: %s: %s" % (name, type(exc).__name__)) from exc
        missing = [member for member in members if not callable(getattr(module, member, None))]
        if missing:
            raise InfrastructureError("API_MISSING: %s: %s" % (name, ",".join(missing)))
        if Path(module.__file__).resolve() != path.resolve():
            raise InfrastructureError("IMPORT_ORIGIN_CONFLICT: " + name)
        loaded[alias] = module
        provenance[alias] = {"path": str(path.resolve()), "sha256": module._xiv_stitch_source_sha256}
    if loaded["robust"].Sub is not loaded["finite"].Sub:
        raise InfrastructureError("XIV_SUB_CLASS_MISMATCH")
    if loaded["core"].gh is not loaded["graph"]:
        raise InfrastructureError("XV_GRAPH_MODULE_MISMATCH")
    return SimpleNamespace(**loaded, provenance=provenance)


def to_xiv_sub(source, api):
    """One-way adapter on the declared common finite simple-edge class."""
    require(isinstance(source, api.nest.Sub), "XV_SUB_REQUIRED")
    require(source.C is not None, "INFINITE_CAPACITY_UNSUPPORTED")
    require(len(source.E) == len(set(source.E)), "PARALLEL_EDGES_UNSUPPORTED")
    return api.finite.Sub(source.X, source.E,
                          {edge: source.phi[i] for i, edge in enumerate(source.E)},
                          source.K, source.C)


def windows(gamma):
    return {gamma[a:b] for a in range(len(gamma)) for b in range(a + 1, len(gamma) + 1)}


def construct_lower(upper, gamma, api):
    """XV Theorem 1 construction; nu is AdmDyn, not a burden-respecting map."""
    gamma = tuple(gamma)
    require(len(gamma) >= 2, "NONEMPTY_MOTION_REQUIRED")
    require(upper.Adm(gamma), "UPPER_ADMISSIBLE_REQUIRED")
    require(upper.Phi(gamma) < upper.C, "UPPER_SUBCRITICAL_REQUIRED")
    states = list(dict.fromkeys(gamma))
    edges = list(dict.fromkeys(zip(gamma, gamma[1:])))
    lower = api.finite.Sub(states, edges, {edge: F(1) for edge in edges}, states,
                           len(gamma) - 1, adm_kind="explicit", adm_set=windows(gamma))
    return lower, {state: state for state in states}


def validate_nesting(upper, lower, nu, api):
    """Full finite explicit-Adm map validation, before calling the margin API."""
    require(isinstance(nu, dict) and set(nu) == set(lower.X), "NU_TOTAL")
    require(set(nu.values()) <= set(upper.X), "NU_CODOMAIN")
    require(api.finite.is_injective(nu), "NU_MONIC")
    require(all((nu[a], nu[b]) in upper.E for a, b in lower.E), "NU_EDGES")
    require(lower.adm_kind == "explicit" and isinstance(lower.adm_set, set), "LOWER_EXPLICIT_ADM")
    require(all(lower.Adm(g) for g in lower.adm_set), "LOWER_ADM_PATHS")
    require(all(upper.Adm(api.finite.push(nu, g)) for g in lower.adm_set), "NU_ADMISSIBILITY")


def verify_constructed_ie(upper, lower, nu, gamma, api):
    """Validate this finite unit-cost window lower against XIV's real API.

    A finite enumeration to k is exhaustive here because explicit Adm contains
    only windows of gamma. This does not invoke the different Theorem R class.
    """
    gamma = tuple(gamma)
    require(len(gamma) >= 2, "NONEMPTY_MOTION_REQUIRED")
    validate_nesting(upper, lower, nu, api)
    require(lower.adm_set == windows(gamma), "LOWER_WINDOW_ADM")
    k = len(gamma) - 1
    require(set(lower.X) == set(gamma) and lower.E == set(zip(gamma, gamma[1:])),
            "LOWER_WINDOW_SKELETON")
    require(all(lower.phi_edge(edge) == F(1) for edge in lower.E), "LOWER_UNIT_BURDENS")
    require(lower.C == F(k), "LOWER_TRAVERSAL_CAPACITY")
    crossings = [j for j in range(1, k + 1) if lower.Phi(gamma[:j + 1]) >= lower.C]
    require(crossings and crossings[0] == k, "LOWER_FIRST_CROSSING")
    image = api.finite.push(nu, gamma)
    slack = upper.C - upper.Phi(image)
    require(slack > 0, "UPPER_SURVIVES")
    # The theorem's construction saturates exactly; overshoot is valid IE but
    # outside this constructed-boundary certificate.
    require(lower.Phi(gamma) == lower.C, "LOWER_EXACT_SATURATION")
    margin = api.robust.m_IE(upper, lower, nu, max_len=k)
    require(margin == F(0), "XIV_BOUNDARY_MARGIN")
    verdict = api.robust.ie_verdict(upper, lower, nu, max_len=k)
    require(verdict == "NESTED-BOUNDARY", "XIV_BOUNDARY_VERDICT")
    return {"verdict": verdict, "steps": k, "first_crossing": crossings[0],
            "upper_slack": str(slack), "m_IE": str(margin),
            "scope": "formal constructed IE witness; no autonomy or deployment evidence"}


def global_class_zero(graph, eta, api):
    """On a finite graph, test the entire target H1 basis, not transported cycles."""
    require(set(eta) <= set(range(len(graph.E))), "COCHAIN_EDGE_DOMAIN")
    require(all(isinstance(v, (int, F)) and not isinstance(v, bool) for v in eta.values()),
            "EXACT_COCHAIN_REQUIRED")
    return all(api.graph.period(eta, cycle) == 0 for cycle in graph.fundamental_cycles())


def transport_report(api):
    G = api.graph.Graph
    source = G(["u", "v"], [("u", "v"), ("v", "u")])
    target = G(["x", "a", "b"], [("x", "a"), ("a", "x"), ("x", "b"), ("b", "x")])
    cycle = source.fundamental_cycles()[0]
    eta, target_eta = {0: F(1)}, {2: F(1)}
    verdict, _ = api.core.transport_classify(source, target, {"u": "x", "v": "a"},
                                            {0: [(0, 1)], 1: [(1, 1)]}, [cycle], eta, target_eta)
    return {"pairing_verdict": verdict, "global_class_zero": global_class_zero(target, target_eta, api),
            "full_regime_w": "NOT_EVALUATED",
            "reason": "HF, sigma-rotation and post-event substrate/carrier binding are not evaluated"}


def _pair(api, states=("a", "b"), edges=(("a", "b"),), costs=(F(1, 4),),
          capacity=F(1), gamma=("a", "b"), K=None):
    source = api.nest.Sub(states, edges, dict(enumerate(costs)), capacity, K)
    upper = to_xiv_sub(source, api)
    lower, nu = construct_lower(upper, gamma, api)
    return upper, lower, nu, tuple(gamma)


def _expect(marker, operation):
    """Only the expected FIRST named refusal proves a negative control."""
    try:
        operation()
    except Refusal as exc:
        if exc.marker == marker:
            return
        raise Refusal("WRONG_FIRST_MARKER: wanted=%s got=%s" % (marker, exc.marker)) from exc
    raise Refusal("MISSING_REFUSAL: " + marker)


def selftest(api):
    rows = []
    def positive(name, pair, steps, slack):
        upper, lower, nu, gamma = pair
        # Literal fixture expectations do not follow a mutated constructor.
        require(lower.C == F(steps) and lower.Phi(gamma) == F(steps), name + "_STEPS")
        result = verify_constructed_ie(*pair, api)
        require(result["steps"] == steps and result["upper_slack"] == str(slack), name + "_RESULT")
        rows.append(name)
    simple = _pair(api)
    require(simple[1].adm_set == {("a",), ("b",), ("a", "b")}, "SIMPLE_LITERAL_WINDOWS")
    positive("SIMPLE", simple, 1, F(3, 4))
    positive("SELF_LOOP", _pair(api, ("x",), (("x", "x"),), (F(2),), F(5), ("x", "x")), 1, F(3))
    repeated = _pair(api, ("a", "b"), (("a", "b"), ("b", "a")),
                     (F(1, 10), F(1, 10)), F(1), ("a", "b", "a", "b"))
    require(repeated[1].adm_set == {("a",), ("b",), ("a", "b"), ("b", "a"),
                                   ("a", "b", "a"), ("b", "a", "b"), ("a", "b", "a", "b")},
            "REPEATED_LITERAL_WINDOWS")
    positive("REPEATED_EDGE", repeated, 3, F(7, 10))
    positive("NU_NOT_BUDGET_RESPECTING", _pair(api, costs=(F(5),), capacity=F(10)), 1, F(5))
    positive("ZERO_COST_MOTION", _pair(api, costs=(F(0),)), 1, F(1))
    wp = _pair(api, ("a", "b", "c"), (("a", "b"), ("b", "a"), ("a", "c")),
               (F(1, 10),) * 3, F(1), ("a", "b", "a", "c"))
    require(not wp[1].Adm(("b", "a", "b")) and wp[1].Adm(("b", "a", "c")), "EXPLICIT_WINDOW_SELECTOR")
    verify_constructed_ie(*wp, api)
    rows.append("EXPLICIT_WINDOW_SELECTOR")
    sealed = api.nest.Sub(["a", "b"], [("a", "b")], {0: 1}, 1)
    require(not api.nest.is_nestable(sealed), "SEALED_CRITERION")
    _expect("UPPER_SUBCRITICAL_REQUIRED", lambda: construct_lower(to_xiv_sub(sealed, api), ("a", "b"), api))
    rows.append("SEALED_CORE")
    nomotion = api.nest.Sub(["a", "b"], [("a", "b")], {0: 0}, 1, K={"a"})
    require(not api.nest.is_nestable(nomotion), "NO_MOTION_CRITERION")
    _expect("UPPER_ADMISSIBLE_REQUIRED", lambda: construct_lower(to_xiv_sub(nomotion, api), ("a", "b"), api))
    rows.append("NO_ADMISSIBLE_MOTION")
    _expect("NONEMPTY_MOTION_REQUIRED", lambda: construct_lower(_pair(api)[0], ("a",), api))
    rows.append("SINGLETON_REJECTED")
    parallel = api.nest.Sub(["a", "b"], [("a", "b"), ("a", "b")], {0: 0, 1: 2}, 1)
    require(api.nest.is_nestable(parallel), "PARALLEL_FIXTURE_IS_NESTABLE")
    _expect("PARALLEL_EDGES_UNSUPPORTED", lambda: to_xiv_sub(parallel, api))
    rows.append("PARALLEL_REFUSAL")
    infinite = api.nest.Sub(["a", "b"], [("a", "b")], {0: 0}, None)
    require(api.nest.is_nestable(infinite), "INFINITE_FIXTURE_IS_NESTABLE")
    _expect("INFINITE_CAPACITY_UNSUPPORTED", lambda: to_xiv_sub(infinite, api))
    rows.append("INFINITE_CAPACITY_REFUSAL")
    transport = transport_report(api)
    require(transport["pairing_verdict"] == "ANNIHILATING" and not transport["global_class_zero"],
            "PAIRING_IS_NOT_GLOBAL_CLASS")
    rows.append("PAIRING_IS_NOT_GLOBAL_CLASS")
    tree = api.graph.Graph(["p", "q"], [("p", "q")])
    require(global_class_zero(tree, {0: F(1)}, api), "TREE_GLOBAL_CLASS_ZERO")
    rows.append("TREE_GLOBAL_CLASS_ZERO")
    cycle = api.graph.Graph(["x", "y"], [("x", "y"), ("y", "x")])
    exact = api.graph.coboundary(cycle, {"x": F(0), "y": F(1)})
    require(any(exact.values()) and global_class_zero(cycle, exact, api), "NONZERO_EXACT_CLASS_ZERO")
    rows.append("NONZERO_EXACT_CLASS_ZERO")
    require(not global_class_zero(cycle, {0: F(1)}, api), "NONZERO_PERIOD_CLASS")
    rows.append("NONZERO_PERIOD_CLASS")
    return rows


def break_checks(api):
    """Mutate model facts in memory, verify first named refusal, restore API controls."""
    rows = []
    def broken(name, marker, mutate, pair=None):
        pair = _pair(api) if pair is None else pair
        mutate(*pair)
        _expect(marker, lambda: verify_constructed_ie(*pair, api))
        rows.append(name)
    broken("map_missing_state", "NU_TOTAL", lambda u, l, n, g: n.pop("b"))
    broken("map_foreign_state", "NU_CODOMAIN", lambda u, l, n, g: n.update(b="foreign"))
    broken("map_not_monic", "NU_MONIC", lambda u, l, n, g: n.update(b="a"))
    broken("missing_image_edge", "NU_EDGES", lambda u, l, n, g: u.E.clear())
    broken("image_outside_K", "NU_ADMISSIBILITY", lambda u, l, n, g: u.K.remove("b"))
    broken("wrong_Adm_mode", "LOWER_EXPLICIT_ADM", lambda u, l, n, g: setattr(l, "adm_kind", "stay_in_K"))
    broken("nonpath_in_lower_Adm", "LOWER_ADM_PATHS", lambda u, l, n, g: l.adm_set.add(("b", "a")))
    broken("missing_admissible_window", "LOWER_WINDOW_ADM", lambda u, l, n, g: l.adm_set.remove(("a",)))
    _expect("XV_SUB_REQUIRED", lambda: to_xiv_sub(object(), api))
    rows.append("foreign_adapter_type")
    wp = _pair(api, ("a", "b", "c"), (("a", "b"), ("b", "a"), ("a", "c")),
               (F(1, 10),) * 3, F(1), ("a", "b", "a", "c"))
    broken("extra_admissible_recombination", "LOWER_WINDOW_ADM",
           lambda u, l, n, g: l.adm_set.add(("b", "a", "b")), wp)
    # The callback is burden data accepted by the real XIV Sub API. Keep
    # total burden and first crossing unchanged while breaking unit costs.
    def chain():
        return _pair(api, ("a", "b", "c", "d"), (("a", "b"), ("b", "c"), ("c", "d")),
                     (F(1, 10),) * 3, F(10), ("a", "b", "c", "d"))
    for name, costs in (("negative_lower_burden", (F(1), F(-1), F(3))),
                        ("nonunit_nonnegative_burden", (F(1, 2), F(1, 2), F(2)))):
        weights = dict(zip((("a", "b"), ("b", "c"), ("c", "d")), costs))
        broken(name, "LOWER_UNIT_BURDENS",
               lambda u, l, n, g: setattr(l, "phi_edge", weights.__getitem__), chain())
    wider = _pair(api, ("a", "b", "extra"), (("a", "b"), ("b", "a")),
                  (F(1, 4), F(1, 4)))
    # Extra upper structure is legitimate; only the constructed lower is exact.
    verify_constructed_ie(*wider, api)
    rows.append("unused_upper_structure_survives")
    def extra_state(u, l, n, g):
        l.X.append("extra")
        n["extra"] = "extra"
    broken("extra_lower_state", "LOWER_WINDOW_SKELETON", extra_state, wider)
    wider = _pair(api, ("a", "b"), (("a", "b"), ("b", "a")), (F(1, 4), F(1, 4)))
    def extra_edge(u, l, n, g):
        l.E.add(("b", "a"))
        l.phi_edge = lambda edge: F(1)
    broken("extra_lower_edge", "LOWER_WINDOW_SKELETON", extra_edge, wider)
    broken("lower_does_not_exhaust", "LOWER_TRAVERSAL_CAPACITY", lambda u, l, n, g: setattr(l, "C", F(2)))
    repeated = _pair(api, ("a", "b"), (("a", "b"), ("b", "a")),
                     (F(1, 10), F(1, 10)), F(1), ("a", "b", "a", "b"))
    broken("count_distinct_edges_not_traversals", "LOWER_TRAVERSAL_CAPACITY",
           lambda u, l, n, g: setattr(l, "C", F(len(l.E))), repeated)
    broken("upper_joint_exhaustion", "UPPER_SURVIVES", lambda u, l, n, g: setattr(u, "C", F(1, 4)))
    broken("fractional_lower_capacity", "LOWER_TRAVERSAL_CAPACITY",
           lambda u, l, n, g: setattr(l, "C", F(1, 2)))
    # Keep boundary-equation checks independent of the declaration checks:
    # a regression in realised Phi can disagree with the unit edge declarations.
    broken("burden_evaluator_never_crosses", "LOWER_FIRST_CROSSING",
           lambda u, l, n, g: setattr(l, "Phi", lambda trajectory: F(0)))
    broken("burden_evaluator_overshoots", "LOWER_EXACT_SATURATION",
           lambda u, l, n, g: setattr(l, "Phi", lambda trajectory: F(2 * (len(trajectory) - 1))))
    for member, replacement, marker in (("m_IE", lambda *a, **k: F(1), "XIV_BOUNDARY_MARGIN"),
                                         ("ie_verdict", lambda *a, **k: "NESTED-ROBUST", "XIV_BOUNDARY_VERDICT")):
        old = getattr(api.robust, member)
        try:
            setattr(api.robust, member, replacement)
            _expect(marker, lambda: verify_constructed_ie(*_pair(api), api))
        finally:
            setattr(api.robust, member, old)
        rows.append("upstream_" + member + "_wrong_value")
    graph = api.graph.Graph(["x", "y"], [("x", "y"), ("y", "x")])
    _expect("COCHAIN_EDGE_DOMAIN", lambda: global_class_zero(graph, {2: F(1)}, api))
    rows.append("foreign_cochain_edge")
    _expect("EXACT_COCHAIN_REQUIRED", lambda: global_class_zero(graph, {0: 0.5}, api))
    rows.append("inexact_cochain")
    # An unrelated crash must escape the negative-control mechanism; only this
    # explicit meta-control catches the sentinel to report correct routing.
    def crash():
        raise NameError("unrelated-crash-control")
    try:
        _expect("NU_MONIC", crash)
    except NameError as exc:
        require(str(exc) == "unrelated-crash-control", "CRASH_CONTROL_CHANGED")
    else:
        raise Refusal("CRASH_MISCLASSIFIED_AS_DETECTION")
    rows.append("unrelated_crash_is_not_a_model_refusal")
    # Break the shared generator: producer and verifier must not agree on the
    # same omitted window. Literal fixture windows are the independent anchor.
    old_windows = globals()["windows"]
    try:
        globals()["windows"] = lambda gamma: old_windows(gamma) - {("b",)}
        _expect("SIMPLE_LITERAL_WINDOWS", lambda: selftest(api))
    finally:
        globals()["windows"] = old_windows
    rows.append("shared_window_generator_omits_singleton")
    # Positive controls also survive the completed mutation batch (no leaked state).
    selftest(api)
    rows.append("positive_controls_survive_mutations")
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xiv-root", required=True, type=Path)
    parser.add_argument("--xv-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--teeth", action="store_true", help="also execute model mutations with first-marker checks")
    args = parser.parse_args(argv)
    try:
        api = load_sources(args.xiv_root, args.xv_root)
        print("SOURCE_PROVENANCE " + json.dumps(api.provenance, sort_keys=True))
        rows = selftest(api)
        for row in rows:
            print("[PASS] " + row)
        print("xiv_stitch selftest: %d/%d OK" % (len(rows), len(rows)))
        if args.teeth:
            controls = break_checks(api)
            for row in controls:
                print("[PASS] control " + row)
            print("xiv_stitch mutation/control rows: %d/%d OK" % (len(controls), len(controls)))
        print("TRANSPORT " + json.dumps(transport_report(api), sort_keys=True))
        print("xiv_stitch: PASS (finite supplied witnesses only)")
        return 0
    except Refusal as exc:
        print("xiv_stitch: FAIL " + exc.marker, file=sys.stderr)
        return 1
    except Exception as exc:
        print("xiv_stitch: ERROR %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    raise SystemExit(main())