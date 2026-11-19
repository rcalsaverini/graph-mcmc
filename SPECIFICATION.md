# Graph Hamiltonian v0 · Technical specification

## 1. Scientific question and acceptance condition

At fixed graph size $N$ and fixed inverse temperature `beta` in thesis Eq. 3.4 (the normalized form, in units of one energy per edge), how do the equilibrium expectations of normalized maximum degree and normalized average degree vary with the **bare coupling** `alpha`? A sweep runs one fresh chain per coupling. Its deliverables are paired measurements after each production attempt, provenance sufficient to identify their meaning, and one figure with both estimated means. A second Python process must be able to rebuild the figure from the recorded sweep alone.

The unit of work visible to a scientist is a sweep. The unit that becomes durable on completion is a run at one parameter point. The unit counted by the sampler is one attempted edge flip. Confusing these units changes what gets averaged and what can be recovered after an interruption.

### Command-line contract

```bash
python -m graph_hamiltonian --n 16 --beta 7
python -m graph_hamiltonian --n 16 --beta 7 --alphas 0.5 2 8 --burn-in 2000 --samples 5000 --seed 42 --out runs
python -m graph_hamiltonian analyze "runs/YOUR_SWEEP_ID"
```

Install the distribution on Python 3.10 or later with `python -m pip install ./graph-hamiltonian-v0.zip`. The declared runtime dependencies are NetworkX 3.2 through 3.x and Matplotlib 3.7 through 3.x. The installed `graph-hamiltonian` console command and `python -m graph_hamiltonian` call the same entry point.

The first two commands execute a sweep and plot it. `analyze` takes an existing sweep directory. A successful command prints the path to `degrees.png`.

| Input | Meaning |
|---|---|
| `--n` | Required integer number of vertices, at least 2. |
| `--beta` | Required finite, nonnegative inverse temperature in the units of Eq. 3.4, where one edge costs one unit of energy. Zero selects the uniform ensemble. |
| `--alphas` | Distinct finite positive bare couplings. Space- and comma-separated values are accepted. The order identifies the planned point indices. |
| `--evaluator` | `full` (default) recomputes shortest paths. `incremental` maintains a per-run distance matrix. Both supply exact changes for the same model and Metropolis kernel. |
| `--burn-in` | Number of discarded attempts per point. Default 2,000. Zero starts production on the first attempted flip. |
| `--samples` | Positive number of production attempts per point. Default 5,000. Cadence is one paired observation per attempt. |
| `--seed` | Nonnegative integer master seed from which the experiment derives point seeds. Default 42. |
| `--out` | Parent directory for new sweep directories. Default `runs`. The sweep directory itself is the input to replay. |

The default alpha values are `0.1, 0.2, 0.4, 0.6, 0.8, 1, 1.25, 1.5, 2, 4`, which bracket the crossover at `alpha = 1`. The exact grid, seed default, and filesystem layout are implementation choices for this release. The scope follows the final v0 request in the shared conversation. The physical convention follows thesis Eq. 3.4 in units of one edge, which is the normalization the historical executable used and the one under which the published figures were produced. The 2011 executable itself remains outside the evidence for v0: only its energy normalization and the temperature scale of its published figures are adopted here. [Arch conversation](https://chatgpt.com/share/6afcfeae-361c-83e9-ba12-f9a3391c7882)

## 2. Physical contract

Let $V=\{0,\ldots,N-1\}$, $B=N(N-1)/2$, and $m=\lvert E\rvert$. A configuration is one simple, undirected, connected graph on exactly those **labeled** vertices. The reference measure assigns each admissible labeled graph unit multiplicity. Distinct labelings that give different edge sets are distinct configurations. For example, there are three labeled paths on three vertices.

For distinct vertices $i,j$, let $d_G(i,j)$ be their shortest-path length in edges and $S(G)=\sum_{i<j}d_G(i,j)=B\bar\ell(G)$ their pair-distance sum. The physical model publishes

$$
\bar\ell(G)=\frac{1}{B}S(G),\qquad
H_\alpha(G)=m+\alpha\,S(G),\qquad
\pi(G)=\frac{\exp[-\beta H_\alpha(G)]}{Z(N,\alpha,\beta)} .
$$

This is thesis Eq. 3.4 in units of one edge: with $\phi_e=m/B$ it reads $H_\alpha=B(\phi_e+\alpha\bar\ell)$, so an edge costs one unit of energy and `beta` is measured per edge, which is the scale of the published figures. It is deliberately not Eq. 3.3 as printed. That form reads $m/\alpha+\bar\ell=H_\alpha/\alpha$: it differs by the factor $\alpha$, so at fixed `beta` it holds temperature against a scale that itself moves with the sweep. The two forms are different ensembles. The crossover is visible in the two competing graphs. A star has $m=N-1$ and $S=(N-1)^2$; the complete graph has $m=B$ and $S=B$. Their energies agree when $N-1+\alpha(N-1)^2=B+\alpha B$, which is $\alpha=1$ for every $N\ge 3$.

A disconnected candidate falls outside the state space and is rejected immediately. Proposals require only a log-weight difference. The partition function cancels.

| Observable on one graph | Definition | Check at the endpoints |
|---|---|---|
| Normalized maximum degree $d_{\max}$ | $\max_i \deg_G(i)/(N-1)$ | 1 for a complete graph and for a star. |
| Normalized average degree $d_{\mathrm{avg}}$ | $2m/[N(N-1)]=m/B$ | 1 for a complete graph, $2/N$ for any tree. |

The two observables are evaluated on the same state. For a connected graph they satisfy $0< d_{\mathrm{avg}}\leq d_{\max}\leq1$. At $N=2$ the sole admissible graph has both values equal to 1. Its only edge is a bridge, every attempt is rejected, and production still yields the requested number of rows.

## 3. Strategic design and glossary

| Context | Authority and terms | Published meaning |
|---|---|---|
| **Physical Modeling** | A *parameter point* fixes $N,\alpha,\beta$ under the named energy convention. A *configuration* is an admissible labeled edge set. An *observable* is a function of one configuration. | Admissibility, physical changes in log weight and normalized degree measurements. |
| **Numerical Inference** | A *proposal* is one uniformly selected unordered pair to toggle. An *attempt* includes the decision and its resulting state. A *sample* carries the attempt index and the two post-decision observables. | Ordered equal-weight observations, including multiplicity after rejections. |
| **Experimentation** | A *sweep plan* is an immutable protocol. A *sweep execution* identifies one performance of that protocol. A *run* belongs to one execution and one point index. *Retention* specifies which numerical output becomes evidence. | Fixed controls, ordered points, identity, numerical settings, completion, and retained records by run. |
| **Analysis** | A *target* names a population expectation. An *estimator* is a rule for turning retained evidence into an estimate. Each *series* identifies its abscissae, ordinate definition, and source data. | Estimates of the two expectations, identified by physical point, and their figure. |

The graph ensemble, inference rule and analysis of degree observables carry the scientific behavior. Experimentation supports repeatable execution. Filesystem operations, graph traversal and graphics are technical services. There is one Python distribution with local calls between contexts.

**Context map.** Physical Modeling supplies evaluations to Numerical Inference. A consumer-owned adapter translates a Metropolis flip into a physical candidate and its log-weight change. Experimentation conforms to the published parameter convention and calls its own inference port. A second adapter translates one planned run into an inference invocation and the resulting samples back into paired records. Experimentation publishes recorded runs. Analysis reads that published representation through its own boundary, independently of the sampler. A future request for triangle counts would require additional retained evidence such as graph configurations. The two degree series alone cannot reconstruct those configurations.

The arrows below follow the runtime call path. Each adapter implements the contract owned by its caller.

```mermaid
flowchart LR
  CLI[CLI] --> E[Experimentation]
  E -->|One planned run| N[Numerical Inference]
  N -->|Flip evaluation| P[Physical Modeling]
  P -->|Distance facts| NX[NetworkX]
  E -->|Publish terminal outcomes| F[(Recorded sweep)]
  CLI --> A[Analysis]
  A -->|Read evidence| F
  A --> R[Summary and PNG]
```

## 4. Metropolis transition and retention

1. Initialize the state to the complete graph $K_N$ for **each** alpha. Each point receives its own seeded random stream. A preceding point's terminal graph never initializes the next point.
2. Choose one of all $B$ unordered pairs with probability $1/B$. Toggle its edge. Drawing only deletable edges or retrying until a feasible candidate appears changes the transition kernel.
3. Obtain the candidate's distance facts by full graph traversal. A move to a disconnected graph is forbidden. For a feasible candidate $G'$, evaluate $\Delta\log w=-\beta[H_\alpha(G')-H_\alpha(G)]$.
4. Accept a feasible candidate with probability $\min(1,\exp(\Delta\log w))$. The comparison can be performed in log space. On acceptance the candidate becomes current. On rejection the current configuration is reused.
5. Advance the attempt index in both cases. Discard attempts $1,\ldots,b$. For attempts $b+1,\ldots,b+s$ emit one row with the attempt index, acceptance decision and both current observables. Here $b$ is burn-in and $s$ is the requested number of samples.

Uniform proposals are symmetric. For adjacent feasible states the unnormalized flux in each direction is $B^{-1}\min(w(G),w(G'))$, giving detailed balance. Self-transitions absorb infeasibility and Metropolis rejections. Counting only accepted moves would estimate an average over the jump chain. The probability of leaving a state depends on the graph, so that change would affect the estimand.

Each full unweighted all-pairs traversal takes at most $O(N(N+m))$ time using breadth-first search from each vertex. For $k$ points, $b$ burn-in attempts and $s$ production attempts, the method makes $k(b+s)$ proposals and retains $ks$ observations. These budgets specify work. They give no guarantee that a chain has equilibrated or that adjacent retained observations are independent.

## 5. Layers, modules and contracts

The package root is `src/graph_hamiltonian/`. A context's `domain.py` owns its values and pure rules. Its `application.py` coordinates those rules, declares the ports its use cases call, and uses types meaningful to the calling context. An adapter supplies a concrete capability through one of those ports. The command line and the composition root select the implementations. Each context's `__init__.py` exposes its public Python interface.

| Module | Responsibility | Principal types or operations |
|---|---|---|
| `physical_modeling/domain.py` | Define the parameter convention, graph measurements, energy and change in log weight from two evaluated configurations. | `ThesisModel`, `Configuration`, `log_weight_change` |
| `physical_modeling/application.py` | Canonicalize undirected vertex pairs and evaluate a complete graph, an edge set, or a candidate flip using distance facts. | `GraphEvaluator`, `DistanceFacts` |
| `physical_modeling/adapters.py` | Build a NetworkX graph including isolated labels, sum shortest-path lengths, detect unreachable vertices. | `NetworkXDistances` |
| `numerical_inference/domain.py` | Compare a supplied log-weight change to a supplied uniform draw and define the output of an attempted update. | `accepts`, `Proposal`, `Sample` |
| `numerical_inference/application.py` | Own the current state, advance the seeded generator, request proposals, apply the decision, emit production measurements. | `FlipProblem`, `sample_degrees` |
| `numerical_inference/adapters.py` | Translate the Metropolis problem vocabulary to Physical Modeling's public API. | `GraphFlipProblem` |
| `experimentation/domain.py` | Validate and freeze one sweep protocol, derive per-point plans, validate paired records. | `SweepPlan`, `RunPlan`, `DegreeMeasurement` |
| `experimentation/application.py` | Allocate one execution identity, run each planned point sequentially, enforce the retained window and publish its terminal outcome. | `execute_sweep`, `InferenceMethod`, `RunStore`, `SweepFailed` |
| `adapters/metropolis.py` | Bind each Experimentation run to its numerical problem and translate the sampler's output values into paired Experimentation records. | `MetropolisMethod` |
| `adapters/storage.py` | Persist the sweep and publish complete or failed point directories. | `DirectoryStore` |
| `analysis/domain.py` | Interpret the retained window, validate degree pairs, compute the arithmetic means and attach them to their alpha coordinates. | `RecordedSweep`, `RecordedPoint`, `PointEstimate`, `DegreeCurve`, `estimate_point`, `EvidenceError` |
| `analysis/application.py` | Obtain evidence through the caller's reading port and derive an entire degree curve. | `RecordedRuns`, `analyze_sweep` |
| `analysis/adapters.py` | Decode the saved sweep, serialize the numerical summary, and draw the PNG. | `FileRecordedRuns`, `write_summary`, `render_degrees` |
| `composition.py` | Choose and connect adapters, execute the sweep, then replay its saved evidence. Replay can also run as its own operation. | `simulate_and_analyze(plan, parent)`, `analyze_run(run_dir)` |
| `cli.py`, `__main__.py` | Parse inputs, build the requested plan, call the composition operation and render its path or error. | `main(argv)`, module entry point |

**Inward dependencies.** The domain receives numerical values, evaluated graph facts or ordered measurements. The application owns the lifetime of capabilities. The three external technical dependencies at these boundaries are graph traversal, local file I/O, and rendering. The inference domain can test a decision with a specific uniform variate. The analysis estimator can evaluate a sequence of three observations without opening a file. The architecture tests inspect imports to keep other contexts' internals and technical adapters out of the inner layers.

### Port contracts

| Caller-owned port | Provider contract | Boundary case |
|---|---|---|
| Physical Modeling's `DistanceFacts.distance_sum(n, edges)` | Return the integer sum of unweighted distances across **unordered** pairs, or `None` for a disconnected candidate. | A missing edge on a three-label path disconnects a vertex. The empty distance to oneself contributes zero. |
| Numerical Inference's `FlipProblem` | Supply `n`, `initial()`, `propose(state, pair)` and `degrees(state)`. A feasible proposal contains a new state and its change in log weight. | Proposing deletion of a bridge returns `None`; the caller keeps the original graph. |
| Experimentation's `InferenceMethod` | Accept one `RunPlan` and yield `DegreeMeasurement(attempt, d_max, d_avg, accepted)` in production order. | An invalid, repeated, skipped or extraneous attempt prevents successful completion of that run. |
| Experimentation's `RunStore` | `create_sweep(plan, runs)` returns an execution ID. `complete_point` consumes the full producer before publishing. `fail_point` records the reason at the same run identity. | One run may fail partway through its producer. Earlier published runs remain addressable. |
| Analysis's `RecordedRuns.read()` | Return an analysis-owned `RecordedSweep` with fixed controls and points mapped to paired measurements. Missing or unusable evidence causes a read or evidence error. | The estimator can read a fixture that implements the same interface as a saved sweep. |

The proposed general architecture supports several methods and output products. V0 has one compatible model, one method, and one retention protocol. Those choices are fixed at composition. V0 can therefore express `InferenceMethod` as one callable. Selecting a solver with a different output contract would require explicit compatibility checks during planning.

### Values and identities

A physical configuration carries a frozen set of undirected edges, an exact integer pair-distance sum and the two normalized degrees. Its vertex convention comes from the evaluator for the point. Inference holds this evaluated value as its current state. A proposed flip creates a new edge set and recomputes the facts. The previous state is still valid if the move is rejected. No candidate mutates an accepted graph.

The frozen sweep plan is a value. Distinct executions of the same plan receive distinct IDs. The pair `(sweep_id, index)` identifies the corresponding run. The point's bare alpha is a physical coordinate. The index identifies a position in the submitted plan and determines its directory name. Reordering inputs changes indices but preserves the deterministic seed for a given alpha.

Analysis holds an independent `DegreeMeasurement` with an attempt index and two normalized degrees. It averages the current graph after each attempt, including the repeated graph on a rejection. The file's acceptance flag describes what happened on that attempt. The flag never weights the mean. `DegreeCurve` carries the sweep ID, size, inverse temperature and point estimates in submitted order.

## 6. Execution and publication

1. Parse the request and construct a frozen `SweepPlan`. Normalize alpha values to floats and reject duplicates, nonfinite controls and out-of-range budgets before allocating a sweep.
2. Build all zero-based `RunPlan` values in the submitted order. Derive the point seed from the master seed and the exact binary64 representation of its alpha.
3. Create the sweep directory and publish the manifest. This records the intended points even if execution later stops.
4. For each plan, bind the thesis model to the full graph evaluator and Metropolis driver. Translate each emitted `Sample` into an Experimentation record. The run service verifies contiguous indices beginning at `burn_in + 1` and requires exactly `samples` rows.
5. Publish the completed point directory. If inference or publication raises an exception, attempt to record a failed terminal outcome and report the sweep ID and failed point. Further planned points remain unexecuted.
6. After all points complete, read them back through Analysis, estimate the curves, write the summary and render the PNG. The replay command enters at this step.

**Per-point random stream.** For a master seed `M` and a binary64 alpha `a`, hash the ASCII string `graph-hamiltonian-v1/{M}/{a.hex()}` with SHA-256. Interpret its first eight bytes as an unsigned big-endian integer. Supply that integer to Python's `random.Random`. The proposal list consists of pairs in lexicographic order. The driver uses `choice` for every attempt and `1 - random()` for the acceptance comparison on every feasible proposal. This gives a draw in $(0,1]$ and handles a zero return from `random()`. The code computes the log-weight change from differences in edge count and distance sum to avoid subtracting extensive total energies. Runtime and algorithm revisions matter for byte-for-byte reruns. Reanalysis uses the realized measurements directly.

### Version 1 disk contract

Each new sweep receives a UUID written as 32 hexadecimal digits. Each sweep directory is self-contained. The ordering and identities come from the manifest. A point directory name uses its zero-based index, padded to at least four digits.

```text
runs/
  <sweep-id>/
    manifest.json
    point-0000/
      outcome.json
      measurements.csv
    point-0001/
      outcome.json
      measurements.csv
    summary.csv
    degrees.png
```

| Artifact | Required interpretation |
|---|---|
| `manifest.json` | Versioned plan, sweep identity, fixed controls, protocol settings and ordered point entries. The core fields are `schema_version`, `sweep_id`, `n`, `beta`, `burn_in`, `samples`, `seed` and `points`. Each entry records `index`, `alpha` and its derived `seed`. |
| `point-XXXX/outcome.json` | A terminal status for one identified run. The shared fields are `sweep_id,index,alpha,seed,status`. A completed outcome adds `rows` and `stopping_reason=attempt_budget`. A failed outcome adds `reason`. |
| `point-XXXX/measurements.csv` | A completed run's paired production records with columns `attempt,d_max,d_avg,accepted`. The first field is a one-based absolute attempt number. The last field is 1 for acceptance and 0 for rejection. All rows have the same statistical weight. |
| `summary.csv` | Columns are `alpha,samples,mean_d_max,mean_d_avg`, with one data row per planned point in submitted order. Reanalysis rebuilds it from the paired measurements. |
| `degrees.png` | One figure containing the series of normalized maximum and normalized average degree estimates. The horizontal axis is bare alpha on a logarithmic scale. The vertical axis is normalized degree. |

The manifest pins the scientific interpretation and the run environment.

| Field | Value written by v0 |
|---|---|
| `model_revision` | `thesis-eq-3.4-v1` |
| `method_revision` | `single-edge-metropolis-v1` |
| `energy` | `edge_count_plus_alpha_distance_sum_v1`, meaning $H_\alpha=m+\alpha S$ |
| `observables` | Ordered IDs `normalized_max_degree_v1`, `normalized_average_degree_v1` |
| `evaluator`, `initial_state` | Selected evaluator revision and `complete_labeled_graph` |
| `step_unit`, `retention` | `attempted_edge_flip`, `paired_post_decision_degrees_every_production_attempt` |
| `rng` | `python.random.Random-MT19937` |
| `python_version`, `networkx_version` | Versions installed in the runtime that executed the sweep |

To publish a point, the store stages its files beside the final point directory, completes the stream and renames the finished directory into place. A later failure cannot expose a truncated CSV as a completed point. Republishing identical terminal content to the same identity succeeds. Conflicting content under that identity fails. An abrupt process termination can leave an unfinished run without a terminal outcome and a hidden staging directory. A deliberate new invocation creates a fresh execution. This mechanism provides atomic visibility within one filesystem. Host-level power-loss durability would additionally require filesystem-specific persistence guarantees.

## 7. Analysis and figure semantics

Let the recorded states after burn-in at one point be $G_{b+1},\ldots,G_{b+s}$. For each observable $d$ in the pair, v0 computes

$$
\widehat{\langle d\rangle}_{\alpha}
  = \frac{1}{s}\sum_{t=b+1}^{b+s} d(G_t).
$$

`estimate_point` enforces the declared count and exact contiguous index sequence. It checks that each pair has valid, ordered normalized values and computes its two sums with `math.fsum`. `analyze_sweep` applies that calculation independently at each alpha and preserves the order and provenance of the source sweep. The renderer connects points in ascending numeric alpha so an explicitly unordered sweep still reads left to right. The plotted lines connect estimated means. Uncertainty bands, graph snapshots, equilibrium diagnostics and interpolation between simulated couplings would each require an additional scientific or retention decision.

A second interpreter can invoke `analyze` with only the saved sweep as input. The computation starts from the manifest and terminal run records. An incomplete selection cannot yield a whole-sweep summary. A summary can be recreated after deletion of the figure, with no RNG draws or new graph traversals. Repeating a simulation at the same seeds tests the sampler and provenance. Replaying the retained data tests the evidence and estimator. These operations exercise different contracts.

### Failure behavior

| Condition | Result visible to the caller |
|---|---|
| CLI syntax error such as a missing required flag | Argument parser prints usage and exits with status 2. |
| Invalid sweep values | `SweepPlan` raises `ValueError` before allocating a sweep. CLI reports the error to stderr and exits with status 1. |
| Failure during execution of a point | `SweepFailed` identifies the sweep, point index, alpha and underlying reason. Failure to publish the failure record also appears in the diagnostic. |
| Missing or unreadable terminal outcome, stale identity, incompatible revision, truncated or malformed measurement window | The reader or estimator raises `EvidenceError`. No curve is returned for the incomplete selection. |
| Summary or figure write fails | The operation reports the filesystem failure. Each derived file is replaced separately after its own write succeeds. The completed evidence can be replayed again. |

## 8. Exact scientific oracle and acceptance tests

At $N=3$, $\alpha=2$ and $\beta=6\log 2$, the four connected labeled graphs are one triangle and three paths. Their pair-distance sums are $S=3$ for the triangle and $S=4$ for each path, so $H_\alpha=m+\alpha S$ is $3+6=9$ for the triangle and $2+8=10$ for each path. The energy gap is $1$. The triangle's Boltzmann mass relative to one path is $\exp[-6\log 2]=1/64$. Normalize the four masses to obtain triangle probability $64/67$ and probability $1/67$ for each individual path.

| From | To | Transition probability per attempt |
|---|---|---|
| Triangle | One specified path | $1/192$. Deleting the specific edge is proposed with probability $1/3$ and accepted with probability $1/64$. |
| One specified path | Triangle | $1/3$. Adding its missing edge is proposed with probability $1/3$ and always accepted. |
| One specified path | Same path | $2/3$. Two of the three proposals delete a bridge and are rejected. |
| Triangle | Triangle | $63/64$. Every proposed change raises energy and is rejected with probability $1-1/64$. |

The flux on each triangle–path link is $1/201$ in either direction. The exact expectation of normalized maximum degree is 1. The exact expectation of normalized average degree is $(64/67)\cdot1+(3/67)\cdot(2/3)=66/67$. At $N=3$ and $\alpha=1$ all four graphs have $H_\alpha=6$, so the stationary law is uniform for every `beta`; that tie is the same condition $N-1+\alpha(N-1)^2=B+\alpha B$ that puts the star–complete crossover at $\alpha=1$. These are deterministic checks on weights and transition probabilities. A finite random trajectory generally yields a different average.

Acceptance covers the following independent cases.

- **Graph facts and degree definitions.** Compare the distance adapter to independent traversal over all simple labeled edge sets on four vertices. Check the four-vertex star and path. Their densities coincide and their maximum degrees differ.
- **Transitions and retention.** Construct the complete finite transition matrix at the oracle point. Compare a seeded driver on the actual model to the same driver on a four-state table. At $N=2$, burn-in three and production five, the output contains attempts 4 through 8, with both degree columns equal to 1 in every row.
- **Experiment identity and reproducibility.** Two deliberate executions obtain distinct sweep IDs. For the same inputs and implementation, corresponding CSV measurements agree. The scientific interpretation and both the master and derived seeds remain readable on disk.
- **Publication and readback.** A method that fails after emitting part of a run cannot publish a successful partial CSV. A completed earlier point remains readable. Analysis rejects incomplete or incompatible evidence.
- **End-to-end replay.** The CLI produces a readable PNG and the two numerical means for the requested grid. Rebuild the figure in a fresh process with sampler imports blocked. Verify input validation and preserve planned order in the numeric results.
- **Architecture.** Check imports mechanically. Domain and application layers use inward dependencies, and cross-context calls go through the provider's public interface.

The baseline makes full distance recomputation observable and testable. A later incremental evaluator could reuse the same flip-problem contracts and the finite reference table. A later analysis that needs a statistic of saved graphs would need a snapshot retention policy and versioned graph representation before collecting its evidence.


From the unpacked ZIP, install the project and execute the tests with the same interpreter.

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

The five test modules exercise the ensemble and kernel, experiment lifecycle, analysis, dependency direction and command line. Increasing the MCMC budget is a protocol decision. It cannot replace deterministic checks on the model, transition rule and retained-data semantics.

### Incremental evaluation and early rejection

The optional incremental evaluator stages one proposed graph at a time. Physical Modeling caches exact unweighted pair distances. Adding an edge compares the old path and both orientations of the shortcut. Deleting an edge first checks connectivity, reuses that first distance row and updates only sources whose shortest routes lose their sole predecessor at the farther endpoint.

For a deletion, let P be the sum of distance increases found so far, counting each unordered pair once. Under the Eq. 3.4 energy used here, the total energy increase is at least −1 + αP. For β ≥ 0 the corresponding upper bound on the change in log weight is −β(−1 + αP). Numerical Inference draws its usual variate after feasibility has been established. It discards a candidate when the bound falls strictly below log(u), and otherwise continues to the exact proposal. A bridge deletion consumes no acceptance draw. Acceptance adopts the complete candidate cache, and a rejected attempt emits the previous state's measurements at the usual cadence. The manifest distinguishes this evaluator revision from the one that computes every candidate to completion.
