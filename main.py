#!/usr/bin/env python3
"""Sandbox entrypoint: copy PREDICTED.json byte-identical to the output dir.

The live strategy lives in python/bot.py and runs on the entrant's
machine against api.predicted.gg; the sandbox only needs the signed
bind receipt for the same agent the bot trades.
"""
import os
import shutil
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "PREDICTED.json")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, "PREDICTED.json")
    with open(source, "rb") as fh:
        payload = fh.read()
    with open(target, "wb") as fh:
        fh.write(payload)
    print("wrote", target, len(payload), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
