"""Command-line interface for running and replaying a sweep."""
import argparse
from pathlib import Path
import sys

from .composition import analyze_run, simulate_and_analyze
from .experimentation import Evaluator, SweepFailed, SweepPlan


DEFAULT_ALPHAS = (0.1, 0.2, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0, 4.0)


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
                            help="Positive couplings, space- or comma-separated; default 0.1 to 4 around the alpha=1 crossover")
        parser.add_argument("--burn-in", type=int, default=2000, help="Discarded attempts per point (default 2000)")
        parser.add_argument("--samples", type=int, default=5000, help="Retained attempts per point (default 5000)")
        parser.add_argument("--evaluator", choices=[e.name.lower() for e in Evaluator],
                            default="full", help="Edge-flip evaluator (default full)")
        parser.add_argument("--seed", type=int, default=42, help="Master seed (default 42)")
        parser.add_argument("--out", type=Path, default=Path("runs"), help="Parent directory of new sweeps (default runs)")
        options = parser.parse_args(args)
    try:
        if replay:
            result = analyze_run(options.sweep_directory)
        else:
            alphas = DEFAULT_ALPHAS
            if options.alphas is not None:
                alphas = tuple(float(a) for group in options.alphas for a in group.split(","))
            plan = SweepPlan(options.n, options.beta, alphas,
                             options.burn_in, options.samples, options.seed,
                             Evaluator[options.evaluator.upper()])
            result = simulate_and_analyze(plan, options.out)
    except (ValueError, OSError, SweepFailed) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(result.resolve())
    return 0
