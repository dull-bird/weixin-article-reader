#!/usr/bin/env python3
"""Extract public WeChat Official Account article content.

The script intentionally uses curl so it works in Python builds without HTTPS
support. It does not send cookies. It checks for id="js_content" instead of
treating HTTP 200 as success.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any


DESKTOP_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)

WECHAT_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.49 NetType/WIFI Language/zh_CN"
)


def run_curl(url: str, ua: str, timeout: int) -> dict[str, Any]:
    cmd = [
        "curl",
        "-LsS",
        "--max-time",
        str(timeout),
        "-A",
        ua,
        "-w",
        "\n__WEIXIN_READER_META__%{http_code}\t%{content_type}\t%{url_effective}",
        url,
    ]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        return {
            "raw": proc.stdout,
            "http_status": None,
            "content_type": "",
            "final_url": url,
            "error": proc.stderr.strip() or f"curl exited {proc.returncode}",
        }

    marker = "\n__WEIXIN_READER_META__"
    raw, meta = proc.stdout.rsplit(marker, 1) if marker in proc.stdout else (proc.stdout, "")
    parts = meta.split("\t", 2)
    status = int(parts[0]) if parts and parts[0].isdigit() else None
    content_type = parts[1] if len(parts) > 1 else ""
    final_url = parts[2].strip() if len(parts) > 2 else url
    return {
        "raw": raw,
        "http_status": status,
        "content_type": content_type,
        "final_url": final_url,
        "error": "",
    }


def strip_tags(fragment: str, keep_breaks: bool = True) -> str:
    fragment = re.sub(r"<(script|style|iframe|mp-common-profile)[\s\S]*?</\1>", " ", fragment, flags=re.I)
    if keep_breaks:
        fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
        fragment = re.sub(r"</(p|section|h\d|li|blockquote|div)>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    fragment = html.unescape(fragment)
    fragment = re.sub(r"[\t\r\f\v ]+", " ", fragment)
    fragment = re.sub(r"\n\s*\n+", "\n", fragment)
    return fragment.strip()


def element_by_id(raw: str, element_id: str) -> str:
    pattern = rf"<[^>]+id=[\"']{re.escape(element_id)}[\"'][^>]*>([\s\S]*?)</[^>]+>"
    match = re.search(pattern, raw, re.I)
    return strip_tags(match.group(1), keep_breaks=False) if match else ""


def js_string(raw: str, name: str) -> str:
    patterns = [
        rf"\bvar\s+{re.escape(name)}\s*=\s*([\"'])([\s\S]*?)\1\s*;",
        rf"\bwindow\.{re.escape(name)}\s*=\s*([\"'])([\s\S]*?)\1\s*;",
        rf"\b{re.escape(name)}\s*:\s*([\"'])([\s\S]*?)\1",
    ]
    for pattern in patterns:
        match = re.search(pattern, raw)
        if match:
            return html.unescape(match.group(2)).strip()
    return ""


def js_number(raw: str, name: str) -> str:
    patterns = [
        rf"\bvar\s+{re.escape(name)}\s*=\s*[\"']?([0-9]{{8,}})[\"']?\s*;",
        rf"\b{name}\s*:\s*[\"']?([0-9]{{8,}})[\"']?",
    ]
    for pattern in patterns:
        match = re.search(pattern, raw)
        if match:
            return match.group(1)
    return ""


def decode_possible_js_escapes(value: str) -> str:
    if not value:
        return ""
    try:
        return value.encode("utf-8").decode("unicode_escape")
    except UnicodeError:
        return value


def extract_js_content(raw: str) -> str:
    match = re.search(
        r"<div[^>]+id=[\"']js_content[\"'][^>]*>([\s\S]*?)"
        r"<p[^>]*style=[\"']display:\s*none;?[\"'][^>]*>\s*<mp-style-type",
        raw,
        re.I,
    )
    if not match:
        match = re.search(
            r"<div[^>]+id=[\"']js_content[\"'][^>]*>([\s\S]*?)</div>\s*<script",
            raw,
            re.I,
        )
    return match.group(1) if match else ""


def extract_images(fragment: str) -> list[str]:
    urls: list[str] = []
    for attr in ("data-src", "src"):
        for match in re.finditer(rf"\b{attr}=[\"']([^\"']+)[\"']", fragment, re.I):
            url = html.unescape(match.group(1)).strip()
            if url.startswith("//"):
                url = "https:" + url
            if url.startswith("http") and url not in urls:
                urls.append(url)
    return urls


def normalize_paragraphs(text: str) -> list[str]:
    paragraphs: list[str] = []
    seen: set[str] = set()
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if len(line) < 2 or line in seen:
            continue
        seen.add(line)
        paragraphs.append(line)
    return paragraphs


def ct_to_beijing(ct: str) -> str:
    if not ct or not ct.isdigit():
        return ""
    ts = int(ct)
    if ts <= 0:
        return ""
    return datetime.fromtimestamp(ts, tz=timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")


def parse_article(url: str, fetch: dict[str, Any], attempt: str) -> dict[str, Any]:
    raw = fetch["raw"]
    content_fragment = extract_js_content(raw)
    has_js_content = bool(content_fragment)
    content_text = strip_tags(content_fragment) if content_fragment else ""
    paragraphs = normalize_paragraphs(content_text)

    ct = js_number(raw, "ct") or js_number(raw, "oriCreateTime")
    ct_beijing = ct_to_beijing(ct)
    create_time = js_string(raw, "createTime") or ct_beijing
    title = (
        element_by_id(raw, "activity-name")
        or decode_possible_js_escapes(js_string(raw, "msg_title"))
        or decode_possible_js_escapes(js_string(raw, "title"))
    )
    author = (
        element_by_id(raw, "js_name")
        or decode_possible_js_escapes(js_string(raw, "nickname"))
        or decode_possible_js_escapes(js_string(raw, "user_name"))
    )
    publish_time = element_by_id(raw, "publish_time") or create_time

    diagnostics = []
    if fetch.get("error"):
        diagnostics.append(fetch["error"])
    if not has_js_content:
        if "环境异常" in raw or "完成验证" in raw:
            diagnostics.append("WeChat returned environment verification page.")
        else:
            diagnostics.append("Response did not contain id=\"js_content\".")
    if has_js_content and not paragraphs:
        diagnostics.append("Found js_content but extracted no text; content may be image-heavy.")

    return {
        "ok": has_js_content and bool(paragraphs),
        "attempt": attempt,
        "url": url,
        "final_url": fetch["final_url"],
        "http_status": fetch["http_status"],
        "content_type": fetch["content_type"],
        "has_js_content": has_js_content,
        "title": title,
        "author": author,
        "publish_time": publish_time,
        "create_time": create_time,
        "ct_beijing": ct_beijing,
        "ct": ct,
        "paragraphs": paragraphs,
        "text": "\n\n".join(paragraphs),
        "images": extract_images(content_fragment),
        "diagnostics": diagnostics,
    }


def read_article(url: str, timeout: int) -> dict[str, Any]:
    first = parse_article(url, run_curl(url, DESKTOP_UA, timeout), "desktop")
    if first["ok"] or first["has_js_content"]:
        return first
    second = parse_article(url, run_curl(url, WECHAT_UA, timeout), "wechat_ua")
    if not second["diagnostics"]:
        second["diagnostics"] = first["diagnostics"]
    return second


def to_markdown(data: dict[str, Any]) -> str:
    lines = []
    title = data.get("title") or "Untitled WeChat Article"
    lines.append(f"# {title}")
    lines.append("")
    if data.get("author"):
        lines.append(f"- Author: {data['author']}")
    if data.get("publish_time"):
        lines.append(f"- Publish time: {data['publish_time']}")
    lines.append(f"- Source: {data['url']}")
    lines.append(f"- Fetch attempt: {data['attempt']}")
    lines.append("")
    if not data.get("ok"):
        lines.append("> Extraction did not find article text.")
        for diagnostic in data.get("diagnostics", []):
            lines.append(f"> {diagnostic}")
        return "\n".join(lines).rstrip() + "\n"
    for paragraph in data.get("paragraphs", []):
        lines.append(paragraph)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Read a public WeChat article URL.")
    parser.add_argument("url", help="mp.weixin.qq.com article URL")
    parser.add_argument("--format", choices=["json", "md", "text"], default="json")
    parser.add_argument("--output", help="Write output to this file")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()

    if "mp.weixin.qq.com" not in args.url:
        print("This script is intended for mp.weixin.qq.com article URLs.", file=sys.stderr)

    data = read_article(args.url, args.timeout)
    if args.format == "json":
        rendered = json.dumps(data, ensure_ascii=False, indent=2)
    elif args.format == "md":
        rendered = to_markdown(data)
    else:
        rendered = data.get("text", "")
        if not rendered:
            rendered = "\n".join(data.get("diagnostics", []))

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        print(rendered)

    return 0 if data.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
