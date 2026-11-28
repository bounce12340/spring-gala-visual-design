# 選用驗證工具

Python 3 與 jsonschema 僅為選用工具的依賴，不是 Skill 的必要依賴。可在自己授權的環境中執行：

```sh
python -m pip install jsonschema
python scripts/validate-content.py examples/design-request.json
python scripts/evaluate-quality.py examples/qa-report.json
python -m unittest discover -s tests -p 'test_*.py'
```

JSON 是工具輸入格式；YAML 報告範例供人類或支援 YAML 的 Agent 使用。兩份 QA 範例皆為虛構，不能當成實際驗收證據。

- validate-content：JSON Schema 與分項加總、晉級數、比例、修改範圍等基本規則。無法確認資料是否與使用者原始需求一致，或實際成品是否正確。
- evaluate-quality：依人工／Agent 填寫的報告計算加權分數、等級及交付判定。未四捨五入分數決定門檻；只計未解決缺失。它不讀取影像、不驗證證據真實性，也不是獨立審查者。
- 結束碼：0 政策或資料計算通過（非交付）；1 不通過或未驗證；2 輸入錯誤、檔案錯誤或缺少依賴。N/A 必須有理由；未驗證不能當作 N/A。
- 不執行任何網路請求、不上傳資料、不修改輸入檔。未授權不得自動安裝依賴。

## v2.0.0
```sh
python -m pip install -r requirements-dev.txt
python scripts/validate-skill.py
python scripts/render-template.py examples/render-prize.json prize.svg
python scripts/build-package.py
``
渲染輸出必須為不存在的 SVG 路徑。替換所有已知欄位，拒絕缺漏、多餘、控制字元及超長字串。文字寬度限制為保守字符數，並非字型實測；仍需檢查輸出。結構檢查驗證 YAML、連結、Schema、SVG 基本結構；不認證美感。封裝使用白名單，ZIP 可重現，單檔只含文字規範。

## v2.1.0 分層渲染（選用）
需 Python、Pillow、fontTools；PNG 另需 CairoSVG 及系統 Cairo。所有依賴僅在需要時安裝，不是核心 Skill 的必要條件。以實際本機合法字型路徑與 TTC face index 執行；不要提交字型。
```sh
python -m pip install -r requirements-layered.txt
python scripts/render-layered.py examples/layered-game.json game.svg --font "/path/to/font.ttc" --font-index 0 --png game.png --report game-layout.json
``
示例路徑及 index 須替換為實際值；可用 fc-match 查詢。本工具以同一字型量測及 raster 合成，SVG 仍可能因目標環境字型替換而有差異。輸出路徑須不存在；所有欄位必須完整，溢出或缺字即拒絕。layout report 是技術證據，不是 QA 合格報告；compare_revision 可比對允許欄位與可選 PNG 安全盒之外像素。若 PNG 缺依賴，不假裝已渲染。測試可透過 GALA_TEST_FONT 與 GALA_TEST_FONT_INDEX 指定字型；若缺合適字型，相關測試明確 skip，不得算成通過。

## v2.2 私有原圖重用與補丁（選用）
先按 fidelity-routing 建立私有 manifest 與 request；完整範例欄位見 examples/private-master-manifest.json。補丁須自行準備與目視確認，工具不會自動修補原圖或辨識文字。
```sh
python scripts/replay-master.py private/manifest.json private/request.json output.png --report evidence.json
``
相同欄位、來源、版型及版本則逐位元重用原檔；有變更必須逐欄提供綁定來源雜湊、舊值、新值與補丁雜湊的 PNG，工具只允許在登錄矩形內貼合。候選需明確允許預覽；有批准證據欄位也不代表工具可核實使用者批准。輸出 evidence 預設未完成內容及視覺審查。不得將私有素材提交公開。

## v2.3 可選工具
- python scripts/task-gate.py compile examples/design-request.json task.json
- python scripts/render-adaptive.py task.json image.png --font /path/to/font.ttc --report evidence.json
- python scripts/task-gate.py check task.json image.png

字型路徑及 index 依本機設定。新工具先檢查任務，單次渲染一個獨立輸出；批次須拆成不同任務並另驗整組。動態母版為簡化候選，不是高擬真生成。品質評分 CLI 回傳 policy_status；未提供可信證據，delivery_status 不得為 pass。verify_attestation 的 trusted digest 必須從獨立可信來源取得；程式不會核實人類審查真偽。公開封裝需 POSIX no-follow 支援。舊版函式 compare_revision 現要求 expected 與 face；缺少證據即 not_verified。

印刷轉換：python scripts/normalize-print.py input.png output.png --paper A3 --orientation landscape --dpi 300 --report print-evidence.json 。僅等比例留白，不裁切或拉伸；原始像素不足時須明確允許放大，報告保留有效來源 DPI 與尚未驗證色彩狀態。

## v2.4
任務含參考時 compile 與 check 均須傳 --reference，修改不得缺原圖。generation-adapter.py 為選用 Python 介面，宿主提供已授權 provider callable，不能以模擬宣稱原生生成。批次逐張驗收。語文例外用 language.exceptions 的 path/text/reason，保守檢查不取代人工。
