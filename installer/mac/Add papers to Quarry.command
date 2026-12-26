#!/bin/bash
# Opens the page for adding your own IB papers to Quarry.
cd "$(dirname "$0")" || exit 1
exec ./venv/bin/python pipeline/quarry_import.py
