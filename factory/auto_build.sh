#!/bin/bash
set -euo pipefail

export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
python3 -m unittest test_dns_rules test_ad test_gfwlist test_tools test_china
bash ./index.sh.bat
python3 -m unittest test_rebuild test_publications test_mobile
python3 generate_qrcode.py
python3 publications.py
