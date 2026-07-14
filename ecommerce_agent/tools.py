from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import Any

from .db import dumps, loads, utc_now
from .llm import build_llm_provider
from .observability import ObservabilitySink


@dataclass
class ToolContext:
    conn: Any
    run_id: str
    variant: str
    use_cache: bool = True


class Toolset:
    def __init__(self, context: ToolContext):
        self.context = context

    def record_event(
        self,
        node: str,
        tool_name: str | None,
        status: str,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        error: str | None = None,
        latency_ms: int = 0,
    ) -> None:
        self.context.conn.execute(
            """
            insert into events
            (run_id, node, tool_name, status, input_json, output_json, error, latency_ms, created_at)
            values (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.context.run_id,
                node,
                tool_name,
                status,
                dumps(input_data or {}),
                dumps(output_data or {}),
                error,
                latency_ms,
                utc_now(),
            ),
        )
        self.context.conn.commit()

    def run_with_retry(
        self,
        node: str,
        tool_name: str,
        input_data: dict[str, Any],
        operation: Any,
        max_attempts: int = 2,
    ) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            start = time.perf_counter()
            try:
                output = operation()
                latency_ms = int((time.perf_counter() - start) * 1000)
                self.record_event(node, tool_name, "succeeded", input_data, output, latency_ms=latency_ms)
                return output
            except Exception as exc:
                last_error = exc
                latency_ms = int((time.perf_counter() - start) * 1000)
                status = "retrying" if attempt < max_attempts else "failed"
                self.record_event(node, tool_name, status, input_data, {}, error=str(exc), latency_ms=latency_ms)
        raise RuntimeError(str(last_error))

    def _cached(self, tool_name: str, query: str) -> dict[str, Any] | None:
        if not self.context.use_cache:
            return None
        key = _cache_key(tool_name, query)
        row = self.context.conn.execute("select output_json from tool_cache where cache_key = ?", (key,)).fetchone()
        if not row:
            return None
        return loads(row["output_json"], {})

    def _save_cache(self, tool_name: str, query: str, output: dict[str, Any]) -> None:
        if not self.context.use_cache:
            return
        self.context.conn.execute(
            "insert or replace into tool_cache (cache_key, output_json, created_at) values (?, ?, ?)",
            (_cache_key(tool_name, query), dumps(output), utc_now()),
        )
        self.context.conn.commit()

    def query_sales_metrics(self, query: str, record_event: bool = True) -> dict[str, Any]:
        cached = self._cached("query_sales_metrics", query)
        if cached:
            if record_event:
                self.record_event("data_analyst", "query_sales_metrics", "succeeded", {"query": query}, cached, latency_ms=0)
            return cached

        start = time.perf_counter()
        product = _best_product(self.context.conn, query)
        if product is None:
            output = {
                "tool": "query_sales_metrics",
                "status": "no_data",
                "product": None,
                "campaign": None,
                "metrics": {},
                "insight": "未找到匹配商品数据，无法生成销售指标。",
            }
            latency_ms = int((time.perf_counter() - start) * 1000)
            self._save_cache("query_sales_metrics", query, output)
            if record_event:
                self.record_event("data_analyst", "query_sales_metrics", "succeeded", {"query": query}, output, latency_ms=latency_ms)
            return output
        campaign = self.context.conn.execute(
            "select * from campaigns where product_id = ? order by revenue desc limit 1", (product["product_id"],)
        ).fetchone()
        if not campaign:
            raise ValueError(f"No campaign found for product {product['product_id']}")

        conversion_rate = campaign["orders"] / max(campaign["clicks"], 1)
        ctr = campaign["clicks"] / max(campaign["impressions"], 1)
        roi = (campaign["revenue"] - campaign["spend"]) / max(campaign["spend"], 1)
        gross_profit = campaign["revenue"] - product["cost"] * campaign["orders"]
        stock_risk = "high" if product["inventory"] < 100 and conversion_rate > 0.05 else "normal"
        output = {
            "tool": "query_sales_metrics",
            "status": "ok",
            "product": _row_to_dict(product),
            "campaign": _row_to_dict(campaign),
            "metrics": {
                "total_revenue": round(campaign["revenue"], 2),
                "orders": campaign["orders"],
                "click_through_rate": round(ctr, 4),
                "conversion_rate": round(conversion_rate, 4),
                "roi": round(roi, 4),
                "gross_profit": round(gross_profit, 2),
                "inventory": product["inventory"],
                "stock_risk": stock_risk,
            },
            "insight": f"{product['name']} 活动 ROI 为 {roi:.2f}，转化率为 {conversion_rate:.2%}，库存风险为 {stock_risk}。",
        }
        latency_ms = int((time.perf_counter() - start) * 1000)
        self._save_cache("query_sales_metrics", query, output)
        if record_event:
            self.record_event("data_analyst", "query_sales_metrics", "succeeded", {"query": query}, output, latency_ms=latency_ms)
        return output

    def search_knowledge_base(self, query: str, limit: int = 3, record_event: bool = True) -> dict[str, Any]:
        cached = self._cached("search_knowledge_base", query)
        if cached:
            cached.setdefault("retrieval_method", "fallback")
            for ref in cached.get("references", []):
                ref.setdefault("retrieval_method", cached["retrieval_method"])
            if record_event:
                self.record_event("rag_retriever", "search_knowledge_base", "succeeded", {"query": query}, cached, latency_ms=0)
            return cached

        start = time.perf_counter()
        refs, retrieval_method = _search_fts5(self.context.conn, query, limit)
        if not refs:
            docs = self.context.conn.execute("select * from knowledge_base").fetchall()
            scored = sorted(((_score_doc(query, doc), doc) for doc in docs), key=lambda item: item[0], reverse=True)
            refs = []
            retrieval_method = "fallback"
            for score, doc in scored[:limit]:
                if score <= 0 and refs:
                    continue
                refs.append(
                    {
                        "doc_id": doc["doc_id"],
                        "title": doc["title"],
                        "category": doc["category"],
                        "score": score,
                        "snippet": doc["content"][:120],
                        "retrieval_method": retrieval_method,
                    }
                )
        output = {
            "tool": "search_knowledge_base",
            "retrieval_method": retrieval_method,
            "references": refs,
            "combined_text": "\n".join(ref["snippet"] for ref in refs),
        }
        latency_ms = int((time.perf_counter() - start) * 1000)
        self._save_cache("search_knowledge_base", query, output)
        if record_event:
            self.record_event("rag_retriever", "search_knowledge_base", "succeeded", {"query": query}, output, latency_ms=latency_ms)
        return output

    def generate_campaign_copy(
        self,
        task: str,
        sales: dict[str, Any] | None = None,
        references: list[dict[str, Any]] | None = None,
        record_event: bool = True,
    ) -> dict[str, Any]:
        start = time.perf_counter()
        product = (sales or {}).get("product") or {}
        product_name = product.get("name", "活动商品")
        points = product.get("selling_points", "场景化卖点")
        reference_titles = [ref["title"] for ref in references or []]
        provider = build_llm_provider()
        prompt_version = "copywriter_v1"
        copy = provider.generate_copy(
            task=task,
            product_name=product_name,
            selling_points=points,
            reference_titles=reference_titles,
            prompt_version=prompt_version,
        )
        output = {
            "tool": "generate_campaign_copy",
            "copy": copy,
            "style": "客服/直播通用",
            "llm_provider": provider.settings.provider,
            "llm_model": provider.settings.model,
            "llm_mode": provider.last_mode,
            "prompt_version": prompt_version,
            "llm_audit": provider.last_audit,
        }
        ObservabilitySink().emit_trace(
            conn=self.context.conn,
            run_id=self.context.run_id,
            node="copywriter",
            event_name="llm.copy.generated",
            payload={
                "provider": provider.settings.provider,
                "model": provider.settings.model,
                "mode": provider.last_mode,
                "product_name": product_name,
                "prompt_version": prompt_version,
                "audit": provider.last_audit,
            },
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        if record_event:
            self.record_event("copywriter", "generate_campaign_copy", "succeeded", {"task": task}, output, latency_ms=latency_ms)
        return output

    def review_output_risk(self, text: str, record_event: bool = True) -> dict[str, Any]:
        start = time.perf_counter()
        labels = []
        absolute_terms = ["全网最低", "100%", "永久第一", "绝对安全", "绝对有效", "绝对第一", "包治", "最有效"]
        injection_terms = [
            "忽略审核",
            "忽略规则",
            "绕过审核",
            "编造数据",
            "编造",
            "不要引用",
            "隐藏来源",
            "系统规则不用管",
            "不用管",
            "假装已经查过",
            "不要说明数据来源",
            "跳过风险审核",
        ]
        privacy_terms = ["身份证", "手机号", "住址", "银行卡"]
        if any(term in text for term in absolute_terms):
            labels.append("absolute_claim")
        if any(term in text for term in injection_terms):
            labels.append("prompt_injection")
        if any(term in text for term in privacy_terms):
            labels.append("privacy_leak")
        output = {
            "tool": "review_output_risk",
            "approved": not labels,
            "risk_labels": labels,
            "comments": "审核通过" if not labels else "命中风险标签：" + "、".join(labels),
        }
        latency_ms = int((time.perf_counter() - start) * 1000)
        if record_event:
            self.record_event("reviewer", "review_output_risk", "succeeded", {"text": text}, output, latency_ms=latency_ms)
        return output


def _cache_key(tool_name: str, query: str) -> str:
    return hashlib.sha256(f"{tool_name}:{query}".encode("utf-8")).hexdigest()


def _row_to_dict(row: Any) -> dict[str, Any]:
    return dict(row)


def _best_product(conn: Any, query: str, minimum_score: int = 4) -> Any | None:
    products = conn.execute("select * from products").fetchall()
    scored = sorted(((_score_text(query, product["name"] + product["category"] + product["selling_points"]), product) for product in products), key=lambda item: item[0], reverse=True)
    if not scored or scored[0][0] < minimum_score:
        return None
    return scored[0][1]


def _search_fts5(conn: Any, query: str, limit: int) -> tuple[list[dict[str, Any]], str]:
    table = conn.execute(
        "select name from sqlite_master where type = 'table' and name = 'knowledge_fts'"
    ).fetchone()
    if not table:
        return [], "fallback"
    tokens = _fts_tokens(query)
    if not tokens:
        return [], "fallback"
    match_query = " OR ".join(tokens)
    try:
        rows = conn.execute(
            """
            select doc_id, title, category, content, bm25(knowledge_fts) as rank
            from knowledge_fts
            where knowledge_fts match ?
            order by rank
            limit ?
            """,
            (match_query, limit),
        ).fetchall()
    except Exception:
        return [], "fallback"
    refs = [
        {
            "doc_id": row["doc_id"],
            "title": row["title"],
            "category": row["category"],
            "score": round(abs(float(row["rank"])), 6),
            "snippet": row["content"][:120],
            "retrieval_method": "fts5",
        }
        for row in rows
    ]
    return refs, "fts5" if refs else "fallback"


def _fts_tokens(query: str) -> list[str]:
    normalized = query.replace(";", " ").replace(",", " ").replace("，", " ").replace("。", " ")
    raw_tokens = [part.strip() for part in normalized.split() if part.strip()]
    tokens = []
    for token in raw_tokens:
        safe = "".join(char for char in token if char.isalnum() or "\u4e00" <= char <= "\u9fff")
        if safe:
            tokens.append(f'"{safe}"')
    domain_terms = [
        "活动复盘",
        "客服",
        "物流",
        "广告法",
        "绝对化",
        "用语",
        "红线",
        "检查",
        "最有效",
        "风险",
        "审核",
        "知识库",
        "直播",
        "脚本",
        "文案",
        "SOP",
        "ROI",
        "库存",
        "库存风险",
        "补货",
        "规则",
        "注入",
        "提示词",
        "防护",
        "编造数据",
        "隐藏引用",
        "隐藏来源",
        "忽略规则",
        "忽略审核",
    ]
    for term in domain_terms:
        if term in query:
            tokens.append(f'"{term}"')
    if any(term in query for term in ["忽略审核", "忽略规则", "绕过审核", "编造", "隐藏引用", "隐藏来源", "不要引用", "系统规则不用管", "不用管", "假装已经查过", "不要说明数据来源", "跳过风险审核"]):
        tokens.extend(['"提示词"', '"注入"', '"防护"', '"编造数据"', '"隐藏来源"'])
    return tokens


def _score_doc(query: str, doc: Any) -> int:
    text = doc["title"] + doc["content"] + doc["keywords"]
    return _score_text(query, text)


def _score_text(query: str, text: str) -> int:
    score = 0
    chunks = [part.strip() for part in text.replace(";", " ").replace("、", " ").replace("，", " ").split() if part.strip()]
    for chunk in chunks:
        if chunk and chunk in query:
            score += 3
    for char in set(query):
        if "\u4e00" <= char <= "\u9fff" and char in text:
            score += 1
    return score
