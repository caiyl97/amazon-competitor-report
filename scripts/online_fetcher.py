"""
Online fetcher with dual backends.

Supported backends:
- Playwright (browser automation)
- Crawlbase (HTML fetch API)

Configuration:
- AMZ_FETCHER=playwright|crawlbase (default: playwright)
- CRAWLBASE_TOKEN and/or CRAWLBASE_JS_TOKEN for Crawlbase
"""

from typing import Any, Dict, List, Optional
import json
import os
import re
import urllib.parse
import urllib.request
from html import unescape


_MARKETPLACE_HOST = {
    "US": "www.amazon.com",
    "UK": "www.amazon.co.uk",
    "DE": "www.amazon.de",
    "FR": "www.amazon.fr",
    "IT": "www.amazon.it",
    "ES": "www.amazon.es",
    "JP": "www.amazon.co.jp",
    "CA": "www.amazon.ca",
    "AU": "www.amazon.com.au",
}


def _amazon_url(asin: str, marketplace: str) -> str:
    host = _MARKETPLACE_HOST.get(marketplace, _MARKETPLACE_HOST["US"])
    return f"https://{host}/dp/{asin}"


def _fetch_with_playwright(url: str) -> str:
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise RuntimeError("Playwright is not installed in this environment.") from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45000)
        try:
            page.wait_for_selector("#productTitle", timeout=10000)
        except Exception:
            pass
        html = page.content()
        browser.close()
    return html


def _fetch_with_crawlbase(url: str, use_js: bool = True) -> str:
    token = os.environ.get("CRAWLBASE_JS_TOKEN") if use_js else os.environ.get("CRAWLBASE_TOKEN")
    if not token:
        raise RuntimeError("Crawlbase token not set. Provide CRAWLBASE_TOKEN or CRAWLBASE_JS_TOKEN.")

    params = {
        "token": token,
        "url": url,
    }
    if use_js:
        params["javascript"] = "true"
    api = "https://api.crawlbase.com/"
    req_url = api + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(req_url, timeout=45) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _strip_tags(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _first_match(patterns: List[str], html: str) -> Optional[str]:
    for pat in patterns:
        m = re.search(pat, html, flags=re.I | re.S)
        if m:
            return _strip_tags(m.group(1))
    return None


def _extract_image_urls(html: str) -> List[str]:
    urls: List[str] = []
    m = re.search(r'data-a-dynamic-image=\"({[^\\\"]+})\"', html)
    if m:
        try:
            data = json.loads(unescape(m.group(1)))
            urls.extend(list(data.keys()))
        except Exception:
            pass
    return urls


def _extract_bullets(html: str) -> List[str]:
    m = re.search(r'<div id=\"feature-bullets\".*?</div>', html, flags=re.I | re.S)
    if not m:
        return []
    block = m.group(0)
    items = re.findall(r'<span class=\"a-list-item\"[^>]*>(.*?)</span>', block, flags=re.I | re.S)
    bullets = [_strip_tags(i) for i in items if _strip_tags(i)]
    return bullets


def _parse_amazon_html(html: str) -> Dict[str, Any]:
    title = _first_match([r'<span id=\"productTitle\"[^>]*>(.*?)</span>'], html)
    price_text = _first_match(
        [
            r'id=\"priceblock_ourprice\"[^>]*>(.*?)</span>',
            r'id=\"priceblock_dealprice\"[^>]*>(.*?)</span>',
            r'class=\"a-offscreen\"[^>]*>(.*?)</span>',
        ],
        html,
    )
    rating_text = _first_match(
        [
            r'id=\"acrPopover\"[^>]*title=\"(.*?)\"',
            r'data-hook=\"rating-out-of-text\"[^>]*>(.*?)</span>',
        ],
        html,
    )
    review_count_text = _first_match(
        [
            r'id=\"acrCustomerReviewText\"[^>]*>(.*?)</span>',
            r'data-hook=\"total-review-count\"[^>]*>(.*?)</span>',
        ],
        html,
    )
    brand = _first_match([r'id=\"bylineInfo\"[^>]*>(.*?)</a>'], html)
    description = _first_match([r'id=\"productDescription\"[^>]*>(.*?)</div>'], html)

    def _to_float(value: Optional[str]) -> Optional[float]:
        if not value:
            return None
        v = re.sub(r"[^0-9.]+", "", value)
        try:
            return float(v)
        except Exception:
            return None

    def _to_int(value: Optional[str]) -> Optional[int]:
        if not value:
            return None
        v = re.sub(r"[^0-9]+", "", value)
        try:
            return int(v)
        except Exception:
            return None

    return {
        "title": title,
        "price": _to_float(price_text),
        "rating": _to_float(rating_text),
        "review_count": _to_int(review_count_text),
        "bsr": None,
        "category": None,
        "bullets": _extract_bullets(html),
        "description": description,
        "variants": [],
        "image_urls": _extract_image_urls(html),
        "top_reviews": [],
        "seller": None,
        "brand": brand,
    }


def fetch_asin_data(asins: List[str], requirements: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    marketplace = (requirements or {}).get("marketplace", "US")
    fetcher = (requirements or {}).get("fetcher") or os.environ.get("AMZ_FETCHER", "playwright")
    results: Dict[str, Dict[str, Any]] = {}

    for asin in asins:
        url = _amazon_url(asin, marketplace)
        if fetcher == "crawlbase":
            html = _fetch_with_crawlbase(url, use_js=True)
        else:
            html = _fetch_with_playwright(url)
        results[asin] = _parse_amazon_html(html)

    return results
