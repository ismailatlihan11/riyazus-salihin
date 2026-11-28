#!/bin/bash
# Build a Windows setup.exe that installs the app without Python or internet.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p packaging/wheels
python3 -m pip download \
  --dest packaging/wheels \
  --python-version 3.12 \
  --platform win_amd64 \
  --only-binary=:all: \
  PySide6_Essentials==6.12.0 \
  shiboken6==6.12.0 \
  pandas \
  matplotlib \
  openpyxl \
  reportlab
export PATH="${HOME}/.local/bin:${PATH}"
export PYTHONPATH="$(pwd)"
pynsist --no-makensis packaging/installer.cfg
python3 packaging/prune_bundle.py packaging/build/nsis/pkgs
makensis packaging/build/nsis/installer.nsi
echo "Setup: $(pwd)/packaging/build/nsis/MailGatewayAnalyzer-1.0.0-Setup.exe"
