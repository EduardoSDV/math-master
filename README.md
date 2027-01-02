# Math Master

[![Tests](https://github.com/EduardoSDV/math-master/actions/workflows/tests.yml/badge.svg)](https://github.com/EduardoSDV/math-master/actions/workflows/tests.yml)

A website that solves equations, derivatives, integrals and limits, and draws graphs.

![Two functions drawn in the grapher](docs/graph.png)

**Built with:** Python, Django, SymPy, NumPy, and Plotly.js

## Features

- **Solver:** equations, derivatives, integrals, simplifying and limits, with the main steps shown
- **Grapher:** up to eight functions at once, with zoom and export to PNG or SVG
- **Normal math typing:** `2x^2 + 3(x - 1)` works
- **Clear messages** when something can't be read or solved
- **Own 404 page** in the site's style, with links to the solver and grapher, for addresses that don't exist. It is only shown when DEBUG is off (`DJANGO_DEBUG=0`). With DEBUG on, Django shows its own debug page.

## Safe input

SymPy's usual way to read text, `sympify`, runs it as Python code, so a visitor could take over the server. [parser.py](solver/parser.py) reads the text into a tree instead and accepts only numbers, single letters, basic operators and a short list of functions. It also refuses input built to use up memory, such as `9^9^9`. The tests try both kinds of attack.

## Run it

Requires Python 3.10 or newer, and an internet connection for the page styles and graphs.

```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

Then open http://127.0.0.1:8000. There is no database to set up.

## Serve the site

For development, `python manage.py runserver` is enough. For a real site, point any WSGI server at `mathmaster.wsgi:application`, for example:

```
gunicorn mathmaster.wsgi:application              # macOS/Linux
waitress-serve mathmaster.wsgi:application        # also works on Windows
uwsgi --http :8000 --module mathmaster.wsgi:application
```

With Apache, mod_wsgi needs `WSGIScriptAlias / /path/to/math-master/mathmaster/wsgi.py` and `WSGIPythonPath /path/to/math-master`. [Django's guide](https://docs.djangoproject.com/en/4.2/howto/deployment/wsgi/modwsgi/) shows the rest. None of these servers is in requirements.txt, so install the one you choose. Set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` first.

Each problem runs in a separate Python process (see Limitations). Under uWSGI or mod_wsgi, `sys.executable` may be the server's own program instead of Python, so [time_limit.py](solver/time_limit.py) finds the real Python by itself. This was tested by faking a wrong `sys.executable`, not on a real uWSGI or mod_wsgi server.

## What you can type

| Math | Type |
|---|---|
| x² | `x^2` or `x**2` |
| √x | `sqrt(x)` or `√x`, e.g. `√(2x)`, `√2` |
| eˣ | `exp(x)` or `e^x` |
| ln x | `log(x)` or `ln(x)` |
| π | `pi` or `π` |
| ∞ | `oo` or `∞` |
| a × b | `a*b`, `a×b` or `a·b` |
| a ÷ b | `a/b` or `a÷b` |

Without brackets, √ takes only the next number, letter or constant, so `√2x` means √2·x.

## Run the tests

```
python manage.py test
```

## Project structure

```
solver/parser.py       Turns typed math into SymPy without running it
solver/calculator.py   Solves, differentiates, integrates and plots
solver/time_limit.py   Stops a problem that takes too long
solver/views.py        Web pages and the graph API
solver/tests.py        Automated tests
templates/             HTML pages
```

## Limitations

A hard problem can take SymPy a long time, so each problem gets at most 10 seconds (`TIME_LIMIT` in [calculator.py](solver/calculator.py)). After that it is stopped and the visitor is told that it took too long. Each problem runs in its own Python process, so it can really be stopped, but starting that process makes every answer slower: by about 0.45 seconds on Linux and 0.9 seconds on Windows, measured on one computer. Graphs have no time limit. To turn off debug mode, set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.
