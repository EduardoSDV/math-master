"""A hard problem must not keep the server busy. The limit is TIME_LIMIT in calculator.py, in seconds."""

import glob
import os
import subprocess
import sys
import threading
import time
from unittest import mock, skipUnless

from django.test import Client, SimpleTestCase

from . import calculator
from .calculator import compute
from .parser import MathInputError

HARD = [
    ('integral', 'sin(x)^10*exp(x)*cos(x)^10'),
    ('simplify', '(sin(x)+cos(x)+tan(x)+x)^30/(x+sin(x))^20'),
    ('equation', 'sin(x)^5 + cos(x)^3 + tan(x) = x'),
]


def in_a_request_thread(work, seconds=7):
    """Run it outside the main thread, as the server does. Returns what it returned or raised."""
    result = []

    def run():
        try:
            result.append(work())
        except Exception as error:
            result.append(error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(seconds)
    if not result:
        raise AssertionError(f'still busy after {seconds} seconds')
    return result[0]


def processor_seconds():
    """How long this process and everything it started have been working so far. Linux only."""
    parents, used = {}, {}
    for file in glob.glob('/proc/[0-9]*/stat'):
        try:
            with open(file) as stat:
                fields = stat.read().rpartition(')')[2].split()
        except OSError:  # it ended while we looked
            continue
        pid = int(file.split('/')[2])
        parents[pid], used[pid] = int(fields[1]), int(fields[11]) + int(fields[12])
    ours = {os.getpid()}
    while more := {pid for pid, parent in parents.items() if parent in ours} - ours:
        ours |= more
    return sum(used[pid] for pid in ours) / os.sysconf('SC_CLK_TCK')


class TimeLimitTests(SimpleTestCase):
    def setUp(self):
        shorter = mock.patch.object(calculator, 'TIME_LIMIT', 2, create=True)
        shorter.start()
        self.addCleanup(shorter.stop)

    def test_hard_problems_are_stopped_with_a_clear_message(self):
        for mode, text in HARD:
            with self.subTest(text):
                error = in_a_request_thread(lambda: compute(mode, text))
                self.assertIsInstance(error, MathInputError)
                self.assertIn('too long', str(error))

    @skipUnless(sys.platform == 'linux', 'reads /proc')
    def test_nothing_goes_on_working_after_the_limit(self):
        in_a_request_thread(lambda: compute(*HARD[0]))
        time.sleep(0.5)
        before = processor_seconds()
        time.sleep(1)
        self.assertLess(processor_seconds() - before, 0.3)

    def test_the_page_says_so_and_the_next_visitor_gets_an_answer(self):
        def ask(mode, text):
            return in_a_request_thread(lambda: Client().post('/solve/', {'equation': text, 'mode': mode}))

        self.assertContains(ask(*HARD[0]), 'too long')
        self.assertContains(ask('equation', 'x^2 = 4'), 'x = -2')


# Run in a fresh Python, because multiprocessing reads sys.executable only once.
# Windows keeps a second path in sys._base_executable, and a server's program can be in both.
WRONG_EXECUTABLE = """
import sys
sys.executable = sys._base_executable = None if sys.argv[1] == 'None' else sys.argv[1]
import os, threading
os.environ['DJANGO_SETTINGS_MODULE'] = 'mathmaster.settings'
import django
django.setup()
from solver.calculator import compute
answer = []
def ask():
    answer.append(compute('equation', 'x^2 = 4')[0])
"""
ONE_VISITOR = WRONG_EXECUTABLE + """
thread = threading.Thread(target=ask)
thread.start()
thread.join()
print(answer)
"""
# The second one comes while the first is still telling multiprocessing which Python to use.
TWO_VISITORS = WRONG_EXECUTABLE + """
import time
from solver import time_limit
tell = time_limit._context.set_executable
time_limit._context.set_executable = lambda path: (time.sleep(1), tell(path))
threads = [threading.Thread(target=ask) for visitor in range(2)]
for thread in threads:
    thread.start()
    time.sleep(0.3)
for thread in threads:
    thread.join()
print(answer)
"""


class WrongExecutableTests(SimpleTestCase):
    """Under uWSGI or mod_wsgi, sys.executable can be the server's program, or empty."""

    project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def answers(self, script, executable):
        done = subprocess.run(
            [sys.executable, '-c', script, executable],
            cwd=self.project, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.count("['x = -2', 'x = 2']"), done.stderr

    def test_a_problem_is_still_answered(self):
        wrong = ['None', '', os.path.join(self.project, 'manage.py'), os.path.join(self.project, 'no-such-program')]
        if sys.platform != 'win32':
            wrong += ['/bin/false', '/bin/true']
        for executable in wrong:
            with self.subTest(executable):
                answered, errors = self.answers(ONE_VISITOR, executable)
                self.assertEqual(answered, 1, errors)

    def test_visitors_at_the_same_time_all_get_an_answer(self):
        answered, errors = self.answers(TWO_VISITORS, os.path.join(self.project, 'no-such-program'))
        self.assertEqual(answered, 2, errors)


class NormalLimitTests(SimpleTestCase):
    def test_visitors_get_ten_seconds(self):
        self.assertEqual(calculator.TIME_LIMIT, 10)
