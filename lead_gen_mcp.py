#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lead Gen MCP Server — 把 lead_gen.py 的核心功能包裝成 MCP tools。
Claude 可透過此 Server 直接呼叫以下工具：
  - search_leads     → 搜尋潛在客戶網址
  - analyze_company  → 分析單一公司是否符合 ICP
  - generate_email   → 生成開發信草稿

環境變數：
    GEMINI_API_KEY  必填
    SERPAPI_KEY     必填

依賴：
    pip install fastmcp httpx beautifulsoup4 google-generativeai google-search-results

執行：
    python lead_gen_mcp.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
import google.generativeai as genai
from fastmcp import FastMCP

# ---------------------------------------------------------------------------
# 從 lead_gen.py 重用核心函數（需在同一資料夾）
# ---------------------------------------------------------------------------
try:
    import lead_gen
except ImportError:
    print("錯誤：找不到 lead_gen.py，請確保兩個檔案在同一資料夾。", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# MCP Server 初始化
# ---------------------------------------------------------------------------
mcp = FastMCP(
    "LeadGenAgent",
    instructions=(
        "此 Server 提供 B2B Lead Gen 三個核心工具：\n"
        "1. search_leads：輸入搜尋關鍵字，回傳潛在客戶網址列表。\n"
        "2. analyze_company：輸入網址 + 產品描述 + ICP，分析是否為潛在客戶或合作夥伴。\n"
        "3. generate_email：根據分析結果生成個人化開發信草稿。\n"
        "建議流程：search_leads → analyze_company（每間公司）→ generate_email（client/partner）"
    ),
)

# ---------------------------------------------------------------------------
# 工具一：search_leads
# ---------------------------------------------------------------------------
@mcp.tool
async def search_leads(
    search_query: str,
    max_results: int = 5,
) -> Dict[str, Any]:
    """
    以 SerpAPI 搜尋潛在客戶網址。

    參數：
        search_query: 搜尋關鍵字，應描述目標客戶的身份和行業。
                      正確範例：「Hong Kong insurance banking company」
                      錯誤範例：「KYC document automation solution」
        max_results:  最多回傳幾筆網址（預設 5，最多 20）

    回傳：
        {
          "urls": ["https://...", ...],
          "count": 5,
          "query": "搜尋關鍵字"
        }
    """
    # 確認環境變數
    serpapi_key = os.environ.get("SERPAPI_KEY", "").strip()
    if not serpapi_key:
        return {"error": "缺少環境變數 SERPAPI_KEY", "urls": [], "count": 0}

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        return {"error": "缺少環境變數 GEMINI_API_KEY", "urls": [], "count": 0}

    genai.configure(api_key=gemini_key)

    limit = max(1, min(max_results, 20))

    try:
        urls = await lead_gen.fetch_search_result_urls(search_query, limit)
        return {
            "urls": urls,
            "count": len(urls),
            "query": search_query,
        }
    except Exception as e:
        return {
            "error": str(e),
            "urls": [],
            "count": 0,
            "query": search_query,
        }


# ---------------------------------------------------------------------------
# 工具二：analyze_company
# ---------------------------------------------------------------------------
@mcp.tool
async def analyze_company(
    url: str,
    product: str,
    icp: str,
) -> Dict[str, Any]:
    """
    分析單一公司網站，判斷是否符合 ICP。

    參數：
        url:     公司官網網址，例如 https://www.hsbc.com.hk/
        product: 你的產品描述，例如「FormX.ai：OCR+LLM 文件自動化擷取工具」
        icp:     理想客戶輪廓，例如「香港保險公司和銀行，需處理大量 KYC 文件」

    回傳：
        {
          "url": "...",
          "title": "...",
          "meta_description": "...",
          "lead_type": "client" | "partner" | "irrelevant",
          "is_icp": true | false,
          "reason": "分析原因...",
          "email_draft": "開發信草稿..."
        }
    """
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        return {"error": "缺少環境變數 GEMINI_API_KEY", "url": url}

    genai.configure(api_key=gemini_key)

    # 抓取網頁 title 和 meta description
    timeout = httpx.Timeout(10.0)
    async with httpx.AsyncClient(
        headers={"User-Agent": lead_gen.USER_AGENT},
        timeout=timeout,
        follow_redirects=True,
    ) as client:
        title, meta_description = await lead_gen.fetch_page_meta(client, url)

    # 呼叫 Gemini 分析
    result = await lead_gen.analyze_icp_with_llm(
        user_product=product,
        user_icp=icp,
        url=url,
        title=title,
        meta_description=meta_description,
    )

    return {
        "url": url,
        "title": title or "（無法取得）",
        "meta_description": meta_description or "（無法取得）",
        "lead_type": result["lead_type"],
        "is_icp": result["is_icp"],
        "reason": result["reason"],
        "email_draft": result["email_draft"],
    }


# ---------------------------------------------------------------------------
# 工具三：generate_email
# ---------------------------------------------------------------------------
@mcp.tool
async def generate_email(
    company_name: str,
    url: str,
    product: str,
    lead_type: str,
    reason: str,
) -> Dict[str, Any]:
    """
    根據公司資訊生成個人化開發信草稿。

    參數：
        company_name: 公司名稱，例如「匯豐銀行」
        url:          公司網址
        product:      你的產品描述
        lead_type:    "client"（潛在客戶）或 "partner"（合作夥伴）
        reason:       analyze_company 回傳的分析原因

    回傳：
        {
          "company_name": "...",
          "lead_type": "...",
          "email_subject": "...",
          "email_body": "..."
        }
    """
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not gemini_key:
        return {"error": "缺少環境變數 GEMINI_API_KEY"}

    genai.configure(api_key=gemini_key)

    if lead_type == "client":
        tone = "強調對方痛點、流程效率提升、降低人工成本，語氣專業但親切"
        purpose = "開發潛在客戶，推廣產品採購"
    elif lead_type == "partner":
        tone = "強調技術整合、API 串接、聯合解決方案，語氣平等互利"
        purpose = "探索技術合作或生態夥伴關係"
    else:
        return {"error": f"lead_type 必須為 client 或 partner，收到：{lead_type}"}

    system = (
        f"你是 B2B 商業開發專家。請為以下公司生成一封個人化開發信。\n"
        f"產品：{product}\n"
        f"目的：{purpose}\n"
        f"語氣要求：{tone}\n"
        f"分析背景：{reason}\n"
        "請只輸出一個 JSON 物件，鍵名為：\n"
        '"email_subject"：郵件主旨（繁體中文，20 字以內）\n'
        '"email_body"：郵件正文（繁體中文，150-250 字，專業且個人化）\n'
    )

    user_text = f"公司名稱：{company_name}\n公司網址：{url}"

    raw = await lead_gen.gemini_generate_json(system, user_text, temperature=0.4)

    try:
        if not raw:
            raise ValueError("empty")
        data = lead_gen._parse_json_object(raw)
        return {
            "company_name": company_name,
            "lead_type": lead_type,
            "email_subject": data.get("email_subject", ""),
            "email_body": data.get("email_body", ""),
        }
    except Exception as e:
        return {
            "company_name": company_name,
            "lead_type": lead_type,
            "error": f"生成失敗：{e}",
        }


# ---------------------------------------------------------------------------
# 啟動 MCP Server
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    mcp.run()
