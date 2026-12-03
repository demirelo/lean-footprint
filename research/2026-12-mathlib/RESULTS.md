# Results, 2026-12-03

Mathlib `7569ed00f9c1` (2026-12-03), toolchain `leanprover/lean4:v4.37.0-rc2`, artifacts from
`lake exe cache get`, macOS (Apple silicon). Question and rule: [PREREGISTRATION.md](PREREGISTRATION.md).

## 1. Pre-registered test: bytes vs module count

`python3 -I measure.py MATHLIB results` (22 s). 60 roots, 170 import edges with `n >= 1`.

| Measure | Value | Threshold |
|---|---|---|
| Spearman, unique modules vs unique bytes per edge | 0.933 | < 0.90 passes |
| p90 / p10 of bytes per module | 7.67 | > 5 passes |
| Spearman at root level (60 roots) | 0.990 | (secondary) |

The rule says **pass** (second test only).

**Exploratory robustness check (not pre-registered):** the pass comes only from edges that add
one module. Those edges measure single-file size variance.

| Edges | Count | Spearman | p90 / p10 |
|---|---|---|---|
| n >= 1 | 170 | 0.933 | 7.67 |
| n >= 2 | 119 | 0.963 | 3.46 |
| n >= 5 | 85 | 0.982 | 2.25 |

The 20 most expensive edges by bytes and by module count share 19 entries. The largest
"few modules, many bytes" edge adds 1.9 MB, against a median of 305 MB selected per root.

**Reading:** for Mathlib, byte size is close to a duplicate of module count. A standalone tool
that reports Mathlib bytes per import adds little to `#import_diff`.

## 2. Validation of the selection

On 5 roots, Lean's own `env.header.modules` (`Footprint.lean`) has exactly the module set of
Lake's `importArts`. 35 to 39 modules per root load IR only (`hasData = false`). Summing Lake's
map therefore over-counts data by about 4 MB (1 to 5 %). Summing every file in the map
over-counts by a median factor of 1.506.

## 3. Side finding: toolchain private parts (exploratory)

Every root also loads 0.88 to 1.08 GB of toolchain (`Init`/`Std`/`Lean`) data, more than its
Mathlib part (72 to 490 MB). Lake writes no `importArts` entries for toolchain modules, so Lean
loads all three parts (`.olean`, `.olean.server`, `.olean.private`) for each of them.

`run_coreprobe.sh` imports `Mathlib.Algebra.Homology.DerivedCategory.TStructure` (3493 modules)
twice: as Lake does it, and with the toolchain modules mapped to their `.olean` alone.

| Mode | Modules | Constants | Peak RSS (3 runs) |
|---|---|---|---|
| Lake setup as written | 3493 | 260362 | 2814, 2814, 2814 MB |
| Toolchain mapped to `.olean` | 3493 | 260362 | 2012, 2012, 2012 MB |

Peak RSS falls by **about 800 MB (28 %)** with the same environment size. Import time was too
noisy to compare (0.5 to 2.3 s in both modes).

This behavior is already reported as leanprover/lean4#16704 (2026-11-23, P-medium, no comments,
no fix PR on 2026-12-03). That report measures open files, address space and time on Linux. It does
not report resident memory. The RSS numbers above are new evidence for it.

Limits: one root, one machine, macOS only. `loadExts := true` with initializers enabled, but no
elaboration of the module body, so this is the import phase only.

## 4. Linux replication (2026-12-03)

GitHub Actions `ubuntu-24.04` (7932 MB RAM), same Mathlib commit and toolchain,
`.github/workflows/coreprobe-linux.yml`, run
[47192284724](https://github.com/demirelo/lean-footprint/actions/runs/47192284724). 5 runs per mode.
The negative test passed (a broken setup made the runner exit non-zero).

| Root | Modules | Constants | Peak RSS, Lake | Peak RSS, toolchain `.olean` only | Import ms, runs 2-5 |
|---|---|---|---|---|---|
| `...DerivedCategory.TStructure` | 3493 | 260362 | 3233-3268 MB | 2478-2479 MB | 1831-1853 vs 881-908 |
| `Mathlib.Algebra.GradedFunLike` | 1758 | 116373 | 2611 MB | 1971-1973 MB | 1336-1376 vs 565-589 |

Peak RSS falls by **790 MB (24 %)** and **640 MB (25 %)**, with identical module and constant
counts. On this runner the import phase is also about **2x faster** (about 950 ms and 770 ms saved).
lean4#16704 reports 45 to 65 ms saved per full compile on its machine. The cause of the difference
is not known; candidates are the runner's slower storage and its 2 CPUs. Do not quote the time
result without a second machine.
