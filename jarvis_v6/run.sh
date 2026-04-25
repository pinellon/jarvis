#!/bin/bash
cd "$(dirname "$0")"
echo "Installing requirements..."
pip install -q -r requirements.txt
echo "Starting J.A.R.V.I.S. v5.0..."
python main.py
