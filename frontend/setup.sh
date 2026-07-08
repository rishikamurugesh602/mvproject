#!/bin/bash
set -e
echo "Setting up FormAI..."
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
echo "Setup complete! Starting server..."
python backend/app.py
