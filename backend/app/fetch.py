"""Only fetch public HTTPS pages. The resolver returns exactly the IPs it checked."""

import ipaddress
import re
import socket

import aiohttp
from yarl import URL

from .measure import policy


class FetchError(ValueError):
    pass


def public_url(raw: str) -> URL:
    try:
        url = URL(raw)
        host = url.raw_host or ""
        if (
            url.scheme != "https"
            or url.port != 443
            or url.raw_user is not None
            or url.raw_password is not None
            or len(raw) > 2048
            or url.query_string
            or url.fragment
            or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}", host)
            or len(host) > 253
            or "\\" in raw
        ):
            raise ValueError
        return url
    except (ValueError, UnicodeError):
        raise FetchError(
            "Use a public HTTPS page without credentials, query string or fragment."
        ) from None


class PublicResolver(aiohttp.ThreadedResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        results = await super().resolve(host, port, family)
        for item in results:
            ip = ipaddress.ip_address(item["host"])
            if (
                not ip.is_global
                or ip.is_multicast
                or ip.is_reserved
                or (
                    ip.version == 6
                    and (
                        ip.ipv4_mapped
                        or ip.sixtofour
                        or ip.teredo
                        or ip in ipaddress.ip_network("64:ff9b::/96")
                    )
                )
            ):
                raise FetchError("Address is outside the allowed public network.")
        return results


REDIRECTS = {301, 302, 303, 307, 308}


async def read_site(raw, read):
    """Read robots before each page hop, including the target of a redirect."""
    rules = {}

    async def optional(url):
        try:
            return await read(url, 512_000)
        except (ValueError, TimeoutError, aiohttp.ClientError):
            return str(url), 0, "", ""

    async def robots(origin):
        if origin not in rules:
            target = origin / "robots.txt"
            for _ in range(6):
                response = await optional(target)
                if response[1] not in REDIRECTS:
                    break
                target = public_url(str(target.join(URL(response[3]))))
            else:
                response = (str(target), 0, "", "")
            rules[origin] = response
        return rules[origin]

    url = public_url(raw)
    for _ in range(6):
        robot = await robots(url.origin())
        state, parser = policy(robot)
        if state == "Unavailable" or not parser.can_fetch(str(url), "SignalAudit"):
            page = (str(url), 0, "", "")
            break
        try:
            page = await read(url, 5_000_000)
        except (TimeoutError, aiohttp.ClientError):
            page = (str(url), -1, "", "")
        if page[1] not in REDIRECTS:
            break
        url = public_url(str(url.join(URL(page[3]))))
    else:
        raise FetchError("Too many redirects.")
    path = url.origin() / "llms.txt"
    if state == "Unavailable" or not parser.can_fetch(str(path), "SignalAudit"):
        llms = (str(path), 0, "", "")
    else:
        llms = await optional(path)
    if state == "Unavailable" and page[1] == 0:
        raise FetchError("The site's crawler rules could not be verified. Try again later.")
    return page, {"/robots.txt": robot, "/llms.txt": llms}


async def collect(url):
    connector = aiohttp.TCPConnector(resolver=PublicResolver(), family=socket.AF_INET, limit=4)
    async with aiohttp.ClientSession(
        connector=connector,
        trust_env=False,
        cookie_jar=aiohttp.DummyCookieJar(),
        headers={"User-Agent": "SignalAudit/2.0", "Accept-Encoding": "identity"},
        auto_decompress=False,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as client:

        async def read(target, limit):
            async with client.get(target, allow_redirects=False) as res:
                if res.status != 200:
                    return str(target), res.status, "", res.headers.get("Location", "")
                raw = bytearray()
                async for data in res.content.iter_chunked(65536):
                    raw.extend(data)
                    if len(raw) > limit:
                        raise FetchError("Page exceeded the size limit.")
                return str(target), res.status, res.content_type, raw.decode("utf-8", "replace")

        return await read_site(url, read)
