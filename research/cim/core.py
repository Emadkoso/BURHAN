"""Experimental CIM reference dynamics; not a validated scientific law."""
from math import isfinite


def soft_threshold(x, threshold):
    if not isfinite(x) or not isfinite(threshold) or threshold < 0:
        raise ValueError("finite input and nonnegative threshold required")
    return max(0.0, x-threshold) if x >= 0 else min(0.0, x+threshold)


def step(p, w, b, q, *, alpha, beta, gamma, threshold):
    """Synchronous signed update. w[i][j] is influence j -> i."""
    n = len(p)
    if not n or len(w) != n or any(len(row) != n for row in w) or len(b) != n or len(q) != n:
        raise ValueError("incompatible dimensions")
    vals = list(p)+list(b)+list(q)+[v for row in w for v in row]+[alpha,beta,gamma,threshold]
    if not all(isfinite(v) for v in vals) or threshold < 0:
        raise ValueError("finite values and nonnegative threshold required")
    return [soft_threshold(alpha*p[i]+beta*sum(w[i][j]*p[j] for j in range(n))+gamma*b[i]+q[i], threshold) for i in range(n)]


def contraction_bound(w, alpha, beta):
    """Infinity norm of alpha I + beta W; <1 is sufficient, not necessary."""
    n = len(w)
    if not n or any(len(row) != n for row in w):
        raise ValueError("square nonempty matrix required")
    if not all(isfinite(v) for row in w for v in row) or not all(isfinite(v) for v in (alpha,beta)):
        raise ValueError("finite values required")
    return max(sum(abs(beta*w[i][j]+(alpha if i == j else 0)) for j in range(n)) for i in range(n))


class ResetMemory:
    """Observable-input accumulator; reset is supplied by caller, not inferred."""
    def __init__(self, decay):
        if not isfinite(decay) or not 0 <= decay < 1:
            raise ValueError("decay must be in [0,1)")
        self.decay = decay
        self.value = 0.0

    def update(self, observation, *, reset=False):
        if not isfinite(observation):
            raise ValueError("finite observation required")
        self.value = 0.0 if reset else self.decay*self.value+observation
        return self.value
