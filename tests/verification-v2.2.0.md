# v2.2.0 系統驗證紀錄
日期：2026-11-28（臺灣時間）。測試 commit：8df5664f363475128191cc43ea7dccee9a004fa1。此紀錄在正式 release 後新增，不改動 tag。

## A — 程式／結構（pass）
在 Python 3.13.18 從固定 GitHub commit 讀取 79 份檔案。結構、59 項 unittest（全通過、無 skip）、白名單 ZIP 封裝皆 exit 0。新增 16 項測試涵蓋原檔 byte identity、候選及批准欄位、雜湊、版型、內容契約、局部補丁、RGBA 像素比較及六款獨立 SVG 實際 raster。補丁測試使用合成圖，不能證明圖中文字正確。
CI 兩次皆 success：
- https://github.com/bounce12340/spring-gala-visual-design/actions/runs/46085585758
- https://github.com/bounce12340/spring-gala-visual-design/actions/runs/46084331399
ZIP SHA-256: 12213b10d6be2af4a483e873dc445db3d65ba1fe137bfe4a2d04bec0e48bdc2a。

## B — 視覺與私有參考（部分通過）
兩款公開虛構候選以 CairoSVG 與 Noto Serif CJK TC 渲染，文字欄位比對 pass；目視縮圖未見明顯裁切或重疊。新圖示改善厚度與材質，但仍是原創向量候選，並非原有高擬真插畫或已核准母版。
另於私有工作區製作歷史獎金圖局部替換試作，對原始 PNG 與試作 PNG 以 Pillow 逐像素比對：尺寸一致，差異僅在單一數字區域，其他 RGBA 像素無差異；實際目視檢查可辨識新數字。此為局部合成試作及獨立像素比較，非原生模型重新生成、亦非完整正式交付驗收。私有圖、金額與資料不公開；使用者批准 pending。
## C — 跨 Agent 原生生成（not_verified）
本版尚未在其他 Agent 實際執行原生圖片生成。原檔重用、確定性渲染、局部補丁與新生成分別統計；不得由局部保留或程式通過推定新圖一次成功。
## 結論
結構及程式測試通過；歷史原圖局部保留試作成功，公開候選風格與跨 Agent 原生生成仍待驗收。真正細明體未確認。未修改授權條款。