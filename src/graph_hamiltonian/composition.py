"""Connect the local graph model, sampler, filesystem and analysis use cases."""
from pathlib import Path

from .experimentation import Evaluator, RunPlan, SweepPlan, execute_sweep


def analyze_run(run_dir: Path) -> Path:
    from .analysis import analyze_sweep
    from .analysis.adapters import FileRecordedRuns, render_degrees, write_summary

    curve = analyze_sweep(FileRecordedRuns(run_dir))
    write_summary(curve, run_dir / "summary.csv")
    return render_degrees(curve, run_dir / "degrees.png")


def simulate_and_analyze(plan: SweepPlan, parent: Path) -> Path:
    from .adapters.metropolis import MetropolisMethod
    from .adapters.storage import DirectoryStore
    from .numerical_inference.adapters import GraphFlipProblem, StagedGraphFlipProblem
    from .physical_modeling import GraphEvaluator, ThesisModel
    from .physical_modeling.adapters import NetworkXDistances

    def problem_at(point: RunPlan) -> GraphFlipProblem | StagedGraphFlipProblem:
        model = ThesisModel(point.n, point.alpha, point.beta)
        if point.evaluator is Evaluator.INCREMENTAL:
            from .physical_modeling.incremental import IncrementalGraphEvaluator

            return StagedGraphFlipProblem(IncrementalGraphEvaluator(model))
        return GraphFlipProblem(GraphEvaluator(model, NetworkXDistances()))

    store = DirectoryStore(parent)
    sweep_id = execute_sweep(plan, MetropolisMethod(problem_at), store)
    return analyze_run(store.directory(sweep_id))
