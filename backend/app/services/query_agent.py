from __future__ import annotations

import json
import logging
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.supplier import Supplier
from app.schemas.query import QueryFilters, QueryMatch, QueryResponse
from app.services.demand import get_reorder_metrics
from app.services.llm_client import chat_completion

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are an inventory filtering assistant for a restock alert system.

Available product fields:
- category (string): the product's category
- supplier_name (string): the name of the product's supplier
- sku (string): the product's SKU code
- current_stock (integer): units currently on hand
- reorder_threshold (integer): static minimum stock level
- avg_daily_usage (number): average units sold per day (recent history)
- days_until_stockout (number, may be unknown): projected days of stock remaining \
at the current usage rate
- needs_reorder (boolean): true if the item is at or below its reorder point

Given the user's question, respond with ONLY a single JSON object (no prose, no \
markdown fences) specifying which of these filters to apply. Omit or set to null any \
filter that does not apply. Use this exact shape:

{
  "category": string or null,
  "supplier_name": string or null,
  "sku": string or null,
  "needs_reorder": true, false, or null,
  "max_days_until_stockout": number or null,
  "min_days_until_stockout": number or null,
  "max_current_stock": number or null,
  "min_current_stock": number or null,
  "limit": integer or null
}

Examples:
"which items will run out this week" -> {"max_days_until_stockout": 7}
"what needs reordering" -> {"needs_reorder": true}
"show me widgets from Acme" -> {"category": "Widgets", "supplier_name": "Acme"}
"""

_SUMMARY_SYSTEM_PROMPT = (
    "You are an inventory assistant. Given a user's question and a list of matching "
    "inventory items, write a concise 1-3 sentence plain-language summary answering "
    "the question. Only reference data present in the list; do not invent numbers."
)

_PARSE_FALLBACK_WARNING = (
    "Couldn't understand the specific intent of your question, so showing an "
    "unfiltered view instead."
)
_LLM_UNAVAILABLE_WARNING = (
    "AI query understanding is temporarily unavailable; showing an unfiltered view instead."
)


def _extract_json_object(raw: str) -> Optional[dict]:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None

    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None

    return parsed if isinstance(parsed, dict) else None


def parse_filters(raw: str) -> Tuple[QueryFilters, Optional[str]]:
    parsed = _extract_json_object(raw)
    if parsed is None:
        return QueryFilters(), _PARSE_FALLBACK_WARNING

    try:
        return QueryFilters.model_validate(parsed), None
    except Exception:
        logger.warning("Groq returned JSON that failed filter validation: %r", parsed)
        return QueryFilters(), _PARSE_FALLBACK_WARNING


def apply_filters(db: Session, filters: QueryFilters) -> List[QueryMatch]:
    query = db.query(Product)
    if filters.category:
        query = query.filter(Product.category.ilike(filters.category))
    if filters.sku:
        query = query.filter(Product.sku.ilike(filters.sku))
    if filters.max_current_stock is not None:
        query = query.filter(Product.current_stock <= filters.max_current_stock)
    if filters.min_current_stock is not None:
        query = query.filter(Product.current_stock >= filters.min_current_stock)
    if filters.supplier_name:
        query = query.join(Product.supplier).filter(Supplier.name.ilike(f"%{filters.supplier_name}%"))

    matches: List[QueryMatch] = []
    for product in query.order_by(Product.name).all():
        metrics = get_reorder_metrics(db, product)

        if filters.needs_reorder is not None and metrics.needs_reorder != filters.needs_reorder:
            continue
        if filters.max_days_until_stockout is not None and (
            metrics.days_until_stockout is None
            or metrics.days_until_stockout > filters.max_days_until_stockout
        ):
            continue
        if filters.min_days_until_stockout is not None and (
            metrics.days_until_stockout is None
            or metrics.days_until_stockout < filters.min_days_until_stockout
        ):
            continue

        matches.append(
            QueryMatch(
                product_id=product.id,
                sku=product.sku,
                name=product.name,
                category=product.category,
                current_stock=product.current_stock,
                reorder_threshold=product.reorder_threshold,
                avg_daily_usage=metrics.avg_daily_usage,
                days_until_stockout=metrics.days_until_stockout,
                needs_reorder=metrics.needs_reorder,
                supplier_name=product.supplier.name if product.supplier else None,
            )
        )

    matches.sort(key=lambda m: (m.days_until_stockout is None, m.days_until_stockout or float("inf")))

    limit = filters.limit or 20
    return matches[:limit]


def _fallback_summary(question: str, matches: List[QueryMatch]) -> str:
    if not matches:
        return f'No items matched "{question}".'
    names = ", ".join(m.name for m in matches[:3])
    remainder = len(matches) - 3
    more = f" and {remainder} more" if remainder > 0 else ""
    return f"Found {len(matches)} item(s) matching your query, including {names}{more}."


def summarize(question: str, matches: List[QueryMatch]) -> str:
    if not matches:
        item_lines = "No products matched the derived filters."
    else:
        item_lines = "\n".join(
            f"- {m.name} ({m.sku}): stock={m.current_stock}, "
            f"days_until_stockout="
            f"{m.days_until_stockout if m.days_until_stockout is not None else 'unknown'}, "
            f"needs_reorder={m.needs_reorder}"
            for m in matches[:15]
        )

    messages = [
        {"role": "system", "content": _SUMMARY_SYSTEM_PROMPT},
        {"role": "user", "content": f"Question: {question}\n\nMatching items:\n{item_lines}"},
    ]

    try:
        content = chat_completion(messages, temperature=0.3).strip()
        return content or _fallback_summary(question, matches)
    except Exception:
        logger.exception("Groq summary generation failed")
        return _fallback_summary(question, matches)


def run_query(db: Session, question: str) -> QueryResponse:
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    warning: Optional[str] = None
    raw = ""
    try:
        raw = chat_completion(messages, temperature=0.0, response_format={"type": "json_object"})
    except Exception:
        logger.exception("Groq filter extraction failed")
        warning = _LLM_UNAVAILABLE_WARNING

    filters, parse_warning = parse_filters(raw)
    if warning is None:
        warning = parse_warning

    matches = apply_filters(db, filters)
    summary = summarize(question, matches)

    return QueryResponse(
        question=question,
        filters=filters,
        products=matches,
        count=len(matches),
        summary=summary,
        warning=warning,
    )
