import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
from datetime import datetime, timezone
from agent import GeoMacroAgent, run


def _load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def test_compute_impact_scores_recency_decay():
    config = _load_json("config.default.json")
    agent = GeoMacroAgent(config)
    now = datetime(2026, 4, 8, 12, 0, 0, tzinfo=timezone.utc)

    events = [
        {
            "timestamp": "2026-04-08T11:00:00Z",
            "title": "OPEC export cut",
            "summary": "",
            "region": "ME",
            "tags": "opec, export cut",
            "severity": 1.0,
        },
        {
            "timestamp": "2026-04-06T11:00:00Z",
            "title": "OPEC export cut",
            "summary": "",
            "region": "ME",
            "tags": "opec, export cut",
            "severity": 1.0,
        },
    ]

    scores = agent.compute_impact_scores(events, now_utc=now)
    assert scores["OIL"] > 0


def test_run_generates_report(tmp_path: Path):
    out_file = tmp_path / "report.json"
    report = run(
        Path("examples/events.sample.json"),
        Path("examples/prices.sample.csv"),
        Path("config.default.json"),
        out_file,
    )
    assert "impact_scores" in report
    assert "market_features" in report
    assert "strategy" in report
    assert out_file.exists()
