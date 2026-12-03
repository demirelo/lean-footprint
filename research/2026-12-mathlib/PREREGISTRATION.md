# Does byte size say more than module count? (pre-registered 2026-12-03, before any Mathlib data)

## Question
`#import_diff` in importGraph already reports how many modules an import adds.
`lean-footprint` is only worth building if the compiled bytes that an import adds
carry information that the module count does not.

## Data
- Mathlib `master` at the commit in `results/meta.json`, toolchain `leanprover/lean4:v4.37.0-rc2`,
  artifacts from `lake exe cache get` (no local rebuild).
- Roots: 60 Mathlib modules, sampled with `random.Random(20261203)` from the imports of `Mathlib.lean`.
- For each root and each of its direct imports: `lake query --json +M:setup` (build mode).
- Bytes of a module = logical file length of `ImportArtifacts.oleanParts (inServer := false)`.

## Unit of analysis: import edges
For root R with direct imports X1..Xk, the unique set of Xi is
`({Xi} ∪ closure(Xi)) \ ⋃_{j≠i} ({Xj} ∪ closure(Xj))`:
the modules that R would no longer load if it dropped only that import.
For each edge we record `n` = size of the unique set and `b` = its bytes.
Edges with `n = 0` are dropped (the import is redundant for loading).

## Decision rule (fixed now)
Bytes carry extra information if **either** holds over all edges with `n ≥ 1`:
1. Spearman rank correlation between `n` and `b` is **below 0.90**, or
2. the ratio of the 90th to the 10th percentile of bytes per module (`b / n`) is **above 5**.

If neither holds, bytes are a near-duplicate of module count. Then the plan is a
small upstream contribution to importGraph, not a standalone tool.

## Secondary checks (reported, not decisive)
- Root level: Spearman between Mathlib module count and Mathlib bytes over the 60 roots.
- Gap between the naive sum of every file in Lake's `importArts` and the selected parts.
- Agreement of the Lake-map selection with Lean's own `env.header.modules` on 5 roots
  (`Footprint.lean`): same module set and the same data bytes.
