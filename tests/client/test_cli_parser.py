from pathlib import Path

import pytest

from distributedfs.client.cli import build_parser


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["status"], {"command": "status"}),
        (["list"], {"command": "list"}),
        (["upload", "source.bin"], {"command": "upload", "path": Path("source.bin")}),
        (
            ["download", "report.txt", "--output", "saved.txt"],
            {
                "command": "download",
                "filename": "report.txt",
                "output": Path("saved.txt"),
            },
        ),
    ],
)
def test_parser_accepts_documented_commands(arguments: list[str], expected: dict) -> None:
    parsed = vars(build_parser().parse_args(arguments))

    assert parsed == expected


@pytest.mark.parametrize("arguments", [[], ["upload"], ["download", "report.txt"]])
def test_parser_rejects_missing_required_arguments(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        build_parser().parse_args(arguments)

    assert error.value.code == 2
