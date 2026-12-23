#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
mkdir -p .venv/plate-models
cp models/* .venv/plate-models/
.venv/bin/python -c 'import vision,scripts_ocr,regional; [regional.session(k) for k in regional.DIGESTS]; [vision._model(k) for k in vision.DIGESTS]; scripts_ocr._model()'
if [ "$(uname)" = Darwin ]; then
  swiftc lines.swift -o .venv/bin/plate-lines
fi
.venv/bin/python -m unittest test_jobs test_recovery test_workflow
