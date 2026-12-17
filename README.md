# Graph Hamiltonian

**Maturity: Research prototype.**

This project revisits a statistical-mechanics model of network organization: what structures emerge when the cost of adding edges competes with the cost of long communication paths? It provides reproducible finite-size Monte Carlo sweeps, not a proof of a thermodynamic phase transition.

Related work: [doctoral thesis](https://github.com/rcalsaverini/Thesis), [defense presentation](https://github.com/rcalsaverini/ThesisPresentation), and [AuthCPP](https://github.com/rcalsaverini/AuthCPP), the original simulation code.

Estimate the equilibrium means of normalized maximum and average degree by sweeping bare coupling α on connected, simple, labeled graphs. Fix N and the inverse temperature β of the thesis energy H = m + α·S, where m is the edge count and S the sum of all pair distances (thesis Eq. 3.4, in units of one edge). A star and the complete graph have equal energy at α = 1 for every N, so the sweep brackets a star-to-complete crossover there. Each point starts from a fresh complete graph and uses single-edge Metropolis. The implementation and its scientific contract are described in [the technical specification](SPECIFICATION.md).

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

A grid of couplings can be written as an inclusive linear range, `START..STOP:STEP`. Ranges and literals can be mixed; the resolved points keep the order written.

```bash
# fifteen points from 0.1 to 1.5 in steps of 0.1
uv run --locked graph-hamiltonian --n 16 --beta 7 --alphas 0.1..1.5:0.1
```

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

The repository includes a full sweep at N = 16 and β = 7 over the default grid under `example/`. Rebuild it with `uv run --locked graph-hamiltonian analyze example`. It shows the star phase below the crossover (α ≤ 0.4, `d_max` ≈ 1 and `d_avg` ≈ 0.125), the disordered region between α = 0.6 and α = 1, and the complete graph from about α = 1.5 (`d_max` = `d_avg` = 1). Each point is one 5,000-attempt production window, so the transition region carries visible scatter.

## License

The original simulation code and software documentation are licensed under the [Apache License 2.0](LICENSE). The bundled doctoral thesis PDF is excluded from this grant and retains its own rights and terms. Example simulation measurements are outputs of the experiment, not third-party input data; this software license does not purport to determine rights in the thesis or other research materials.
