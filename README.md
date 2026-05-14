# B2B Lead Gen Agent — Growth Engineer Demo

一個由 AI 驅動的 B2B 潛在客戶自動化系統，透過 MCP 協議讓 Claude 能自主搜尋、分析潛在客戶並生成個人化開發信。

---

## 專案介紹

傳統 B2B Lead Generation 需要人工搜尋公司、逐一判斷是否符合 ICP、再手動撰寫開發信，耗時且效率低。

這個工具讓 AI 自動完成整個流程：

```
輸入：產品描述 + 理想客戶定義（ICP）
        ↓
自動搜尋潛在客戶（SerpAPI）
        ↓
分析每間公司是否符合 ICP（Gemini）
        ↓
分類：潛在客戶（client）/ 合作夥伴（partner）
        ↓
生成個人化開發信草稿
```

---

## 技術架構

```
Claude / Claude Code
        │
        │ MCP Protocol
        ▼
lead_gen_mcp.py（MCP Server）
        │
        ├── search_leads      → SerpAPI 搜尋潛在客戶網址
        ├── analyze_company   → Gemini 分析 ICP 符合度
        └── generate_email    → Gemini 生成個人化開發信
        │
        ▼
lead_gen.py（核心邏輯）
        │
        ├── SerpAPI           → Google 搜尋結果
        ├── httpx             → 抓取公司網站 meta
        └── Gemini API        → LLM 分析與生成
```

---

## 工具清單

| 工具 | 功能 | 輸入 | 輸出 |
|------|------|------|------|
| `search_leads` | 搜尋潛在客戶網址 | search_query, max_results | urls 列表 |
| `analyze_company` | 分析單一公司 ICP 符合度 | url, product, icp | lead_type, reason, email_draft |
| `generate_email` | 生成個人化開發信 | company_name, url, product, lead_type | email_subject, email_body |

---

## 安裝

```bash
pip install fastmcp httpx beautifulsoup4 google-generativeai google-search-results
```

設定環境變數：

```bash
# Windows PowerShell
$env:GEMINI_API_KEY="你的 Gemini API Key"
$env:SERPAPI_KEY="你的 SerpAPI Key"
```

---

## 執行方式

### 方法一：Claude Code（推薦）

```bash
# 註冊 MCP Server
claude mcp add lead-gen python lead_gen_mcp.py \
  --env GEMINI_API_KEY=你的key \
  --env SERPAPI_KEY=你的key

# 啟動 Claude Code
claude
```

然後直接用自然語言：

```
幫我找 5 間香港保險公司，
產品是 FormX.ai（文件自動化擷取），
ICP 是需要處理大量 KYC 文件的金融機構
```

### 方法二：Cursor

在 Cursor MCP 設定加入 `lead_gen_mcp.py`，然後在對話框直接輸入需求。

---

## Demo 結果範例

```
┌─────┬──────────────┬───────────────────┬────────────┬────────┐
│  #  │     公司     │       網址        │ ICP 符合度 │  類型  │
├─────┼──────────────┼───────────────────┼────────────┼────────┤
│ 1   │ AIA 友邦保險 │ aia.com.hk        │ ★★★★★      │ Client │
│ 2   │ FWD 富衛保險 │ fwd.com           │ ★★★★★      │ Client │
│ 3   │ 保誠人壽     │ prudential.com.hk │ ★★★★☆      │ Client │
│ 4   │ 宏利金融     │ manulife.com.hk   │ ★★★★☆      │ Client │
│ 5   │ 蘇黎世保險   │ zurich.com.hk     │ ★★★☆☆      │ Client │
└─────┴──────────────┴───────────────────┴────────────┴────────┘
```

---

## 技術決策說明

**為什麼用 MCP 而不是直接跑腳本？**
MCP 讓 AI 能自主決定什麼時候呼叫工具、怎麼組合工具，不需要人工介入每個步驟。這是 Agentic AI 的核心概念。

**為什麼用 SerpAPI 而不是 DuckDuckGo 爬蟲？**
SerpAPI 穩定、結果準確、不會被封鎖，適合生產環境。DuckDuckGo 爬蟲雖然免費，但不穩定。

**為什麼用 Gemini 而不是 OpenAI？**
Gemini 2.0 Flash Lite 免費額度充足，速度快，適合 Prototype 快速迭代。

**search_query 為什麼要搜尋客戶身份而不是解決方案？**
搜尋「KYC automation solution」找到的是競品，搜尋「Hong Kong insurance company」找到的才是真正的潛在客戶官網。

---

## 下一步規劃

- [ ] 加入 RAG 過濾（處理 500+ 筆資料時提升效率）
- [ ] 串接 Gmail API 一鍵發送開發信
- [ ] 加入定時執行（每週自動跑一次）
- [ ] 建立 Streamlit Dashboard 供非技術人員使用

---

## 作者

Growth Engineer Demo — 為 Oursky 實習面試準備