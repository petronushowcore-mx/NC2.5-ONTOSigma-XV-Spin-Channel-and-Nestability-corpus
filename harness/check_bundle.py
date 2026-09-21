"""check_bundle.py -- bundle-level consistency gate for the ONTOSigma XV repository.

Three checks, one exit code:

  C1  SMOKE      every listed standalone module runs clean (exit 0) as a script, in BOTH the
                 normal and the -O interpreter mode, from an intact repository
                 layout. These smoke runs alone do not show that every check
                 remains effective when Python assertions are stripped.
  C2  COUNTS     each verification module ends its nonblank stdout with its own
                 "<module> selftest: N/N OK" tally, matching MANIFEST.md -- the
                 comparison of reported stdout, not a census of executed assertions.
                 The separate computed mutation-registry summary must also match
                 its own manifest declaration; it is outside the model-group tally.
  C3  HYGIENE    the packaging documents (README.md, MANIFEST.md) pass the same
                 hygiene gates corpus_gate.py applies to the corpus works:
                 logical quote-punctuation and no reserved serial patterns.

Stdlib only, -O-safe.  Usage:
    python check_bundle.py           # run the gate (exit 0 / 1)
    python check_bundle.py --teeth   # synthetic-fixture self-audit (exit 0 / 1)
"""
import os
import re
import subprocess
import sys

HARNESS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HARNESS)
sys.path.insert(0, HARNESS)
from corpus_gate import inv_absent, check  # noqa: E402  (shared checker helpers)

# model modules with a numeric self-tally, then gate modules with success markers;
# teeth_audit also emits a separate computed registry summary.
COUNTED = ["graph_hodge.py", "nestability.py", "core_reduction.py",
           "boundary_witness.py", "bridge_falsifier.py", "pilot_entrainment.py",
           "tower_transport.py", "funnel_channels.py", "fano_channel.py"]
MARKERED = {"teeth_audit.py": "teeth_audit: PASS",
            "corpus_gate.py": "corpus_gate: PASS"}

_TALLY = re.compile(r"([a-z_]+) selftest: (\d+)/(\d+) OK")


def _final_tally(module, output):
    """Read only the final nonblank stdout line, with the emitting module named."""
    lines = output.rstrip().splitlines()
    match = _TALLY.fullmatch(lines[-1].strip()) if lines else None
    if match is None or match.group(1) != module.removesuffix(".py"):
        return None
    return int(match.group(2)), int(match.group(3))


def _registry_tally(output):
    """Read the computed registry summary directly before its final PASS line."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if len(lines) < 2 or lines[-1] != "teeth_audit: PASS (all as predicted)":
        return None
    match = re.fullmatch(
        r"teeth_audit: ([0-9]+) rows, ([0-9]+) RED \(named failures\) \+ "
        r"([0-9]+) SURVIVE \(positive controls\), all as predicted; "
        r"corpus_gate teeth folded in: PASS", lines[-2])
    if match is None:
        return None
    total, reds, survives = map(int, match.groups())
    return total if reds + survives == total else None


def _run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable] + args, cwd=HARNESS, env=env,
                       capture_output=True, timeout=120)
    return p.returncode, p.stdout.decode("utf-8", errors="replace")


def _manifest_counts(text):
    """Read three-cell pipe rows: `leaf.py` or `harness/leaf.py`, role, N checks.

    N is ASCII decimal; the role contains no pipe. Paths are case-sensitive and
    other directories never alias a known leaf. Counted modules require this
    format; any other row with a numeric check/checks phrase is validated too.
    The teeth_audit row requires a leading N registered mutations declaration.
    Other nonnumeric gate/optional rows and non-table prose are outside counts.
    Duplicate aliases and malformed declarations remain errors, never overwritten.
    """
    declared, errors, seen = {}, [], set()
    required = COUNTED + ["teeth_audit.py"]
    for ln, line in enumerate(text.splitlines(), 1):
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip()[1:].removesuffix("|").split("|")]
        match = re.fullmatch(r"`((?:harness/)?[a-z_][a-z_0-9]*\.py)`", cells[0])
        name = match.group(1).removeprefix("harness/") if match else None
        if name not in required and not re.search(r"[0-9]+\s*checks?\b", " ".join(cells[1:])):
            continue
        if len(cells) != 3:
            errors.append(f"C2.MANIFEST_FORMAT: line {ln} must have three cells")
        elif name is None:
            errors.append(f"C2.MANIFEST_PATH: line {ln} needs a leaf or harness/leaf module path")
        elif name not in required:
            errors.append(f"C2.MANIFEST_EXTRA: line {ln} declares uncounted module {name}")
        elif name in seen:
            errors.append(f"C2.MANIFEST_DUPLICATE: line {ln} repeats {name}")
        else:
            seen.add(name)
            pattern = (r"([0-9]+)\s+registered mutations(?:\s.*)?" if name == "teeth_audit.py"
                       else r"([0-9]+)\s+checks")
            count = re.fullmatch(pattern, cells[2])
            if count is None:
                phrase = "N registered mutations" if name == "teeth_audit.py" else "N checks"
                errors.append(f"C2.MANIFEST_FORMAT: line {ln} needs a {phrase} cell")
            else:
                declared[name] = int(count.group(1))
    errors += [f"C2.MANIFEST_MISSING: no valid count for {name}"
               for name in required if name not in declared]
    return declared, errors


def c1_c2(manifest_text, verbose=True, run_module=None):
    """Compare reported results; runner timeouts/spawn errors are infrastructure refusals.

    An optional runner supplies (exit code, stdout). Other exceptions propagate.
    """
    if run_module is None:
        run_module = _run
    ok = True
    declared, errors = _manifest_counts(manifest_text)
    if errors:
        if verbose:
            for error in errors:
                print("  [FAIL] " + error)
        return False
    for f in COUNTED + list(MARKERED):
        tallies = []
        for mode in ([], ["-O"]):
            try:
                rc, out = run_module(mode + [f])
            except subprocess.TimeoutExpired:
                if verbose:
                    print("  [FAIL] C1.INFRA_TIMEOUT: %s %s" % (f, "-O" if mode else "normal"))
                return False
            except OSError as exc:
                if verbose:
                    print("  [FAIL] C1.INFRA_SPAWN: %s %s (%s)" %
                          (f, "-O" if mode else "normal", type(exc).__name__))
                return False
            good = rc == 0 and (f in COUNTED or MARKERED[f] in out)
            if f in COUNTED:
                tally = _final_tally(f, out)
                good = good and tally is not None and tally[0] == tally[1]
                if tally is not None:
                    tallies.append(tally[1])
            elif f == "teeth_audit.py":
                tally = _registry_tally(out)
                good = good and tally is not None
                if tally is not None:
                    tallies.append(tally)
            if verbose:
                print("  [%s] C1 smoke %-22s %s" % ("OK  " if good else "FAIL", f,
                                                    "-O" if mode else ""))
            ok = ok and good
        if f in COUNTED or f == "teeth_audit.py":
            want = declared.get(f)
            good = want is not None and tallies and all(t == want for t in tallies)
            if verbose:
                print("  [%s] C2 count %-22s manifest=%s reported=%s"
                      % ("OK  " if good else "FAIL", f, want, tallies))
            ok = ok and good
    return ok


def c3(texts, verbose=True):
    """texts: dict name -> content of the packaging docs."""
    gates = [("quotes", r'\."|,"'),
             ("serials", r"6[34]/[0-9]{3},?[0-9]{3}")]
    ok = True
    for name, pat in gates:
        label, clean, detail = inv_absent(name, pat, list(texts), texts)
        if verbose:
            print("  [%s] C3 %-8s %s" % ("OK  " if clean else "FAIL", label,
                                         "" if clean else detail))
        ok = ok and clean
    return ok


def _missing_packaging(root):
    return [n for n in ("README.md", "MANIFEST.md")
            if not os.path.exists(os.path.join(root, n))]


def _load_packaging():
    missing = _missing_packaging(ROOT)
    if missing:
        sys.stderr.write(
            "check_bundle: packaging documents not found. This gate reads README.md and\n"
            "MANIFEST.md relative to the repository layout (the .md files at the repository\n"
            "root, this script inside harness/). Run it from an intact clone, not from a\n"
            "flattened copy. Missing:\n"
            + "".join("  %s\n" % os.path.join(ROOT, n) for n in missing))
        sys.exit(2)
    texts = {}
    for name in ("README.md", "MANIFEST.md"):
        with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
            texts[name] = fh.read()
    return texts


# -- synthetic-fixture teeth (never touch the real files) -------------------
def run_teeth(verbose=True):
    from contextlib import redirect_stdout
    import io

    manifest = "\n".join("| `%s` | fixture | 14 checks |" % f for f in COUNTED)
    registry_row = "| `teeth_audit.py` | gate | 3 registered mutations |"
    manifest += "\n" + registry_row
    registry_good = ("teeth_audit: 3 rows, 2 RED (named failures) + 1 SURVIVE "
                     "(positive controls), all as predicted; corpus_gate teeth folded in: PASS\n"
                     "teeth_audit: PASS (all as predicted)\n")

    def accepts(output, declarations=manifest, registry_output=registry_good):
        # Exercise the same acceptance path as the CLI without subprocesses.
        def runner(args):
            f = args[-1]
            if f == "graph_hodge.py":
                return 0, output
            if f in COUNTED:
                return 0, "%s selftest: 14/14 OK\n" % f.removesuffix(".py")
            if f == "teeth_audit.py":
                return 0, registry_output
            return 0, MARKERED[f]
        return c1_c2(declarations, verbose=False, run_module=runner)

    good_tally = "graph_hodge selftest: 14/14 OK\n"
    def rejected(text, marker):
        _, errors = _manifest_counts(text)
        return bool(errors and errors[0].startswith(marker)) and not accepts(good_tally, text)

    def infrastructure(exception, marker):
        def runner(args):
            raise exception
        captured = io.StringIO()
        try:
            with redirect_stdout(captured):
                accepted = c1_c2(manifest, run_module=runner)
        except (subprocess.TimeoutExpired, OSError):
            return False
        lines = captured.getvalue().splitlines()
        return accepted is False and bool(lines) and lines[0].strip().startswith("[FAIL] " + marker)

    def foreign_error():
        def runner(args):
            raise ValueError("fixture unrelated failure")
        try:
            c1_c2(manifest, verbose=False, run_module=runner)
        except ValueError:
            return True
        return False

    rows = [
        ("C2_MANIFEST_LEAF", lambda: accepts(good_tally), True),
        ("C2_MANIFEST_PREFIX",
         lambda: accepts(good_tally, manifest.replace("| `", "| `harness/")), True),
        ("C2_MANIFEST_OPTIONAL", lambda: accepts(good_tally, manifest +
         "\n| `harness/xiv_stitch.py` | optional | 15 scenarios + 28 controls |\n"
         "`harness/xiv_stitch.py` is outside the standalone count."), True),
        ("C2_MANIFEST_EXTRA", lambda: rejected(manifest +
         "\n| `new_module.py` | fixture | 99 checks |", "C2.MANIFEST_EXTRA:"), True),
        ("C2_MANIFEST_TWO_CELLS", lambda: rejected(manifest +
         "\n| `new_module.py` | 99 checks |", "C2.MANIFEST_FORMAT:"), True),
        ("C2_MANIFEST_PATH", lambda: rejected(manifest +
         "\n| `other/graph_hodge.py` | fixture | 14 checks |", "C2.MANIFEST_PATH:"), True),
        ("C2_MANIFEST_DUPLICATE", lambda: rejected(manifest +
         "\n| `harness/graph_hodge.py` | fixture | 14 checks |", "C2.MANIFEST_DUPLICATE:"), True),
        ("C2_MANIFEST_FORMAT", lambda: rejected(manifest.replace("14 checks", "14 checks extra", 1),
                                               "C2.MANIFEST_FORMAT:"), True),
        ("C2_MANIFEST_MISSING", lambda: rejected("\n".join(manifest.splitlines()[1:]),
                                                "C2.MANIFEST_MISSING:"), True),
        ("C2_FINAL_POSITIVE",
         lambda: accepts("progress\n" + good_tally + "\n  \n"), True),
        ("C2_FINAL_RESULT",
         lambda: accepts(good_tally + "graph_hodge selftest: 0/14 OK\n"), False),
        ("C2_FINAL_OWNER",
         lambda: accepts(good_tally + "nestability selftest: 14/14 OK\n"), False),
        ("C2_FINAL_TRAILER",
         lambda: accepts(good_tally + "unfinished output\n"), False),
        ("C2_FINAL_FORMAT",
         lambda: accepts(good_tally + "graph_hodge selftest: 14/14 OK extra\n"), False),
        ("C2_FINAL_RECOVERY",
         lambda: accepts("graph_hodge selftest: 0/14 OK\n" + good_tally), True),
        ("C2_FINAL_EMPTY", lambda: accepts("\n  \n"), False),
        ("C2_MANIFEST_VALUE",   # positive parse-assert: C2's
         # comparison logic is only as real as this extraction (anti-vacuum guard)
          lambda: _manifest_counts("| `graph_hodge.py` | core | 99 checks |")[0].get("graph_hodge.py") == 99,
         True),
        ("C2_REGISTRY_COUNT", lambda: accepts(good_tally, registry_output=registry_good.replace(
            "3 rows, 2 RED", "2 rows, 1 RED")), False),
        ("C2_REGISTRY_MANIFEST", lambda: rejected(manifest.replace(registry_row, ""),
                                                 "C2.MANIFEST_MISSING:"), True),
        ("C2_REGISTRY_FORMAT", lambda: accepts(good_tally, registry_output=registry_good.replace(
            "3 rows", "3 entries")), False),
        ("C2_REGISTRY_FINAL", lambda: accepts(good_tally, registry_output=registry_good.replace(
            "teeth_audit: PASS (all as predicted)", "teeth_audit: PASS unfinished")), False),
        ("C2_REGISTRY_TRAILER", lambda: accepts(good_tally,
            registry_output=registry_good + "unfinished output\n"), False),
        ("C2_REGISTRY_TOTAL", lambda: accepts(good_tally, registry_output=registry_good.replace(
            "2 RED", "1 RED")), False),
        ("C2_REGISTRY_INDEPENDENT", lambda: accepts(good_tally,
            manifest.replace("3 registered mutations", "4 registered mutations"),
            registry_good.replace("3 rows, 2 RED", "4 rows, 3 RED")), True),
        ("C1_TIMEOUT", lambda: infrastructure(subprocess.TimeoutExpired(["fixture"], 120),
                                               "C1.INFRA_TIMEOUT:"), True),
        ("C1_SPAWN", lambda: infrastructure(OSError("fixture spawn failure"),
                                             "C1.INFRA_SPAWN:"), True),
        ("C1_FOREIGN", foreign_error, True),
        ("quote violation is caught",
         lambda: not c3({"fx": 'they said "done."'}, verbose=False), True),
        ("clean packaging text survives",
         lambda: c3({"fx": 'a clean line, quoted "properly", no vocabulary'}, verbose=False), True),
        ("flat-layout guard detects missing packaging docs",
         lambda: _missing_packaging(os.path.join(HARNESS, "no-such-root"))
         == ["README.md", "MANIFEST.md"], True),
    ]
    ok = True
    for name, fn, expect in rows:
        got = bool(fn())
        good = got == expect
        ok = ok and good
        if verbose:
            print("  %-38s %s" % (name, "ok" if good else "*** MISMATCH ***"))
    return ok


if __name__ == "__main__":
    if "--teeth" in sys.argv:
        print("check_bundle teeth:")
        good = run_teeth(verbose=True)
        print("teeth:", "PASS" if good else "FAIL")
        sys.exit(0 if good else 1)
    texts = _load_packaging()
    print("check_bundle -- bundle-level gates:")
    ok = c1_c2(texts["MANIFEST.md"], verbose=True)
    ok = c3(texts, verbose=True) and ok
    check(run_teeth(verbose=False), "check_bundle: self-audit teeth failed")
    print("check_bundle:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)
