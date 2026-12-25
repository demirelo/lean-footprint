<img src="assets/icon.svg" width="64" height="64" alt="">

# lean-footprint

Measurements of what a Lean 4 build loads when it imports a module: which compiled
artifacts (`.olean`, `.olean.server`, `.olean.private`, `.ir`), how many bytes, and what that
costs in memory and time.

This is a research repository. It has scripts and data, not a finished tool.

## Findings (2026-12-03)

Mathlib [`7569ed00f9c1`](https://github.com/leanprover-community/mathlib4/commit/7569ed00f9c17a1f2e56b25db02de68e5ba5c1f2),
toolchain `leanprover/lean4:v4.37.0-rc2`. Full write-up: [RESULTS.md](research/2026-12-mathlib/RESULTS.md).

**1. Toolchain modules load parts that a module-system import does not need.**
Lake writes no `importArts` entries for `Init`, `Std` and `Lean`, so Lean loads all three data
parts of every toolchain module. Mapping them to their `.olean` alone gives the same environment
(same module and constant counts) with less memory:

| Root | Modules | Peak RSS, as Lake runs it | Toolchain mapped to `.olean` |
|---|---|---|---|
| `Mathlib.Algebra.Homology.DerivedCategory.TStructure` | 3493 | 3233-3268 MB | 2478-2479 MB |
| `Mathlib.Algebra.GradedFunLike` | 1758 | 2611 MB | 1971-1973 MB |

Linux, GitHub Actions `ubuntu-24.04`, 5 runs per mode
([run](https://github.com/demirelo/lean-footprint/actions/runs/47192284724)). macOS gives
2814 MB and 2012 MB for the first root. This is tracked upstream as
[leanprover/lean4#16704](https://github.com/leanprover/lean4/issues/16704); the memory data
is in [this comment](https://github.com/leanprover/lean4/issues/16704#issuecomment-7390971935).

**2. For Mathlib, artifact bytes add little to module count.**
A pre-registered test ([PREREGISTRATION.md](research/2026-12-mathlib/PREREGISTRATION.md)) over
60 roots and 170 import edges passed on one of its two criteria. The pass comes only from edges
that add a single module. For edges that add two or more modules, the rank correlation between
modules added and bytes added is 0.963, and the 20 most expensive edges by each measure share 19
entries. A per-import byte report would mostly repeat what
[`#import_diff`](https://github.com/leanprover-community/import-graph) already shows.

## Reproduce

Needs `elan`, `python3` and about 8 GB of disk for the Mathlib cache.

```sh
git clone https://github.com/leanprover-community/mathlib4.git mathlib
cd mathlib && git checkout 7569ed00f9c17a1f2e56b25db02de68e5ba5c1f2 && lake exe cache get && cd ..

# Finding 2, from the committed results only (no Lean, no Mathlib; runs in CI)
python3 -I research/2026-12-mathlib/check_results.py

# Finding 2: bytes vs module count (about 20 s)
python3 research/2026-12-mathlib/measure.py mathlib out

# Finding 1: peak RSS in both modes
R=Mathlib.Algebra.GradedFunLike
(cd mathlib && lake query --json "+${R}:setup") > setup.json
research/2026-12-mathlib/run_coreprobe.sh "$PWD/mathlib" "$PWD/setup.json" Mathlib/Algebra/GradedFunLike.lean 3
```

The Linux numbers come from [`.github/workflows/coreprobe-linux.yml`](.github/workflows/coreprobe-linux.yml),
which you can run from the Actions tab.

## Files

| Path | What it does |
|---|---|
| `research/2026-12-mathlib/Footprint.lean` | Lists the artifacts Lean loads for one module, with Lean's own selection |
| `research/2026-12-mathlib/CoreProbe.lean` | Imports a module as Lake does, or with toolchain modules mapped to `.olean` |
| `research/2026-12-mathlib/run_coreprobe.sh` | Runs both modes, records peak RSS, fails on any crashed import |
| `research/2026-12-mathlib/measure.py` | The bytes vs module count study |
| `research/2026-12-mathlib/check_results.py` | Recomputes the Finding 2 numbers from `results/` and fails on any difference |
| `research/2026-12-mathlib/results/` | Raw output of `measure.py` |

A useful shortcut found on the way: `lake query --json +Mod:setup` prints the build-mode
artifact map for a module without rebuilding anything.

## License

Apache-2.0, the same license as Lean and Mathlib. See [LICENSE](LICENSE).
