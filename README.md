# 新春年會視覺設計系統

*Spring Gala Visual Design System* · v2.4.0

一套為企業新春年會、尾牙、春酒及相關活動設計的可重複使用 AI 技能（Agent Skill）。將實際設計與反覆修訂經驗整理為一致的視覺規範、標準版型、精確修改流程與交付驗收機制。

> 典雅而不失可愛，精緻而不過度華麗，簡潔而不失資訊完整。

## 跨 Agent 通用設計

本技能遵循 [Agent Skills 開放規格](https://agentskills.io/specification)，採用標準 YAML frontmatter 與 Markdown 指令，核心不依賴特定模型、圖片生成服務或外掛。

| AI Agent | 建議使用方式 |
|---|---|
| OpenAI Codex | 放入工作區 `.agents/skills/spring-gala-visual-design/` |
| Claude Code | 放入工作區 `.claude/skills/spring-gala-visual-design/` |
| GitHub Copilot | 放入工作區 `.github/skills/spring-gala-visual-design/` |
| Cursor | 放入工作區 `.agents/skills/` 或 `.cursor/skills/` 下同名目錄 |
| ChatGPT、Gemini 及其他 Agent | 依平台支援的技能匯入方式；不支援時提供核心文件及參考規範 |

上列為規格與官方文件導向的相容設計，尚未逐平台執行實際測試。圖片生成與精確編輯能力仍取決於代理可使用的工具。詳細能力分流與安裝原則見 [跨 Agent 相容性](references/agent-portability.md)。

## v1.2.0 品質保證與評估機制（Quality Assurance & Evaluation Edition）

本版將品質驗收提升為核心能力：生成前資料確認（G1）、生成後成品驗證（G2）、交付前品質評分（G3）。

| 評分維度 | 權重 |
|---|---:|
| 資訊正確性 | 30% |
| 文字可讀性 | 20% |
| 風格符合度 | 15% |
| 版面清晰度 | 15% |
| 系列一致性 | 10% |
| 修改精確性 | 10% |

正式交付須同時符合：未四捨五入分數 ≥90、未解決重大（Critical）與主要（Major）缺失均為零、必要驗證全部通過、實際圖像已檢視。不能以高分彌補金額或內容錯誤，未驗證亦不得算通過。無系列或修改需求時，僅排除對應維度並重新正規化權重。

設計與審查角色分離（可獨立 Agent 或自我審查）；每次修改後回歸檢查。品質評分是有證據的審查判斷，並非自動化影像測量。Agent 驗收不等同使用者確認。

- [品質關卡](references/quality-gates.md)、[評分標準](references/evaluation-rubric.md)、[缺失分級](references/defect-classification.md)
- [審查流程](references/reviewer-protocol.md)、[回歸檢查](references/regression-testing.md)、[偏好沉澱](references/feedback-protocol.md)
- [品質報告 Schema](schemas/qa-report.schema.json)、[設計需求 Schema](schemas/design-request.schema.json)、[虛構品質報告](examples/qa-report.json)
- [選用驗證程式](scripts/README.md)、[跨 Agent 測試案例](tests/quality-benchmark.md)、[回歸案例](tests/regression-cases.md)

選用 Python 驗證工具可檢查結構化資料與計算分數，但不會自行檢視圖片或核實證據；不構成任何 Agent 的必要依賴。跨 Agent 實際影像測試尚未完成。

## v1.3.0 視覺素材與可重現性
新增 [Design Tokens](assets/design-tokens.json)、[八份可編輯 SVG 候選母版](assets/templates/README.md)、[混合式渲染](references/hybrid-rendering.md) 及 [視覺案例](references/visual-examples.md)。母版為原創簡化示例，非核准的實際年會素材。精確文案優先由排版工具處理，圖像模型負責插畫，禁止因技能名稱自動新增新春意象或活動資訊。

## v2.0.0 完整視覺設計系統
本版新增確定性 SVG 文字渲染、Skill 結構檢查、回歸單元測試、可重現白名單封裝與 GitHub Actions CI。核心技能依舊不依賴 Python、特定 Agent 或圖片 API。

### 選用工具
```sh
python -m pip install -r requirements-dev.txt
python scripts/validate-skill.py
python -m unittest discover -s tests -p 'test_*.py'
python scripts/render-template.py examples/render-prize.json prize.svg
python scripts/render-template.py examples/render-game.json game.svg
python scripts/build-package.py
```
輸出 `dist/SKILL.standalone.md` 與 `dist/spring-gala-visual-design.zip`（由封裝工具或 CI 建立）；SVG 欄位替換不等同實際圖片驗收。正式交付仍依 G1–G3 與 90 分門檻。
- [系統驗證](references/system-verification.md)
- [驗證矩陣](tests/verification-matrix.md)
- [工具使用說明](scripts/README.md)
- [貢獻規範](CONTRIBUTING.md)／[安全規範](SECURITY.md)

## v2.1.0 分層母版與長文字自適應
針對 v2.0.0 的視覺質感與長文字問題，新增兩款原創半立體分層候選 SVG、真實字形量測、自動換行、字形缺漏攔截、可編輯 SVG 與同字型 PNG 合成，以及指定欄位之外的像素回歸驗證。原本八款基礎母版仍保留。
- [半立體候選母版](assets/layered/README.md)／[分層渲染](references/layered-rendering.md)／[私有母版管理](references/master-registry.md)
- [驗證計畫](tests/visual-regression-v21.md)
- [選用工具與字型設定](scripts/README.md)
候選未經使用者批准；真正細明體需由合法字型提供，預設無內建字型。PNG 與 SVG 有不同渲染環境的相容性風險；正式品質驗收依原有 G1–G3、90 分及重大缺失門檻。

## v2.2.0 高擬真重現與私有母版
新增六款 [原創立體 SVG 圖示](assets/premium/README.md)，並融入既有分層獎金及遊戲候選母版。新增 [重現路由](references/fidelity-routing.md)、[私有原圖工具](scripts/replay-master.py) 與 [跨 Agent 原生生成基準](references/native-generation-benchmark.md)。相同需求可以經完整文案、來源雜湊及版本驗證後原檔重用；需要局部修改時，使用已準備的補丁並驗證指定區域外像素。工具不會自動辨識或生成補丁文字；必須目視驗收。重用不是重新生成；候選不是已批准。公開版不含真實公司素材與字型，私有素材由使用者自行管理。

## v2.3.0 生成可靠性與品質驗收強化
新增 G0/G4、任務專屬資料契約、獨立任務編譯、單項最低分數、成品雜湊綁定、可信審查紀錄、幾何安全與封裝保護、動態候選 PNG 渲染。詳見 [強化規範](references/hardening-v23.md) 與 [工具說明](scripts/README.md)。政策計分 pass 不等於正式交付；沒有可信審查證據時交付仍未驗證。原生生成上下文隔離仍依平台能力，不能聲稱已消除模型跑題。

## v2.4.0 執行與驗收完整性
核心 SKILL.md 改為單一 G0–G4 流程。強制任務適用性、參考圖核對及模板欄位限制；新增保守語文檢查與宿主可接入的生成／批次介面，不附模型服務。詳見 [執行規範](references/execution-v24.md)。

## 核心設計原則

- **資訊優先：** 文字、金額、桌數、名次與規則必須正確、完整且容易閱讀。
- **簡潔美學：** 暖米白背景優先，柔和配色、細緻金邊與低密度裝飾；預設不使用桂冠及驚嘆式圖示。
- **文字規範：** 繁體中文（臺灣），正式資訊優先使用細明體或相近明體風格。
- **系列一致：** 沿用最新確認的母版，統一比例、版面、字體及插畫語言。
- **最小變更：** 僅調整使用者指定的元素，鎖定其餘內容。
- **實際驗收：** 檢查生成後的圖片，而非僅檢查生成指令。

## 適用場景

| 類型 | 設計用途 |
|---|---|
| 活動封面 | 抽獎開場、個人獎、團體獎、章節轉場 |
| 遊戲規則 | 道具、準備動作、遊戲方式、晉級資訊 |
| 流程圖 | 個人獎與團體遊戲的橫向流程 |
| 獎金揭曉 | 獎金、禮券與現金明細、冠軍及其他名次 |
| 現場動線 | 排隊方向、餐飲領取、口味選擇 |
| 一般公告 | 活動提醒、操作說明、教育圖卡 |

## 快速開始

1. 下載或複製本儲存庫，保留 `SKILL.md` 與其他資料夾的相對路徑。
2. 在支援 Agent Skills 的環境中，依該平台的方式匯入技能資料夾；一般 AI 對話則可提供核心文件及相關參考規範。
3. 提供本次活動的文字、數據、尺寸與參考圖片，指定使用「新春年會視覺設計系統」。
4. 若有既有母版，提供最近確認的圖片，並指明需要修改的部分。

```sh
git clone https://github.com/bounce12340/spring-gala-visual-design.git
```

本技能為工具無關的文字規範，不自帶圖片生成引擎；實際圖像生成、精確字型排版及匯入方式取決於使用平台。

### 使用範例

- 「使用新春年會視覺設計系統，製作一張 16:9 遊戲規則圖，背景米白色，縮小左側插畫，放大右側說明。」
- 「以已確認的獎金揭曉圖為母版，只修改金額，其餘元素保持不變。」
- 「製作 A3 橫式領取動線告示，人物與箭頭朝右，使用我提供的口味清單。」

## 文件導覽

| 文件 | 說明 |
|---|---|
| [SKILL.md](SKILL.md) | 技能入口、硬規則及執行順序 |
| [視覺設計系統](references/design-system.md) | 配色、字體、構圖、圖示、材質與光影 |
| [標準版型](references/templates.md) | 六類視覺母版的配置規則 |
| [工作流程](references/workflows.md) | 生成、元素鎖定、最小變更、版本與交付 |
| [品質檢核清單](references/quality-checklist.md) | 成品內容及視覺驗收 |
| [設計偏好及反面案例](references/preferences-and-anti-patterns.md) | 歷次修訂的經驗沉澱 |
| [年度資料範例](examples/annual-event.yaml) | 風格與活動內容分離的虛構範例 |
| [素材管理](assets/README.md) | 參考圖片、母版及使用權管理 |
| [驗收情境](tests/acceptance-cases.md) | 人工或代理檢核案例（非自動化影像測試） |
| [版本紀錄](CHANGELOG.md) | 版本與修訂紀錄 |

## 跨年度使用與公開範圍

每年保留設計規範，更新年度主題、遊戲、獎金、參與人數及場地資訊。僅將使用者確認的圖片納入正式母版。

公開版僅包含通用方法、文字版型及虛構資料，不包含實際企業年會圖片、內部活動數據、私人素材或字型檔。真實年度資料與獲准使用的圖片應另行維護。

目前尚未指定授權條款；公開閱覽不等於授予開源再利用權限。

---

## English summary

Version 1.2.0 adds three quality gates, weighted evaluation, critical/major defect blocking, evidence-based review, and regression checks. A portable, vendor-neutral Agent Skill following the Agent Skills open format for corporate spring galas and year-end celebrations. It prioritizes elegant yet playful design, readable Traditional Chinese typography, warm ivory backgrounds, restrained decoration, consistent templates, precise edits and visual quality assurance. Version 2.2 adds private raster-master replay, bounded patch verification and six original dimensional vector assets. Version 2.1 adds measured wrapping, layered candidate artwork and pixel-level regression. Version 2.0 adds an optional deterministic SVG text renderer, structural checks, regression tests and reproducible packaging; it does not bundle an AI image-generation engine. The primary documentation is written in Traditional Chinese.
