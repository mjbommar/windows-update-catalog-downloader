#!/usr/bin/env python
"""
Main entry point for Windows Update Catalog Downloader.

This allows the package to be run as a module:
    python -m windows_update_catalog_downloader
"""

from .enterprise.cli import cli_main

if __name__ == "__main__":
    cli_main()
