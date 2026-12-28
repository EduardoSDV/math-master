"""The math behind the two pages, kept apart from Django so it is easy to test."""

import math

import numpy as np
import sympy as sp

from . import time_limit
from .parser import MathInputError, parse, parse_variable

MAX_GRAPHS = 8
MAX_POINTS = 2000
MAX_HEIGHT = 1e6
TIME_LIMIT = 10  # seconds that one problem may take before it is stopped


def compute(mode, text, variable='x', limit_point='0'):
    """Return (results, steps), both lists of strings. Stops after TIME_LIMIT seconds."""
    try:
        return time_limit.run(_compute, (mode, text, variable, limit_point), TIME_LIMIT)
    except time_limit.TimeLimitExceeded:
        raise MathInputError(
            f'This one is taking too long, so it was stopped after {TIME_LIMIT} seconds. '
            'Try a simpler problem.'
        ) from None


def _compute(mode, text, variable, limit_point):
    if mode not in OPERATIONS:
        raise MathInputError('Unknown operation.')
    var = parse_variable(variable)
    try:
        if mode == 'limit':
            return _limit(text, var, limit_point)
        return OPERATIONS[mode](text, var)
    except NotImplementedError:
        raise MathInputError("SymPy can't find an exact answer for this one.") from None


def _equation(text, var):
    if text.count('=') > 1:
        raise MathInputError('Use only one equals sign.')
    left, _, right = text.partition('=')
    difference = parse(left) - (parse(right) if '=' in text else 0)
    steps = [f'Move everything to one side: {sp.expand(difference)} = 0']
    if sp.simplify(difference) == 0:
        return [f'True for every {var}'], steps
    solutions = sp.solve(difference, var)
    if not solutions:
        return ['No solution found'], steps
    factored = sp.factor(difference)
    if factored != sp.expand(difference):
        steps.append(f'Factor: {factored} = 0')
    steps.append(f'Solve for {var}')
    return [f'{var} = {solution}' for solution in solutions], steps


def _derivative(text, var):
    raw = sp.diff(parse(text), var)
    return [str(sp.simplify(raw))], [f'Differentiate with respect to {var}: {raw}', 'Simplify']


def _integral(text, var):
    answer = sp.integrate(parse(text), var)
    if answer.has(sp.Integral):
        raise NotImplementedError
    return [f'{answer} + C'], [
        f'Integrate with respect to {var}: {answer} + C',
        f'Check by differentiating: {sp.simplify(sp.diff(answer, var))}',
    ]


def _simplify(text, var):
    expression = parse(text)
    return [str(sp.simplify(expression))], [
        f'Expanded: {sp.expand(expression)}',
        f'Factored: {sp.factor(expression)}',
    ]


def _limit(text, var, point):
    expression, target = parse(text), parse(point)
    if target.is_infinite:
        return [str(sp.limit(expression, var, target))], [f'Let {var} approach {target}']
    left, right = (sp.limit(expression, var, target, side) for side in '-+')
    steps = [f'From the left: {left}', f'From the right: {right}']
    return [str(left) if left == right else "The limit doesn't exist, because the two sides differ"], steps


OPERATIONS = {
    'equation': _equation, 'derivative': _derivative, 'integral': _integral,
    'simplify': _simplify, 'limit': _limit,
}


def curve(text, x_min, x_max, points=800):
    """Return x and y lists for a graph. Gaps, such as at 1/0, are None."""
    x = sp.Symbol('x')
    expression = parse(text)
    if expression.free_symbols - {x}:
        raise MathInputError('Graphs can only use the variable x.')
    xs = np.linspace(x_min, x_max, points)
    with np.errstate(all='ignore'):
        ys = np.asarray(sp.lambdify(x, expression, modules=['numpy'])(xs))
        # A constant such as 5 gives one number, not one per point.
        ys = np.broadcast_to(ys, xs.shape).astype(complex)
        shown = (ys.imag == 0) & np.isfinite(ys.real) & (np.abs(ys.real) <= MAX_HEIGHT)
    return xs.tolist(), [round(float(y.real), 8) if ok else None for y, ok in zip(ys, shown)]


def check_range(x_min, x_max, points):
    x_min, x_max, points = float(x_min), float(x_max), int(points)
    if not (math.isfinite(x_min) and math.isfinite(x_max) and x_min < x_max):
        raise MathInputError('The smallest x must be below the largest x.')
    return x_min, x_max, max(2, min(points, MAX_POINTS))
