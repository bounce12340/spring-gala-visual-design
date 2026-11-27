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
- 結束碼：0 通過；1 不通過或未驗證；2 輸入錯誤、檔案錯誤或缺少依賴。N/A 必須有理由；未驗證不能當作 N/A。
- 不執行任何網路請求、不上傳資料、不修改輸入檔。未授權不得自動安裝依賴。

## v2.0.0
```sh
python -m pip install -r requirements-dev.txt
python scripts/validate-skill.py
python scripts/render-template.py examples/render-prize.json prize.svg
python scripts/build-package.py
``
渲染輸出必須為不存在的 SVG 路徑。替換所有已知欄位，拒絕缺漏、多餘、控制字元及超長字串。文字寬度限制為保守字符數，並非字型實測；仍需檢查輸出。結構檢查驗證 YAML、連結、Schema、SVG 基本結構；不認證美感。封裝使用白名單，ZIP 可重現，單檔只含文字規範。
