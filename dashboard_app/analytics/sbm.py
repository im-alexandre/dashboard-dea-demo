"""Pure implementation of the non-oriented SBM model with variable returns to scale."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import linprog

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class SbmSolution:
    """Score in [0, 1] and slacks in the same units as the submitted arrays."""

    score: float
    input_slacks: FloatArray
    output_slacks: FloatArray


class SbmVrs:
    """Solve one linear program per decision-making unit (DMU).

    The transformed variables are t, t·λ, t·s⁻ and t·s⁺. VRS requires
    sum(t·λ) = t. Dividing the optimized slacks by t restores their units.
    See the README for the fractional objective and its linearization.
    """

    def __init__(self, inputs: FloatArray, outputs: FloatArray) -> None:
        self.inputs = np.array(inputs, dtype=float, copy=True)
        self.outputs = np.array(outputs, dtype=float, copy=True)
        if self.inputs.ndim != 2 or self.outputs.ndim != 2:
            raise ValueError("Inputs and outputs must be two-dimensional.")
        n, m = self.inputs.shape
        n_outputs, s = self.outputs.shape
        if n < 2 or n != n_outputs or not m or not s:
            raise ValueError("Provide at least two DMUs with matching inputs and outputs.")
        if any(not np.isfinite(a).all() or np.any(a <= 0) for a in (self.inputs, self.outputs)):
            raise ValueError("SBM requires finite, strictly positive inputs and outputs.")

        self._weights = slice(1, 1 + n)
        self._input_slacks = slice(1 + n, 1 + n + m)
        self._output_slacks = slice(1 + n + m, 1 + n + m + s)
        self._inputs = slice(0, m)
        self._outputs = slice(m, m + s)
        self._normalization_row = m + s

        # These blocks are independent of the DMU being evaluated.
        self._template = np.zeros((m + s + 2, 1 + n + m + s))
        self._template[self._inputs, self._weights] = self.inputs.T
        self._template[self._inputs, self._input_slacks] = np.eye(m)
        self._template[self._outputs, self._weights] = self.outputs.T
        self._template[self._outputs, self._output_slacks] = -np.eye(s)
        self._template[self._normalization_row, 0] = 1.0
        self._template[-1, 0] = -1.0
        self._template[-1, self._weights] = 1.0
        self._rhs = np.zeros(m + s + 2)
        self._rhs[self._normalization_row] = 1.0

    def solve(self, index: int) -> SbmSolution | None:
        """Return None when HiGHS does not find a usable optimum."""
        x0, y0 = self.inputs[index], self.outputs[index]
        equalities = self._template.copy()
        equalities[self._inputs, 0] = -x0
        equalities[self._outputs, 0] = -y0
        equalities[self._normalization_row, self._output_slacks] = 1 / y0 / y0.size

        objective = np.zeros(equalities.shape[1])
        objective[0] = 1.0
        objective[self._input_slacks] = -1 / x0 / x0.size
        result = linprog(
            objective, A_eq=equalities, b_eq=self._rhs, bounds=(0, None), method="highs"
        )
        if not result.success or result.x is None or not np.isfinite(result.x).all():
            return None

        t = result.x[0]
        if t <= 0 or not np.isfinite(result.fun) or not -1e-7 <= result.fun <= 1 + 1e-7:
            return None
        return SbmSolution(
            score=float(np.clip(result.fun, 0, 1)),
            input_slacks=np.maximum(result.x[self._input_slacks], 0) / t,
            output_slacks=np.maximum(result.x[self._output_slacks], 0) / t,
        )
