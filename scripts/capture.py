"""Refresh the public benchmark from a fixed panel. Run from repository root.

This is a maintainer-only capture script. curl can use a trusted system HTTPS
proxy. No live audit or user-provided URL can reach this code.
"""

import asyncio
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.fetch import read_site  # noqa: E402

PANEL = {
    "Stripe": ("stripe.com", "Payment processing"),
    "Razorpay": ("razorpay.com", "Payment processing"),
    "Shopify": ("www.shopify.com", "Ecommerce platforms"),
    "Notion": ("www.notion.com", "Productivity software"),
    "Cloudflare": ("www.cloudflare.com", "Web infrastructure"),
    "Figma": ("www.figma.com", "Design software"),
    "Slack": ("slack.com", "Team communication"),
    "GitHub": ("github.com", "Developer tools"),
    "Vercel": ("vercel.com", "Cloud platforms"),
    "Linear": ("linear.app", "Project management"),
}


def capture(name):
    host, category = PANEL[name]
    site = host.removeprefix("www.")

    async def read(target, limit):
        url = str(target)
        if urlsplit(url).netloc not in {site, "www." + site}:
            raise ValueError("Redirect outside fixed panel")
        with tempfile.NamedTemporaryFile() as temp:
            info = subprocess.check_output(
                [
                    "curl",
                    "-sS",
                    "--proto",
                    "=https",
                    "--max-time",
                    "25",
                    "--max-filesize",
                    str(limit),
                    "--retry",
                    "1",
                    "-A",
                    "SignalAudit/2.0",
                    "-o",
                    temp.name,
                    "-w",
                    "%{http_code}\n%{redirect_url}\n%{content_type}",
                    url,
                ],
                text=True,
            )
            code, location, mime = info.split("\n", 2)
            return [url, int(code), mime, location or temp.read().decode(errors="replace")]

    page, files = asyncio.run(read_site(f"https://{host}/", read))
    print(name, page[0], page[1], len(page[3]), [f[1] for f in files.values()], flush=True)
    return dict(
        name=name,
        category=category,
        page=page,
        files=files,
        captured=datetime.now(UTC).isoformat(timespec="seconds"),
    )


def run(name):
    try:
        row = capture(name)
        if os.getenv("CAPTURE_CACHE"):
            (Path(os.environ["CAPTURE_CACHE"]) / (name + ".json")).write_text(json.dumps(row))
        return row
    except (ValueError, subprocess.SubprocessError) as err:
        print(name, err, file=sys.stderr)


if __name__ == "__main__":
    if "--cached" in sys.argv:
        rows = [
            json.loads(p.read_text())
            for name in PANEL
            if (p := Path(os.environ["CAPTURE_CACHE"]) / (name + ".json")).exists()
        ]
    else:
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            rows = list(filter(None, pool.map(run, PANEL)))
    if "--fetch-only" not in sys.argv:
        from app.measure import snapshot

        reports = []
        for row in rows:
            try:
                report = snapshot(**row)
                if report["score"] is None:
                    raise ValueError(report["reason"])
                reports.append(report)
            except ValueError as exc:
                print(row["name"], exc, file=sys.stderr)
        print(len(reports), "usable snapshots")
        if len(reports) != len(PANEL):
            sys.exit("Incomplete panel. Existing snapshots preserved.")
        (ROOT / "data" / "snapshots.json").write_text(
            json.dumps(reports, indent=2, ensure_ascii=False) + "\n"
        )
