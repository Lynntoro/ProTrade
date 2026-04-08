# ProTrade Geo-Macro Agent

国際情勢（地政学）ニュースをトリガーに、**BTC / GOLD / OIL** への影響評価、トレンド戦略、リスク制御、アラート運用を一体化したプロ向けAIエージェントです。

## 機能

- 地政学イベント（JSON）から**時間減衰付きインパクトスコア**を計算
- 価格系列（CSV）から短期/長期MAと**トレンド強度・ボラティリティ**を算出
- インパクト×トレンドを合成して **BUY / SELL / HOLD** を判定
- リスク制御（ポジションサイズ、SL/TP）を自動提案
- IMPACT / VOLATILITY の2種類のアラートを生成

## 構成

- `agent.py` : エージェント本体（CLI）
- `config.default.json` : シグナル重み、リスク、閾値設定
- `docs/OPERATIONS_JA.md` : 日本語の運用ガイド
- `examples/events.sample.json` : サンプルイベント
- `examples/prices.sample.csv` : サンプル価格

## 実行

```bash
python3 agent.py run \
  --events examples/events.sample.json \
  --prices examples/prices.sample.csv \
  --config config.default.json \
  --output out/report.json
```

## 出力 `report.json`

- `impact_scores`: 資産別の地政学インパクト
- `market_features`: MA・トレンド強度・ボラティリティ
- `strategy`: action/confidence/position_size/SL/TP
- `alerts`: IMPACT/VOLATILITYアラート

## 次の拡張候補

- ニュースAPI連携（自動収集）
- Slack/Telegram通知連携
- バックテスト評価（PF/DD/Sharpe）
- LLMによるイベント要約と因果説明の強化

