> Historical v2 implementation notes. For new managed runs, use [Workflow v3](workflow-v3.md). These notes do not authorize delivery or override the current SKILL.md.

# v2.4 執行與驗收完整性
SKILL.md 為唯一權威流程，歷史章節不得覆寫。
- 適用性從任務推導；修改需實際參考圖，含參考、series_id 或多輸出時系列適用。生成、輸出檢查、綁定、驗證 attestation 皆須實際參考圖。
- 各模板有欄位白名單；流程目前僅支援左至右。不能忽略其他方向要求。
- 語文採保守詞／字檢查，無命中也僅 not_verified；指定原文以 language.exceptions 的 path/text/reason 保留，或明確選 verbatim。不得自動改字。
- generation-adapter.prepare 傳當前 prompt、任務摘要、參考 bytes、畫布、張數；invoke 只呼叫宿主明確提供的已授權 provider callable。宿主須真正用新請求；回應須相同 task_sha256 與實際檔案。沒有內建模型服務，不保證任意模型遵循隔離。
- split_batch 為每個獨立需求編譯唯一任務；inspect_batch 核對順序、身份、張數、重複圖檔、參考及尺寸。逐張 QA/G4 與系列美感另行審查。
- 原生生成、完整語文、可信審查身分及高擬真風格，仍須實際證據。
