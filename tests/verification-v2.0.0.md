# v2.0.0 系統驗證紀錄
日期：2026-11-28（臺灣時間）。被測 commit: d4c5ac26cc0abe0aebeda4d5eba0a22ea47acfd7。此報告在 release 之後新增，未改動 tag。

## A — 結構與程式（pass）
透過 GitHub GraphQL 讀取固定 commit 的 54 份檔案，Python 3.13.18 環境執行。結構檢查、JSON Schema 檢查、資料範例驗證、QA 範例計算（96.25 分，虛構報告）、28 項 unittest、可重現 ZIP 封裝、兩份 SVG 文字欄位替換皆成功（exit 0）。GitHub Actions 在同 commit 的兩次 run 顯示 success：
- https://github.com/bounce12340/spring-gala-visual-design/actions/runs/46082279949
- https://github.com/bounce12340/spring-gala-visual-design/actions/runs/46082200349
完整套件與單檔版已發行，ZIP SHA-256: a0ec19380f30b00f3f3ea3e9ed8eec5c574f68374d1fb1c44058a0c3b4389845。
## B — 確定性版面及實際視覺（部分通過）
使用固定 commit 的兩份 SVG 文字母版及示例資料，在另一環境重建文字替換後使用 Inkscape 渲染，實際目視檢查。兩份 1600×900 PNG 的指定文字可辨識，沒有重疊及裁切。字型為環境可用的明體風格替代，非精確 MingLiU 認證。
另以既有實際獎金與遊戲規則私下回歸：獎金文字正確、結構穩定，但造型偏平面，與原先精緻半立體系列差異明顯。依自我審查：資訊 100、可讀性 90、風格 80、版面 90、系列 75、修改精確性 N/A（重新製作），加權 90.00；系列差異為 Major，正式成品不通過。實際遊戲規則的長文字欄位 26 字元超出單行限制 21，正確拒絕（資料保護測試通過，圖片再現測試未通過）。不公開原始活動文字、金額、圖片或私人資料。
## C — 跨 Agent 原生生成（not_verified）
尚未在其他 Agent 進行相同任務的實際生成與審查；不宣稱所有平台產出一致。上一版原生生成已觀察到風格偏移及無關題材，v2 加入相關結構測試但尚未完成原生生成回歸。
## 後續改善
支援保留完整原文的自動換行／文字度量及較長規則；建立使用者確認的原圖母版或授權圖示分層；增加真正接近原圖的插畫素材及跨 Agent 原生生成驗收。上述不影響程式層級已通過結論，但阻止宣稱全系統視覺驗收完成。
