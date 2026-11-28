---
name: spring-gala-visual-design
description: 新春年會視覺設計系統。Create or revise elegant, playful, readable corporate gala visuals including event covers, game rules, flow diagrams, prize announcements, and food or queue signs. Use when asked for 年會、春酒、尾牙、抽獎、頒獎、團體遊戲、領取動線 or matching an approved gala graphic.
metadata:
  version: "2.4.0"
  language: zh-TW
---
# 新春年會視覺設計系統
Spring Gala Visual Design System

本文件的 G0–G4 是唯一權威執行流程。歷史參考章節不得覆寫本版。優先順序：平台安全、使用者當下明確要求、資訊正確性、實際可讀性、原圖保留與系列一致、美感。

## 核心設計偏好
典雅而不失可愛，暖米白底、香檳金、柔和光影、低裝飾密度。正式文字優先細明體／明體，真實字型無法確認時揭露替代。酒紅金個人獎、藍金團體獎；局部色彩區分關卡。預設不用桂冠、驚嘆放射圖示、過多星芒、彩帶與強光；指定保留則僅保留指定組數。不自行新增祝福、規則、生肖、節慶意象、公司、日期、地點、數字或貨幣。繁體中文（臺灣）、品牌與指定文字逐字保留。資訊優先於插畫。投影字體清楚；系列以最新確認母版為準。年度事實與長期偏好分離。

## 唯一執行順序
### G0 — 任務隔離
先辨識新作、原檔重用、局部修改或系列新作。建立唯一任務 ID、精確文案、數字、順序、尺寸、張數、風格、參考圖及系列 ID。修改必須取得實際原圖；記錄 editable、locked、dependent。參考圖在生成、輸出檢查及審查時須重新核對實際檔案摘要。多張獨立任務分開編譯及生成；僅明確要求才合併。平台支援時使用真正獨立的模型請求，僅傳當前 prompt、指定參考，不傳 QA 報告或其他任務。選用 [任務閘門](scripts/task-gate.py) 與 [生成適配](scripts/generation-adapter.py)。無法隔離則 not_verified，不假稱原生模型已受控。
### G1 — 需求與資料
選擇 [母版](references/templates.md) 與 [設計規範](references/design-system.md)，依 [資料契約](schemas/design-request.schema.json) 驗證必要及禁止欄位、金額分項、名次重疊、方向、尺寸、印刷與內容完整性。由任務推導適用性：edit 欄位決定修改，series_id、參考圖或多張使系列一致性適用。預設 zh-TW；保守語文檢查阻擋疑似簡體／非臺灣用語，不自動改寫原文；特定名稱、引文可明確列逐欄原文例外及理由。無完整語文審查不能宣稱驗證。只缺關鍵資訊才詢問。
### G2 — 生成與實際成品檢查
按能力選擇原生圖像、混合渲染、可控排版、私有原圖重用／局部補丁或文字規格。原檔重用不冒稱重新生成；扁平 PNG 不冒稱分層。精確文案優先分離插畫及文字、實際字型量測，拒絕缺字、溢出或難辨識字級。候選不等於已批准母版。實際檢視每張圖：題材、逐字文字、金額、數量、順序、圖示、配色、裝飾、字型、可見性、比例、DPI、影片空白及張數。投影預設 16:9，印刷按紙張與 DPI；不得拉伸裁切。放大揭露有效來源解析度。原生跑題或擅加活動事實為 Critical；阻擋、有限重試、切換備援，不冒稱成功。若工具直接顯示錯圖，立即標草稿並更正錯誤資訊。
### G3 — 品質審查與回歸
依 [評分](references/evaluation-rubric.md)、[缺失分級](references/defect-classification.md)、[回歸](references/regression-testing.md) 執行。權重 30/20/15/15/10/10，適用維度最低分 100/90/85/85/90/100；未四捨五入總分≥90、Critical/Major 零、必要檢查皆 pass。僅實際不適用的系列／修改維度可 N/A；未驗證為 not_verified。修改須同時驗證預期新值、確實改動、全部鎖定欄位、真實字型、成品及可信區域。設計與審查分離；單 Agent 誠實標 self-review。評分須有具體證據，已解決重大缺失須有修復證據。
### G4 — 證據與交付
逐張綁定任務、實際參考圖、成品摘要、版本、QA 報告及可信審查紀錄。政策計分通過不等於交付；外部可信摘要只證明相符，不證明審查真實性。無可信證據則 not_verified，不冒稱獨立審查或使用者批准。系列逐張審查再驗整組順序、張數與一致性；不得一份報告代替多張。使用者拒絕不得發布。交付指定格式，能力不足時明示未驗收草稿或規格。僅明確確認才登錄 approved master。公開包不得含私有素材、活動資料或未授權字型。不擅自安裝工具、使用付費 API 或公開資料。

## 工具能力適配
核心技能平台、模型與工具中立；程式為選用依賴。圖像工具可用則按規範生成；程式可用則採 SVG/PNG/PPTX 等可控排版；僅文字則交付設計規格並明示未出圖。不可用靜態圖假裝影片可播放或可編輯。跨 Agent 原生生成、確定性渲染及原檔重用分開統計，不能用單元測試取代美感與使用者驗收。

## 按需載入
- [設計系統](references/design-system.md)、[標準版型](references/templates.md)、[偏好及反面案例](references/preferences-and-anti-patterns.md)
- [新版執行細節](references/execution-v24.md)、[強化規範](references/hardening-v23.md)、[驗收清單](references/quality-checklist.md)
- [混合渲染](references/hybrid-rendering.md)、[分層](references/layered-rendering.md)、[私有母版](references/master-registry.md)、[高擬真路由](references/fidelity-routing.md)
- [跨 Agent](references/agent-portability.md)、[原生生成測試](references/native-generation-benchmark.md)、[回饋](references/feedback-protocol.md)、[工具](scripts/README.md)
