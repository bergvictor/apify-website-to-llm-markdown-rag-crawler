"""Fast zero-browser website & documentation crawler producing clean LLM-ready Markdown & RAG chunks."""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
import xml.etree.ElementTree as ET
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse

import httpx
from bs4 import BeautifulSoup, NavigableString, Tag

SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif",
    ".pdf", ".zip", ".gz", ".tar", ".mp4", ".mp3", ".webm", ".woff", ".woff2", ".ttf",
    ".css", ".js", ".mjs", ".map", ".xml", ".json", ".rss", ".atom",
}
BOILERPLATE_TAGS = {"script", "style", "noscript", "svg", "iframe", "canvas", "form", "button", "template"}
CHROME_TAGS = {"nav", "footer", "aside"}
NOISE_ATTR_RE = re.compile(
    r"(cookie|consent|banner|modal|popup|drawer|sidebar|toc|table-of-contents|breadcrumb|pagination|share-btn|social-share|newsletter|announcement|sr-only|visually-hidden)",
    re.I,
)
LANG_RE = re.compile(r"(?:language|lang)-([a-z0-9_+#.-]+)", re.I)
LLMS_URL_RE = re.compile(r"https?://[^\s\)\]>\"']+")


def normalize_url(raw: str, base: str = "") -> str:
    s = raw.strip()
    if not s or s.startswith(("mailto:", "tel:", "javascript:", "data:", "#")):
        return ""
    if base:
        s = urljoin(base, s)
    elif not re.match(r"^https?://", s, re.I):
        s = "https://" + s
    s, _ = urldefrag(s)
    p = urlparse(s)
    if p.scheme.lower() not in ("http", "https") or not p.netloc:
        return ""
    path = p.path or "/"
    if len(path) > 1 and path.endswith("/"):
        path = path[:-1]
    query = f"?{p.query}" if p.query else ""
    return f"{p.scheme.lower()}://{p.netloc.lower()}{path}{query}"


def is_public_host(hostname: str) -> bool:
    if not hostname or hostname.lower() in {"localhost", "localhost.localdomain"}:
        return False
    try:
        infos = socket.getaddrinfo(hostname, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def is_allowed_url(url: str, allowed_hosts: set[str], prefix: str, excludes: list[str]) -> bool:
    p = urlparse(url)
    host = p.netloc.lower().split(":", 1)[0]
    if host not in allowed_hosts:
        return False
    path_low = (p.path or "/").lower()
    if any(path_low.endswith(ext) for ext in SKIP_EXTS):
        return False
    if prefix and not (p.path or "/").startswith(prefix):
        return False
    full_low = url.lower()
    if any(ex in full_low for ex in excludes):
        return False
    return True


def _is_noise_node(tag: Tag) -> bool:
    if tag.name in BOILERPLATE_TAGS or tag.name in CHROME_TAGS:
        return True
    role = (tag.get("role") or "").lower()
    if role in {"navigation", "banner", "contentinfo", "complementary", "dialog"}:
        return True
    if tag.get("aria-hidden") == "true" or tag.has_attr("hidden"):
        return True
    classes = " ".join(tag.get("class") or [])
    tid = str(tag.get("id") or "")
    if NOISE_ATTR_RE.search(f"{classes} {tid}"):
        # Don't strip large main containers that happen to have a noisy wrapper name
        if tag.name in {"main", "article", "body"}:
            return False
        if len(tag.get_text(" ", strip=True)) < 1500:
            return True
    return False


def _inline_md(node: Tag | NavigableString, base_url: str) -> str:
    if isinstance(node, NavigableString):
        return re.sub(r"[ \t\r\n]+", " ", str(node))
    if not isinstance(node, Tag) or _is_noise_node(node):
        return ""
    name = node.name
    if name == "br":
        return "\n"
    if name == "code":
        txt = node.get_text("", strip=False).strip()
        return f"`{txt}`" if txt else ""
    if name == "a":
        text = "".join(_inline_md(c, base_url) for c in node.children).strip()
        href = normalize_url(str(node.get("href") or ""), base_url)
        if not text:
            return ""
        return f"[{text}]({href})" if href else text
    if name in ("strong", "b"):
        inner = "".join(_inline_md(c, base_url) for c in node.children).strip()
        return f"**{inner}**" if inner else ""
    if name in ("em", "i"):
        inner = "".join(_inline_md(c, base_url) for c in node.children).strip()
        return f"*{inner}*" if inner else ""
    return "".join(_inline_md(c, base_url) for c in node.children)


def _table_md(table: Tag, base_url: str) -> str:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [
            _inline_md(td, base_url).strip().replace("|", "\\|").replace("\n", " ")
            for td in tr.find_all(["th", "td"], recursive=False)
        ]
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    cols = max(len(r) for r in rows)
    norm = [r + [""] * (cols - len(r)) for r in rows]
    lines = [
        "| " + " | ".join(norm[0]) + " |",
        "| " + " | ".join(["---"] * cols) + " |",
    ]
    for r in norm[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def _list_md(lst: Tag, base_url: str, depth: int = 0) -> str:
    ordered = lst.name == "ol"
    indent = "  " * depth
    out: list[str] = []
    idx = 1
    for li in lst.find_all("li", recursive=False):
        parts: list[str] = []
        sublists: list[str] = []
        for child in li.children:
            if isinstance(child, Tag) and child.name in ("ul", "ol"):
                sub = _list_md(child, base_url, depth + 1)
                if sub:
                    sublists.append(sub)
            else:
                parts.append(_inline_md(child, base_url))
        line = re.sub(r"\s+", " ", "".join(parts)).strip()
        if line:
            bullet = f"{idx}." if ordered else "-"
            out.append(f"{indent}{bullet} {line}")
            idx += 1
        out.extend(sublists)
    return "\n".join(out)


def _blocks_md(container: Tag, base_url: str, stats: dict) -> list[str]:
    blocks: list[str] = []
    for child in container.children:
        if isinstance(child, NavigableString):
            txt = re.sub(r"\s+", " ", str(child)).strip()
            if len(txt) > 1 and any(ch.isalnum() for ch in txt):
                blocks.append(txt)
            continue
        if not isinstance(child, Tag) or _is_noise_node(child):
            continue
        name = child.name
        if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(name[1])
            txt = re.sub(r"\s+", " ", child.get_text(" ", strip=True)).strip()
            if txt:
                blocks.append(f"{'#' * level} {txt}")
                if level <= 3:
                    stats["headings"].append(txt)
        elif name == "pre":
            code_tag = child.find("code")
            raw_code = (code_tag or child).get_text("", strip=False).strip("\n")
            cls = " ".join((code_tag.get("class") if code_tag else []) or (child.get("class") or []))
            m = LANG_RE.search(cls)
            lang = m.group(1) if m else ""
            if raw_code.strip():
                stats["code_blocks"] += 1
                blocks.append(f"```{lang}\n{raw_code}\n```")
        elif name in ("ul", "ol"):
            md = _list_md(child, base_url)
            if md:
                blocks.append(md)
        elif name == "table":
            md = _table_md(child, base_url)
            if md:
                blocks.append(md)
        elif name == "blockquote":
            txt = re.sub(r"\s+", " ", _inline_md(child, base_url)).strip()
            if txt:
                blocks.append("\n".join(f"> {line}" for line in txt.splitlines()))
        elif name == "p":
            txt = re.sub(r"[ \t]+", " ", _inline_md(child, base_url)).strip()
            if txt:
                blocks.append(txt)
        elif name == "hr":
            blocks.append("---")
        else:
            blocks.extend(_blocks_md(child, base_url, stats))
    return blocks


def chunk_markdown(markdown: str, max_tokens: int) -> list[dict]:
    if max_tokens <= 0 or not markdown.strip():
        return []
    max_chars = max(200, max_tokens * 4)
    chunks: list[dict] = []
    current_heading = ""
    buf: list[str] = []
    buf_len = 0

    def _flush() -> None:
        nonlocal buf, buf_len
        text = "\n\n".join(buf).strip()
        if text:
            chunks.append({
                "index": len(chunks),
                "heading": current_heading,
                "text": text,
                "estTokens": max(1, round(len(text) / 4)),
            })
        buf = []
        buf_len = 0

    for para in [p.strip() for p in re.split(r"\n{2,}", markdown) if p.strip()]:
        if para.startswith("#"):
            if buf_len > max_chars // 2:
                _flush()
            current_heading = para.lstrip("# ").strip()
        if buf_len + len(para) + 2 > max_chars and buf:
            _flush()
        if len(para) > max_chars:
            for start in range(0, len(para), max_chars):
                piece = para[start:start + max_chars].strip()
                if piece:
                    buf.append(piece)
                    _flush()
        else:
            buf.append(para)
            buf_len += len(para) + 2
    _flush()
    return chunks


def extract_page(
    html: str,
    url: str,
    *,
    include_frontmatter: bool = True,
    chunk_max_tokens: int = 0,
) -> tuple[dict, list[str]]:
    """Parse HTML into structured LLM Markdown + discovered same-page links."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    meta_desc = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    description = str(meta_desc.get("content") or "").strip() if meta_desc else ""
    canon_tag = soup.find("link", attrs={"rel": lambda v: v and "canonical" in [x.lower() for x in (v if isinstance(v, list) else [v])]})
    canonical = normalize_url(str(canon_tag.get("href") or ""), url) if canon_tag else None

    root = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or soup.body or soup
    discovered_links: list[str] = []
    for a in root.find_all("a", href=True):
        link = normalize_url(str(a["href"]), url)
        if link:
            discovered_links.append(link)
    if not discovered_links:
        for a in soup.find_all("a", href=True):
            link = normalize_url(str(a["href"]), url)
            if link:
                discovered_links.append(link)
    stats = {"headings": [], "code_blocks": 0}
    blocks = _blocks_md(root, url, stats)
    body_md = re.sub(r"\n{3,}", "\n\n", "\n\n".join(blocks)).strip()

    h1_tag = root.find("h1") or soup.find("h1")
    h1 = re.sub(r"\s+", " ", h1_tag.get_text(" ", strip=True)).strip() if h1_tag else ""
    words = len(re.findall(r"\S+", body_md))
    est_tokens = max(1, round(len(body_md) / 4)) if body_md else 0

    markdown = body_md
    if include_frontmatter and body_md:
        safe_title = title.replace('"', "'")
        safe_desc = description.replace('"', "'")
        fm_lines = ["---", f'title: "{safe_title}"', f'url: "{url}"']
        if safe_desc:
            fm_lines.append(f'description: "{safe_desc}"')
        fm_lines.extend([f"wordCount: {words}", f"estTokens: {est_tokens}", "---", ""])
        markdown = "\n".join(fm_lines) + "\n" + body_md

    chunks = chunk_markdown(body_md, chunk_max_tokens)
    row = {
        "url": url,
        "canonicalUrl": canonical,
        "title": title,
        "description": description,
        "h1": h1,
        "headings": stats["headings"][:40],
        "markdown": markdown,
        "chunks": chunks,
        "chunkCount": len(chunks),
        "wordCount": words,
        "estTokens": est_tokens,
        "codeBlocks": stats["code_blocks"],
        "internalLinks": len(set(discovered_links)),
        "ok": bool(body_md),
        "error": None if body_md else "empty_content",
    }
    return row, discovered_links


async def _get_with_retry(client: httpx.AsyncClient, url: str) -> httpx.Response:
    for attempt in range(3):
        r = await client.get(url, follow_redirects=True)
        if r.status_code != 429 or attempt == 2:
            return r
        wait_s = min(5.0, float(r.headers.get("Retry-After") or (1.0 * (attempt + 1))))
        await asyncio.sleep(wait_s)
    return r


async def discover_from_llms_and_sitemap(
    client: httpx.AsyncClient,
    origin: str,
    allowed_hosts: set[str],
    prefix: str,
    excludes: list[str],
    limit: int,
) -> list[tuple[str, str]]:
    """Return list of (url, discovery_source) from /llms.txt and /sitemap.xml."""
    found: list[tuple[str, str]] = []
    seen: set[str] = set()

    # 1. Try /llms.txt (fast growing standard across AI & developer docs)
    try:
        r = await client.get(f"{origin}/llms.txt", follow_redirects=True)
        if r.status_code == 200 and "text" in r.headers.get("content-type", "").lower():
            for raw in LLMS_URL_RE.findall(r.text):
                u = normalize_url(raw.rstrip(".,;)"))
                if u and u not in seen and is_allowed_url(u, allowed_hosts, prefix, excludes):
                    seen.add(u)
                    found.append((u, "llms_txt"))
                    if len(found) >= limit:
                        return found
    except Exception:
        pass

    # 2. Try /sitemap.xml (supports 1 level of sitemapindex)
    try:
        r = await client.get(f"{origin}/sitemap.xml", follow_redirects=True)
        if r.status_code == 200 and "<" in r.text[:200]:
            sitemaps_to_read = [r.text]
            try:
                root_el = ET.fromstring(r.text)
                if root_el.tag.endswith("sitemapindex"):
                    sitemaps_to_read = []
                    sub_locs = [el.text.strip() for el in root_el.iter() if el.tag.endswith("loc") and el.text]
                    for sub_url in sub_locs[:4]:
                        sr = await client.get(sub_url, follow_redirects=True)
                        if sr.status_code == 200:
                            sitemaps_to_read.append(sr.text)
            except ET.ParseError:
                sitemaps_to_read = []

            for xml_text in sitemaps_to_read:
                try:
                    el_root = ET.fromstring(xml_text)
                except ET.ParseError:
                    continue
                for el in el_root.iter():
                    if el.tag.endswith("loc") and el.text:
                        u = normalize_url(el.text)
                        if u and u not in seen and is_allowed_url(u, allowed_hosts, prefix, excludes):
                            seen.add(u)
                            found.append((u, "sitemap"))
                            if len(found) >= limit:
                                return found
    except Exception:
        pass

    return found


async def crawl_to_markdown(
    start_urls: list[str],
    client: httpx.AsyncClient,
    *,
    crawl_mode: str = "auto",
    max_pages: int = 25,
    include_path_prefix: str = "",
    exclude_patterns: list[str] | None = None,
    include_frontmatter: bool = True,
    chunk_max_tokens: int = 0,
    concurrency: int = 8,
    check_dns: bool = True,
) -> list[dict]:
    excludes = [e.strip().lower() for e in (exclude_patterns or []) if e.strip()]
    prefix = include_path_prefix.strip()
    if prefix and not prefix.startswith("/"):
        prefix = "/" + prefix

    queue: deque[tuple[str, str]] = deque()
    queued: set[str] = set()
    allowed_hosts: set[str] = set()
    origins: list[str] = []

    for raw in start_urls:
        u = normalize_url(raw)
        if not u:
            continue
        p = urlparse(u)
        host = p.netloc.lower().split(":", 1)[0]
        if check_dns and not is_public_host(host):
            continue
        allowed_hosts.add(host)
        origin = f"{p.scheme}://{p.netloc}"
        if origin not in origins:
            origins.append(origin)
        if u not in queued:
            queued.add(u)
            queue.append((u, "seed"))

    if not queue:
        return []

    if crawl_mode in ("auto", "sitemap") and len(queue) < max_pages:
        for origin in origins:
            extra = await discover_from_llms_and_sitemap(
                client, origin, allowed_hosts, prefix, excludes, max_pages * 2
            )
            for u, src in extra:
                if u not in queued:
                    queued.add(u)
                    queue.append((u, src))

    results: list[dict] = []
    sem = asyncio.Semaphore(max(1, concurrency))

    async def _fetch_one(target_url: str, discovery: str) -> tuple[dict, list[str]]:
        async with sem:
            try:
                r = await _get_with_retry(client, target_url)
                ctype = r.headers.get("content-type", "").lower()
                if r.status_code >= 400:
                    return {
                        "url": target_url, "canonicalUrl": None, "title": "", "description": "", "h1": "",
                        "headings": [], "markdown": "", "chunks": [], "chunkCount": 0, "wordCount": 0,
                        "estTokens": 0, "codeBlocks": 0, "internalLinks": 0, "sourceDiscovery": discovery,
                        "httpStatus": r.status_code, "ok": False, "error": f"http_{r.status_code}",
                    }, []
                if "markdown" in ctype or "text/plain" in ctype:
                    body = r.text.strip()
                    md_headings = [m.group(1).strip() for m in re.finditer(r"^#{1,3}\s+(.+)$", body, re.M)][:40]
                    h1_m = re.search(r"^#\s+(.+)$", body, re.M)
                    h1 = h1_m.group(1).strip() if h1_m else ""
                    title = h1 or urlparse(target_url).path.rsplit("/", 1)[-1] or target_url
                    words = len(re.findall(r"\S+", body))
                    est = max(1, round(len(body) / 4)) if body else 0
                    md_out = body
                    if include_frontmatter and body and not body.startswith("---\n"):
                        safe_title = title.replace('"', "'")
                        md_out = f'---\ntitle: "{safe_title}"\nurl: "{r.url}"\nwordCount: {words}\nestTokens: {est}\n---\n\n{body}'
                    chunks = chunk_markdown(body, chunk_max_tokens)
                    return {
                        "url": str(r.url), "canonicalUrl": str(r.url), "title": title,
                        "description": "", "h1": h1, "headings": md_headings, "markdown": md_out, "chunks": chunks,
                        "chunkCount": len(chunks), "wordCount": words, "estTokens": est, "codeBlocks": body.count("```") // 2,
                        "internalLinks": 0, "sourceDiscovery": discovery, "httpStatus": r.status_code,
                        "ok": bool(body), "error": None if body else "empty_content",
                    }, []
                if "html" not in ctype and "<html" not in r.text[:400].lower():
                    return {
                        "url": target_url, "canonicalUrl": None, "title": "", "description": "", "h1": "",
                        "headings": [], "markdown": "", "chunks": [], "chunkCount": 0, "wordCount": 0,
                        "estTokens": 0, "codeBlocks": 0, "internalLinks": 0, "sourceDiscovery": discovery,
                        "httpStatus": r.status_code, "ok": False, "error": "non_html_content",
                    }, []
                row, links = extract_page(
                    r.text, str(r.url), include_frontmatter=include_frontmatter, chunk_max_tokens=chunk_max_tokens
                )
                row["sourceDiscovery"] = discovery
                row["httpStatus"] = r.status_code
                return row, links
            except Exception as exc:
                return {
                    "url": target_url, "canonicalUrl": None, "title": "", "description": "", "h1": "",
                    "headings": [], "markdown": "", "chunks": [], "chunkCount": 0, "wordCount": 0,
                    "estTokens": 0, "codeBlocks": 0, "internalLinks": 0, "sourceDiscovery": discovery,
                    "httpStatus": 0, "ok": False, "error": type(exc).__name__,
                }, []

    while queue and len(results) < max_pages:
        batch_size = min(concurrency, max_pages - len(results), len(queue))
        batch = [queue.popleft() for _ in range(batch_size)]
        done = await asyncio.gather(*(_fetch_one(u, src) for u, src in batch))
        for row, links in done:
            results.append(row)
            if crawl_mode in ("auto", "links") and len(queued) < max_pages * 3:
                for lk in links:
                    if lk not in queued and is_allowed_url(lk, allowed_hosts, prefix, excludes):
                        queued.add(lk)
                        queue.append((lk, "bfs"))

    return results[:max_pages]
