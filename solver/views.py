import json
import sympy as sp
import numpy as np
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt


# ─── Symbol registry ───────────────────────────────────────────────────────────
_SYMBOLS = {k: sp.Symbol(k) for k in 'xyztnabcm'}
_SAFE_LOCALS = {**_SYMBOLS, **{f: getattr(sp, f) for f in dir(sp) if not f.startswith('_')}}

# ─── Shared context data ───────────────────────────────────────────────────────
_MODES = [
    ('equation',   'Solve',       '⚖'),
    ('derivative', 'Derivative',  '∂'),
    ('integral',   'Integral',    '∫'),
    ('simplify',   'Simplify',    '≡'),
    ('limit',      'Limit',       '→'),
]

_EXAMPLES = [
    {'eq': 'x**2 - 5*x + 6',        'mode': 'equation',   'var': 'x', 'label': 'Quadratic equation',       'icon': '①'},
    {'eq': 'sin(x)**2 + cos(x)**2',  'mode': 'simplify',   'var': 'x', 'label': 'Trig identity',            'icon': '②'},
    {'eq': 'x**3 - 6*x**2 + 11*x',  'mode': 'derivative', 'var': 'x', 'label': 'Cubic derivative',         'icon': '③'},
    {'eq': 'x**2 + 2*x',            'mode': 'integral',   'var': 'x', 'label': 'Polynomial integral',       'icon': '④'},
    {'eq': 'sin(x)/x',              'mode': 'limit',       'var': 'x', 'label': 'Famous limit (x→0)',       'icon': '⑤'},
    {'eq': 'exp(-x**2)',            'mode': 'derivative',  'var': 'x', 'label': 'Gaussian derivative',      'icon': '⑥'},
]

_GRAPH_EXAMPLES = [
    {'label': 'sin & cos',    'exprs': ['sin(x)', 'cos(x)'],               'x_min': -10, 'x_max': 10},
    {'label': 'Quadratic',    'exprs': ['x**2 - 4'],                        'x_min': -5,  'x_max': 5},
    {'label': 'Cubic',        'exprs': ['x**3 - 3*x'],                      'x_min': -3,  'x_max': 3},
    {'label': 'Exponential',  'exprs': ['exp(x)', 'exp(-x)'],               'x_min': -3,  'x_max': 3},
    {'label': '1/x',          'exprs': ['1/x'],                             'x_min': -5,  'x_max': 5},
    {'label': 'tan(x)',       'exprs': ['tan(x)'],                          'x_min': -5,  'x_max': 5},
    {'label': 'Gaussian',     'exprs': ['exp(-x**2)'],                      'x_min': -4,  'x_max': 4},
    {'label': 'log(x)',       'exprs': ['log(x)'],                          'x_min': 0.1, 'x_max': 10},
]


def _parse(expr_str):
    """Safely parse a mathematical expression string."""
    return sp.sympify(expr_str, locals=_SAFE_LOCALS)


# ─── Views ─────────────────────────────────────────────────────────────────────

def index(request):
    return render(request, 'index.html', {'examples': _EXAMPLES})


def solve_view(request):
    result = None
    steps = []
    error = None
    form_data = {}

    if request.method == 'POST':
        equation_str = request.POST.get('equation', '').strip()
        solve_for    = request.POST.get('solve_for', 'x').strip() or 'x'
        mode         = request.POST.get('mode', 'equation')
        form_data    = {'equation': equation_str, 'solve_for': solve_for, 'mode': mode}

        try:
            var = _SYMBOLS.get(solve_for, sp.Symbol(solve_for))

            if mode == 'equation':
                if '=' in equation_str:
                    lhs_str, rhs_str = equation_str.split('=', 1)
                    eq = sp.Eq(_parse(lhs_str), _parse(rhs_str))
                else:
                    eq = sp.Eq(_parse(equation_str), 0)

                solutions = sp.solve(eq, var)
                if not solutions:
                    result = ['No solution found']
                    steps = [
                        f'Equation: {equation_str}',
                        f'Solving for {solve_for}',
                        'SymPy found no closed-form solutions.',
                    ]
                else:
                    result = [sp.pretty(s) for s in solutions]
                    steps = [
                        f'Equation: {equation_str}',
                        f'Solving for {solve_for}',
                        f'Move all terms to one side: 0 = {sp.expand(eq.lhs - eq.rhs)}',
                        f'Apply algebraic solver (SymPy)',
                        f'Solution(s): {", ".join(str(s) for s in solutions)}',
                    ]

            elif mode == 'derivative':
                expr   = _parse(equation_str)
                deriv  = sp.diff(expr, var)
                simple = sp.simplify(deriv)
                result = [str(simple)]
                steps  = [
                    f'Expression: f({solve_for}) = {equation_str}',
                    f'Apply differentiation rules with respect to {solve_for}',
                    f"Raw derivative: {deriv}",
                    f"Simplified:     {simple}",
                ]

            elif mode == 'integral':
                expr     = _parse(equation_str)
                integral = sp.integrate(expr, var)
                result   = [f'{integral} + C']
                steps    = [
                    f'Expression: f({solve_for}) = {equation_str}',
                    f'Apply integration rules with respect to {solve_for}',
                    f'∫ f({solve_for}) d{solve_for} = {integral} + C',
                ]

            elif mode == 'simplify':
                expr      = _parse(equation_str)
                simplified = sp.simplify(expr)
                factored   = sp.factor(expr)
                expanded   = sp.expand(expr)
                result     = [str(simplified)]
                steps      = [
                    f'Input:    {equation_str}',
                    f'Expanded: {expanded}',
                    f'Factored: {factored}',
                    f'Simplified: {simplified}',
                ]

            elif mode == 'limit':
                expr  = _parse(equation_str)
                point = request.POST.get('limit_point', '0').strip()
                point_val = _parse(point)
                lim   = sp.limit(expr, var, point_val)
                result = [str(lim)]
                steps  = [
                    f'Expression: {equation_str}',
                    f'Compute lim({solve_for} → {point}) of expression',
                    f'Result: {lim}',
                ]

        except Exception as exc:
            error = f'Could not compute result: {exc}. Please check your syntax.'

    return render(request, 'solve.html', {
        'result':     result,
        'steps':      steps,
        'error':      error,
        'form_data':  form_data,
        'modes':      _MODES,
        'modes_json': json.dumps([m[0] for m in _MODES]),
        'examples':   _EXAMPLES,
    })


def graph_view(request):
    return render(request, 'graph.html', {'graph_examples': _GRAPH_EXAMPLES})


@csrf_exempt
def graph_data(request):
    """JSON API – returns Plotly trace data for one or more expressions."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=400)

    try:
        payload     = json.loads(request.body)
        expressions = payload.get('expressions', [])
        x_min       = float(payload.get('x_min', -10))
        x_max       = float(payload.get('x_max', 10))
        n_pts       = min(int(payload.get('points', 800)), 2000)
        graph_type  = payload.get('graph_type', 'line')   # line | scatter | area

        x_sym  = sp.Symbol('x')
        x_vals = np.linspace(x_min, x_max, n_pts)
        traces = []

        for expr_str in expressions:
            expr_str = expr_str.strip()
            if not expr_str:
                continue
            try:
                expr = sp.sympify(expr_str, locals=_SAFE_LOCALS)
                f    = sp.lambdify(x_sym, expr, modules=['numpy'])
                y_raw = np.array(f(x_vals), dtype=complex)

                # Drop imaginary parts for purely real outputs
                if np.all(np.isreal(y_raw)):
                    y_vals = np.real(y_raw)
                else:
                    y_vals = np.abs(y_raw)   # magnitude for complex functions

                # Clip extreme values for clean rendering
                y_vals = np.where(np.isinf(y_vals) | np.isnan(y_vals), np.nan, y_vals)
                y_vals = np.where(np.abs(y_vals) > 1e6, np.nan, y_vals)

                mode = 'lines' if graph_type == 'line' else 'markers'
                fill = 'tozeroy' if graph_type == 'area' else None

                trace = {
                    'x':    x_vals.tolist(),
                    'y':    [None if np.isnan(v) else round(float(v), 8) for v in y_vals],
                    'name': f'f(x) = {expr_str}',
                    'type': 'scatter',
                    'mode': mode,
                    'line': {'width': 2},
                }
                if fill:
                    trace['fill'] = fill
                traces.append(trace)

            except Exception as exc:
                traces.append({'error': str(exc), 'name': expr_str})

        return JsonResponse({'traces': traces, 'x_range': [x_min, x_max]})

    except Exception as exc:
        return JsonResponse({'error': str(exc)}, status=400)
