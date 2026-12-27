#!/usr/bin/env bash
set -e
curl -fsSL https://raw.githubusercontent.com/inkseal-sec/inkseal-action/main/inkseal_bridge.py -o /tmp/inkseal_bridge.py
python3 /tmp/inkseal_bridge.py
