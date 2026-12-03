# madridFines

[![Python](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Tests](https://img.shields.io/badge/tests-46%20passed-brightgreen.svg)](#tests)
[![Coverage](https://img.shields.io/badge/coverage-99%25-brightgreen.svg)](#tests)

Python package to **download, clean and analyze traffic fines** issued by the City Council of Madrid, from its open data portal [datos.madrid.es](https://datos.madrid.es).

Developed as the final assignment of **Module 1 (Python for Developers)** in the Master's Degree in Big Data & Data Engineering (UCM / NTIC).

---

## ✨ What it does

- **Scrapes** the Madrid open data portal to locate the detailed CSV for any given month/year since 2014.
- **Downloads and caches** the CSV locally using an MD5 hash of the URL (no repeated downloads).
- **Cleans and normalizes** the data — whitespace, null bytes, mixed encodings, inconsistent schemas across months.
- **Analyzes**:
  - Distribution of fines by severity (light, serious, very serious) per month/year.
  - Total revenue with and without early-payment discount.
  - Hourly evolution chart (one line per month).

---

## 🏗️ Architecture

The package is structured in two modules following the **Cache + Specialization** pattern (inheritance):

```
src/madridFines/
├── cache.py         # Cache (base) + CacheURL (specialization for URLs via MD5)
└── madridFines.py   # MadridFines orchestration + get_url scraping + MadridError
```

Key design choices:

- **`Cache`** handles local file storage with `app_name`, `cache_dir` (private, exposed via `@property`), and obsolescence control.
- **`CacheURL`** inherits from `Cache` and only overrides the methods that need URL-to-MD5 translation. `clear()` is inherited untouched — a clean example of inheritance.
- **HTTP calls are isolated**: tests mock `requests.get` with a dynamic `side_effect` so no network is touched.

---

## 🚀 Installation

### From the wheel

```bash
pip install dist/madridfines-0.1.0-py3-none-any.whl
```

### From source (with [uv](https://github.com/astral-sh/uv))

```bash
git clone https://github.com/JCGadeaDev/madrid-traffic-fines-python.git
cd madrid-traffic-fines-python
uv sync --all-extras
```

---

## 🧑‍💻 Quick usage

```python
from madridFines.madridFines import MadridFines

mf = MadridFines("my_app", obsolescence=30)

# Load one month (first time downloads, next time reads from cache)
mf.add(2026, 5)
mf.add(2026, 6)

# Analysis
mf.fines_calification()   # DataFrame by (month, year) × severity
mf.total_payment()        # Revenue min/max per month
mf.fines_hour("chart.png")  # Multi-line chart, one line per loaded month
```

See [`demo_madridFines.ipynb`](./demo_madridFines.ipynb) for a full walk-through.

---

<img width="1003" height="501" alt="EVOLUCION DEMO" src="https://github.com/user-attachments/assets/64943931-b42e-4b42-8894-00feca15ec60" />


## 🧪 Tests

```bash
uv run pytest tests -v
uv run pytest tests --cov=madridFines --cov-report=term-missing
```

- **46 tests** covering `Cache`, `CacheURL`, `MadridFines` and the exceptions.
- **99% line coverage** on the package source.
- HTTP calls mocked with `pytest-mock`; filesystem isolated per-test with `tmp_path`.

---

## 📦 Build

```bash
uv build
```

Generates the installable wheel in `dist/`.

---

## 🛠️ Tech stack

`Python 3.13` · `pandas` · `requests` · `beautifulsoup4` · `matplotlib` · `pytest` · `pytest-mock` · `pytest-cov` · `uv` · `hatchling`

---

## 📂 Project layout

```
├── src/madridFines/              # The package
│   ├── __init__.py
│   ├── cache.py
│   └── madridFines.py
├── tests/                        # Unit tests (not distributed)
│   ├── conftest.py
│   ├── test_cache.py
│   ├── test_cacheurl.py
│   ├── test_madridfines.py
│   └── data/
├── dist/                         # Built wheel
├── enunciado.ipynb               # Exploratory notebook (Stage 1)
├── demo_madridFines.ipynb        # Demo notebook (Stage 2)
├── pyproject.toml
└── README.md
```

---

## 📄 License

MIT — see [LICENSE](./LICENSE).

---

## 👤 Author

**Juan Carlos Gadea Brenes** — Data Engineer & Full Stack Developer
[LinkedIn](https://www.linkedin.com/in/jcgadeadev/) · [Portfolio](https://portafolio.jcgadeadev.com) · [GitHub](https://github.com/JCGadeaDev)
