# Graph Hamiltonian

Estimate the equilibrium means of normalized maximum and average degree by sweeping bare coupling α on connected, simple, labeled graphs. Fix N and inverse temperature β in thesis Eq. 3.3, initialize a fresh complete graph at each α, and use single-edge Metropolis. The implementation and its scientific contract are described in [the technical specification](SPECIFICATION.md).

## Install and run

From the repository root, use uv to create the project environment and install the dependency versions in `uv.lock`. The project supports Python 3.10 or newer.

```bash
uv sync --locked
uv run --locked graph-hamiltonian --n 16 --beta 7
```

For a quick three-point sweep, run

```bash
uv run --locked graph-hamiltonian --n 8 --beta 7 --alphas 0.5 2 8 --burn-in 100 --samples 500 --seed 42 --out runs
```

The command prints the path to `degrees.png`. Its directory also contains `summary.csv` with the two sample means at each coupling, `manifest.json` with the model and protocol, and one directory per point with measurements and a terminal outcome. Each row records both normalized degrees after an attempted update. A rejection counts as another observation of the current graph. A completed run establishes that the requested budget was reached. Assess equilibration separately.

## Rebuild a figure

Replace SWEEP_DIRECTORY below with the directory containing the manifest. Replay reads the original paired measurements and writes a new summary and figure.

```bash
uv run --locked graph-hamiltonian analyze SWEEP_DIRECTORY
```

## Verify the source

Run the test suite from the repository root.

```bash
uv run --locked python -m unittest discover -s tests -v
```

## Included example

The repository includes a full sweep at N = 16 and β = 7 under `example/`. Rebuild it with `uv run --locked graph-hamiltonian analyze example`. At α = 0.5 all 5,000 retained moves were rejected. The degree estimates at that point therefore reflect one graph.
