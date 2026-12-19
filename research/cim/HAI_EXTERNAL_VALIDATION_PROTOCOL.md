# CIM external validation protocol — HAIEnd 23.05

Status: **pre-registered protocol draft; dataset run not yet performed**  
Protocol ID: `CIM-HAIEND-23.05-v1`  
Target branch: `research/cim-hai-external-validation`

## 1. Research question and scope

Does the frozen CIM propagation state provide a more useful *unsupervised anomaly score* than the same system's local standardized deviations on an independent industrial control-system dataset?

This experiment tests transfer to one HIL-based industrial control-system subsystem. HAIEnd 23.05 records internal boiler-DCS control-logic tags and provides NetworkX graph data. It is **not** a general rotating-equipment failure dataset, and an anomaly label in this dataset is not automatically a physical failure label. Results will not establish causal discovery, universal superiority, or operational safety.

Primary source: https://github.com/icsdataset/hai  
Selected release: **HAIEnd 23.05** (not HAI 23.05). The upstream README describes HAIEnd as internal boiler-DCS logic-tag data and says NetworkX graph data is provided. It lists four normal training files (`end-train1` through `end-train4`) and two attack test files (`end-test1`, `end-test2`), with 52 attack scenarios across the two test files. The release is sampled at 225 data points per second as described by the upstream dataset table.

## 2. Frozen model

The CIM recurrence remains unchanged:

```text
p[t+1] = phi((alpha I + beta W_tilde) p[t] + gamma b[t] + q[t])
```

- No equation, parameter, threshold function, or state-reset rule may be tuned against either test file.
- The prior SKAB physical-graph candidate reported by the experiment owner was `alpha=0.70`, `beta=0.25`, `gamma=0.50`, `tau=0`, with `q[t]=0`. These values are **not yet independently verified against the archived SKAB configuration**. Before any HAI test labels are opened, the exact source config and its SHA-256 must be recorded in the run manifest. If the archived config cannot be verified, the experiment is blocked rather than silently choosing new values.
- The original CIM implementation and normalization routine must be reused. No HAI-specific parameter fitting is permitted.
- State starts from zero at the start of each independent file/episode. State must never carry across files.
- Local reference means/scales are estimated from the fit-normal files only. Zero-variance and missing-value handling must be declared in the manifest and applied identically to all comparators.
- `q[t]=0` unless an independently measured external-disturbance channel is explicitly identified before labels are inspected. No attack label or future information may enter `b[t]`, `q[t]`, or `p[t]`.

## 3. Graph and feature admissibility gate

The HAIEnd NetworkX graph is the only admissible source for the initial topology. Before running the detector:

1. Record the exact upstream HAI repository commit and graph-file hashes.
2. Inspect the graph schema and establish a documented, one-to-one mapping from graph nodes to measured HAIEnd tags.
3. Preserve edge direction and documented weights/signs. Apply the repository's existing CIM normalization routine without changing it.
4. Record node order, edge list, graph hash, mapping table, and `rho(alpha I + beta W_tilde)` plus the induced infinity norm.
5. Verify that the resulting topology actually represents the measured boiler-DCS channels used in the experiment.

**Hard stop:** if the supplied graph does not map to the selected measured tags, if direction/weight semantics are undocumented, or if a defensible mapping requires looking at test labels, do not invent a graph. Mark HAIEnd topology transfer as *not evaluable with this release* and report why. A hand-drawn topology based only on desired results is prohibited.

## 4. Data split — official files, no test tuning

| Role | Files | Permitted use |
|---|---|---|
| Fit | `end-train1`, `end-train2`, `end-train3` | Fit normal references and unsupervised comparators |
| Threshold calibration | `end-train4` | Set alarm thresholds to the same predeclared normal false-alarm budget |
| Locked external test | `end-test1`, `end-test2` | Final evaluation only; no fitting, feature selection, graph editing, or threshold changes |

All files are continuous time series according to the upstream README. Preserve file boundaries and timestamps. Do not randomly split rows. Do not concatenate files in a way that creates artificial transitions. Do not inspect test labels until the graph, feature mapping, code version, parameters, calibration rule, and metrics are frozen and hashed.

## 5. Comparators and scoring

This is a normal-only training design. Do not train a supervised classifier on attack labels from the locked test files.

Primary comparison:
- **Raw-local score:** `||b[t]||_2`.
- **CIM-propagated score:** `||p[t]||_2`.

Secondary comparators, if implemented with the same fit/calibration split:
- Per-channel robust deviation score using training-normal medians and MAD.
- One-class Isolation Forest fitted only on `end-train1..3`, with a fixed published random seed.

Every comparator uses the same channels, timestamps, missing-data policy, and threshold-calibration file. Thresholds are set on `end-train4` to the same predeclared false-alarm budget (target: at most **one alarm episode per 24 normal hours**). Alarm grouping/debounce rules must be fixed before test labels are opened and applied identically to every method.

## 6. Outcomes

Report all of the following; do not select only the favorable metric:

- Event-aware precision/recall and F1, including eTaPR where the official implementation can be used reproducibly.
- Pointwise average precision (AP), with the warning that row-level AP is not independent-sample inference.
- Event recall and missed-event count.
- False alarm episodes per 24 hours of normal test time.
- Detection delay from each labelled event onset; never count a pre-onset false alarm as an early detection.
- Per-file and per-event results, plus pooled results.

Primary effect estimate: paired difference in event-aware F1 between CIM and raw-local scoring at the common calibrated false-alarm budget. Secondary: paired difference in event recall and AP. Use an event/episode-level paired bootstrap (5,000 resamples) and report 95% confidence intervals. The independent unit is the labelled event episode or normal interval—not individual rows. State the number of independent events and intervals; bootstrap draws do not increase that number.

## 7. Acceptance and falsification rules

- A successful run means the dataset was ingested correctly, the graph/mapping gate passed, and all predeclared metrics were produced. It does **not** mean CIM won.
- Evidence favoring CIM requires a positive paired primary-effect estimate with a 95% interval excluding zero, without a material deterioration in false alarms or missed events.
- If the interval includes zero, conclude **no demonstrated advantage** on this external dataset.
- If CIM is worse, report the negative result. Do not modify the equation or parameters and rerun against the same locked test.
- Any post-test change to graph, parameters, normalization, features, threshold policy, or model selection requires a new protocol version and a new untouched test set.

## 8. Reproducibility and provenance

Before the run, save:
- Upstream HAI commit SHA, release name, dataset file hashes, and license attribution.
- Exact graph file hashes, node/edge mapping, and graph normalization report.
- Exact archived SKAB parameter-config hash.
- Code commit SHA, Python/dependency versions, random seeds, and command line.
- A manifest recording every exclusion, missing-value rule, and timestamp alignment decision.

Do not commit the raw dataset to BURHAN. Keep raw data in the runner's temporary workspace or a separately permissioned data location. Publish only compact derived metrics, hashes, and figures allowed by the upstream license.

## 9. Dataset provenance and license

The upstream README describes HAIEnd 23.05 as internal boiler-DCS logic-tag data and points to the accompanying graph data. Its main README license section states **CC BY-SA 4.0**; the dataset metadata section elsewhere states CC BY 4.0. To avoid relying on the less restrictive statement, treat redistributed derived material as requiring CC BY-SA 4.0 attribution unless the maintainers clarify otherwise. Do not redistribute raw data in this repository.

## 10. Current blockers — do not claim a result

This protocol is not an executed benchmark. The following gates remain open:
1. Download/obtain the HAIEnd 23.05 files and record exact hashes.
2. Inspect the actual graph and CSV headers; prove tag-to-node mapping.
3. verify the archived SKAB configuration and freeze its hash.
4. Implement and unit-test the HAIEnd loader, event parser, graph mapper, and event-level metrics.
5. Run the locked evaluation and publish the raw machine-readable report.

Until those gates are complete, the scientifically correct status is **external validation prepared; empirical result pending**.
