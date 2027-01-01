#!/usr/bin/env python3
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

SITEMAP_FILE = "sitemap.xml"
CSS_PATH = "/styles.css"
LOGO_PATH = "/logo.svg"


def get_page_title(filepath):
    """Extracts <title> text from an HTML file, falling back to a clean filename."""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
    if match and match.group(1).strip():
        return " ".join(match.group(1).split())
    return os.path.splitext(os.path.basename(filepath))[0].replace("_", " ").title()


def get_sitemap_pages(sitemap_path):
    """Parses sitemap.xml in order and maps ALL URLs to local HTML files and titles."""
    tree = ET.parse(sitemap_path)
    root = tree.getroot()

    urls = [elem.text.strip() for elem in root.iter() if elem.tag.endswith("loc") and elem.text]

    pages = []
    for url in urls:
        path = urlparse(url).path.lstrip("/")
        local_file = os.path.join(path, "index.html") if (not path or path.endswith("/")) else path

        if os.path.isfile(local_file):
            title = get_page_title(local_file)
            href = "/" + path
            is_top_level = (os.path.dirname(local_file) == "")
            pages.append({
                "file": local_file,
                "href": href,
                "title": title,
                "is_top_level": is_top_level,
            })
        else:
            print(f"[Warning] Local file missing for {url} -> expected '{local_file}'")

    return pages


def build_navbar(pages):
    """Generates the logo home button + horizontal_navbar HTML (excluding index.html)."""
    top_pages = [
        p for p in pages
        if p["is_top_level"] and os.path.basename(p["file"]).lower() != "index.html"
    ]
    links = [f'            <li><a href="{p["href"]}">{p["title"]}</a></li>' for p in top_pages]
    return (
        '    <div style="display: flex; align-items: center">\n'
        '        <a href="/index.html" style="flex-shrink: 0;">\n'
        f'            <img src="{LOGO_PATH}" alt="Home" style="width: clamp(80px, 5vw, 150px); height: auto; display: block;">\n'
        '        </a>\n\n'
        '        <ul class="horizontal_navbar">\n'
        + "\n".join(links) + '\n'
        '        </ul>\n'
        '    </div>'
    )


def build_folder_tree(folder_path):
    """Recursively builds a nested tree of HTML files and subfolders, merging matching file/folder pairs."""
    items = []
    try:
        entries = sorted(os.listdir(folder_path))
    except FileNotFoundError:
        return items

    files = [e for e in entries if e.lower().endswith(".html") and os.path.isfile(os.path.join(folder_path, e))]
    dirs = [e for e in entries if os.path.isdir(os.path.join(folder_path, e)) and not e.startswith(".")]
    dirs_by_stem = {d.lower(): d for d in dirs}
    matched_dirs = set()

    for fname in files:
        fpath = os.path.join(folder_path, fname)
        href = "/" + fpath.replace(os.sep, "/")
        stem = os.path.splitext(fname)[0].lower()

        children = []
        if stem in dirs_by_stem and dirs_by_stem[stem] not in matched_dirs:
            dname = dirs_by_stem[stem]
            matched_dirs.add(dname)
            children = build_folder_tree(os.path.join(folder_path, dname))

        items.append({
            "type": "file",
            "file": fpath,
            "href": href,
            "title": get_page_title(fpath),
            "children": children,
        })

    for dname in dirs:
        if dname in matched_dirs:
            continue
        dpath = os.path.join(folder_path, dname)
        children = build_folder_tree(dpath)
        if children:
            items.append({
                "type": "dir",
                "title": dname.replace("_", " ").title(),
                "children": children,
            })

    return items


def render_tree_html(items, indent=16):
    """Renders nested <li>...</li> HTML for the vertical_navbar tree without <span> wrappers."""
    pad = " " * indent
    lines = []
    for item in items:
        if item["type"] == "file":
            if item["children"]:
                lines.append(f'{pad}<li><a href="{item["href"]}">{item["title"]}</a>')
                lines.append(f'{pad}    <ul>')
                lines.extend(render_tree_html(item["children"], indent + 8))
                lines.append(f'{pad}    </ul>')
                lines.append(f'{pad}</li>')
            else:
                lines.append(f'{pad}<li><a href="{item["href"]}">{item["title"]}</a></li>')
        else:
            lines.append(f'{pad}<li>{item["title"]}')
            lines.append(f'{pad}    <ul>')
            lines.extend(render_tree_html(item["children"], indent + 8))
            lines.append(f'{pad}    </ul>')
            lines.append(f'{pad}</li>')
    return lines


def build_vertical_navbar(root_page, tree_items):
    """Wraps the folder tree with a mobile toggle without repeating the root page."""
    lines = [
        '    <input type="checkbox" id="sidebar-toggle" class="sidebar-toggle">',
        f'    <label for="sidebar-toggle" class="sidebar-toggle-label">{root_page["title"]}</label>',
        '    <ul class="vertical_navbar">',
    ]
    lines.extend(render_tree_html(tree_items, indent=8))
    lines.append('    </ul>')
    return "\n".join(lines)


def get_vertical_navbar_map(pages):
    """
    For each top-level name.html with a matching name/ folder,
    maps name.html and every .html file inside name/ to its section root & tree.
    """
    vnav_map = {}
    for p in pages:
        if not p["is_top_level"]:
            continue
        stem = os.path.splitext(os.path.basename(p["file"]))[0]
        if stem.lower() == "index":
            continue
        if os.path.isdir(stem):
            tree = build_folder_tree(stem)
            if not tree:
                continue
            section = {"root": p, "tree": tree}
            vnav_map[os.path.normpath(p["file"])] = section
            for dirpath, _, filenames in os.walk(stem):
                for fname in filenames:
                    if fname.lower().endswith(".html"):
                        full_path = os.path.normpath(os.path.join(dirpath, fname))
                        vnav_map[full_path] = section
    return vnav_map


def strip_vertical_navbar(html, filepath=""):
    """Removes any existing mobile toggle and .vertical_navbar or .sidenav <ul>."""
    toggle_pattern = re.compile(
        r'\s*<input\b[^>]*\bclass=["\'][^"\']*\bsidebar-toggle\b[^"\']*["\'][^>]*>'
        r'|\s*<label\b[^>]*\bclass=["\'][^"\']*\bsidebar-toggle-label\b[^"\']*["\'][^>]*>.*?</label>',
        re.IGNORECASE | re.DOTALL,
    )
    html = toggle_pattern.sub("", html)

    open_pattern = re.compile(
        r'\s*<ul\b[^>]*\bclass=["\'][^"\']*\b(?:vertical_navbar|sidenav)\b[^"\']*["\'][^>]*>',
        re.IGNORECASE,
    )
    tag_pattern = re.compile(r'<ul\b[^>]*>|</ul\s*>', re.IGNORECASE)

    while True:
        match = open_pattern.search(html)
        if not match:
            break

        depth = 1
        end_pos = match.end()
        for tag_match in tag_pattern.finditer(html, match.end()):
            if tag_match.group(0).lower().startswith("</ul"):
                depth -= 1
            else:
                depth += 1
            if depth == 0:
                end_pos = tag_match.end()
                break

        if depth != 0:
            print(f"[Warning] Unclosed vertical navbar <ul> in {filepath}; skipped stripping.")
            break

        html = html[:match.start()] + html[end_pos:]

    return html


def update_html_files(pages, navbar_html, vnav_map):
    """Injects viewport, favicon, /styles.css, horizontal navbar, and optional vertical navbar."""
    old_nav_pattern = re.compile(
        r'\s*<div\b[^>]*>\s*<a\b[^>]*>\s*<img\b[^>]*>\s*</a>\s*<ul\b[^>]*\bclass=["\'][^"\']*\b(?:horizontal_)?navbar\b[^"\']*["\'][^>]*>.*?</ul>\s*</div>'
        r'|\s*<ul\b[^>]*\bclass=["\'][^"\']*\b(?:horizontal_)?navbar\b[^"\']*["\'][^>]*>.*?</ul>',
        re.IGNORECASE | re.DOTALL,
    )
    body_pattern = re.compile(r'(<body[^>]*>)', re.IGNORECASE)
    head_close_pattern = re.compile(r'(</head>)', re.IGNORECASE)
    css_check_pattern = re.compile(
        rf'<link\b[^>]*href=["\']{re.escape(CSS_PATH)}["\'][^>]*>',
        re.IGNORECASE,
    )
    viewport_check_pattern = re.compile(
        r'<meta\b[^>]*name=["\']viewport["\'][^>]*>',
        re.IGNORECASE,
    )
    favicon_check_pattern = re.compile(
        r'<link\b[^>]*rel=["\'](?:shortcut\s+)?icon["\'][^>]*>',
        re.IGNORECASE,
    )

    css_tag = f'    <link rel="stylesheet" href="{CSS_PATH}">\n'
    viewport_tag = '    <meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
    favicon_tag = f'    <link rel="icon" type="image/svg+xml" href="{LOGO_PATH}">\n'

    for page in pages:
        filepath = page["file"]
        with open(filepath, "r", encoding="utf-8") as f:
            html = f.read()

        if not viewport_check_pattern.search(html):
            if head_close_pattern.search(html):
                html = head_close_pattern.sub(lambda m: viewport_tag + m.group(1), html, count=1)
            else:
                print(f"[Warning] No </head> tag found in {filepath}; skipped viewport meta tag.")

        if not favicon_check_pattern.search(html):
            if head_close_pattern.search(html):
                html = head_close_pattern.sub(lambda m: favicon_tag + m.group(1), html, count=1)
            else:
                print(f"[Warning] No </head> tag found in {filepath}; skipped favicon link.")

        if not css_check_pattern.search(html):
            if head_close_pattern.search(html):
                html = head_close_pattern.sub(lambda m: css_tag + m.group(1), html, count=1)
            else:
                print(f"[Warning] No </head> tag found in {filepath}; skipped CSS link.")

        html = old_nav_pattern.sub("", html)
        html = strip_vertical_navbar(html, filepath)

        inject_html = navbar_html
        norm_path = os.path.normpath(filepath)
        if norm_path in vnav_map:
            section = vnav_map[norm_path]
            vnav_html = build_vertical_navbar(section["root"], section["tree"])
            inject_html = navbar_html + "\n" + vnav_html

        if body_pattern.search(html):
            html = body_pattern.sub(lambda m: m.group(1) + "\n" + inject_html, html, count=1)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"[Updated] {filepath}")
        else:
            print(f"[Skipped] No <body> tag found in {filepath}")


if __name__ == "__main__":
    if not os.path.exists(SITEMAP_FILE):
        print(f"[Error] {SITEMAP_FILE} not found in {os.getcwd()}")
        exit(1)

    pages = get_sitemap_pages(SITEMAP_FILE)
    if pages:
        navbar_html = build_navbar(pages)
        vnav_map = get_vertical_navbar_map(pages)
        update_html_files(pages, navbar_html, vnav_map)
