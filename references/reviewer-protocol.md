# 設計者與審查者分離

Designer 負責需求清單、版型、生成及修正。Reviewer 使用相同的原始需求、鎖定清單、母版與實際輸出獨立比對；先查事實再評美感，不以 Designer 的主觀分數為依據。

- 多 Agent 環境：若有授權及能力，交由另一 Agent 審查，標 independent-agent；不等同獨立人類第三方認證。
- 單 Agent 環境：切換審查角色，重新讀原始要求及實際圖片，標 self-review。
- 人工審查：只有實際收到審查結果才標 human-review。
- 不支援視覺檢查：標 not_verified；可提供未驗收草稿或設計規格，不能冒充完成。
- 記錄每個評分的證據與具體缺失；Reviewer 不得擅自變更需求或降低硬規則。修正由 Designer 執行，再審查最新版本。
- 報告應有 artifact_id、skill_version、review_type、關卡、各維度分數及證據、缺失、驗證狀態、修正次數與 user_approval；資料不應預設為 pass，或未經同意公開。
- 平常可簡潔交付成品；使用者要求時提供報告。若未通過或有限制，交付時必須說明。
