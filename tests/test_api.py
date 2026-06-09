"""Smoke tests against the FastAPI app using a TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_health(client: TestClient):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_summary_shape(client: TestClient):
    r = client.get("/summary")
    assert r.status_code == 200
    body = r.json()
    for k in ["n_trades", "realized_pnl", "unrealized_pnl", "total_pnl", "pair"]:
        assert k in body
    # MTM final must equal realized + unrealized (reconciliation invariant)
    assert body["mtm_final"] == pytest.approx(body["total_pnl"], rel=1e-6)


def test_position_and_pnl_shapes(client: TestClient):
    rp = client.get("/position?points=120").json()
    rl = client.get("/pnl?points=120").json()
    assert len(rp["timestamps"]) == len(rp["inventory_M"]) == len(rp["mid"])
    assert len(rl["timestamps"]) == len(rl["mtm"])


def test_markout_endpoint(client: TestClient):
    r = client.get("/markout").json()
    assert "by_client" in r and "overall" in r
    assert isinstance(r["by_client"], list) and len(r["by_client"]) >= 1


def test_clients_segments(client: TestClient):
    r = client.get("/clients?horizon_sec=5&benign_threshold_bps=0.1&toxic_threshold_bps=0.1").json()
    segments = {row["segment"] for row in r["clients"]}
    # Our planted population produces all three segments
    assert segments.issuperset({"toxic", "benign"})


def test_skew_curve(client: TestClient):
    r = client.get("/skew?aggressiveness_pips=1.0&inventory_cap=5000000&half_spread_pips=0.5").json()
    n = len(r["inventory_M"])
    assert n == len(r["bid_pips_vs_mid"]) == len(r["ask_pips_vs_mid"]) == 120
    # The ask should be HIGHER than the bid at every inventory level
    for b, a in zip(r["bid_pips_vs_mid"], r["ask_pips_vs_mid"]):
        assert a > b


def test_backtest_runs(client: TestClient):
    r = client.get("/backtest").json()
    runs = r["runs"]
    labels = [row["label"] for row in runs]
    assert labels == ["none", "mild", "moderate", "aggressive", "max"]
    # No skew should produce the highest peak |inventory|
    peak_none = next(row for row in runs if row["label"] == "none")["max_abs_inventory"]
    peak_max  = next(row for row in runs if row["label"] == "max")["max_abs_inventory"]
    assert peak_none > peak_max
