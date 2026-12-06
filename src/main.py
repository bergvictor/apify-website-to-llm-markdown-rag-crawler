"""Apify Actor entry point for Website & Docs to LLM Markdown RAG Crawler."""
from __future__ import annotations

import httpx
from apify import Actor

from .crawler import crawl_to_markdown

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LLM-Markdown-RAG-Crawler/1.0; +https://apify.com/vimplement)",
    "Accept": "text/html,application/xhtml+xml,text/markdown,text/plain;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        start_urls = [str(u).strip() for u in (inp.get("startUrls") or []) if str(u).strip()]
        crawl_mode = str(inp.get("crawlMode") or "auto").strip().lower()
        if crawl_mode not in {"auto", "sitemap", "links", "single"}:
            crawl_mode = "auto"
        max_pages = max(1, min(500, int(inp.get("maxPages", 25))))
        include_prefix = str(inp.get("includePathPrefix") or "").strip()
        exclude_patterns = [str(x).strip() for x in (inp.get("excludePatterns") or []) if str(x).strip()]
        include_frontmatter = bool(inp.get("includeFrontmatter", True))
        chunk_max_tokens = max(0, min(8000, int(inp.get("chunkMaxTokens", 0))))
        concurrency = max(1, min(20, int(inp.get("concurrency", 8))))

        if not start_urls:
            Actor.log.warning("No startUrls provided in input.")
            return

        limits = httpx.Limits(max_connections=concurrency * 2, max_keepalive_connections=concurrency)
        async with httpx.AsyncClient(headers=HEADERS, timeout=18.0, limits=limits) as client:
            rows = await crawl_to_markdown(
                start_urls,
                client,
                crawl_mode=crawl_mode,
                max_pages=max_pages,
                include_path_prefix=include_prefix,
                exclude_patterns=exclude_patterns,
                include_frontmatter=include_frontmatter,
                chunk_max_tokens=chunk_max_tokens,
                concurrency=concurrency,
            )

        ok_rows = [r for r in rows if r.get("ok")]
        if rows:
            await Actor.push_data(rows)
        if ok_rows:
            try:
                await Actor.charge(event_name="page-crawled", count=len(ok_rows))
            except Exception:
                pass

        stats = {
            "crawled": len(rows),
            "ok": len(ok_rows),
            "failed": len(rows) - len(ok_rows),
            "totalWords": sum(int(r.get("wordCount") or 0) for r in ok_rows),
            "totalEstTokens": sum(int(r.get("estTokens") or 0) for r in ok_rows),
        }
        await Actor.set_value("OUTPUT", stats)
