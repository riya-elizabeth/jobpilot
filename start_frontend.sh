#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
streamlit run app/main.py --server.port 8501
