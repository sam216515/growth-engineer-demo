#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Core lead generation functions imported by lead_gen_mcp.py.

Provides:
    USER_AGENT
    fetch_search_result_urls(query, max_results) -> List[str]
    fetch_page_meta(client, url)                 -> Tuple[str|None, str|None]
    analyze_icp_with_llm(...)                    -> Dict[str, Any]
    gemini_generate_json(system, user, temp)     -> str
    _parse_json_object(raw)                      -> Dict[str, Any]
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from bs4 import BeautifulSoup
import google.generativeai as genai

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

_GEMINI_MODEL = "gemini-1.5-flash"


async def fetch_search_result_urls(query: str, max_results: int = 5) -> List[str]:
    """Search via SerpAPI and return a list of organic result URLs."""
    from serpapi import GoogleSearch

    serpapi_key = os.environ.get("SERPAPI_KEY", "").strip()

    params = {
        "q": query,
        "api_key": serpapi_key,
        "num": max_results,
        "hl": "en",
        "gl": "us",
    }

    loop = asyncio.get_event_loop()
    search = GoogleSearch(params)
    results = await loop.run_in_executor(None, search.get_dict)

    urls: List[str] = []
    for item in results.get("organic_results", []):
        link = item.get("link")
        if link:
            urls.append(link)
        if len(urls) >= max_results:
            break

    return urls


async def fetch_page_meta(
    client: httpx.AsyncClient, url: str
) -> Tuple[Optional[str], Optional[str]]:
    """Return (title, meta_description) for a URL; returns (None, None) on failure."""
    try:
        response = await client.get(url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        title: Optional[str] = None
        if soup.title and soup.title.string:
            title = soup.title.string.strip()

        meta_description: Optional[str] = None
        meta_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
        if meta_tag and meta_tag.get("content"):
            meta_description = meta_tag["content"].strip()

        return title, meta_description
    except Exception:
        return None, None


async def gemini_generate_json(
    system: str, user_text: str, temperature: float = 0.3
) -> str:
    """Call Gemini and return the raw response text."""
    model = genai.GenerativeModel(
        model_name=_GEMINI_MODEL,
        system_instruction=system,
        generation_config=genai.GenerationConfig(temperature=temperature),
    )

    loop = asyncio.get_event_loop()
    response = await loop.run_in_executor(
        None, lambda: model.generate_content(user_text)
    )
    return response.text


def _parse_json_object(raw: str) -> Dict[str, Any]:
    """Extract and parse the first JSON object from an LLM response."""
    text = raw.strip()
    # Strip markdown code fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group())

    raise ValueError(f"No valid JSON object found in LLM response: {text[:200]}")


async def analyze_icp_with_llm(
    user_product: str,
    user_icp: str,
    url: str,
    title: Optional[str],
    meta_description: Optional[str],
) -> Dict[str, Any]:
    """Use Gemini to classify a company as client / partner / irrelevant."""
    system = (
        "你是 B2B 商業開發分析師。根據公司網站資訊判斷該公司是否為潛在客戶或合作夥伴。\n"
        "請只輸出一個 JSON 物件，鍵名為：\n"
        '"lead_type"：必須是 "client"、"partner" 或 "irrelevant" 之一\n'
        '"is_icp"：布林值，true 表示符合 ICP\n'
        '"reason"：繁體中文，50-100 字，說明判斷原因\n'
        '"email_draft"：若 lead_type 非 irrelevant，提供一段繁體中文開發信草稿（100 字以內）；否則留空字串\n'
    )

    user_text = (
        f"產品：{user_product}\n"
        f"ICP：{user_icp}\n"
        f"公司網址：{url}\n"
        f"網頁標題：{title or '（無法取得）'}\n"
        f"Meta 描述：{meta_description or '（無法取得）'}"
    )

    raw = await gemini_generate_json(system, user_text, temperature=0.2)

    try:
        data = _parse_json_object(raw)
        return {
            "lead_type": data.get("lead_type", "irrelevant"),
            "is_icp": bool(data.get("is_icp", False)),
            "reason": data.get("reason", ""),
            "email_draft": data.get("email_draft", ""),
        }
    except Exception:
        return {
            "lead_type": "irrelevant",
            "is_icp": False,
            "reason": "分析失敗",
            "email_draft": "",
        }
