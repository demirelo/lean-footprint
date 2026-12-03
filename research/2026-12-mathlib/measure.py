"""Mathlib footprint measurement. See PREREGISTRATION.md for the question and decision rule.

Usage: python3 measure.py MATHLIB_DIR OUT_DIR
Runs only `lake query` and `lake env lean --run` inside MATHLIB_DIR; it builds nothing.
"""
import json, os, random, re, subprocess, sys, time, statistics
from pathlib import Path

SEED = 20261203
N_ROOTS = 60
N_VALIDATE = 5
HERE = Path(__file__).resolve().parent


def run(cmd, cwd):
    t = time.monotonic()
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"{cmd[:3]} failed ({p.returncode}):\n{p.stderr[-2000:]}")
    return p.stdout, time.monotonic() - t


def query_setups(mathlib, mods, chunk=200):
    """One `lake query` call per chunk; output lines are in target order."""
    out, secs = {}, 0.0
    for i in range(0, len(mods), chunk):
        part = mods[i:i + chunk]
        stdout, s = run(["lake", "query", "--json"] + [f"+{m}:setup" for m in part], mathlib)
        secs += s
        lines = [l for l in stdout.splitlines() if l.strip()]
        if len(lines) != len(part):
            raise RuntimeError(f"expected {len(part)} lines, got {len(lines)}")
        for m, l in zip(part, lines):
            out[m] = json.loads(l)
    return out, secs


def data_parts(arts):
    """ImportArtifacts.oleanParts (inServer := false), from Lean/Setup.lean:
    the .olean, plus .olean.server and .olean.private only when a private part is present."""
    data = arts[0] if arts else []
    return list(data) if len(data) > 2 else list(data[:1])


def header_imports(src):
    """Imports in a Lean header: stop at the first line that is not a comment, blank,
    `module`, `prelude` or an import. Raises if a line looks like an import after the header."""
    body = re.sub(r"/-.*?-/", "", src, flags=re.S)
    out = []
    for line in body.splitlines():
        t = line.split("--")[0].strip()
        if not t or t in ("module", "prelude"):
            continue
        m = re.fullmatch(r"(?:public\s+)?(?:meta\s+)?import\s+(?:all\s+)?([\w.']+)", t)
        if not m:
            break
        out.append(m.group(1))
    if not out:
        raise RuntimeError("no imports found in header")
    return out


def all_parts(arts):
    return [p for group in arts for p in group]


_size = {}
def size(path):
    if path not in _size:
        _size[path] = os.stat(path).st_size  # missing file: raise, never count as 0
    return _size[path]


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    return statistics.correlation(rx, ry)


def pct(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def main():
    mathlib, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    all_mods = re.findall(r"^(?:public )?import (Mathlib\.\S+)", (mathlib / "Mathlib.lean").read_text(), re.M)
    roots = sorted(random.Random(SEED).sample(all_mods, N_ROOTS))
    rev = subprocess.run(["git", "rev-parse", "HEAD"], cwd=mathlib, capture_output=True, text=True).stdout.strip()

    root_setups, s1 = query_setups(mathlib, roots)
    direct = {}
    for r in roots:
        src = (mathlib / (r.replace(".", "/") + ".lean")).read_text()
        imps = [{"module": m} for m in header_imports(src)]
        direct[r] = sorted({i["module"] for i in imps if i["module"] != "Init"})
    # Core modules (Init, Std, Lean, Lake) are not Lake modules and never appear in `importArts`,
    # so their unique sets contain no Lake-tracked files; they cannot add bytes to an edge.
    core = {"Init", "Std", "Lean", "Lake"}
    need = sorted({x for r in roots for x in direct[r] if x.split(".")[0] not in core} - set(root_setups))
    dep_setups, s2 = query_setups(mathlib, need)
    setups = {**root_setups, **dep_setups}

    def closure(m):
        """Modules loaded when importing m, plus m itself (Lake map keys)."""
        return set(setups[m]["importArts"]) | {m} if m in setups else {m}

    def bytes_of(mods, arts_map):
        return sum(size(p) for m in mods if m in arts_map for p in data_parts(arts_map[m]))

    edges, root_rows = [], []
    for r in roots:
        arts = setups[r]["importArts"]
        mathlib_mods = [m for m in arts if m.startswith("Mathlib")]
        root_rows.append({
            "root": r,
            "modules": len(arts), "mathlibModules": len(mathlib_mods),
            "selectedBytes": bytes_of(arts, arts), "mathlibBytes": bytes_of(mathlib_mods, arts),
            "naiveBytes": sum(size(p) for m in arts for p in all_parts(arts[m])),
        })
        cl = {x: closure(x) for x in direct[r]}
        for x in direct[r]:
            others = set().union(*(cl[y] for y in direct[r] if y != x)) if len(direct[r]) > 1 else set()
            uniq = cl[x] - others
            n = len([m for m in uniq if m in arts])
            if n == 0:
                continue
            b = bytes_of(uniq, arts)
            edges.append({"root": r, "import": x, "n": n, "bytes": b, "bytesPerModule": b / n,
                          "uniqueModules": sorted(m for m in uniq if m in arts)})

    ns, bs, bpm = [e["n"] for e in edges], [e["bytes"] for e in edges], [e["bytesPerModule"] for e in edges]
    rho_edges = spearman(ns, bs)
    p10, p50, p90 = pct(bpm, .10), pct(bpm, .50), pct(bpm, .90)
    rho_roots = spearman([r["mathlibModules"] for r in root_rows], [r["mathlibBytes"] for r in root_rows])
    verdict = rho_edges < 0.90 or (p90 / p10) > 5

    # Validation: Lean's own selection on a few roots.
    validation = []
    for r in roots[:N_VALIDATE]:
        sp = out / f"setup-{r}.json"
        sp.write_text(json.dumps(setups[r]))
        src = mathlib / (r.replace(".", "/") + ".lean")
        stdout, secs = run(["lake", "env", "lean", "--run", str(HERE / "Footprint.lean"), str(sp), str(src)], mathlib)
        lean = json.loads(stdout)
        lean_mods = {m["module"]: m for m in lean["modules"] if m["source"] == "lake"}
        lake_mods = set(setups[r]["importArts"])
        validation.append({
            "root": r, "seconds": round(secs, 1), "importMs": lean["importMs"],
            "leanModules": len(lean["modules"]), "leanLakeModules": len(lean_mods), "lakeMapModules": len(lake_mods),
            "inLakeNotLoaded": sorted(lake_mods - set(lean_mods))[:20],
            "noDataCount": sum(1 for m in lean_mods.values() if not m["hasData"]),
            "leanDataBytesLakePart": sum(m["dataBytes"] for m in lean_mods.values()),
            "lakeMapSelectedBytes": bytes_of(lake_mods, setups[r]["importArts"]),
            "coreDataBytes": sum(m["dataBytes"] for m in lean["modules"] if m["source"] == "searchPath"),
        })
        sp.unlink()

    summary = {
        "mathlibRev": rev, "seed": SEED, "roots": len(roots), "edges": len(edges),
        "lakeQuerySeconds": round(s1 + s2, 1), "setupsQueried": len(setups),
        "edgeSpearman_n_vs_bytes": round(rho_edges, 4),
        "bytesPerModule_p10_p50_p90": [round(p10), round(p50), round(p90)],
        "p90_over_p10": round(p90 / p10, 2),
        "rootSpearman_mathlibModules_vs_bytes": round(rho_roots, 4),
        "naiveOverSelected_median": round(statistics.median(r["naiveBytes"] / r["selectedBytes"] for r in root_rows), 3),
        "verdict_bytesAddInformation": verdict,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    (out / "edges.json").write_text(json.dumps(edges, indent=1))
    (out / "roots.json").write_text(json.dumps(root_rows, indent=1))
    (out / "validation.json").write_text(json.dumps(validation, indent=1))
    print(json.dumps(summary, indent=2))
    print(json.dumps(validation, indent=1))


if __name__ == "__main__":
    main()
