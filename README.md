# 新春年會視覺設計系統
Spring Gala Visual Design System · v1.0.0

一套可重複使用的 Agent Skill，將企業新春年會、尾牙、春酒的活動視覺設計經驗整理為風格規範、標準母版、精確修改及品質驗收流程。

**典雅而不失可愛，精緻而不過度華麗，資訊優先於裝飾。**

## 使用方式
將本儲存庫完整下載或 clone，保留 SKILL.md 與相關資料夾的相對路徑。在支援 Agent Skills 的環境中依該平台的安裝方式匯入整個技能資料夾，或在一般對話中提供 SKILL.md 和相關參考文件。此技能為工具無關的文字規範，不自帶圖片生成引擎，也不保證所有平台支援相同的匯入功能。

```sh
git clone https://github.com/bounce12340/spring-gala-visual-design.git
```

### 提示詞範例
- 使用新春年會視覺設計系統，製作 16:9 的遊戲規則圖。背景米白，左側插畫縮小，右側文字放大。
- 以已確認的獎金公布圖為母版，只修改金額，其餘元素鎖定。
- 製作 A3 橫式領取動線告示，人物與箭頭朝右，使用我提供的口味清單。

## 文件導覽
| 文件 | 內容 |
|---|---|
| [SKILL.md](SKILL.md) | 技能入口、硬規則、工作流程 |
| [設計系統](references/design-system.md) | 色彩、明體、構圖、材質及圖示 |
| [標準母版](references/templates.md) | 六類常用視覺版型 |
| [工作流程](references/workflows.md) | 最小變更、系列一致性、版本與輸出 |
| [品質檢核](references/quality-checklist.md) | 交付前驗收 |
| [偏好及反面案例](references/preferences-and-anti-patterns.md) | 反覆修訂經驗 |
| [年度內容範例](examples/annual-event.yaml) | 風格與內容分離的虛構 YAML 範例 |
| [驗收情境](tests/acceptance-cases.md) | 人工或代理檢核案例 |
| [素材管理](assets/README.md) | 正式母版及參考圖片管理 |
| [版本紀錄](CHANGELOG.md) | 變更紀錄 |

## 公開版範圍
此公開版本僅包含通用方法、文字版型與虛構示例，不包含真實公司活動數據、實際年會圖片、字型檔或私人素材。請將年度資料與獲准使用的參考圖置於自己的工作空間，避免公開敏感內容。

本 repo 目前未指定授權條款；公開可閱覽不等同於授予開源再利用權限。

## English overview
A reusable design skill for elegant, playful and readable gala event graphics: warm ivory backgrounds, restrained decoration, Ming-style typography, exact copy and numerical verification, consistent master layouts, and minimal edits. The skill contains instructions and templates, not a standalone image renderer.
