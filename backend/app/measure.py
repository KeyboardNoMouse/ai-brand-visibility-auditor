"""Transparent, deterministic page diagnostics shared by live and recorded audits."""

import re
from urllib.parse import urlsplit

from protego import Protego

from .parse import parse_html

BOTS = {
    "Search": ["OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"],
    "User requests": ["ChatGPT-User", "Claude-User"],
    "Training": ["GPTBot", "ClaudeBot", "CCBot"],
}
VERSION = "2.0"


def policy(robots):
    _, status, mime, raw = robots
    if status in (404, 410):
        state = "Missing"
    elif status == 200 and "html" not in mime and not raw.lstrip().startswith("<"):
        state = "Found"
    else:
        state = "Unavailable"
    parser = Protego.parse(raw if state == "Found" else "")
    return state, parser


def crawler_rules(url, robots):
    state, parser = policy(robots)
    bots = [
        {
            "bot": bot,
            "group": group,
            "allowed": parser.can_fetch(url, bot) if state != "Unavailable" else None,
        }
        for group, agents in BOTS.items()
        for bot in agents
    ]
    return state, bots


def snapshot(name, category, page, files, captured):
    url, code, mime, html = page
    robots, bots = crawler_rules(url, files["/robots.txt"])
    _, status, lmime, text = files["/llms.txt"]
    llms = (
        "Found"
        if status == 200
        and text.strip()
        and "html" not in lmime
        and not text.lstrip().startswith("<")
        else "Missing"
        if status in (404, 410)
        else "Unavailable"
    )
    report = dict(
        id=urlsplit(url).hostname.removeprefix("www.").replace(".", "-"),
        name=name,
        category=category,
        url=url,
        captured=captured,
        version=VERSION,
        source="snapshot",
        bots=bots,
        robots=robots,
        llms=llms,
        llms_links=len(re.findall(r"\]\(https?://", text)) if llms == "Found" else None,
        ai=None,
        retrieval=None,
        score=None,
        checks=[],
        words=None,
    )
    if code == 0:
        return dict(
            report,
            reason="The site’s robots.txt excludes this path for SignalAudit. Only permitted discovery files were checked.",
        )
    if code != 200 or "html" not in mime:
        issue = f"HTTP {code}" if code > 0 else "network failure"
        return dict(
            report, reason=f"Page HTML unavailable ({issue}). Showing discovery files only."
        )
    parsed = parse_html(html)
    title = parsed["title"] or ""
    if parsed["word_count"] < 15 or re.search(
        r"access denied|just a moment|verify you are human|captcha|attention required", title, re.I
    ):
        return dict(
            report, reason="Too little static text or a browser challenge. No page score assigned."
        )
    checks = []

    def add(label, points, ratio, detail, fix):
        checks.append(
            dict(
                label=label,
                points=points,
                earned=round(points * ratio, 1),
                detail=detail,
                fix=fix if ratio < 1 else None,
            )
        )

    meta = parsed["meta_description"] or ""
    add(
        "Page title",
        10,
        bool(title),
        f"{len(title)} characters",
        "Add a descriptive title to the page head.",
    )
    add(
        "Meta description",
        15,
        bool(meta),
        f"{len(meta)} characters",
        "Summarize the product and audience in a meta description.",
    )
    types = [t[:60] for t in parsed["schema_types"] if isinstance(t, str) and t.strip()][:10]
    add(
        "Structured data",
        20,
        bool(types),
        ", ".join(types) or "No typed JSON-LD",
        "Add relevant JSON-LD such as Organization and validate its claims.",
    )
    heads = {k: sum(bool(s) for s in v) for k, v in parsed["headings"].items()}
    add(
        "Heading structure",
        15,
        (int(heads["h1"] == 1) * 2 + int(heads["h2"] > 0)) / 3,
        f"{heads['h1']} H1 · {heads['h2']} H2",
        "Use one descriptive H1 and H2s for major sections.",
    )
    canonical = parsed["canonical_url"]
    add(
        "Canonical link",
        10,
        bool(canonical),
        "Present" if canonical else "Missing",
        "Declare a canonical URL for the preferred version of this page.",
    )
    images, missing = parsed["total_images"], parsed["missing_alt"]
    add(
        "Image attributes",
        10,
        1 - missing / max(1, images),
        f"{missing} missing alt out of {images}",
        f"Review {missing} images missing alt attributes. Describe meaningful images and use empty alt for decoration.",
    )
    count = parsed["word_count"]
    add(
        "Readable text",
        10,
        min(count / 300, 1),
        f"{count:,} words",
        "Provide useful product details in the initial HTML. Review pages that depend on JavaScript.",
    )
    tags = sum(bool(parsed["og_tags"].get("og:" + key)) for key in ["title", "description"])
    add(
        "Social metadata",
        10,
        tags / 2,
        f"{tags} of 2 tags",
        "Include both og:title and og:description for link previews.",
    )
    report.update(
        score=round(sum(c["earned"] for c in checks), 1),
        checks=checks,
        words=count,
        images=images,
        missing=missing,
        types=types,
        heads=heads,
    )
    return report
