#!/usr/bin/env python3
"""Convenience entry point: `python run_pipeline.py [--generate-demo]`."""
import sys

from src.pipeline import main

if __name__ == "__main__":
    sys.exit(main())
