"""Run a function in its own process, and stop that process if it takes too long.

A thread can't be stopped from outside, and signal-based timeouts work only in the
main thread and not on Windows. A separate process can always be ended, so the
work really stops. Each call gets a fresh process, so one stuck problem never
blocks the next visitor.
"""

import multiprocessing
import os
import pickle
import re
import sys

# "spawn" starts a fresh Python. It is the only way on Windows, and on Linux it is
# safe to use from the server's request threads, unlike "fork".
_context = multiprocessing.get_context('spawn')
_interpreter = None


def _looks_like_python(path):
    """python, python3, python3.12, python.exe, pythonw.exe and the like."""
    name = os.path.basename(path or '').lower()
    return re.fullmatch(r'pythonw?(\d+(\.\d+)*)?(\.exe)?', name) is not None and os.path.isfile(path)


def _find_interpreter():
    """The Python program for the child process.

    Under uWSGI or mod_wsgi, sys.executable can be the server's own program, or
    empty, and the child would never start. Then look for the running Python's
    real program in its install folders. The child gets sys.path from spawn, so
    the packages of a virtual environment are still found.
    """
    if _looks_like_python(sys.executable):
        return sys.executable
    if sys.platform == 'win32':
        # The base python.exe first: a venv's Scripts\python.exe only starts
        # another process, which would keep working if only the first is stopped.
        names = ['python.exe']
    else:
        names = [os.path.join('bin', 'python%d.%d' % sys.version_info[:2]), os.path.join('bin', 'python3')]
    tried = []
    for prefix in (sys.base_exec_prefix, sys.exec_prefix, sys.prefix):
        for name in names:
            path = os.path.join(prefix or '', name)
            if prefix and path not in tried:
                tried.append(path)
                if os.path.isfile(path) and os.access(path, os.X_OK):
                    return path
    raise RuntimeError(
        f'Can\'t find Python to run the problem in: sys.executable is {sys.executable!r}, '
        f'which is not Python, and none of these exist: {", ".join(tried) or "(no folders known)"}.'
    )


def _use_interpreter():
    global _interpreter
    if _interpreter is None:
        # Python may not know its own path. On Windows multiprocessing can't handle None there.
        for name in ('executable', '_base_executable'):
            if getattr(sys, name, '') is None:
                setattr(sys, name, '')
        found = _find_interpreter()
        _context.set_executable(found)
        _interpreter = found  # last, so that no other visitor's thread goes on before it is set


class TimeLimitExceeded(Exception):
    """The function was still working when the time ran out, so it was stopped."""


def _child(connection, function, args):
    try:
        outcome = (True, function(*args))
    except BaseException as error:  # sent back and raised again in the caller
        outcome = (False, error)
    try:
        connection.send(outcome)
    except (pickle.PicklingError, TypeError, AttributeError):
        connection.send((False, RuntimeError(f'{type(outcome[1]).__name__}: {outcome[1]}')))
    connection.close()


def run(function, args, seconds):
    """Return function(*args), or raise what it raised, or TimeLimitExceeded after `seconds`."""
    _use_interpreter()
    receiver, sender = _context.Pipe(duplex=False)
    process = _context.Process(target=_child, args=(sender, function, args), daemon=True)
    process.start()
    sender.close()
    try:
        if not receiver.poll(seconds):
            raise TimeLimitExceeded
        try:
            succeeded, value = receiver.recv()
        except EOFError:
            raise RuntimeError('The worker process ended without an answer.') from None
    finally:
        receiver.close()
        if process.is_alive():
            process.kill()
        process.join()
    if succeeded:
        return value
    raise value
