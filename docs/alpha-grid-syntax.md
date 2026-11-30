# Decision: linear alpha ranges on the command line

Status: implemented (2026-11-18). The syntax below is the accepted part of the earlier proposal;
everything else in that proposal is deferred and not present in the code.

## Decision

`--alphas` accepts, in any position and mixed freely with literals:

```
--alphas 0.1..1.5:0.1
--alphas 0.5 1..3:1
--alphas 0.1..1.5:0.1,2
```

Grammar:

```
alphas := expr ("," expr)*      # each argv token is comma-split; tokens concatenate
expr   := LITERAL | LINEAR
LINEAR := decimal ".." decimal ":" decimal
```

## Rules, as implemented

- **Expansion in place, ascending.** `START` is included; `STOP` is included only when the step
  lands on it (`0.1..1.4:0.5` gives 0.1, 0.6, 1.1). The written order survives, so the existing
  "reordering changes indices but not per-alpha seeds" contract still holds.
- **Decimal arithmetic.** Points come from `Decimal(repr(value))` addition, so
  `0.1..1.5:0.1` yields bit-identical values to the same literals typed by hand. This is a
  provenance requirement, not cosmetics: a point's seed is derived from its binary64 alpha
  (`experimentation/domain.py`, `SweepPlan.runs`), so a float-drifted 0.30000000000000004 would
  silently name a different experiment than 0.3.
- **Bounded.** A range must hold at least two points (`step <= stop - start`) and at most 10,000;
  endpoints must be finite and positive, and `start < stop`. A one-point range is rejected in
  favour of the literal.
- **Validation stays in the domain.** `linear_grid` owns the arithmetic and the range invariants;
  `SweepPlan` still owns duplicate, positivity and finiteness rules, so an overlap such as
  `0.1..0.4:0.1 0.2` fails before a sweep is allocated.
- **Parsing stays in the adapter.** `resolve_alphas` in `cli.py` recognises the token form and
  delegates to `linear_grid`.

Code: `experimentation/domain.py` (`linear_grid`), `experimentation/__init__.py` (export),
`cli.py` (`resolve_alphas`, `--alphas` help). Contract: `SPECIFICATION.md` §1 and §6 step 1.

## Verified

- `tests/test_experimentation.py::LinearGridTests` — decimal equality with the typed 0.1…1.5
  list (compared by `float.hex()`), STOP exclusion, degenerate and oversized ranges.
- `tests/test_cli.py` — a range lands in the manifest as `[0.1, 0.2, 0.3, 0.4]`; literals and
  ranges keep written order; malformed and duplicate ranges exit 1 without creating a sweep.
- End to end: `--alphas 0.1..0.3:0.1` and `--alphas 0.1 0.2 0.3` at n=4, beta=2, 50 samples
  produce the same per-point seeds and byte-identical `measurements.csv` files.

## Deferred, with reasons

- **Geometric ranges (`1..256:x2`).** Useful — several recorded sweeps in `runs/` use a constant
  ratio — but a ratio form needs its own exactness decision (float multiplication snapped to N
  significant digits), and the linear case was the request.
- **`--dry-run`.** Would print the resolved grid and seeds before paying for the chains. Cheap to
  add later: `SweepPlan.runs()` is already pure and needs no port.
- **Recording the request (`alpha_spec` in the manifest).** The manifest records the resolved
  points, which is sufficient evidence but not intent.
- **Sweeping `n` or `beta`.** A model change, not a syntax change: point identity becomes a
  coordinate tuple, the seed key must hash the whole coordinate, `manifest.points` needs per-point
  controls, and `DegreeCurve` becomes a surface. The grammar here leaves room: `--betas
  1..10:1` would be the same form.
