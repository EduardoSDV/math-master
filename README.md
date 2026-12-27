# Math Master 🧮

Interactive math solver and function visualizer built with Django, SymPy, and Plotly.

## Features

| Feature | Description |
|---|---|
| **Equation Solver** | Solve algebraic & trigonometric equations with step-by-step solutions |
| **Differentiation** | Symbolic derivatives using SymPy's `diff()` |
| **Integration** | Indefinite integrals with `+C` |
| **Simplification** | Factor, expand, and simplify expressions |
| **Limits** | Evaluate limits at any point (including infinity) |
| **Graph Visualizer** | Plot multiple functions interactively with Plotly |
| **Export** | Download graphs as PNG or SVG |

---

## Quick Start

### 1. Clone the project

```bash
git clone https://github.com/EduardoSDV/math-master.git
cd math-master
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate        # macOS / Linux
venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the development server

```bash
python manage.py runserver
```

Open your browser at **http://127.0.0.1:8000**

---

## Input Syntax (SymPy)

Use standard Python / SymPy math notation:

| Math | Input |
|---|---|
| x² | `x**2` |
| √x | `sqrt(x)` |
| sin(x) | `sin(x)` |
| e^x | `exp(x)` |
| ln(x) | `log(x)` |
| x = 5 | `x - 5 = 0` or `x - 5` |
| ∞ | `oo` |

---

## Tech Stack

- **Backend** – Django 4.x, SymPy, NumPy
- **Frontend** – Tailwind CSS (CDN), Plotly.js (CDN)
- **Fonts** – Inter (Google Fonts)

---

## Deployment (Render / Heroku)

**Fix this first:** the solver passes typed input to SymPy's `sympify`, which can run it as Python code. Only run the app on your own computer until that is replaced with a safe parser.

1. Add `gunicorn` to requirements.txt
2. Set `DEBUG=False` in settings.py, and put a secret key in the `DJANGO_SECRET_KEY` environment variable
3. Point your platform to `gunicorn mathmaster.wsgi`

---

*Built by Eduardo Suarez · Portfolio project*
