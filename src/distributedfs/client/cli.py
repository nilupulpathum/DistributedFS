"""Argument parsing for the DistributedFS command-line client."""

import argparse
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    """Build the parser for the documented client commands."""
    parser = argparse.ArgumentParser(prog="python -m distributedfs.client")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("status", help="show cluster status")
    commands.add_parser("list", help="list committed files")

    upload = commands.add_parser("upload", help="create a file from a local path")
    upload.add_argument("path", type=Path, help="local source file")

    download = commands.add_parser("download", help="download a committed file")
    download.add_argument("filename", help="committed DistributedFS filename")
    download.add_argument(
        "--output", required=True, type=Path, help="local destination path"
    )

    return parser
