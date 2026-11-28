# 版本紀錄（Changelog）

## 3.0.1 — Standalone resource discovery and precise guarantees

- Added version-pinned package, source and schema locators to the standalone skill.
- Preserved local resource references as resolvable version-pinned links instead
  of leaving names that a fresh host could not locate.
- Clarified that reproducing source pixels does not independently verify the
  caller-supplied association between field names and edit-region coordinates.
- Revalidated the saved skill, deterministic release package and actual local
  artwork workflow without inferring native-model quality or user approval.

## 3.0.0 — Managed workflow architecture

- Replaced optional orchestration with one persistent Pipeline and shared CLI/API.
- Added immutable task/reference/candidate snapshots, SQLite states/events,
  optimistic concurrency, export recovery and exact evidence binding.
- Resolved source-to-target edit fields, default locks and mandatory pixel regression;
  measured edits reproduce source pixels with the actual renderer/font.
- Bound ordered batches to members and enforced whole-batch checks on member export,
  including identical decoded pixels hidden by metadata changes.
- Replaced caller-digest approval with labelled operator-recorded reviews;
  no reviewer authentication, independence or user approval is inferred.
- Separated wire schema from engine version, retained useful rendering utilities,
  and removed historical workflow concatenation from the active standalone skill.
- Added end-to-end, concurrency, recovery, CLI and extracted-package checks.
- Corrected interpretation of earlier null/incomplete-prompt native experiments.
  Software tests do not establish native-model accuracy or visual acceptance.

## 2.4.0 — 執行與驗收完整性
- 統一 G0–G4、任務適用性、參考強制驗證、模板欄位白名單。
- 新增保守語文檢查、宿主可接入的生成介面、批次身份與輸出驗證。
- 原生生成、可信審查與完整語文仍需實測；不以 mock 取代。

## 2.3.0 — 生成可靠性與品質驗收強化
- 嚴格資料契約、重複 JSON、巢狀鎖定、紙張與金額驗證。
- 單項最低分、缺失修復證據、政策計分與可信交付狀態分離。
- 實際字形重新量測、報告與成品比對、私有區域保護、封裝全路徑防連結、輸出失敗回收。
- 新增獨立任務編譯、成品證據閘門、動態候選 PNG 母版、負向測試。
- 原生工具是否遵守隔離指令、審查者證據真實性、美術品質及跨 Agent 能力仍須實測；不以雜湊代替目視。

## 2.2.0 — 高擬真重現與私有母版
- 新增私有原圖重用、完整內容契約、SHA-256 及局部補丁驗證。
- 新增六款原創立體向量素材並升級兩款分層候選母版。
- 區分原檔重用、確定性渲染、跨 Agent 原生生成；新增基準及測試。
- 保留真實字形量測、90 分門檻與重大缺失阻擋；未取得使用者批准的候選仍非正式母版。

## 2.1.0 — 分層母版與自適應排版
- 新增兩款半立體原創候選母版、真實字形量測、完整自動換行、SVG/PNG 及 layout evidence。
- 加入字形缺漏、文字溢出與跨題材攔截，及安全盒外像素回歸。
- 新增私有母版管理規範與長文測試；保留舊版八款母版及品質門檻。
- 候選版面與真正批准的原圖仍需視覺對照；未宣稱跨 Agent 原生生成通過。

## 2.0.0 — 完整視覺設計系統
- 新增 SVG 確定性文字渲染、任務內容契約、結構檢查、回歸單元測試及可重現封裝。
- 新增 CI、公開素材白名單、貢獻與安全規範。
- 明確區分程式測試、實際渲染審查、跨 Agent 原生生成實測；未完成不得標示通過。
- 原品質規範維持，程式工具為選用。

## 1.3.0 — 視覺素材與可重現性
- 新增 Design Tokens、八份可編輯 SVG 候選母版、混合式渲染規範及案例。
- 加入內容契約、跨案例污染防止及禁止自行添加節慶題材。
- 候選母版尚非使用者批准成品。

## 1.2.0 — 品質保證與評估機制版
- 新增三道品質關卡、100 分加權評分與 90 分交付門檻。
- Critical 一票否決，Major 阻擋交付；未驗證不得視為通過。
- 新增審查角色、回歸檢查、偏好沉澱與真實品質指標。
- 新增 JSON Schema、虛構報告、選用 Python 資料驗證及評分工具、單元測試與跨 Agent 驗收案例。
- 保持平台、模型及工具中立；影像品質仍需實際審查。未執行的測試不得標示通過。

## 1.1.0
- 明確採用 Agent Skills 開放規格及平台中立設計。
- 增加跨 Agent 安裝指引、工具能力分流與誠實交付規範。
- 保留原有視覺設計、母版、精確修改及驗收規則。
- 相容性依官方規格設計，尚未完成各平台實測。

## 1.0.0
- 初版：核心風格、六類母版、最小變更、系列一致性、品質驗收與跨年度管理。
- 公開範例採虛構資料，未包含私人或企業實際活動圖片。
