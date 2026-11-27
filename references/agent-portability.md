# 跨 Agent 相容性與工具能力適配

本技能採用 Agent Skills 開放規格（https://agentskills.io/specification），核心規範不依賴特定模型、API、MCP、外掛、帳號、作業系統或絕對檔案路徑。保留技能目錄名稱 spring-gala-visual-design 與 SKILL.md 的 name 一致。相對路徑以技能根目錄為基準，按任務需要讀取參考文件。

## 能力分流（先確認實際工具，不假定存在）
| 環境能力 | 執行方式 |
|---|---|
| 支援原生圖片生成及編輯 | 以母版與內容清單生成或局部修改，檢查實際輸出 |
| 支援圖像生成但文字控制有限 | 如有排版工具，先產生無文字素材再疊加精確文字；否則明示字型與文字限制 |
| 支援程式或排版，但沒有圖片生成 | 依需求以 SVG、HTML/CSS、Canvas、PPTX 或其他可用工具製作圖文版面；使用合法可用素材，不假裝生成不存在的插畫 |
| 僅能處理文字 | 提供完整設計規格、逐字文案、配置與可移植提示詞，明示未產出實際圖檔 |
| 無法讀取參考檔或檢視輸出 | 說明限制，請使用者提供必要素材，或交付明確標註的未驗收草稿 |

不得因缺少某項工具而擅自把使用者要求的可編輯檔、印刷檔或互動功能替換為靜態示意圖。不要自動安裝工具、呼叫付費 API 或上傳私有素材；依當前平台權限與使用者授權執行。

## 安裝與載入
- 原生支援 Agent Skills 的代理：將整個技能目錄放入該代理實際支援的技能路徑，或依平台介面匯入。
- 可讀取工作區檔案的代理：明確要求讀取 SKILL.md，並依其中相對路徑載入相關文件。
- 不支援技能自動發現的對話代理：手動提供 SKILL.md 與相關參考文件；不可假定會跨對話保存。
- 若使用平台只能匯入單一 Markdown，將核心與必要參考文件合併成自包含指令，保留原有設計規則。
- 不在核心技能中加入廠商專屬工具名稱或私有前置設定；平台安裝指引放在本文件或 README。

## 參考安裝位置
以下為各平台官方文件所載的工作區位置示例，實際支援依版本、設定與權限而異；並非本技能已於各平台實測。
- OpenAI Codex: .agents/skills/spring-gala-visual-design/
- Claude Code: .claude/skills/spring-gala-visual-design/
- GitHub Copilot: .github/skills/spring-gala-visual-design/
- Cursor: .agents/skills/spring-gala-visual-design/ 或 .cursor/skills/spring-gala-visual-design/
- ChatGPT 與其他 Agent：依實際提供的技能匯入機制；無匯入功能時使用文件方式。

官方參考：https://agentskills.io/specification 、 https://code.visualstudio.com/docs/agent-customization/agent-skills 、 https://cursor.com/docs/skills 、 https://learn.chatgpt.com/docs/build-skills 。

## 跨平台驗收
檢查是否能發現／載入技能、解析 YAML frontmatter、讀取相對路徑、依能力分流、保留指定文字數字、最小修改及輸出實際檢核。不同模型的圖像風格與文字準確度可能不同，格式可移植不等同於生成結果完全一致。未執行的相容性測試不得標記通過。

## 品質驗收適配（v1.2.0）
所有 Agent 均適用相同品質關卡、權重及重大缺失阻擋。Python、jsonschema 與驗證程式皆選用；無程式工具仍可依文件手動計算與驗收。無視覺工具則記 not_verified，不能假設檢視完成。若支援多 Agent 可用獨立審查，否則標自我審查。見 [品質關卡](quality-gates.md) 與 [評分](evaluation-rubric.md)。
