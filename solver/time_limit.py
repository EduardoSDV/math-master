"""Run a function in its own process, and stop that process if it takes too long.

A thread can't be stopped from outside, and signal-based timeouts work only in the
main thread and not on Windows. A separate process can always be ended, so the
work really stops. Each call gets a fresh process, so one stuck problem never
blocks the next visitor.
"""

import multiprocessing
import pickle

# "spawn" starts a fresh Python. It is the only way on Windows, and on Linux it is
# safe to use from the server's request threads, unlike "fork".
_context = multiprocessing.get_context('spawn')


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
