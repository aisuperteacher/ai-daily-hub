#!/usr/bin/env python3
"""Generate a text-only search index for the public Pages artifact."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path


class ReportText(HTMLParser):
    skip = {"nav", "style", "script", "template", "noscript"}
    blocks = set("address article aside blockquote br dd details div dl dt fieldset "
                 "figcaption figure footer h1 h2 h3 h4 h5 h6 header hr li main ol p "
                 "pre section summary table td th tr ul".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.ignored = []
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.in_body = True
        if not self.in_body:
            return
        if tag in self.skip:
            self.ignored.append(tag)
        elif not self.ignored and tag in self.blocks:
            self.chunks.append(" ")

    def handle_endtag(self, tag):
        if tag == "body":
            self.in_body = False
        if self.ignored and self.ignored[-1] == tag:
            self.ignored.pop()
        elif self.in_body and not self.ignored and tag in self.blocks:
            self.chunks.append(" ")

    def handle_data(self, data):
        if self.in_body and not self.ignored:
            self.chunks.append(data)


def extract_text(raw):
    parser = ReportText()
    parser.feed(raw)
    parser.close()
    return " ".join("".join(parser.chunks).split())


def build(site):
    manifest = json.loads((site / "manifest.json").read_text(encoding="utf-8"))
    docs = {}
    for category in manifest["categories"]:
        for report in category.get("reports", []):
            if report.get("kind") != "full":
                continue
            key = report["path"]
            path = (site / key).resolve()
            if (not key.startswith("reports/") or not path.is_relative_to(site.resolve() / "reports")
                    or path.suffix.lower() != ".html" or key in docs):
                raise ValueError(f"Unexpected report path: {key}")
            docs[key] = extract_text(path.read_text(encoding="utf-8-sig"))
            if not docs[key]:
                print(f"::warning::No static body text in {key}, using metadata only")
    out = site / "channels" / "search-index.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"version": 1, "docs": docs}, ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8")
    print(f"Search index: {len(docs)} reports, {out.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="Root of the staged public site")
    build(parser.parse_args().site)
