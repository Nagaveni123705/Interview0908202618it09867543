#!/bin/bash
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt || exit 1
[ -f data/stories.json ] || python scripts/seed_samples.py
python -m streamlit run app.py
