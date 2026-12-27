import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .calculator import MAX_GRAPHS, check_range, compute, curve
from .parser import MathInputError

# ─── Shared context data ───────────────────────────────────────────────────────
_MODES = [
    ('equation',   'Solve',       '⚖'),
    ('derivative', 'Derivative',  '∂'),
    ('integral',   'Integral',    '∫'),
    ('simplify',   'Simplify',    '≡'),
    ('limit',      'Limit',       '→'),
]

_EXAMPLES = [
    {'eq': 'x^2 - 5*x + 6',        'mode': 'equation',   'var': 'x', 'label': 'Quadratic equation',       'icon': '①'},
    {'eq': 'sin(x)^2 + cos(x)^2',  'mode': 'simplify',   'var': 'x', 'label': 'Trig identity',            'icon': '②'},
    {'eq': 'x^3 - 6*x^2 + 11*x',  'mode': 'derivative', 'var': 'x', 'label': 'Cubic derivative',         'icon': '③'},
    {'eq': 'x^2 + 2*x',            'mode': 'integral',   'var': 'x', 'label': 'Polynomial integral',       'icon': '④'},
    {'eq': 'sin(x)/x',              'mode': 'limit',       'var': 'x', 'label': 'Famous limit (x→0)',       'icon': '⑤'},
    {'eq': 'exp(-x^2)',            'mode': 'derivative',  'var': 'x', 'label': 'Gaussian derivative',      'icon': '⑥'},
]

_GRAPH_EXAMPLES = [
    {'label': 'sin & cos',    'exprs': ['sin(x)', 'cos(x)'],               'x_min': -10, 'x_max': 10},
    {'label': 'Quadratic',    'exprs': ['x^2 - 4'],                        'x_min': -5,  'x_max': 5},
    {'label': 'Cubic',        'exprs': ['x^3 - 3*x'],                      'x_min': -3,  'x_max': 3},
    {'label': 'Exponential',  'exprs': ['exp(x)', 'exp(-x)'],               'x_min': -3,  'x_max': 3},
    {'label': '1/x',          'exprs': ['1/x'],                             'x_min': -5,  'x_max': 5},
    {'label': 'tan(x)',       'exprs': ['tan(x)'],                          'x_min': -5,  'x_max': 5},
    {'label': 'Gaussian',     'exprs': ['exp(-x^2)'],                      'x_min': -4,  'x_max': 4},
    {'label': 'log(x)',       'exprs': ['log(x)'],                          'x_min': 0.1, 'x_max': 10},
]


# ─── Views ─────────────────────────────────────────────────────────────────────

def index(request):
    return render(request, 'index.html', {'examples': _EXAMPLES})


def solve_view(request):
    result, steps, error, form_data = None, [], None, {}

    if request.method == 'POST':
        form_data = {
            'equation':    request.POST.get('equation', '').strip(),
            'solve_for':   request.POST.get('solve_for', '').strip() or 'x',
            'mode':        request.POST.get('mode', 'equation'),
            'limit_point': request.POST.get('limit_point', '').strip() or '0',
        }
        try:
            result, steps = compute(form_data['mode'], form_data['equation'],
                                    form_data['solve_for'], form_data['limit_point'])
        except MathInputError as exc:
            error = str(exc)
        except Exception:
            # SymPy raises many error types on unusual input.
            error = "SymPy couldn't work this one out."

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


@csrf_exempt  # Safe to skip: it saves nothing and there are no accounts.
@require_POST
def graph_data(request):
    """JSON API: returns Plotly trace data for one or more expressions."""
    try:
        payload = json.loads(request.body)
        x_min, x_max, points = check_range(payload.get('x_min', -10), payload.get('x_max', 10),
                                           payload.get('points', 800))
        expressions = [str(text) for text in payload.get('expressions', [])][:MAX_GRAPHS]
    except MathInputError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except (ValueError, TypeError, AttributeError, OverflowError):
        return JsonResponse({'error': 'The request was not valid.'}, status=400)

    graph_type = payload.get('graph_type', 'line')
    traces = []
    for text in expressions:
        try:
            xs, ys = curve(text, x_min, x_max, points)
        except MathInputError as exc:
            traces.append({'error': str(exc), 'name': text})
        except Exception:
            traces.append({'error': "can't be plotted", 'name': text})
        else:
            trace = {'x': xs, 'y': ys, 'name': f'f(x) = {text}', 'type': 'scatter',
                     'mode': 'markers' if graph_type == 'scatter' else 'lines'}
            if graph_type == 'area':
                trace['fill'] = 'tozeroy'
            traces.append(trace)
    return JsonResponse({'traces': traces, 'x_range': [x_min, x_max]})
