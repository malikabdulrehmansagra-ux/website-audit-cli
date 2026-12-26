#!/usr/bin/env python3
"""Audit a small-business website for basic SEO and mobile readiness.

Uses only the Python standard library. Checks, from the page HTML:
- page title and its length
- meta description and its length
- mobile viewport tag
- single H1 heading
- images missing alt text
- HTTPS usage

Usage:
    python website_audit.py https://example.com
    python website_audit.py --file page.html
"""

import argparse
import re
import ssl
import sys
import urllib.request
from html.parser import HTMLParser


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._in_title = False
        self.meta = {}
        self.h1_count = 0
        self.images = 0
        self.images_without_alt = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = (attributes.get("name") or attributes.get("property") or "").lower()
            if name:
                self.meta[name] = attributes.get("content", "")
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "img":
            self.images += 1
            if not (attributes.get("alt") or "").strip():
                self.images_without_alt += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def audit(html, url=""):
    parser = PageParser()
    parser.feed(html)
    title = parser.title.strip()
    description = parser.meta.get("description", "").strip()
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    add("Title tag", 10 <= len(title) <= 60, f"{len(title)} characters: {title!r}")
    add(
        "Meta description",
        50 <= len(description) <= 160,
        f"{len(description)} characters",
    )
    add("Mobile viewport", "viewport" in parser.meta, parser.meta.get("viewport", "missing"))
    add("Exactly one H1", parser.h1_count == 1, f"{parser.h1_count} H1 heading(s)")
    add(
        "Image alt text",
        parser.images_without_alt == 0,
        f"{parser.images_without_alt} of {parser.images} images missing alt text",
    )
    if url:
        add("HTTPS", url.lower().startswith("https://"), url)
    return checks


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "website-audit-cli/1.0"})
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=15, context=context) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace"), response.geturl()


def main(argv=None):
    arg_parser = argparse.ArgumentParser(description="Basic website SEO/mobile audit")
    arg_parser.add_argument("url", nargs="?", help="Website URL to audit")
    arg_parser.add_argument("--file", help="Audit a local HTML file instead")
    args = arg_parser.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8", errors="replace") as handle:
            html, url = handle.read(), ""
    elif args.url:
        url = args.url if "://" in args.url else "https://" + args.url
        try:
            html, url = fetch(url)
        except Exception as error:  # network, TLS or HTTP errors
            print(f"Could not fetch {url}: {error}")
            return 1
    else:
        arg_parser.error("give a URL or --file page.html")

    checks = audit(html, url)
    passed = sum(1 for check in checks if check["ok"])
    for check in checks:
        mark = "PASS" if check["ok"] else "FIX "
        print(f"[{mark}] {check['check']}: {check['detail']}")
    print(f"\nScore: {passed}/{len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
