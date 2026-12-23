"""
crawl4ai_client.py — Self-hosted Crawl4AI REST client for Turing-Agent Lite.

Replaces TinyFish's paid cloud API with an unlimited, open-source Crawl4AI
Docker server (unclecode/crawl4ai v0.9.6). See crawl4ai/README.md for setup.

Environment variables:
  - CRAWL4AI_BASE_URL   Base URL of your Crawl4AI server (e.g. http://localhost:11235
                        or https://crawl.your-domain.com)
  - CRAWL4AI_API_TOKEN  Optional bearer token (recommended on public cloud hosts)
  - CRAWL4AI_MOCK       Set "true" to skip live HTTP requests during local dev
"""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger("crawl4ai.client")


def get_base_url(base_url: Optional[str] = None) -> str:
    return (base_url or os.getenv("CRAWL4AI_BASE_URL", "")).strip().rstrip("/")


def get_api_token(api_token: Optional[str] = None) -> str:
    return (api_token or os.getenv("CRAWL4AI_API_TOKEN", "")).strip()


def is_mock_mode(mock_mode: Optional[bool] = None, base_url: Optional[str] = None) -> bool:
    if mock_mode is not None:
        return mock_mode
    if os.getenv("CRAWL4AI_MOCK", "false").strip().lower() == "true":
        return True
    return not bool(get_base_url(base_url))


def _headers(api_token: Optional[str] = None) -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Turing-Agent-Lite-Crawl4AI",
    }
    token = get_api_token(api_token)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _extract_markdown(entry: Dict[str, Any]) -> str:
    md = entry.get("markdown")
    if isinstance(md, str):
        return md
    if isinstance(md, dict):
        return str(md.get("fit_markdown") or md.get("raw_markdown") or "")
    return ""


def _artifact_url(base: str, payload: Dict[str, Any]) -> Optional[str]:
    artifact_id = payload.get("artifact_id") or payload.get("id")
    if artifact_id:
        return f"{base}/artifacts/{artifact_id}"
    url = payload.get("artifact_url")
    if isinstance(url, str) and url:
        return url if url.startswith("http") else f"{base}/{url.lstrip('/')}"
    return None


def health_check(
    base_url: Optional[str] = None,
    api_token: Optional[str] = None,
    timeout: int = 10,
) -> Dict[str, Any]:
    base = get_base_url(base_url)
    if not base:
        return {"ok": False, "reason": "CRAWL4AI_BASE_URL not configured"}
    try:
        res = requests.get(f"{base}/health", headers=_headers(api_token), timeout=timeout)
        return {"ok": res.ok, "status_code": res.status_code, "url": f"{base}/health"}
    except Exception as exc:
        return {"ok": False, "reason": str(exc), "url": f"{base}/health"}


def fetch_markdown(
    url: str,
    filter_type: str = "fit",
    query: Optional[str] = None,
    base_url: Optional[str] = None,
    api_token: Optional[str] = None,
    timeout: int = 45,
) -> Dict[str, Any]:
    """Calls POST /md on self-hosted Crawl4AI for fast URL-to-markdown extraction."""
    base = get_base_url(base_url)
    if not base:
        return {"success": False, "markdown": "", "error": "CRAWL4AI_BASE_URL not configured"}

    payload: Dict[str, Any] = {"url": url, "f": filter_type}
    if query:
        payload["q"] = query

    try:
        res = requests.post(f"{base}/md", json=payload, headers=_headers(api_token), timeout=timeout)
        if not res.ok:
            return {"success": False, "markdown": "", "status_code": res.status_code, "error": res.text[:400]}
        data = res.json()
        md = data.get("markdown", "") if isinstance(data, dict) else str(data)
        return {"success": True, "url": url, "markdown": str(md), "status_code": res.status_code}
    except Exception as exc:
        logger.warning(f"[Crawl4AI] /md failed for {url}: {exc}")
        return {"success": False, "markdown": "", "error": str(exc)}


def capture_screenshot(
    url: str,
    wait_for: float = 2.0,
    wait_for_images: bool = False,
    base_url: Optional[str] = None,
    api_token: Optional[str] = None,
    timeout: int = 45,
) -> Dict[str, Any]:
    """Calls POST /screenshot on self-hosted Crawl4AI."""
    base = get_base_url(base_url)
    if not base:
        return {"success": False, "error": "CRAWL4AI_BASE_URL not configured"}

    try:
        res = requests.post(
            f"{base}/screenshot",
            json={
                "url": url,
                "screenshot_wait_for": wait_for,
                "wait_for_images": wait_for_images,
            },
            headers=_headers(api_token),
            timeout=timeout,
        )
        if not res.ok:
            return {"success": False, "status_code": res.status_code, "error": res.text[:400]}
        data = res.json() if isinstance(res.json(), dict) else {}
        return {
            "success": bool(data.get("success", True)),
            "screenshot_base64": data.get("screenshot"),
            "artifact_url": _artifact_url(base, data),
            "artifact_id": data.get("artifact_id"),
        }
    except Exception as exc:
        logger.warning(f"[Crawl4AI] /screenshot failed for {url}: {exc}")
        return {"success": False, "error": str(exc)}


def crawl_url(
    url: str,
    capture_screenshot_flag: bool = False,
    base_url: Optional[str] = None,
    api_token: Optional[str] = None,
    timeout: int = 60,
) -> Dict[str, Any]:
    """Calls POST /crawl on self-hosted Crawl4AI."""
    base = get_base_url(base_url)
    if not base:
        return {"success": False, "error": "CRAWL4AI_BASE_URL not configured"}

    crawler_cfg: Dict[str, Any] = {}
    if capture_screenshot_flag:
        crawler_cfg["screenshot"] = True

    try:
        res = requests.post(
            f"{base}/crawl",
            json={
                "urls": [url],
                "browser_config": {},
                "crawler_config": crawler_cfg,
            },
            headers=_headers(api_token),
            timeout=timeout,
        )
        if not res.ok:
            return {"success": False, "status_code": res.status_code, "error": res.text[:400]}
        data = res.json()
        results = data.get("results", []) if isinstance(data, dict) else []
        entry = results[0] if results and isinstance(results[0], dict) else (data if isinstance(data, dict) else {})
        return {
            "success": bool(entry.get("success", data.get("success", True) if isinstance(data, dict) else True)),
            "url": entry.get("url") or url,
            "markdown": _extract_markdown(entry),
            "html": entry.get("cleaned_html") or entry.get("html") or "",
            "links": entry.get("links") or {},
            "status_code": entry.get("status_code"),
            "error_message": entry.get("error_message"),
            "screenshot_base64": entry.get("screenshot"),
            "artifact_url": _artifact_url(base, entry),
        }
    except Exception as exc:
        logger.warning(f"[Crawl4AI] /crawl failed for {url}: {exc}")
        return {"success": False, "error": str(exc)}


def inspect_live_page(
    url: str,
    goal: str = "",
    base_url: Optional[str] = None,
    api_token: Optional[str] = None,
    timeout: int = 60,
) -> Tuple[Optional[str], List[str]]:
    """
    Drop-in replacement for the old TinyFish live inspection helper.
    Crawls the live URL via self-hosted Crawl4AI, captures a screenshot artifact
    when supported, and returns (summary_text, screenshot_urls).
    """
    base = get_base_url(base_url)
    if not base or is_mock_mode(base_url=base):
        logger.info("[Crawl4AI] Skipping live inspection (CRAWL4AI_BASE_URL unset or CRAWL4AI_MOCK=true).")
        return None, []

    logger.info(f"[Crawl4AI] Inspecting live URL: {url}")
    crawl = crawl_url(url, capture_screenshot_flag=True, base_url=base, api_token=api_token, timeout=timeout)
    if not crawl.get("success"):
        err = crawl.get("error_message") or crawl.get("error") or "unknown crawl error"
        logger.warning(f"[Crawl4AI] Live inspection failed for {url}: {err}")
        return None, []

    screenshots: List[str] = []
    if crawl.get("artifact_url"):
        screenshots.append(crawl["artifact_url"])
    else:
        shot = capture_screenshot(url, base_url=base, api_token=api_token, timeout=min(timeout, 45))
        if shot.get("success") and shot.get("artifact_url"):
            screenshots.append(shot["artifact_url"])

    md_preview = (crawl.get("markdown") or "").strip()[:1800]
    status_code = crawl.get("status_code")
    parts = [f"Crawled `{crawl.get('url') or url}` via self-hosted Crawl4AI (HTTP {status_code or 'unknown'})."]
    if goal:
        parts.append(f"Inspection goal: {goal}")
    if md_preview:
        parts.append(f"Rendered page excerpt:\n{md_preview}")
    return "\n\n".join(parts), screenshots
