"""The math symbols √ π ∞ × · ÷ mean the same as sqrt, pi, oo, *, * and /."""

import sympy as sp
from django.test import SimpleTestCase

from .calculator import compute
from .parser import MathInputError, parse

x = sp.Symbol('x')


class SymbolTests(SimpleTestCase):
    def test_symbols_mean_the_same_as_their_ascii_forms(self):
        cases = [
            ('√2', 'sqrt(2)'), ('√2.5', 'sqrt(2.5)'), ('√x', 'sqrt(x)'), ('√π', 'sqrt(pi)'),
            ('√2x', 'sqrt(2)*x'), ('2√2', '2sqrt(2)'), ('2π', '2pi'), ('√(2x)', 'sqrt(2x)'),
            ('√(x+1)', 'sqrt(x+1)'), ('√(π)', 'sqrt(pi)'), ('π', 'pi'), ('√e', 'sqrt(e)'),
            ('2·π·x', '2*pi*x'), ('√(x^2+1)', 'sqrt(x^2+1)'), ('3×(x-1)÷4', '3*(x-1)/4'),
            ('∞', 'oo'), ('-∞', '-oo'),
            ('√2√3', 'sqrt(2)*sqrt(3)'), ('√x(x+1)', 'sqrt(x)*(x+1)'),
        ]
        for typed, ascii_form in cases:
            with self.subTest(typed):
                self.assertEqual(parse(typed), parse(ascii_form))

    def test_symbols_give_the_expected_values(self):
        cases = [
            ('3×4÷2', 6), ('2·3', 6), ('x·x', x**2), ('x×x', x**2), ('x÷2', x / 2),
            ('sin(π/2)', 1), ('∞', sp.oo), ('-∞', -sp.oo), ('π', sp.pi), ('√2', sp.sqrt(2)),
            ('√2x', sp.sqrt(2) * x),
        ]
        for typed, value in cases:
            with self.subTest(typed):
                self.assertEqual(parse(typed), value)

    def test_limit_point_can_be_infinity_symbol(self):
        self.assertEqual(compute('limit', '1/x', 'x', '∞')[0], ['0'])

    def test_refused_input_stays_refused(self):
        refused = [
            # Attacks and resource cases from solver/tests.py, with symbols around them.
            '√(__import__("os").system("echo unsafe"))', 'π.__class__', '√x.__class__',
            '√2.__class__', '√(().__class__.__bases__)', 'π×open("/etc/passwd")', '√(lambda: 1)',
            '√(x if x else 1)', 'sin.__globals__÷1', 'x^∞', '2÷0', '1÷0', '9^9^9×1',
            '10^(10^10)·1', 'factorial(99999)÷1', '√(9^9^9)', '9' * 31 + '×1',
            '√x+' * 67 + 'x',
            # Incomplete input.
            '√', '×2', '2×', '2÷', '÷', '·', '√-1', '√√2', '√ 2',
            # Doubled symbols must not turn into ** or //.
            '2××3', '2÷÷3', '2·×3', '2^×3',
            # Names are not split up or extended.
            '√pix', '√sin(x)', 'xπ', 'x√2', 'π2', 'ππ', 'π(1)',
            # Other new characters stay refused.
            '2−1', 'x²',
        ]
        for text in refused:
            with self.subTest(text), self.assertRaises(MathInputError):
                parse(text)

    def test_length_limit_counts_the_typed_text(self):
        with self.assertRaisesRegex(MathInputError, 'under 200 characters'):
            parse('√' * 201)
        with self.assertRaisesRegex(MathInputError, 'under 200 characters'):
            parse('√' + 'x×' * 100)
        self.assertEqual(parse('π+' * 99 + 'π'), 100 * sp.pi)


class SymbolPageTests(SimpleTestCase):
    def test_solver_page_accepts_a_symbol(self):
        page = self.client.post('/solve/', {'equation': 'x×2 = 6', 'mode': 'equation'})
        self.assertContains(page, 'x = 3')
