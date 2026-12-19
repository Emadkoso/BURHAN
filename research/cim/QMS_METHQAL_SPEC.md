# QMS-METHQAL — Frozen Mathematical Specification (Experimental)

**Status:** experimental research specification; not a validated scientific law, industrial alarm, or release-approved model.  
**Repository:** BURHAN  
**Version:** 0.1 (equation transcription from the supplied HAIEnd implementation)  
**Date:** 2026-12-19

## 1. Scope and epistemic status

QMS-METHQAL is an experimental extension of the frozen Cascading Imbalance Model (CIM) recurrence. It retains the local-deviation and network-propagation state and adds an exponentially weighted memory of the propagated state, called *Mithqal*.

The names Qadr, Mizan/Qist, and Mithqal are conceptual labels inspired by Qur'anic themes. The equations below are mathematical hypotheses and engineering definitions; they are not presented as equations stated by the Qur'an or as uniquely derived from scripture.

This specification transcribes the implementation supplied for the HAIEnd 23.05 experiment. It does not independently verify the reported SKAB v2 metrics. Those results remain owner-reported until the source code, locked split, raw per-episode predictions, and bootstrap procedure are independently reproduced.

## 2. Variables and dimensions

Let a system have (d) measured components and discrete time (t=0,1,\ldots,T-1).

- (x(t)\in\mathbb{R}^d): observed component values.
- (r\in\mathbb{R}^d): reference vector. In the supplied HAIEnd script, it is the training mean.
- (s\in\mathbb{R}^d): scale vector. In the supplied script, it is the training standard deviation.
- (b(t)\in\mathbb{R}^d): standardized local deviation.
- (W\in\mathbb{R}_{\geq0}^{d\times d}): directed influence/association matrix, with (W_{ij}) representing influence from component (j) to component (i).
- \(\widetilde W\): row-normalized influence matrix.
- (p(t)\in\mathbb{R}^d): signed propagated imbalance state.
- (m(t)\in\mathbb{R}^d): Mithqal memory state.
- (q(t)\in\mathbb{R}^d): optional external disturbance input. The supplied HAIEnd implementation sets (q(t)=0).
- (I\): (d\times d) identity matrix.

## 3. Qadr — local deviation

For each component (i):

\[
b_i(t)=\frac{x_i(t)-r_i}{s_i+\varepsilon},
\qquad \varepsilon=10^{-8}.
\]

In vector form:

\[
b(t)=(x(t)-r)\oslash(s+\varepsilon),
\]

where \(\oslash\) denotes componentwise division.

The supplied HAIEnd script estimates (r) and (s) from the concatenated normal training files only. It applies those fixed values to calibration and test data.

## 4. Mizan/Qist — balanced network propagation

### 4.1 Row normalization

\[
\widetilde W_{ij}
=
\frac{W_{ij}}{\max\left(1,\sum_{k=1}^{d}W_{ik}\right)}.
\]

This is the normalization implemented in the supplied script. The interpretation of each row is the incoming influence assigned to a receiving component.

### 4.2 Propagation operator

\[
A=\alpha I+\beta\widetilde W.
\]

### 4.3 Soft-threshold nonlinearity

For scalar (u):

\[
\phi(u)=\operatorname{sign}(u)\max(0,|u|-\tau).
\]

The function is applied componentwise to vectors.

### 4.4 Synchronous state update

\[
u(t)=A p(t-1)+\gamma b(t)+q(t),
\]

\[
\boxed{
p(t)=\phi\!\left(Ap(t-1)+\gamma b(t)+q(t)\right).
}
\]

Equivalently, with zero-based indexing and the first input row (b(0)), initialize (p(-1)=0) and calculate (p(0)=\phi(Ap(-1)+\gamma b(0)+q(0))).

The supplied HAIEnd implementation uses (q(t)=0), (\alpha=0.70), (\beta=0.25), (\gamma=0.50), and tests (\tau=0) or (\tau=1).

## 5. Mithqal — exponentially weighted effect memory

The new memory state is:

\[
\boxed{
m(t)=\eta m(t-1)+(1-\eta)p(t),
\qquad m(-1)=0.
}
\]

This is an exponentially weighted moving average (EWMA) of the propagated state, not an unbounded cumulative sum. For (0\leq\eta<1), it retains a decaying weighted history of prior (p) values.

The supplied implementation updates (p(t)) first, then updates (m(t)) using that newly computed (p(t)). It initializes both states to zero at the start of each run. Reproductions must preserve this order and reset policy.

Interpretation must remain conditional: averaging may attenuate zero-mean fluctuations under suitable noise assumptions, while persistent signed deviations may remain represented. Cancellation and improved detection are not guaranteed for arbitrary noise, correlated disturbances, drift, or parameter choices.

## 6. Readout scores

The implementation exposes three scores.

### 6.1 CIM propagation-state magnitude

\[
\boxed{S_p(t)=\|p(t)\|_2.}
\]

### 6.2 Propagation plus Mithqal memory magnitude

\[
\boxed{
S_{PM}(t)=\|p(t)\|_2+\lambda\|m(t)\|_2.
}
\]

The supplied HAIEnd script uses \(\lambda=1\) for this score.

### 6.3 Componentwise maximum hybrid score

\[
\boxed{
S_{\max}(t)=
\max_{1\leq i\leq d}
\left(
|b_i(t)|+\lambda|p_i(t)|+\kappa|m_i(t)|
\right).
}
\]

The supplied script uses \(\lambda=2\) and \(\kappa=1\), so:

\[
\boxed{
S_{\max}(t)=
\max_i\left(
|b_i(t)|+2|p_i(t)|+|m_i(t)|
\right).
}
\]

A score is a ranking/alert statistic, not automatically a calibrated probability, diagnosis, or causal attribution. An alarm threshold must be calibrated using a declared training/calibration protocol that does not inspect test labels.

## 7. Parameter sets present in the supplied HAIEnd script

| Parameter | Tested values |
|---|---:|
| \(\alpha\) | 0.70 |
| \(\beta\) | 0.25 |
| \(\gamma\) | 0.50 |
| \(\tau\) | 0.0 and 1.0 |
| \(\eta\) | 0.95 and 0.97 |
| \(\lambda\), for \(S_{PM}\) | 1.0 |
| \(\lambda\), for \(S_{\max}\) | 2.0 |
| \(\kappa\), for \(S_{\max}\) | 1.0 |
| \(\varepsilon\) | \(10^{-8}\) |

These are experiment configurations, not universally optimal constants. The SKAB report supplied separately contains additional reported configurations and metric inconsistencies; do not silently combine those values with the HAIEnd script.

## 8. Stability and mathematical cautions

For the linear propagation operator, a common fixed-system stability condition is:

\[
\rho(A)<1,
\]

where \(\rho(A)\) is the spectral radius. This condition concerns the linear operator; it is not by itself a blanket guarantee for arbitrary time-varying inputs, changing graphs, nonlinear feedback, or an incorrectly normalized matrix. If a contraction guarantee is needed, verify a suitable induced-norm bound such as \(\|A\|_2<1\), together with the relevant Lipschitz assumptions on \(\phi\).

The memory recursion is stable as a standalone EWMA for \(0\leq\eta<1\), but its output still depends on the behavior of (p(t)).

The supplied HAIEnd code does not calculate or report \(\rho(A)\), a contraction bound, confidence intervals, or counterfactual root-cause attribution. Those must not be implied by the script.

## 9. What this specification does not include

The supplied code does not implement:
- a counterfactual root-cause score \(I_j(H)\);
- a causal graph learner or proof that graph edges are physical causes;
- an adaptive reference update;
- a probabilistic calibration layer;
- a universal alarm threshold;
- a guarantee that random noise cancels or that persistent faults are always detected.

If a counterfactual impact score is added later, it must be specified and tested as a separate extension, not represented as part of the current HAIEnd implementation.

## 10. Reported evidence and verification status

The SKAB v2 metrics in the originating user report are not independently reproduced by this document. The report contains incomplete formula/table rendering and inconsistent values (including different stated PR-AUC and valve2 results). Therefore:
- preserve the reported numbers as claims pending artifact-level audit;
- do not label the result statistically conclusive based only on displayed (p=0.0000);
- report a displayed zero as below the reporting precision, not literally zero;
- verify the bootstrap resampling unit, paired comparison, threshold-selection protocol, test-lock evidence, and multiplicity handling;
- distinguish ranking metrics (PR-AUC/ROC-AUC) from one-threshold operating metrics (F1/FAR);
- do not claim parity with a trained MLP from F1 alone without matched protocol and uncertainty analysis.

The HAIEnd script is a proposed experiment harness supplied by the user. Its output has not been run or verified by this specification. HAIEnd is a separate external benchmark, and success there would still not establish real-plant deployment readiness or causality.

## 11. Conceptual framing

- **Qadr:** define and scale local deviations.
- **Mizan/Qist:** represent directed interactions with explicit normalization and a bounded propagation operator.
- **Mithqal:** retain a decaying memory of propagated effects through an EWMA.

These labels are interpretive inspiration. Scientific validity depends on reproducible definitions, leakage-safe evaluation, independent replication, and performance against fair baselines—not on the religious source of the conceptual analogy.
