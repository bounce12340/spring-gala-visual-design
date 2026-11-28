---
name: spring-gala-visual-design
description: 新春年會視覺設計系統。Create or revise elegant, playful, readable corporate gala visuals including event covers, game rules, flow diagrams, prize announcements, and food or queue signs. Use when asked for 年會、春酒、尾牙、抽獎、頒獎、團體遊戲、領取動線 or matching an approved gala graphic.
metadata:
  version: "2.3.0"
  language: zh-TW
---

# 新春年會視覺設計系統
Spring Gala Visual Design System

## 核心規則
- 典雅而不失可愛；簡潔而不失資訊完整。資訊優先於裝飾。
- 預設暖米白、低裝飾密度、柔和光影；局部主題色區隔各頁。不要以更多炫光代表更高級。
- 正式文字優先細明體／明體風格；確切字型需用合法可用字型與可控制文字的排版工具。不得假稱生成圖片使用了指定真實字型。
- 預設繁體中文（臺灣）。品牌名稱、使用者指定文字、數字、標點、順序不得擅改。
- 預設不使用桂冠、驚嘆式放射小圖示；如指定保留標題兩側，僅保留該兩組。避免大量星芒、彩帶、重描邊與強烈反光。
- 以最近一次使用者確認的圖為母版；只修改指定元素，未指定者鎖定。明確要求優先於預設風格。
- 不擅加祝福語、標語、規則、貨幣單位、獎金分配、參與人數或裝飾。
- 一張需求對應一張獨立成品；只有明確要求才合併。
- 年度內容與長期規範分離；不要將舊年度數據帶入新年度。

## 跨 Agent 執行原則
- 採用 Agent Skills 開放規格；不綁定特定模型、廠商、API、MCP 或外掛。根據當前環境實際提供的工具執行，不假設存在圖片工具、程式環境或檔案權限。
- 依 [跨平台能力適配](references/agent-portability.md) 選擇原生圖像、精確排版、程式繪圖或純文字設計規格。無法產出或驗收實際圖片時明確說明，不宣稱完成。
- 相對路徑均以技能根目錄為準；若平台不支援多檔技能，載入所需參考內容或使用自包含版本。

## 強制品質驗收（v1.2.0）
- 每張圖及每次修正必須經過 G1 生成前資料驗證、G2 生成後實際成品驗證、G3 交付前評分與回歸驗收。依 [品質關卡](references/quality-gates.md) 執行。
- 評分六維：資訊正確性 30、可讀性 20、風格 15、版面 15、系列一致性 10、修改精確性 10。僅真正不適用的系列／修改維度可排除並重新正規化；未驗證不等於不適用。依 [評分標準](references/evaluation-rubric.md) 記錄證據與扣分原因。
- 正式交付必須未四捨五入分數 ≥90、未解決 Critical=0、Major=0、必要驗證全部 pass 且實際圖像已檢視。[缺失分級](references/defect-classification.md) 一票否決優先於總分；不得捏造分數或證據。
- 依能力進行獨立 Agent 審查或自我審查，並誠實標示。[審查流程](references/reviewer-protocol.md)；[回歸檢查](references/regression-testing.md) 每次修正後重做。
- 可按 [報告格式](schemas/qa-report.schema.json) 內部記錄；選用程式見 [工具說明](scripts/README.md)，不需安裝即可按規範人工執行。分數計算程式不代表實際視覺驗證。
- 無法檢視或必要項目未驗證，標 not_verified；有已知錯誤則 fail。兩者都不得宣稱正式交付合格。使用者確認與 Agent 驗收獨立；僅使用者確認才標 approved。
- 持續沉澱依 [回饋規範](references/feedback-protocol.md) 執行，不將一次性年度內容變成永久偏好，不未經授權修改或公開 repository。

## 可重現視覺與混合式渲染（v1.3.0）
- 先鎖定當前任務類型、逐字文案、數字、圖示、母版與輸出數量。不得因技能名稱自動添加生肖、梅花、燈籠、公司、時間或地點。
- 使用 [設計參數](assets/design-tokens.json) 與 [SVG 候選母版](assets/templates/README.md) 作為可重現基礎，使用者已核准母版優先。
- 精確文字優先可控排版，插畫與文字分層；依 [混合式渲染](references/hybrid-rendering.md) 執行。無程式環境可依規範手動操作。
- 生成後核對完整內容契約；題材錯置或擅加活動事實屬 Critical，不得交付。候選母版不等同核准成品。

## 系統驗證與確定性備援（v2.0.0）
- 精確文字優先以 [SVG 候選母版](assets/templates/README.md) 及可控排版完成。選用 [文字渲染工具](scripts/render-template.py) 要求所有欄位完整且拒絕多餘欄位、錯誤母版、超長文字；仍必須實際目視檢查，不得把解析成功當成成品合格。
- 按 [系統驗證](references/system-verification.md) 分層執行：A 結構與程式、B 確定性輸出與視覺、C 跨 Agent 實測。A 不可取代 B/C。CI 與封裝均選用，不綁定特定模型。
- 每次生成後先驗證任務身份（題材、母版、內容清單、張數），不符合直接阻擋。若同次請求有多張圖，須分別固定內容契約，不可混用提示或生成無關活動封面。
- 如平台工具直接將未驗收圖顯示給使用者，立即標示為草稿及指出缺失；不得將它稱為合格成品。必要時切換確定性排版，仍需符合用戶指定的輸出媒介。
- [封裝工具](scripts/build-package.py) 以固定白名單產生完整 ZIP 與單檔指令；私人素材及真實年度資料不得進入公開包。僅使用者明確批准才能更新正式母版。

## 分層渲染與自適應排版（v2.1.0）
- 既有使用者確認原圖優先；沒有真正可編輯原始檔時，不冒稱已取得分層母版。依 [母版登錄](references/master-registry.md) 管理私有參考與批准狀態。
- [半立體候選母版](assets/layered/README.md) 提供獎金及遊戲規則；背景、插畫與文字分層。選用 [量測渲染器](scripts/render-layered.py) 以真實可用字型測量，保留原文、自然換行、拒絕缺字和超出最小字級的文字。規範見 [分層渲染](references/layered-rendering.md)。不以字元數直接推定字寬。
- 若是修改，先固定背景與版面 SHA-256、字型、鎖定欄位及允許修改的安全盒；有 PNG 時可驗證盒外像素。只有實際比較才可說精確保留。
- 質感與原系列一致性仍需目視驗收。候選不等於批准，程式測試不等於原生生成測試；若工具不可靠，明確標示 not_verified 並換方法。未驗收草稿不得宣稱合格。
- 新版選用工具不增加核心技能必須依賴；無法量測／渲染則採能力分流及人工審查。跨 Agent 驗證須各自有證據。


## 高擬真重現與私有母版（v2.2.0）
- 先判斷重取同一成品、原圖局部修改、同系列新圖或新設計。依 [重現路由](references/fidelity-routing.md) 選擇。相同需求且使用者指定原檔重用時，核對完整內容、SHA-256、版型及尺寸，明示原檔重用，不冒稱新生成。
- 優先使用已確認分層母版。扁平歷史 PNG 不冒稱可編輯；需改字時先準備及目視確認指定區域補丁，再以 [私有原圖工具](scripts/replay-master.py) 驗證盒外 RGBA 像素不變。補丁的文字、美感、批准證據仍需審查；候選不得自行標 approved。
- [原創立體素材庫](assets/premium/README.md) 含六種獨立 SVG 圖示，已融入兩款公開候選母版。保持低裝飾密度與原系列優先；素材層與文字層仍分開。
- 依 [原生生成基準](references/native-generation-benchmark.md) 分開統計原檔重用、確定性渲染與原生生成。未實測的 Agent 不標通過。G1–G3、90 分及 Critical/Major 阻擋規則維持不變。

## 生成可靠性與可信驗收（v2.3.0）
- 依 [強化規範](references/hardening-v23.md) 增加 G0 任務隔離與 G4 證據綁定；既有 G1–G3 保留。
- 依任務專屬資料契約檢查，逐字保留指定內容。選用 [任務閘門](scripts/task-gate.py) 及 [動態候選渲染](scripts/render-adaptive.py)，實際驗證輸出尺寸、張數、DPI、內容與版面。
- 各適用評分最低門檻為資訊100、可讀性90、風格85、版面85、系列90、修改100，總分至少90；Critical/Major 阻擋。計分通過不是證據通過。只有獨立可信審查紀錄綁定成品及任務方可正式交付；使用者拒絕不得發布。
- 回歸必須包含預期新值、完整鎖定元素、可信母版區域及真實 PNG。不得用兩張無關圖、過期報告或未驗證雜湊宣稱通過。
- 原生模型隔離、生成美感、跨 Agent 實測及使用者批准仍需個別證據，不能由軟體測試代替。

## 執行順序
1. G1：判斷用途（投影、印刷、社群等）及建立內容清單。優先使用當前需求和指定圖，只有缺少會實質改變成品的資訊才詢問。
2. 選擇母版，讀取 [設計系統](references/design-system.md) 與 [標準版型](references/templates.md) 的相關章節。
3. 對修改任務，先區分 locked / editable / dependent 元素；讀取 [工作流程](references/workflows.md)。
4. 依工具能力執行圖片生成或修改。密集或精確文字優先考慮圖像與排版分離；若工具不能編輯局部，不保證像素級不變。
5. G2：實際檢查輸出，對照 [驗收規範](references/quality-checklist.md)。錯誤應修正；無法修正則明確指出，不把草稿描述為完成品。
6. G3：完成評分、缺失分級與回歸驗收，通過後交付所需尺寸與格式；多張圖逐張驗收。使用者未要求分析時，交付簡潔。

## 延伸資料
- [內容資料範例](examples/annual-event.yaml)：虛構數據，不得視為真實活動資訊。
- [偏好與反面案例](references/preferences-and-anti-patterns.md)
- [素材管理](assets/README.md)：使用者確認的參考圖應留在可授權使用的位置。
- [驗收測試情境](tests/acceptance-cases.md)

## 優先順序
平台與安全規則 > 使用者明確要求 > 資訊正確性 > 實際使用與閱讀性 > 原圖保留與系列一致性 > 美學與創意。當修改與必要排版調整衝突時，僅進行最小必要調整並揭露實質差異。
