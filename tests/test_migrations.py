from hroshyky.core.config import Settings
from tests.conftest import alembic


def test_models_and_migrations_agree(settings: Settings) -> None:
    result = alembic("check")

    assert result.returncode == 0, result.stdout + result.stderr


def test_migrations_can_be_rolled_back(settings: Settings) -> None:
    for step in (("downgrade", "base"), ("upgrade", "head")):
        result = alembic(*step)
        assert result.returncode == 0, result.stderr
