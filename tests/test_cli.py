# Command line entry point: python -m src ...
import pytest
from sqlalchemy import func, select

from src.__main__ import build_parser, main


def test_parser_commands_and_options():
    p = build_parser()
    assert p.parse_args(["fetch", "--limit", "50", "--from-raw"]).limit == 50
    args = p.parse_args(["load", "--reset", "--batch-size", "100"])
    assert args.reset and args.batch_size == 100
    assert p.parse_args(["serve", "--port", "9000"]).port == 9000
    assert p.parse_args(["mcp"]).command == "mcp"
    with pytest.raises(SystemExit):
        p.parse_args(["bogus"])


def test_load_missing_csv_fails_cleanly(tmp_path, capsys):
    assert main(["load", "--csv", str(tmp_path / "nope.csv")]) == 1
    assert "python -m src fetch" in capsys.readouterr().err


def test_load_with_reset_is_repeatable(processed_csv, capsys):
    from src.database.connection import SessionLocal
    from src.database.models import Planet

    assert main(["load", "--csv", str(processed_csv), "--reset"]) == 0
    assert main(["load", "--csv", str(processed_csv), "--reset"]) == 0  # reset again: no duplicates, no error
    with SessionLocal() as db:
        assert db.scalar(select(func.count(Planet.id))) == 3
    assert "Planets        : 3" in capsys.readouterr().out
