#!/usr/bin/env python3
"""Geo-Macro agent for BTC, GOLD, OIL.

Production-oriented rule engine:
1) Parse geopolitical events and compute recency-decayed impact scores.
2) Compute trend and volatility features from price history.
3) Fuse impact + trend into strategy actions with risk controls.
4) Generate deduplicated alerts with severity and operator actions.
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from math import exp, sqrt
from pathlib import Path
from statistics import fmean
from typing import Any

ASSETS = ("BTC", "GOLD", "OIL")


@dataclass
class MarketFeatures:
    short_ma: float
    long_ma: float
    trend_direction: str
    trend_strength: float
    volatility: float


class GeoMacroAgent:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.keyword_weights: dict[str, dict[str, float]] = config["keyword_weights"]
        self.alert_thresholds: dict[str, float] = config["alert_thresholds"]
        self.strategy: dict[str, Any] = config["strategy"]
        self.risk: dict[str, Any] = config["risk"]
        self.validate_config()

    def validate_config(self) -> None:
        required = ["short_window", "long_window", "keyword_weights", "alert_thresholds", "strategy", "risk"]
        missing = [k for k in required if k not in self.config]
        if missing:
            raise ValueError(f"Missing required config keys: {missing}")
        if int(self.config["short_window"]) >= int(self.config["long_window"]):
            raise ValueError("short_window must be smaller than long_window")

    def _parse_iso_ts(self, ts: str) -> datetime:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)

    def _recency_weight(self, timestamp: str, now_utc: datetime) -> float:
        half_life_hours = float(self.strategy.get("event_half_life_hours", 24.0))
        dt = self._parse_iso_ts(timestamp)
        age_hours = max(0.0, (now_utc - dt).total_seconds() / 3600)
        return exp(-age_hours / half_life_hours)

    def compute_impact_scores(
        self, events: list[dict[str, Any]], now_utc: datetime | None = None
    ) -> dict[str, float]:
        scores = {asset: 0.0 for asset in ASSETS}
        now_utc = now_utc or datetime.now(timezone.utc)

        for event in events:
            text = " ".join(
                str(event.get(k, "")) for k in ("title", "summary", "region", "tags")
            ).lower()
            severity = float(event.get("severity", 1.0))
            recency = self._recency_weight(str(event.get("timestamp", now_utc.isoformat())), now_utc)

            for keyword, weights in self.keyword_weights.items():
                if keyword.lower() in text:
                    for asset in ASSETS:
                        scores[asset] += float(weights.get(asset, 0.0)) * severity * recency

        return {k: round(v, 4) for k, v in scores.items()}

    def compute_market_features(
        self, price_rows: list[dict[str, str]], short_window: int, long_window: int
    ) -> dict[str, MarketFeatures]:
        per_asset: dict[str, list[float]] = {asset: [] for asset in ASSETS}

        for row in price_rows:
            asset = row["asset"].upper()
            if asset in per_asset:
                per_asset[asset].append(float(row["close"]))

        result: dict[str, MarketFeatures] = {}
        for asset, closes in per_asset.items():
            if len(closes) < long_window:
                raise ValueError(
                    f"Not enough rows for {asset}: {len(closes)} < long_window({long_window})"
                )

            short_ma = fmean(closes[-short_window:])
            long_ma = fmean(closes[-long_window:])
            trend_strength = (short_ma - long_ma) / long_ma
            if trend_strength > 0:
                trend_direction = "UP"
            elif trend_strength < 0:
                trend_direction = "DOWN"
            else:
                trend_direction = "FLAT"

            returns = []
            start = len(closes) - long_window + 1
            for i in range(start, len(closes)):
                prev = closes[i - 1]
                curr = closes[i]
                returns.append((curr - prev) / prev)

            mu = fmean(returns)
            variance = fmean([(r - mu) ** 2 for r in returns])
            volatility = sqrt(variance)

            result[asset] = MarketFeatures(
                short_ma=round(short_ma, 6),
                long_ma=round(long_ma, 6),
                trend_direction=trend_direction,
                trend_strength=round(trend_strength, 6),
                volatility=round(volatility, 6),
            )
        return result

    def make_strategy(
        self, impacts: dict[str, float], features: dict[str, MarketFeatures]
    ) -> dict[str, dict[str, Any]]:
        alpha = float(self.strategy.get("impact_weight", 0.6))
        beta = float(self.strategy.get("trend_weight", 0.4))
        buy_th = float(self.strategy.get("buy_threshold", 0.25))
        sell_th = float(self.strategy.get("sell_threshold", -0.25))

        risk_target_vol = float(self.risk.get("target_volatility", 0.015))
        max_position = float(self.risk.get("max_position_pct", 0.2))
        min_position = float(self.risk.get("min_position_pct", 0.03))

        strategy: dict[str, dict[str, Any]] = {}

        for asset in ASSETS:
            impact = impacts[asset]
            feat = features[asset]
            combined_score = alpha * impact + beta * (feat.trend_strength * 100)

            if combined_score >= buy_th:
                action = "BUY"
            elif combined_score <= sell_th:
                action = "SELL"
            else:
                action = "HOLD"

            raw_pos = risk_target_vol / max(feat.volatility, 1e-9)
            position_size_pct = max(min_position, min(max_position, raw_pos))
            if action == "HOLD":
                position_size_pct = 0.0

            stop_loss_pct = round(max(0.005, feat.volatility * 2.0), 4)
            take_profit_pct = round(max(0.01, feat.volatility * 3.5), 4)

            confidence = min(0.95, 0.5 + min(abs(combined_score), 2.0) / 4)

            strategy[asset] = {
                "action": action,
                "confidence": round(confidence, 2),
                "position_size_pct": round(position_size_pct, 4),
                "stop_loss_pct": stop_loss_pct,
                "take_profit_pct": take_profit_pct,
                "combined_score": round(combined_score, 4),
                "rationale": (
                    f"impact={impact:.4f}, trend_strength={feat.trend_strength:.4f}, "
                    f"volatility={feat.volatility:.4f}"
                ),
            }

        return strategy

    def generate_alerts(
        self, impacts: dict[str, float], features: dict[str, MarketFeatures], strategy: dict[str, dict[str, Any]]
    ) -> list[dict[str, Any]]:
        alerts: list[dict[str, Any]] = []
        vol_mult = float(self.alert_thresholds.get("volatility_multiplier", 1.5))

        for asset in ASSETS:
            impact_abs = abs(impacts[asset])
            impact_threshold = float(self.alert_thresholds.get(asset, 5.0))
            vol_threshold = float(self.risk.get("target_volatility", 0.015)) * vol_mult

            if impact_abs >= impact_threshold:
                sev = "HIGH" if impact_abs >= impact_threshold * 1.5 else "MEDIUM"
                alerts.append(
                    {
                        "asset": asset,
                        "type": "IMPACT",
                        "severity": sev,
                        "message": (
                            f"{asset}: impact={impact_abs:.4f} >= {impact_threshold}, "
                            f"action={strategy[asset]['action']}"
                        ),
                        "operator_action": "Re-check geopolitical headlines and hedge exposure.",
                    }
                )

            if features[asset].volatility >= vol_threshold:
                alerts.append(
                    {
                        "asset": asset,
                        "type": "VOLATILITY",
                        "severity": "MEDIUM",
                        "message": (
                            f"{asset}: volatility={features[asset].volatility:.4f} >= {vol_threshold:.4f}"
                        ),
                        "operator_action": "Reduce position size and tighten stop-loss.",
                    }
                )

        deduped: list[dict[str, Any]] = []
        seen = set()
        for alert in alerts:
            key = (alert["asset"], alert["type"], alert["severity"])
            if key not in seen:
                seen.add(key)
                deduped.append(alert)

        return deduped


def read_events(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("events must be a JSON array")
    return data


def read_prices(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        if "asset" not in row or "close" not in row:
            raise ValueError("prices CSV must include 'asset' and 'close' columns")
    return rows


def read_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def run(events_path: Path, prices_path: Path, config_path: Path, output_path: Path) -> dict[str, Any]:
    config = read_config(config_path)
    agent = GeoMacroAgent(config)

    events = read_events(events_path)
    prices = read_prices(prices_path)

    impacts = agent.compute_impact_scores(events)
    features = agent.compute_market_features(
        prices,
        short_window=int(config["short_window"]),
        long_window=int(config["long_window"]),
    )
    strategy = agent.make_strategy(impacts, features)
    alerts = agent.generate_alerts(impacts, features, strategy)

    report = {
        "impact_scores": impacts,
        "market_features": {k: vars(v) for k, v in features.items()},
        "strategy": strategy,
        "alerts": alerts,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    return report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Geo-Macro agent for BTC/GOLD/OIL")
    sub = p.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Run strategy calculation")
    run_p.add_argument("--events", required=True, type=Path)
    run_p.add_argument("--prices", required=True, type=Path)
    run_p.add_argument("--config", required=True, type=Path)
    run_p.add_argument("--output", required=True, type=Path)

    return p


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "run":
        report = run(args.events, args.prices, args.config, args.output)
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
