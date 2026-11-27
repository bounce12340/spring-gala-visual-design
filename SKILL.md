---
name: spring-gala-visual-design
description: 新春年會視覺設計系統。Create or revise elegant, playful, readable corporate gala visuals including event covers, game rules, flow diagrams, prize announcements, and food or queue signs. Use when asked for 年會、春酒、尾牙、抽獎、頒獎、團體遊戲、領取動線 or matching an approved gala graphic.
metadata:
  version: "1.1.0"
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

## 執行順序
1. 判斷用途（投影、印刷、社群等）及建立內容清單。優先使用當前需求和指定圖，只有缺少會實質改變成品的資訊才詢問。
2. 選擇母版，讀取 [設計系統](references/design-system.md) 與 [標準版型](references/templates.md) 的相關章節。
3. 對修改任務，先區分 locked / editable / dependent 元素；讀取 [工作流程](references/workflows.md)。
4. 依工具能力執行圖片生成或修改。密集或精確文字優先考慮圖像與排版分離；若工具不能編輯局部，不保證像素級不變。
5. 實際檢查輸出，對照 [驗收規範](references/quality-checklist.md)。錯誤應修正；無法修正則明確指出，不把草稿描述為完成品。
6. 交付所需尺寸與格式；多張圖逐張驗收。使用者未要求分析時，交付簡潔。

## 延伸資料
- [內容資料範例](examples/annual-event.yaml)：虛構數據，不得視為真實活動資訊。
- [偏好與反面案例](references/preferences-and-anti-patterns.md)
- [素材管理](assets/README.md)：使用者確認的參考圖應留在可授權使用的位置。
- [驗收測試情境](tests/acceptance-cases.md)

## 優先順序
平台與安全規則 > 使用者明確要求 > 資訊正確性 > 實際使用與閱讀性 > 原圖保留與系列一致性 > 美學與創意。當修改與必要排版調整衝突時，僅進行最小必要調整並揭露實質差異。
