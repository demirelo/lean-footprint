"""Recompute every bytes-vs-modules number in RESULTS.md and the README from the committed
results/ files, and fail if one differs. Needs only Python 3.10+, no Lean or Mathlib.

Usage: python3 -I check_results.py [RESULTS_DIR]
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from measure import pct, spearman  # noqa: E402  (same functions that made the numbers)

res = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "results"
edges = json.loads((res / "edges.json").read_text())
roots = json.loads((res / "roots.json").read_text())
summary = json.loads((res / "summary.json").read_text())


def subset(min_n):
    es = [e for e in edges if e["n"] >= min_n]
    bpm = [e["bytesPerModule"] for e in es]
    return len(es), spearman([e["n"] for e in es], [e["bytes"] for e in es]), pct(bpm, .9) / pct(bpm, .1)


checks = []


def check(name, got, want):
    ok = got == want
    checks.append(ok)
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f" (published {want})"))


n1, rho1, ratio1 = subset(1)
check("edges with n >= 1", n1, summary["edges"])
check("edge Spearman, summary.json", round(rho1, 4), summary["edgeSpearman_n_vs_bytes"])
bpm = [e["bytesPerModule"] for e in edges]
check("bytes per module p10/p50/p90", [round(pct(bpm, q)) for q in (.1, .5, .9)],
      summary["bytesPerModule_p10_p50_p90"])
check("p90/p10, summary.json", round(ratio1, 2), summary["p90_over_p10"])
rho_roots = spearman([r["mathlibModules"] for r in roots], [r["mathlibBytes"] for r in roots])
check("root Spearman, summary.json", round(rho_roots, 4), summary["rootSpearman_mathlibModules_vs_bytes"])
check("naive/selected median", round(statistics.median(r["naiveBytes"] / r["selectedBytes"] for r in roots), 3),
      summary["naiveOverSelected_median"])
check("verdict (rho < 0.90 or p90/p10 > 5)", rho1 < 0.90 or ratio1 > 5, summary["verdict_bytesAddInformation"])

# RESULTS.md, robustness table and text (3 significant figures there).
for min_n, count, rho, ratio in ((1, 170, 0.933, 7.67), (2, 119, 0.963, 3.46), (5, 85, 0.982, 2.25)):
    n, r, q = subset(min_n)
    check(f"RESULTS.md n >= {min_n}: count, Spearman, p90/p10", (n, round(r, 3), round(q, 2)), (count, rho, ratio))
check("RESULTS.md root Spearman", round(rho_roots, 3), 0.990)
top = lambda key: {(e["root"], e["import"]) for e in sorted(edges, key=lambda e: -e[key])[:20]}  # noqa: E731
check("top-20 edges by bytes and by modules share", len(top("bytes") & top("n")), 19)
check("median selected bytes per root (MB)", round(statistics.median(r["selectedBytes"] for r in roots) / 1e6),
      305)

print(f"\n{sum(checks)}/{len(checks)} checks passed")
sys.exit(0 if all(checks) else 1)
