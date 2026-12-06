# Website & Docs to LLM Markdown RAG Crawler (Fast / llms.txt / MCP)

Ultra-fast, zero-browser **website and documentation crawler** that turns any docs site, knowledge base, or blog into clean, token-counted **LLM-ready Markdown** (with YAML frontmatter and optional heading-aware RAG chunks). Built for **RAG vector pipelines**, **NotebookLM**, **Cursor / Claude Projects**, **n8n / Make**, and **Model Context Protocol (MCP)** agents.

## Why use this crawler instead of a headless browser?
- **10x faster & zero browser RAM overhead** — Pure async HTTP + semantic HTML-to-Markdown conversion crawls 25+ docs pages in seconds on 512 MB memory.
- **Native `llms.txt` & `sitemap.xml` discovery** — Automatically reads `/llms.txt`, `/sitemap.xml` (including sitemap indexes), and falls back to same-domain BFS links.
- **Clean signal, zero boilerplate** — Strips navbars, footers, sidebars, cookie banners, scripts, and SVGs while preserving headings (`#`–`######`), fenced code blocks with language tags, Markdown tables, lists, and absolute links.
- **Built-in RAG chunking** — Set `chunkMaxTokens` (e.g. `500`) to automatically split every page on heading & paragraph boundaries with per-chunk token estimates ready for Pinecone, Qdrant, Supabase pgvector, or OpenAI Vector Stores.

## Example Input
```json
{
  "startUrls": ["https://modelcontextprotocol.io/introduction"],
  "crawlMode": "auto",
  "maxPages": 25,
  "includePathPrefix": "",
  "includeFrontmatter": true,
  "chunkMaxTokens": 500
}
```

## Example Output Item
```json
{
  "url": "https://modelcontextprotocol.io/introduction",
  "title": "Introduction - Model Context Protocol",
  "h1": "Introduction",
  "headings": ["Introduction", "General architecture", "Quickstart"],
  "markdown": "---\ntitle: \"Introduction - Model Context Protocol\"\nurl: \"https://modelcontextprotocol.io/introduction\"\nwordCount: 412\nestTokens: 645\n---\n\n# Introduction\n...",
  "chunks": [
    { "index": 0, "heading": "Introduction", "text": "# Introduction\n...", "estTokens": 318 }
  ],
  "chunkCount": 2,
  "wordCount": 412,
  "estTokens": 645,
  "codeBlocks": 2,
  "sourceDiscovery": "seed",
  "httpStatus": 200,
  "ok": true
}
```

## Quickstart: n8n / Make HTTP Request Node
```json
POST https://api.apify.com/v2/acts/vimplement~website-to-llm-markdown-rag-crawler/run-sync-get-dataset-items?token=YOUR_APIFY_TOKEN
Content-Type: application/json

{
  "startUrls": ["https://docs.python.org/3/library/asyncio.html"],
  "crawlMode": "single",
  "chunkMaxTokens": 600
}
```

## Quickstart: AI Agents (Apify MCP Server)
Connect directly to Claude Desktop, Cursor, or any MCP client:
- Server URL: `https://mcp.apify.com/?actors=vimplement/website-to-llm-markdown-rag-crawler`

## Fair Pay-Per-Event Pricing
- **`$0.002` per crawled page** (`$2.00` per 1,000 clean LLM Markdown pages)
- **`$0.001` Actor start fee**
- Failed, empty, or non-HTML URLs (`ok: false`) are never charged.
