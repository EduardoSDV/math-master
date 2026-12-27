import json

import sympy as sp
from django.test import SimpleTestCase

from .calculator import compute, curve
from .parser import MathInputError, parse

x = sp.Symbol('x')


class ParserTests(SimpleTestCase):
    def test_reads_normal_math(self):
        self.assertEqual(parse('2x^2 + 3(x - 1)'), 2 * x**2 + 3 * x - 3)
        self.assertEqual(parse('sin(pi/2) + log(e)'), 2)

    def test_code_is_refused_and_never_runs(self):
        attacks = [
            '__import__("os").system("echo unsafe")', '().__class__.__bases__', 'x.__class__',
            'open("/etc/passwd")', 'lambda: 1', '[1 for i in x]', 'eval("1")', '"text"',
            'sin.__globals__', 'x if x else 1', 'exec', 'Symbol("x")', 'f"{x}"', 'sin(*x)',
        ]
        for text in attacks:
            with self.subTest(text), self.assertRaises(MathInputError):
                parse(text)

    def test_input_that_would_use_up_the_server_is_refused(self):
        for text in ['9^9^9', '10^(10^10)', 'factorial(99999)', '9' * 31, 'x+' * 150 + 'x', 'x^oo', '1/0']:
            with self.subTest(text), self.assertRaises(MathInputError):
                parse(text)


class ComputeTests(SimpleTestCase):
    def test_each_operation(self):
        cases = [
            ('equation', 'x^2 - 5x + 6 = 0', ['x = 2', 'x = 3']),
            ('equation', 'x + 1 = x + 1', ['True for every x']),
            ('equation', 'x = x + 1', ['No solution found']),
            ('derivative', 'x^3', ['3*x**2']),
            ('integral', '2x', ['x**2 + C']),
            ('simplify', 'sin(x)^2 + cos(x)^2', ['1']),
            ('limit', 'sin(x)/x', ['1']),
        ]
        for mode, text, expected in cases:
            with self.subTest(text):
                self.assertEqual(compute(mode, text)[0], expected)

    def test_limit_at_infinity(self):
        self.assertEqual(compute('limit', '1/x', 'x', 'oo')[0], ['0'])

    def test_limit_with_different_sides_does_not_exist(self):
        self.assertIn("doesn't exist", compute('limit', '1/x')[0][0])
        self.assertEqual(compute('limit', '1/x^2')[0], ['oo'])

    def test_curve_handles_constants_gaps_and_other_letters(self):
        self.assertEqual(curve('5', 0, 1, 3)[1], [5, 5, 5])
        self.assertEqual(curve('1/x', -1, 1, 3)[1], [-1, None, 1])
        self.assertEqual(curve('sqrt(x)', -1, 1, 3)[1], [None, 0, 1])
        with self.assertRaises(MathInputError):
            curve('x + y', 0, 1)


class PageTests(SimpleTestCase):
    def plot(self, **payload):
        return self.client.post('/graph/data', json.dumps(payload), content_type='application/json')

    def test_pages_load(self):
        for path in ['/', '/solve', '/graph']:
            self.assertEqual(self.client.get(path, follow=True).status_code, 200)

    def test_solver_shows_answers_and_errors(self):
        page = self.client.post('/solve/', {'equation': 'x^2 = 4', 'mode': 'equation'})
        self.assertContains(page, 'x = -2')
        page = self.client.post('/solve/', {'equation': 'open(1)', 'mode': 'equation'})
        self.assertContains(page, 'Unknown function')

    def test_one_bad_graph_does_not_stop_the_others(self):
        traces = self.plot(expressions=['x^2', 'import os']).json()['traces']
        self.assertEqual(len(traces[0]['y']), 800)
        self.assertIn('error', traces[1])

    def test_bad_graph_requests_get_a_clear_error(self):
        self.assertEqual(self.plot(expressions=['x'], x_min=5, x_max=1).status_code, 400)
        self.assertEqual(self.client.post('/graph/data', '[]', content_type='application/json').status_code, 400)
        self.assertEqual(self.client.get('/graph/data').status_code, 405)
