"""Command-line interface for running and replaying a sweep."""
import argparse
from pathlib import Path
import re
import sys

from .composition import analyze_run, simulate_and_analyze
from .experimentation import SweepFailed, SweepPlan, linear_grid


DEFAULT_ALPHAS = (0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0, 4.0)

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_RANGE = re.compile(rf"^(?P<start>{_NUMBER})\.\.(?P<stop>{_NUMBER}):(?P<step>{_NUMBER})$")


def resolve_alphas(tokens: list[str]) -> tuple[float, ...]:
    """Expand literals and START..STOP:STEP ranges, preserving the order they were written in."""
    alphas: list[float] = []
    for token in tokens:
        for item in token.split(","):
            item = item.strip()
            span = _RANGE.match(item)
            if span:
                alphas.extend(linear_grid(*(float(part) for part in span.groups())))
            elif not item:
                raise ValueError("empty alpha specification")
            else:
                try:
                    alphas.append(float(item))
                except ValueError:
                    raise ValueError(
                        f"invalid alpha {item!r}; expected a number or START..STOP:STEP"
                    ) from None
    return tuple(alphas)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    replay = args[:1] == ["analyze"]
    if replay:
        parser = argparse.ArgumentParser(prog="graph_hamiltonian analyze",
                                         description="Rebuild the degree plot from a recorded sweep.")
        parser.add_argument("sweep_directory", type=Path)
        options = parser.parse_args(args[1:])
    else:
        parser = argparse.ArgumentParser(
            prog="graph_hamiltonian",
            description="Sweep bare alpha at fixed N and beta in thesis Eq. 3.3.",
            epilog="Replay a recorded sweep with: python -m graph_hamiltonian analyze SWEEP_DIRECTORY",
        )
        parser.add_argument("--n", type=int, required=True, help="Number of labeled vertices")
        parser.add_argument("--beta", type=float, required=True, help="Nonnegative inverse temperature")
        parser.add_argument("--alphas", nargs="+", metavar="ALPHA",
                            help="Positive couplings as literals or inclusive linear ranges "
                                 "START..STOP:STEP, space- or comma-separated; "
                                 "default 0.1 to 4 around the alpha=1 crossover")
        parser.add_argument("--burn-in", type=int, default=2000, help="Discarded attempts per point (default 2000)")
        parser.add_argument("--samples", type=int, default=5000, help="Retained attempts per point (default 5000)")
        parser.add_argument("--seed", type=int, default=42, help="Master seed (default 42)")
        parser.add_argument("--out", type=Path, default=Path("runs"), help="Parent directory of new sweeps (default runs)")
        options = parser.parse_args(args)
    try:
        if replay:
            result = analyze_run(options.sweep_directory)
        else:
            alphas = DEFAULT_ALPHAS
            if options.alphas is not None:
                alphas = resolve_alphas(options.alphas)
            plan = SweepPlan(options.n, options.beta, alphas,
                             options.burn_in, options.samples, options.seed)
            result = simulate_and_analyze(plan, options.out)
    except (ValueError, OSError, SweepFailed) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(result.resolve())
    return 0
