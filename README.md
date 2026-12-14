# Website & Docs to LLM Markdown RAG Crawler (Fast / llms.txt / MCP)

Ultra-fast, zero-browser **website and documentation crawler** that turns any docs site, knowledge base, or blog into clean, token-counted **LLM-ready Markdown** (with YAML frontmatter and optional heading-aware RAG chunks). Built for **RAG vector pipelines**, **NotebookLM**, **Cursor / Claude Projects**, **n8n / Make**, and **Model Context Protocol (MCP)** agents.

> **Try our [19 Free Live Browser Tools](https://vimplement-tools.pages.dev) (zero signup):** inspect `llms.txt` / AI Search readiness and test live data tools in your browser before crawling in bulk here.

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

## Official Global MCP Registry & Interactive Setup Hubs

Connect this Actor alongside all **20 Zero-Proxy Apify APIs** in seconds:

- **Official Global MCP Registry:** [`io.github.bergvictor/vimplement-mcp-toolkit`](https://registry.modelcontextprotocol.io/v0/servers?search=vimplement) — live listing in the official Model Context Protocol Registry.
- **Interactive MCP Config Generator:** [vimplement-tools.pages.dev/mcp-server/](https://vimplement-tools.pages.dev/mcp-server/) — 1-click copy configs for Claude Desktop, Cursor, VS Code, Windsurf, and n8n.
- **20 Free Importable n8n Workflows:** [vimplement-tools.pages.dev/n8n-templates/](https://vimplement-tools.pages.dev/n8n-templates/) — 1-click copy or download ready-to-import JSON templates (also on [GitHub](https://github.com/bergvictor/vimplement-mcp-toolkit)).
- **19 Free Live Browser Tools:** [vimplement-tools.pages.dev](https://vimplement-tools.pages.dev) — zero-signup browser checkers across all vimplement RAG, AI Search, B2B, GovCon & financial data pipelines.
- **Done-For-You 48h Pipeline Setup (`$299` flat):** [Book a custom Slack / HubSpot / Clay / n8n setup](https://www.vimplement.com/en/book?need=weekly-workflow&service=aiAutomation) — live in 48 hours, fixed price, no retainers.

## More Fast Zero-Proxy APIs by vimplement (20 Total)
- [Website Contact, Ad Pixel & Tech Stack Enricher](https://apify.com/vimplement/website-contact-pixel-tech-enricher) — B2B emails, phones, ad pixels & tech stack (`$5/1k`).
- [B2B Email Verifier: MX, SPF, DMARC & Provider Check](https://apify.com/vimplement/b2b-email-mx-smtp-deliverability-verifier) — Verify cold email lists with Google/M365/Proofpoint detection (`$3/1k`).
- [Norway Brreg B2B Company & CEO Registry Scraper](https://apify.com/vimplement/norway-brreg-company-lead-registry-scraper) — Official Norwegian companies, new startups & CEO roles (`$5/1k`).
- [Shopify Store Product, Price, Discount & Stock Scraper](https://apify.com/vimplement/shopify-store-product-catalog-monitor) — Fast DTC price, discount & stock monitor (`$1/1k`).
- [PDF & Document to Markdown](https://apify.com/vimplement/document-to-markdown) — OCR + clean document conversion.
- [Career Site Job Scraper](https://apify.com/vimplement/career-site-jobs) — Direct ATS career page job extractor.
- [AI Search (GEO) & llms.txt Readiness Auditor](https://apify.com/vimplement/ai-search-geo-llms-txt-readiness-auditor) — Audit `robots.txt` AI bots (`GPTBot`, `ClaudeBot`, `PerplexityBot`), `/llms.txt`, `sitemap.xml`, Schema.org & 0–100 GEO score (`$5/1k`).
- [Podcast Host Email, RSS Feed & Episode Scraper](https://apify.com/vimplement/podcast-rss-host-email-episode-scraper) — Zero-proxy Apple Podcasts & RSS host `<itunes:email>`, active status, sponsors, MP3 & transcripts (`$5/1k`).
- [Browse all 20 Zero-Proxy Apify APIs](https://apify.com/vimplement) — RAG crawlers, PDF/OCR Markdown, ATS jobs, B2B lead gen, SEC Form 13F/4/D, USASpending, SAM.gov, Federal Register, OpenFDA, EU TED & ClinicalTrials.
