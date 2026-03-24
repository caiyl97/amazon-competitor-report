import argparse
import json
import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Tuple

try:
    from online_fetcher import fetch_asin_data
except Exception:
    fetch_asin_data = None


def _now_iso() -> str:
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def _coerce_float(value):
    if value is None:
        return None
    try:
        return float(value)
    except Exception:
        return None


def _coerce_int(value):
    if value is None:
        return None
    try:
        return int(value)
    except Exception:
        try:
            return int(float(value))
        except Exception:
            return None


def _safe_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _normalize_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "asin": raw.get("asin"),
        "title": raw.get("title"),
        "price": _coerce_float(raw.get("price")),
        "rating": _coerce_float(raw.get("rating")),
        "review_count": _coerce_int(raw.get("review_count")),
        "bsr": _coerce_int(raw.get("bsr")),
        "category": raw.get("category"),
        "bullets": _safe_list(raw.get("bullets")),
        "description": raw.get("description"),
        "variants": _safe_list(raw.get("variants")),
        "image_urls": _safe_list(raw.get("image_urls")),
        "top_reviews": _safe_list(raw.get("top_reviews")),
        "seller": raw.get("seller"),
        "brand": raw.get("brand"),
        "raw": raw,
    }


def _tokenize(text: str) -> List[str]:
    if not text:
        return []
    cleaned = []
    for ch in text:
        if ch.isalnum() or ch in ["-", "_"]:
            cleaned.append(ch)
        else:
            cleaned.append(" ")
    tokens = [t.lower() for t in "".join(cleaned).split() if len(t) >= 3]
    return tokens


def _keyword_counts(records: List[Dict[str, Any]], top_k: int = 10) -> List[Tuple[str, int]]:
    counts: Dict[str, int] = {}
    for rec in records:
        parts = []
        parts.extend(_safe_list(rec.get("bullets")))
        parts.extend(_safe_list(rec.get("top_reviews")))
        if rec.get("title"):
            parts.append(rec.get("title"))
        for p in parts:
            for tok in _tokenize(str(p)):
                counts[tok] = counts.get(tok, 0) + 1
    items = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return items[:top_k]


def _best_by(records: List[Dict[str, Any]], key: str, reverse: bool = False):
    candidates = [r for r in records if r.get(key) is not None]
    if not candidates:
        return None
    return sorted(candidates, key=lambda r: r.get(key), reverse=reverse)[0]


def _render_table(records: List[Dict[str, Any]]) -> str:
    headers = ["ASIN", "标题", "价格", "评分", "评论数", "BSR", "品牌"]
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in records:
        lines.append("| " + " | ".join([
            str(r.get("asin") or ""),
            str(r.get("title") or ""),
            str(r.get("price") if r.get("price") is not None else ""),
            str(r.get("rating") if r.get("rating") is not None else ""),
            str(r.get("review_count") if r.get("review_count") is not None else ""),
            str(r.get("bsr") if r.get("bsr") is not None else ""),
            str(r.get("brand") or ""),
        ]) + " |")
    return "\n".join(lines)


def generate_report(records: List[Dict[str, Any]], requirements: Dict[str, Any]) -> str:
    lang = (requirements or {}).get("language", "zh")
    marketplace = (requirements or {}).get("marketplace", "US")
    focus = (requirements or {}).get("focus", [])

    if lang == "en":
        title = "Amazon Competitor Report"
        overview_label = "Overview"
        table_label = "Competitor Snapshot"
        price_label = "Price Positioning"
        rating_label = "Rating & Reviews"
        keyword_label = "Recurring Keywords"
        conclusion_label = "Conclusions"
    else:
        title = "亚马逊竞品报告"
        overview_label = "概览"
        table_label = "竞品概览表"
        price_label = "价格与定位"
        rating_label = "评分与评论"
        keyword_label = "高频关键词"
        conclusion_label = "结论与机会"

    best_price = _best_by(records, "price", reverse=False)
    best_rating = _best_by(records, "rating", reverse=True)
    most_reviews = _best_by(records, "review_count", reverse=True)
    best_bsr = _best_by(records, "bsr", reverse=False)

    keywords = _keyword_counts(records, top_k=10)

    lines = []
    lines.append(f"# {title}")
    lines.append("")
    lines.append(f"{overview_label}")
    lines.append(f"- 生成时间: {_now_iso()}")
    lines.append(f"- Marketplace: {marketplace}")
    if focus:
        lines.append(f"- 关注点: {', '.join(focus)}")
    lines.append("")

    lines.append(f"## {table_label}")
    lines.append(_render_table(records))
    lines.append("")

    lines.append(f"## {price_label}")
    if best_price:
        lines.append(f"- 最低价: {best_price.get('asin')} ({best_price.get('price')})")
    else:
        lines.append("- 价格数据不足")
    lines.append("")

    lines.append(f"## {rating_label}")
    if best_rating:
        lines.append(f"- 最高评分: {best_rating.get('asin')} ({best_rating.get('rating')})")
    else:
        lines.append("- 评分数据不足")
    if most_reviews:
        lines.append(f"- 评论最多: {most_reviews.get('asin')} ({most_reviews.get('review_count')})")
    else:
        lines.append("- 评论数数据不足")
    if best_bsr:
        lines.append(f"- 最佳BSR: {best_bsr.get('asin')} ({best_bsr.get('bsr')})")
    else:
        lines.append("- BSR数据不足")
    lines.append("")

    lines.append(f"## {keyword_label}")
    if keywords:
        for k, v in keywords:
            lines.append(f"- {k}: {v}")
    else:
        lines.append("- 无关键词数据")
    lines.append("")

    lines.append(f"## {conclusion_label}")
    lines.append("- 结合价格、评分与评论规模，优先锁定高评分且评论增长快的竞品进行对标。")
    lines.append("- 若存在明显低价竞品，需评估其配置/材质差异，避免简单价格战。")
    lines.append("- 高频关键词可用于优化Listing标题、五点描述与广告投放词包。")

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", help="Path to input JSON")
    parser.add_argument("--output", help="Path to write report (optional)")
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            payload = json.load(f)
    else:
        payload = json.load(sys.stdin)

    mode = payload.get("mode", "auto")
    asins = payload.get("asins", [])
    data = payload.get("data", {})
    requirements = payload.get("requirements", {})

    records: Dict[str, Dict[str, Any]] = {}

    fetched = {}
    if mode in ["auto", "online"] and asins:
        if fetch_asin_data is None:
            if mode == "online":
                raise RuntimeError("online_fetcher is not available. Provide data or implement online_fetcher.")
        else:
            try:
                fetched = fetch_asin_data(asins, requirements)
            except Exception:
                if mode == "online":
                    raise

    for asin in asins:
        source = None
        if asin in fetched:
            source = fetched[asin]
        elif asin in data:
            source = data[asin]
        if source:
            source = dict(source)
            source["asin"] = asin
            records[asin] = _normalize_record(source)

    if not records:
        raise RuntimeError("No competitor data available. Provide data or enable online fetching.")

    report = generate_report(list(records.values()), requirements)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report)
    else:
        sys.stdout.write(report)


if __name__ == "__main__":
    main()
