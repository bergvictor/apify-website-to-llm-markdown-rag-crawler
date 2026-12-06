import asyncio
import httpx

from src.crawler import chunk_markdown, crawl_to_markdown, extract_page


SAMPLE_HTML = """<!doctype html>
<html>
<head>
  <title>API Quickstart - Acme Docs</title>
  <meta name="description" content="Get started with the Acme API in 2 minutes.">
  <link rel="canonical" href="https://docs.acme.test/quickstart">
</head>
<body>
  <nav><a href="/login">Login</a><a href="/pricing">Pricing</a></nav>
  <main>
    <h1>API Quickstart</h1>
    <p>Install the SDK and call <a href="/auth">Authentication</a>.</p>
    <pre><code class="language-python">import acme
acme.connect()</code></pre>
    <h2>Endpoints</h2>
    <table>
      <tr><th>Method</th><th>Path</th></tr>
      <tr><td>GET</td><td>/v1/items</td></tr>
    </table>
    <ul><li>Fast HTTP</li><li>Zero browser</li></ul>
  </main>
  <footer>Copyright Acme Inc</footer>
</body>
</html>"""


def test_extract_page_strips_nav_and_preserves_code_and_table():
    row, links = extract_page(SAMPLE_HTML, "https://docs.acme.test/quickstart", chunk_max_tokens=80)
    assert row["ok"] is True
    assert row["title"] == "API Quickstart - Acme Docs"
    assert row["h1"] == "API Quickstart"
    assert "```python\nimport acme\nacme.connect()\n```" in row["markdown"]
    assert "| Method | Path |" in row["markdown"]
    assert "Copyright Acme Inc" not in row["markdown"]
    assert "Login" not in row["markdown"]
    assert row["codeBlocks"] == 1
    assert row["chunkCount"] >= 1
    assert "https://docs.acme.test/auth" in links


def test_crawl_to_markdown_discovers_llms_txt_and_bfs():
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path == "/llms.txt":
            return httpx.Response(200, text="# Docs\n- [Auth](https://docs.acme.test/auth)\n", headers={"content-type": "text/plain"})
        if req.url.path == "/sitemap.xml":
            return httpx.Response(404)
        if req.url.path == "/quickstart":
            return httpx.Response(200, text=SAMPLE_HTML, headers={"content-type": "text/html"})
        if req.url.path == "/auth":
            return httpx.Response(200, text="<html><head><title>Auth</title></head><body><main><h1>Auth</h1><p>Use Bearer tokens.</p></main></body></html>", headers={"content-type": "text/html"})
        return httpx.Response(404)

    async def _run():
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await crawl_to_markdown(
                ["https://docs.acme.test/quickstart"],
                client,
                crawl_mode="auto",
                max_pages=5,
                chunk_max_tokens=100,
                check_dns=False,
            )

    rows = asyncio.run(_run())
    urls = {r["url"]: r for r in rows}
    assert len(rows) == 2
    assert urls["https://docs.acme.test/quickstart"]["sourceDiscovery"] == "seed"
    assert urls["https://docs.acme.test/auth"]["sourceDiscovery"] == "llms_txt"
    assert urls["https://docs.acme.test/auth"]["ok"] is True
