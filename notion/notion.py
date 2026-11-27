#!/usr/bin/env python3
"""Notion API CLI (stdlib only).

Token lookup order:
  1. env NOTION_TOKEN
  2. macOS Keychain: service "notion-token" (security find-generic-password -s notion-token -w)

Output is intentionally compact so that only what is needed enters the agent context.
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://api.notion.com/v1"
NOTION_VERSION = "2026-03-11"
MAX_RETRY = 5


# ---------------------------------------------------------------- HTTP

def get_token():
    token = os.environ.get("NOTION_TOKEN")
    if token:
        return token.strip()
    try:
        out = subprocess.run(
            ["security", "find-generic-password", "-s", "notion-token", "-w"],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        sys.exit("ERROR: 토큰 없음. NOTION_TOKEN 환경변수 또는 키체인(service=notion-token)에 저장하세요.")


TOKEN = None


def call(method, path, body=None, query=None):
    global TOKEN
    if TOKEN is None:
        TOKEN = get_token()
    url = API + path
    if query:
        url += "?" + "&".join(f"{k}={v}" for k, v in query.items())
    data = json.dumps(body).encode() if body is not None else None
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    for attempt in range(MAX_RETRY):
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                raw = res.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code in (429, 529, 502, 503) and attempt < MAX_RETRY - 1:
                wait = float(e.headers.get("Retry-After") or 2 ** attempt)
                time.sleep(wait + random.random())
                continue
            try:
                err = json.loads(e.read())
                msg = f"{err.get('code')}: {err.get('message')}"
            except Exception:
                msg = str(e)
            sys.exit(f"ERROR {e.code} {method} {path} -> {msg}")
        except urllib.error.URLError as e:
            if attempt < MAX_RETRY - 1:
                time.sleep(2 ** attempt)
                continue
            sys.exit(f"ERROR network: {e}")


def paginate(method, path, body=None, query=None, limit=None):
    """Yield results across pages (start_cursor)."""
    body = dict(body or {}) if method == "POST" else None
    query = dict(query or {})
    count = 0
    while True:
        res = call(method, path, body=body, query=query or None)
        for item in res.get("results", []):
            yield item
            count += 1
            if limit and count >= limit:
                return
        if not res.get("has_more"):
            return
        cursor = res.get("next_cursor")
        if method == "POST":
            body["start_cursor"] = cursor
        else:
            query["start_cursor"] = cursor


# ---------------------------------------------------------------- helpers

def norm_id(s):
    """Accept a raw id or a Notion URL; return 32-hex id with dashes."""
    m = re.findall(r"[0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", s)
    if not m:
        sys.exit(f"ERROR: id를 찾을 수 없음: {s}")
    h = m[-1].replace("-", "").lower()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


def rich_text_plain(rt):
    return "".join(t.get("plain_text", "") for t in rt or [])


def title_of(obj):
    if obj.get("object") == "page":
        for p in obj.get("properties", {}).values():
            if p.get("type") == "title":
                return rich_text_plain(p["title"])
    if "title" in obj and isinstance(obj["title"], list):
        return rich_text_plain(obj["title"])
    return ""


def prop_value(p):
    t = p.get("type")
    v = p.get(t)
    if v is None:
        return ""
    if t in ("title", "rich_text"):
        return rich_text_plain(v)
    if t in ("select", "status"):
        return v.get("name", "")
    if t == "multi_select":
        return ", ".join(o["name"] for o in v)
    if t == "date":
        return v.get("start", "") + (f" ~ {v['end']}" if v.get("end") else "")
    if t == "people":
        return ", ".join(u.get("name") or u["id"][:8] for u in v)
    if t == "relation":
        return ", ".join(r["id"][:8] for r in v)
    if t == "files":
        return ", ".join(f.get("name", "") for f in v)
    if t == "formula":
        return str(v.get(v.get("type")))
    if t == "rollup":
        return str(v.get(v.get("type")))
    if t in ("unique_id",):
        return f"{v.get('prefix') or ''}{v.get('number')}"
    return str(v)


def resolve_data_source(id_):
    """Accept a database id or data source id; return data source id."""
    try_db = call_quiet("GET", f"/databases/{id_}")
    if try_db and try_db.get("data_sources"):
        return try_db["data_sources"][0]["id"]
    return id_


def call_quiet(method, path):
    global TOKEN
    if TOKEN is None:
        TOKEN = get_token()
    req = urllib.request.Request(API + path, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Notion-Version": NOTION_VERSION})
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError:
        return None


# ---------------------------------------------------------------- block <-> text

BLOCK_PREFIX = {
    "heading_1": "# ", "heading_2": "## ", "heading_3": "### ",
    "bulleted_list_item": "- ", "numbered_list_item": "1. ",
    "quote": "> ", "callout": "> ",
}


def block_to_line(b):
    t = b["type"]
    v = b.get(t, {})
    if t == "to_do":
        return f"- [{'x' if v.get('checked') else ' '}] {rich_text_plain(v.get('rich_text'))}"
    if t == "code":
        return f"```{v.get('language', '')}\n{rich_text_plain(v.get('rich_text'))}\n```"
    if t == "divider":
        return "---"
    if t == "child_page":
        return f"[page] {v.get('title')} ({b['id']})"
    if t == "child_database":
        return f"[database] {v.get('title')} ({b['id']})"
    if t in ("image", "file", "pdf", "video"):
        return f"[{t}]"
    if t == "table":
        return "[table]"
    if t == "table_row":
        return "| " + " | ".join(rich_text_plain(c) for c in v.get("cells", [])) + " |"
    if "rich_text" in v:
        return BLOCK_PREFIX.get(t, "") + rich_text_plain(v["rich_text"])
    return f"[{t}]"


def read_blocks(block_id, depth, max_depth, out, show_ids):
    for b in paginate("GET", f"/blocks/{block_id}/children", query={"page_size": 100}):
        line = block_to_line(b)
        indent = "  " * depth
        suffix = f"  <{b['id'][:8]}>" if show_ids else ""
        out.append("\n".join(indent + l for l in line.split("\n")) + suffix)
        if b.get("has_children") and depth < max_depth and b["type"] not in ("child_page", "child_database"):
            read_blocks(b["id"], depth + 1, max_depth, out, show_ids)


def rt(text):
    # Notion limits text.content to 2000 chars per rich text object
    return [{"type": "text", "text": {"content": text[i:i + 2000]}} for i in range(0, max(len(text), 1), 2000)]


INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*)")


def rt_inline(text):
    """Rich text with inline `code` and **bold** support."""
    out = []
    for part in INLINE.split(text):
        if not part:
            continue
        ann = {}
        if part.startswith("`") and part.endswith("`") and len(part) > 1:
            part, ann = part[1:-1], {"code": True}
        elif part.startswith("**") and part.endswith("**") and len(part) > 3:
            part, ann = part[2:-2], {"bold": True}
        for chunk in rt(part):
            if ann:
                chunk["annotations"] = ann
            out.append(chunk)
    return out or rt("")


def split_row(line):
    cells = line.strip().strip("|").split("|")
    return [c.strip().replace("\\|", "|") for c in cells]


def text_to_blocks(text):
    """Minimal markdown -> Notion blocks (headings, lists, todo, quote, code, divider, tables)."""
    blocks, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i]):  # skip |---| separator
                    rows.append(split_row(lines[i]))
                i += 1
            width = max(len(r) for r in rows)
            blocks.append({"type": "table", "table": {
                "table_width": width, "has_column_header": True, "has_row_header": False,
                "children": [{"type": "table_row", "table_row": {
                    "cells": [rt_inline(c) for c in r + [""] * (width - len(r))]}} for r in rows],
            }})
            continue
        if line.startswith("```"):
            lang, code = line[3:].strip() or "plain text", []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append({"type": "code", "code": {"language": lang, "rich_text": rt("\n".join(code))}})
        elif not line.strip():
            pass
        elif line.strip() == "---":
            blocks.append({"type": "divider", "divider": {}})
        elif m := re.match(r"^(#{1,3}) (.*)", line):
            t = f"heading_{len(m.group(1))}"
            blocks.append({"type": t, t: {"rich_text": rt_inline(m.group(2))}})
        elif m := re.match(r"^- \[([ xX])\] (.*)", line):
            blocks.append({"type": "to_do", "to_do": {"rich_text": rt_inline(m.group(2)), "checked": m.group(1) != " "}})
        elif m := re.match(r"^[-*] (.*)", line):
            blocks.append({"type": "bulleted_list_item", "bulleted_list_item": {"rich_text": rt_inline(m.group(1))}})
        elif m := re.match(r"^\d+\. (.*)", line):
            blocks.append({"type": "numbered_list_item", "numbered_list_item": {"rich_text": rt_inline(m.group(1))}})
        elif m := re.match(r"^> (.*)", line):
            blocks.append({"type": "quote", "quote": {"rich_text": rt_inline(m.group(1))}})
        else:
            blocks.append({"type": "paragraph", "paragraph": {"rich_text": rt_inline(line)}})
        i += 1
    return blocks


def append_blocks(parent_id, blocks, after=None):
    for i in range(0, len(blocks), 100):  # max 100 per request
        body = {"children": blocks[i:i + 100]}
        if after and i == 0:
            body["position"] = {"type": "after_block", "after_block": {"id": after}}
        res = call("PATCH", f"/blocks/{parent_id}/children", body)
        if after:
            after = res["results"][-1]["id"] if res.get("results") else after


def read_input(arg):
    if arg == "-":
        return sys.stdin.read()
    if arg.startswith("@"):
        with open(arg[1:], encoding="utf-8") as f:
            return f.read()
    return arg


# ---------------------------------------------------------------- commands

def cmd_whoami(a):
    me = call("GET", "/users/me")
    print(f"{me.get('type')}: {me.get('name')} ({me['id']})")


def cmd_search(a):
    body = {"query": a.query or ""}
    if a.type:
        body["filter"] = {"property": "object", "value": a.type}
    for r in paginate("POST", "/search", body, limit=a.limit):
        print(f"{r['object']:<12} {r['id']}  {title_of(r) or '(제목 없음)'}")


def cmd_page(a):
    p = call("GET", f"/pages/{norm_id(a.id)}")
    print(f"title: {title_of(p)}\nurl: {p.get('url')}\nlast_edited: {p.get('last_edited_time')}")
    for name, prop in p.get("properties", {}).items():
        if prop.get("type") != "title":
            print(f"  {name} [{prop['type']}]: {prop_value(prop)}")


def cmd_read(a):
    out = []
    read_blocks(norm_id(a.id), 0, a.depth, out, a.ids)
    text = "\n".join(out)
    if a.max_chars and len(text) > a.max_chars:
        text = text[:a.max_chars] + f"\n... (잘림, 전체 {len(text)}자)"
    print(text)


def cmd_schema(a):
    ds = call("GET", f"/data_sources/{resolve_data_source(norm_id(a.id))}")
    print(f"data_source: {ds['id']}  {title_of(ds)}")
    for name, prop in ds.get("properties", {}).items():
        t = prop["type"]
        opts = ""
        if t in ("select", "multi_select", "status"):
            opts = " -> " + ", ".join(o["name"] for o in prop[t].get("options", []))
        print(f"  {name} [{t}]{opts}")


def cmd_query(a):
    ds_id = resolve_data_source(norm_id(a.id))
    body = {}
    if a.filter:
        body["filter"] = json.loads(read_input(a.filter))
    if a.sorts:
        body["sorts"] = json.loads(read_input(a.sorts))
    cols = [c.strip() for c in a.props.split(",")] if a.props else None
    n = 0
    for r in paginate("POST", f"/data_sources/{ds_id}/query", body, limit=a.limit):
        n += 1
        props = r.get("properties", {})
        vals = [f"{k}={prop_value(v)}" for k, v in props.items()
                if v.get("type") != "title" and (cols is None or k in cols)]
        print(f"{r['id']}  {title_of(r)}" + ("  | " + " | ".join(vals) if vals else ""))
    print(f"({n}건)")


def cmd_update(a):
    body = json.loads(read_input(a.json))
    p = call("PATCH", f"/pages/{norm_id(a.id)}", body)
    print(f"updated: {p['id']}  {title_of(p)}")


def cmd_append(a):
    blocks = text_to_blocks(read_input(a.text))
    append_blocks(norm_id(a.id), blocks, norm_id(a.after) if a.after else None)
    print(f"appended {len(blocks)} blocks")


def cmd_replace(a):
    """Delete all top-level blocks of a page, then write new body."""
    pid = norm_id(a.id)
    blocks = text_to_blocks(read_input(a.text))  # parse first so a bad input deletes nothing
    old = [b["id"] for b in paginate("GET", f"/blocks/{pid}/children", query={"page_size": 100})
           if b["type"] not in ("child_page", "child_database")]
    for bid in old:
        call("DELETE", f"/blocks/{bid}")
    append_blocks(pid, blocks)
    print(f"replaced: removed {len(old)} blocks, wrote {len(blocks)} blocks")


def cmd_find(a):
    """Find DB rows by Method + URI (path variable names ignored)."""
    ds_id = resolve_data_source(norm_id(a.db))
    def norm(u):
        return re.sub(r"\{[^}]*\}", "{}", u.strip().rstrip("/"))
    target = norm(a.uri)
    body = {"filter": {"property": "Method", "select": {"equals": a.method.upper()}}}
    hits = [r for r in paginate("POST", f"/data_sources/{ds_id}/query", body)
            if norm(prop_value(r["properties"].get("URI", {}))) == target]
    for r in hits:
        print(f"{r['id']}  {title_of(r)}  | {a.method.upper()} {prop_value(r['properties']['URI'])}")
    print(f"({len(hits)}건)")


def cmd_create(a):
    pid = norm_id(a.parent)
    if a.db:
        parent = {"type": "data_source_id", "data_source_id": resolve_data_source(pid)}
        props = json.loads(read_input(a.props)) if a.props else {}
        if a.title:
            # find title property name from schema
            ds = call("GET", f"/data_sources/{parent['data_source_id']}")
            tname = next(k for k, v in ds["properties"].items() if v["type"] == "title")
            props[tname] = {"title": rt(a.title)}
    else:
        parent = {"type": "page_id", "page_id": pid}
        props = {"title": {"title": rt(a.title or "Untitled")}}
    blocks = text_to_blocks(read_input(a.text)) if a.text else []
    body = {"parent": parent, "properties": props}
    if blocks:
        body["children"] = blocks[:100]
    p = call("POST", "/pages", body)
    if len(blocks) > 100:
        append_blocks(p["id"], blocks[100:])
    print(f"created: {p['id']}  {p.get('url')}")


def cmd_trash(a):
    p = call("PATCH", f"/pages/{norm_id(a.id)}", {"in_trash": True})
    print(f"trashed: {p['id']}  {title_of(p)}")


def cmd_delete_block(a):
    call("DELETE", f"/blocks/{norm_id(a.id)}")
    print(f"deleted block: {a.id}")


def cmd_raw(a):
    body = json.loads(read_input(a.json)) if a.json else None
    res = call(a.method.upper(), a.path if a.path.startswith("/") else "/" + a.path, body)
    text = json.dumps(res, ensure_ascii=False, indent=None if a.compact else 1)
    if len(text) > a.max_chars:
        text = text[:a.max_chars] + f"\n... (잘림, 전체 {len(text)}자)"
    print(text)


def main():
    ap = argparse.ArgumentParser(description="Notion API CLI")
    sp = ap.add_subparsers(dest="cmd", required=True)

    sp.add_parser("whoami").set_defaults(f=cmd_whoami)

    s = sp.add_parser("search"); s.add_argument("query", nargs="?")
    s.add_argument("--type", choices=["page", "data_source"]); s.add_argument("--limit", type=int, default=20)
    s.set_defaults(f=cmd_search)

    s = sp.add_parser("page"); s.add_argument("id"); s.set_defaults(f=cmd_page)

    s = sp.add_parser("read"); s.add_argument("id")
    s.add_argument("--depth", type=int, default=2); s.add_argument("--ids", action="store_true")
    s.add_argument("--max-chars", type=int, default=20000); s.set_defaults(f=cmd_read)

    s = sp.add_parser("schema"); s.add_argument("id"); s.set_defaults(f=cmd_schema)

    s = sp.add_parser("query"); s.add_argument("id")
    s.add_argument("--filter"); s.add_argument("--sorts"); s.add_argument("--props")
    s.add_argument("--limit", type=int, default=50); s.set_defaults(f=cmd_query)

    s = sp.add_parser("update"); s.add_argument("id"); s.add_argument("json"); s.set_defaults(f=cmd_update)

    s = sp.add_parser("append"); s.add_argument("id"); s.add_argument("text")
    s.add_argument("--after"); s.set_defaults(f=cmd_append)

    s = sp.add_parser("replace"); s.add_argument("id"); s.add_argument("text"); s.set_defaults(f=cmd_replace)

    s = sp.add_parser("find"); s.add_argument("db"); s.add_argument("method"); s.add_argument("uri")
    s.set_defaults(f=cmd_find)

    s = sp.add_parser("create"); s.add_argument("parent")
    s.add_argument("--db", action="store_true"); s.add_argument("--title")
    s.add_argument("--props"); s.add_argument("--text"); s.set_defaults(f=cmd_create)

    s = sp.add_parser("trash"); s.add_argument("id"); s.set_defaults(f=cmd_trash)
    s = sp.add_parser("delete-block"); s.add_argument("id"); s.set_defaults(f=cmd_delete_block)

    s = sp.add_parser("raw"); s.add_argument("method"); s.add_argument("path"); s.add_argument("json", nargs="?")
    s.add_argument("--max-chars", type=int, default=8000); s.add_argument("--compact", action="store_true")
    s.set_defaults(f=cmd_raw)

    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
