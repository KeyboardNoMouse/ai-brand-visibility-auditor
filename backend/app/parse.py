"""Extract page signals from static HTML. No JavaScript execution."""

import json
from typing import Any

from bs4 import BeautifulSoup


def _text_or_none(tag) -> str | None:
    if tag is None:
        return None
    text = tag.get_text(" ", strip=True)
    return text or None


def _extract_json_ld(soup: BeautifulSoup) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if isinstance(parsed, list):
            blocks.extend([b for b in parsed if isinstance(b, dict)])
        elif isinstance(parsed, dict):
            # Handle @graph containers.
            if "@graph" in parsed and isinstance(parsed["@graph"], list):
                blocks.extend([b for b in parsed["@graph"] if isinstance(b, dict)])
            else:
                blocks.append(parsed)
    return blocks


def _schema_types(blocks: list[dict[str, Any]]) -> list[str]:
    types: list[str] = []
    for block in blocks:
        t = block.get("@type")
        if isinstance(t, list):
            types.extend([str(x) for x in t])
        elif t:
            types.append(str(t))
    # de-dupe, preserve order
    seen = set()
    out = []
    for t in types:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def parse_html(html: str) -> dict[str, Any]:
    """Parse HTML into a dict of signals used by the analyzer modules."""
    soup = BeautifulSoup(html, "lxml")

    # Title / meta description
    title = _text_or_none(soup.title)
    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = (meta_desc_tag.get("content", "").strip() if meta_desc_tag else None) or None

    # Canonical
    canonical_tag = soup.find("link", rel="canonical")
    canonical_url = (
        canonical_tag.get("href").strip() if canonical_tag and canonical_tag.get("href") else None
    )

    # Open Graph
    og_tags: dict[str, str] = {}
    for tag in soup.find_all("meta", property=True):
        prop = tag.get("property", "")
        if prop.startswith("og:"):
            og_tags[prop] = tag.get("content", "")

    # Headings
    def heading_texts(level: str) -> list[str]:
        return [_text_or_none(h) or "" for h in soup.find_all(level)]

    headings = {
        "h1": heading_texts("h1"),
        "h2": heading_texts("h2"),
        "h3": heading_texts("h3"),
    }

    # JSON-LD structured data
    json_ld_blocks = _extract_json_ld(soup)
    schema_types = _schema_types(json_ld_blocks)

    # Missing attributes are distinct from decorative empty alt text.
    images = soup.find_all("img")
    total_images = len(images)
    missing_alt = sum(1 for img in images if not img.has_attr("alt"))

    # Word count from visible body text
    for element in soup(["script", "style", "noscript"]):
        element.decompose()
    body_text = (soup.body or soup).get_text(separator=" ", strip=True)
    word_count = len(body_text.split())

    return {
        "title": title,
        "meta_description": meta_description,
        "canonical_url": canonical_url,
        "og_tags": og_tags,
        "headings": headings,
        "schema_types": schema_types,
        "missing_alt": missing_alt,
        "total_images": total_images,
        "word_count": word_count,
    }
