> Historical v2 implementation notes. For new managed runs, use [Workflow v3](workflow-v3.md). These notes do not authorize delivery or override the current SKILL.md.

# 系統驗證（v2.0）
驗證分三層：A 結構／Schema／單元測試／ZIP；B 確定性 SVG 文字替換、實際渲染與視覺審查；C 跨 Agent 原生生成及最小修改。A 通過不代表 B/C 已通過。每一測試須留證據、版本、工具及結果，不可預填通過。首次通過率以真實首次結果計算；任何缺失不得透過反覆抽樣隱藏。

公開基準測試採虛構資料。已觀察的 v1.2 失敗：獎金圖風格偏移（新增節慶裝飾），及規則圖產出完全無關封面（Critical）。v2 測試包含錯誤題材、額外欄位、缺欄、金額錯誤、XML 轉義、長文、N/A、門檻及回歸。可控 SVG 僅確保指定文字與結構，不保證字型、圖像美感、實體印刷或跨模型一致性；必要時人工檢查。無圖像能力一律 not_verified。

使用方法：python scripts/validate-skill.py；python -m unittest discover -s tests -p 'test_*.py'；python scripts/build-package.py。選用依賴見 requirements-dev.txt。

## v2.1 補充
加入真實字型量測、多行原文保留、字形檢查、半立體候選圖及 PNG 安全盒外像素回歸。參見 [分層渲染](layered-rendering.md) 與 [測試計畫](../tests/visual-regression-v21.md)。字型測試若 skipped 不列通過，視覺審查仍由人或具視覺能力的 Agent 進行。

## v2.2 補充
原檔重用、局部補丁與新生成分別驗證；新增六款圖示 raster 測試、來源雜湊、內容契約、局部 RGBA 比對。見 [重現路由](fidelity-routing.md) 及 [跨 Agent 原生生成基準](native-generation-benchmark.md)。不把原檔 byte-identical 當作新生成合格證據。
