"""``classifier_config`` and ``GET /v1/config`` (W5-2)."""

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import config_store
from app.config import Settings
from app.db.models import ClassifierConfig
from app.main import create_app
from tests.helpers import auth_headers, insert_user, new_email
from tests.me.contract import assert_matches

SERVER_DIR = Path(__file__).resolve().parents[2]
CONTRACT = SERVER_DIR.parent / "contracts" / "openapi.yaml"


def _rules_1() -> dict[str, Any]:
    path = SERVER_DIR / "migrations" / "versions" / "0008_w5_admin.py"
    spec = importlib.util.spec_from_file_location("m0008", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seed: dict[str, Any] = module.RULES_1
    return seed


RULES_1 = _rules_1()


def add_version(client: TestClient, version: str, active: bool = False, **changes: float) -> int:
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        row = ClassifierConfig(version=version, thresholds={**RULES_1, **changes}, active=active)
        db.add(row)
        db.commit()
        return row.id


def test_names_are_the_contract_names_and_the_seed() -> None:
    schema = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["components"]["schemas"]
    names = schema["ClassifierConfig"]["properties"]["thresholds"]["required"]
    assert set(names) == set(config_store.THRESHOLD_BOUNDS) == set(RULES_1)
    assert config_store.check_thresholds(RULES_1)  # the seed passes its own bounds


def test_route_matches_contract() -> None:
    contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))["paths"]["/config"]["get"]
    served = create_app(Settings(env="dev", log_level="WARNING")).openapi()["paths"]
    get = served["/v1/config"]["get"]
    assert get["operationId"] == contract["operationId"] == "getClassifierConfig"
    assert set(get["responses"]) == set(contract["responses"])
    assert get["security"] == [{"bearerAuth": []}]


def test_get_config(client: TestClient) -> None:
    add_version(client, "rules-1", active=True)
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        headers = auth_headers(client.app, insert_user(db, new_email()))  # type: ignore[arg-type]
    assert client.get("/v1/config").status_code == 401
    response = client.get("/v1/config", headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "max-age=300"
    body = response.json()
    assert_matches(body, "ClassifierConfig")
    assert body == {"version": "rules-1", "thresholds": {k: float(v) for k, v in RULES_1.items()}}

    # Plan 9.3: a new version is live on the next GET, without a deploy; rollback likewise.
    new = add_version(client, "rules-2", stairs_vert_speed_max_mps=1.1)
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        config_store.activate(db, new)
    body = client.get("/v1/config", headers=headers).json()
    assert body["version"] == "rules-2"
    assert body["thresholds"]["stairs_vert_speed_max_mps"] == 1.1
    active = "SELECT version FROM classifier_config WHERE active ORDER BY id"
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        assert list(db.execute(text(active)).scalars()) == ["rules-2"]
        old = db.execute(text("SELECT id FROM classifier_config WHERE version = 'rules-1'"))
        config_store.activate(db, old.scalar_one())
    assert client.get("/v1/config", headers=headers).json()["version"] == "rules-1"


def test_one_active_row_enforced_by_the_database(client: TestClient) -> None:
    add_version(client, "rules-1", active=True)
    with pytest.raises(IntegrityError):
        add_version(client, "rules-2", active=True)
    with pytest.raises(IntegrityError):
        add_version(client, "rules-1")  # version is unique


def test_activate_unknown(client: TestClient) -> None:
    with (
        client.app.state.sessionmaker() as db,  # type: ignore[attr-defined]
        pytest.raises(LookupError),
    ):
        config_store.activate(db, 12345)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"stairs_vert_speed_min_mps": 0.0}, "between"),
        ({"stairs_vert_speed_max_mps": -1.0}, "between"),
        ({"stairs_window_max_s": 10_000.0}, "between"),
        ({"stairs_steps_per_m_min": float("nan")}, "between"),
        ({"stairs_steps_per_m_min": 11.0}, "below"),
        ({"stairs_window_min_s": 180.0}, "below"),
        ({"elevator_steps_per_m_max": True}, "number"),
        ({"elevator_steps_per_m_max": "1"}, "number"),
        ({"extra": 1.0}, "exactly"),
    ],
)
def test_bounds_refused(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        config_store.check_thresholds({**RULES_1, **changes})


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"min_ascent_m": 1.9}, "between"),
        ({"max_ascent_m": 121.0}, "between"),
        ({"min_ascent_m": 10.0, "max_ascent_m": 10.0}, "below"),
        ({"min_ascent_m": "3"}, "number"),
    ],
)
def test_optional_bounds_refused(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        config_store.check_thresholds({**RULES_1, **changes})


def test_optional_thresholds_accepted() -> None:
    """Contract 0.11.0: min_ascent_m and max_ascent_m are optional, one or both."""
    both = config_store.check_thresholds({**RULES_1, "min_ascent_m": 3, "max_ascent_m": 60.0})
    assert both["min_ascent_m"] == 3.0 and both["max_ascent_m"] == 60.0
    only_min = config_store.check_thresholds({**RULES_1, "min_ascent_m": 2.0})
    assert "max_ascent_m" not in only_min
    assert "min_ascent_m" not in config_store.check_thresholds(dict(RULES_1))


def test_missing_name_refused() -> None:
    values = dict(RULES_1)
    del values["stairs_window_max_s"]
    with pytest.raises(ValueError, match="exactly"):
        config_store.check_thresholds(values)


def test_seeded_by_migration(make_app: Callable[..., TestClient]) -> None:
    # ``clean`` truncates the seed; this checks the migration's own row through a downgrade.
    from alembic import command

    from tests.conftest import alembic_config

    cfg = alembic_config()
    command.downgrade(cfg, "0008_w5_admin-1")  # the revision before 0008
    command.upgrade(cfg, "head")
    client = make_app()
    with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
        config = config_store.current_config(db)
    assert config.version == "rules-1"
    assert config.thresholds == {k: float(v) for k, v in RULES_1.items()}
