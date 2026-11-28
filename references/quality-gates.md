> Historical v2 implementation notes. For new managed runs, use [Workflow v3](workflow-v3.md). These notes do not authorize delivery or override the current SKILL.md.

# 三道品質驗收關卡（Quality Gates）

本規範適用每張圖片、每次修改及每組系列。不得將提示詞、生成成功訊息、檔名或預覽的存在視為成品已驗收。

| 關卡 | 必要檢查 | 通過條件 |
|---|---|---|
| G1 生成前 | 最新內容基準、逐字清單、數字／明細、名次、順序、尺寸、輸出數量、修改鎖定範圍、實際工具能力 | 必要資料一致且足夠；不自行補造 |
| G2 生成後 | 實際圖像逐項比對、字體／可讀性、圖示語意、位置、尺寸、遺漏／多餘項目 | 所有必要項目已檢視，無未處理 Critical 或 Major |
| G3 交付前 | 評分、缺失分級、回歸檢查、系列一致性、檔案及輸出數量、最終版與需求對照 | 原始未四捨五入評分 ≥90、Critical=0、Major=0、全部必要驗證 pass，實際成品已檢視 |

## 判定
- pass：有證據且符合；fail：有證據且不符合；not_verified：未查證或能力不足；not_applicable：確實不適用，附理由。
- 核心內容、可讀性、風格、版面、檔案與實際視覺檢查不得以 N/A 跳過。系列比較、修改回歸等僅在沒有相應需求時可 N/A。
- 任一必要驗證 not_verified，禁止標示合格。已知 fail 優先列為不通過；無已知 fail 但有未驗證項目，標示尚未驗收。
- 成品需重新修正時，依缺失返回 G1/G2，重新執行 G3；不可只複用上一版分數。
- 重複文字／金額錯誤時切換可控文字排版或局部編輯；依工具成本與可行性設定有限重試（建議同方法最多兩次修正，再改方法）。無法完成則明示限制及草稿狀態，不冒充合格品。
- 系列每張獨立驗收；整組須確認數量、順序、一致性及全部單張合格。
- Agent 驗收通過與使用者確認滿意是兩個狀態，只有使用者明確確認才能標 approved master。

詳見 [評分](evaluation-rubric.md)、[缺失分級](defect-classification.md)、[審查](reviewer-protocol.md)、[回歸](regression-testing.md)。

## v2.3 補充
G1–G3 仍有效，增加 G0 與 G4、單項門檻與實際成品證據綁定；依 [強化規範](hardening-v23.md) 執行。
