"""Turns typed math into SymPy expressions without running it as code.

SymPy's own sympify() passes text to eval(), so a visitor could run any Python
on the server. Here Python's ast module only reads the text into a tree, and
every node must be on the short list below. Anything else is refused.
"""

import ast
import re

import sympy as sp

MAX_LENGTH = 200
MAX_DIGITS = 30
MAX_EXPONENT = 100
MAX_FACTORIAL = 100

CONSTANTS = {'pi': sp.pi, 'e': sp.E, 'E': sp.E, 'oo': sp.oo}
FUNCTIONS = {name: getattr(sp, name) for name in (
    'sin', 'cos', 'tan', 'sec', 'csc', 'cot', 'asin', 'acos', 'atan',
    'sinh', 'cosh', 'tanh', 'exp', 'log', 'ln', 'sqrt', 'factorial',
)} | {'abs': sp.Abs, 'Abs': sp.Abs}


class MathInputError(ValueError):
    """The text is not math this app accepts. The message is shown to the user."""


def parse_variable(name):
    name = name.strip()
    if not re.fullmatch(r'[A-Za-z]', name) or name in CONSTANTS:
        raise MathInputError('The variable must be a single letter other than e.')
    return sp.Symbol(name)


def parse(text):
    text = text.strip()
    if not text:
        raise MathInputError('Please enter an expression.')
    if len(text) > MAX_LENGTH:
        raise MathInputError(f'Please keep expressions under {MAX_LENGTH} characters.')
    text = text.replace('^', '**')
    # Allow 2x and 2(x + 1), but leave names such as log2 alone.
    text = re.sub(r'(?<![\w.])(\d+(?:\.\d+)?)\s*(?=[A-Za-z(])', r'\1*', text)
    try:
        tree = ast.parse(text, mode='eval')
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        raise MathInputError(f'"{text}" is not complete. Check the brackets and operators.') from None
    return _convert(tree.body)


def _convert(node):
    if isinstance(node, ast.Constant):
        return _number(node.value)
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        if len(node.id) == 1:
            return sp.Symbol(node.id)
        raise MathInputError(f'"{node.id}" is not a known name. Use * between variables.')
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _convert(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp):
        return _operation(node.op, _convert(node.left), _convert(node.right))
    if isinstance(node, ast.Call):
        return _call(node)
    raise MathInputError('Only numbers, letters, + - * / ^ and math functions are allowed.')


def _number(value):
    if type(value) is int:
        if abs(value) >= 10 ** MAX_DIGITS:
            raise MathInputError(f'Please use numbers with at most {MAX_DIGITS} digits.')
        return sp.Integer(value)
    if type(value) is float:
        return sp.Float(value)
    raise MathInputError('Only numbers, letters, + - * / ^ and math functions are allowed.')


def _operation(operator, left, right):
    if isinstance(operator, ast.Add):
        return left + right
    if isinstance(operator, ast.Sub):
        return left - right
    if isinstance(operator, ast.Mult):
        return left * right
    if isinstance(operator, ast.Div):
        if right == 0:
            raise MathInputError('Division by zero.')
        return left / right
    if isinstance(operator, ast.Pow):
        # A short input such as 9^9^9 would otherwise fill the memory.
        if right.is_number and not abs(right) <= MAX_EXPONENT:
            raise MathInputError(f'Please keep exponents between -{MAX_EXPONENT} and {MAX_EXPONENT}.')
        return left ** right
    raise MathInputError('Only + - * / and ^ are allowed between terms.')


def _call(node):
    name = node.func.id if isinstance(node.func, ast.Name) else None
    if name not in FUNCTIONS:
        raise MathInputError(f'Unknown function. Try one of: {", ".join(sorted(FUNCTIONS))}.')
    if node.keywords or not 1 <= len(node.args) <= (2 if name == 'log' else 1):
        raise MathInputError(f'{name} was given the wrong number of values.')
    values = [_convert(argument) for argument in node.args]
    if name == 'factorial' and values[0].is_number and not 0 <= values[0] <= MAX_FACTORIAL:
        raise MathInputError(f'factorial works from 0 to {MAX_FACTORIAL} here.')
    return FUNCTIONS[name](*values)
