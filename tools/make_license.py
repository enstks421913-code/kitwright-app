#!/usr/bin/env python3
"""Mint Kitwright licence keys (operator tool).

Usage:
    LICENSE_SECRET=your-secret python3 tools/make_license.py --plan lifetime
    LICENSE_SECRET=your-secret python3 tools/make_license.py --plan monthly --count 5

Keys are offline-verifiable: the same LICENSE_SECRET the web server uses is
all that is needed, so no database is involved. Keep the secret private.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import licensing  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Mint Kitwright licence keys")
    ap.add_argument("--plan", choices=["monthly", "lifetime"], required=True)
    ap.add_argument("--count", type=int, default=1, help="how many keys to mint (default 1)")
    args = ap.parse_args()

    if licensing.using_default_secret():
        print("WARNING: LICENSE_SECRET is not set — signing with the built-in development secret. "
              "Do not use these keys in production.", file=sys.stderr)
    for _ in range(max(1, args.count)):
        print(licensing.generate_key(args.plan))


if __name__ == "__main__":
    main()
