# 運用ガイド（国際情勢 × BTC/GOLD/OIL）

## 1. 目的

本エージェントは、地政学イベントを定量化し、
BTC・GOLD・OILの執行判断を補助します。

## 2. 実運用サイクル（推奨）

1. **イベント更新**: 直近ニュースをJSONに追加
2. **価格更新**: 終値CSVを更新
3. **戦略実行**: `agent.py run` でレポートを生成
4. **アラート転送**: `alerts` を通知基盤へ送信
5. **執行判断**: `strategy` の action と position_size をレビュー

## 3. 重要な見るべき項目

- `impact_scores`: 地政学ドライバーの方向性
- `market_features.trend_strength`: 価格トレンドの強弱
- `market_features.volatility`: 直近変動率
- `strategy.position_size_pct`: リスク調整後の推奨サイズ

## 4. アラート運用ルール

- `IMPACT/MEDIUM`: ヘッジ比率見直し
- `IMPACT/HIGH`: 新規建て抑制、緊急レビュー
- `VOLATILITY/MEDIUM`: 建玉圧縮、SLを近づける

## 5. パラメータ調整のコツ

- 反応を速くする: `event_half_life_hours` を短く
- ノイズを減らす: `buy_threshold`/`sell_threshold` を絶対値で拡大
- 保守運用: `max_position_pct` を下げる

## 6. 注意事項

- 本実装はルールベースであり、万能ではありません
- 発注前に流動性・スプレッド・約定可能性を確認してください
- 重大イベント時は人間の最終判断を必須としてください

