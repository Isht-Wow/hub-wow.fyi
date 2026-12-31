#!/usr/bin/env python3
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

SITEMAP_FILE = "sitemap.xml"
CSS_PATH = "/styles.css"

def get_sitemap_pages(sitemap_path):
    """Parses sitemap.xml in order and maps ALL URLs to local HTML files and titles."""
    tree = ET.parse(sitemap_path)
    root = tree.getroot()
    
    # Extract all <loc> tags regardless of XML namespace
    urls = [elem.text.strip() for elem in root.iter() if elem.tag.endswith("loc") and elem.text]
    
    pages = []
    for url in urls:
        path = urlparse(url).path.lstrip("/")
        local_file = os.path.join(path, "index.html") if (not path or path.endswith("/")) else path
        
        if os.path.isfile(local_file):
            with open(local_file, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Extract <title> text or fall back to clean filename
            match = re.search(r"<title[^>]*>(.*?)</title>", content, re.IGNORECASE | re.DOTALL)
            if match and match.group(1).strip():
                title = " ".join(match.group(1).split())  # Normalize whitespace/newlines
            else:
                title = os.path.splitext(os.path.basename(local_file))[0].replace("_", " ").title()
            
            href = "/" + path
            is_top_level = (os.path.dirname(local_file) == "")
            pages.append({
                "file": local_file,
                "href": href,
                "title": title,
                "is_top_level": is_top_level
            })
        else:
            print(f"[Warning] Local file missing for {url} -> expected '{local_file}'")
            
    return pages

def build_navbar(pages):
    """Generates the horizontal_navbar HTML using ONLY top-level pages."""
    top_pages = [p for p in pages if p["is_top_level"]]
    links = [f'        <li><a href="{p["href"]}">{p["title"]}</a></li>' for p in top_pages]
    return '    <ul class="horizontal_navbar">\n' + "\n".join(links) + '\n    </ul>'

def update_html_files(pages, navbar_html):
    """Injects /styles.css and the horizontal_navbar into ALL sitemap files (including nested ones)."""
    old_nav_pattern = re.compile(
        r'\s*<ul\b[^>]*\bclass=["\'][^"\']*\b(?:horizontal_)?navbar\b[^"\']*["\'][^>]*>.*?</ul>',
        re.IGNORECASE | re.DOTALL
    )
    body_pattern = re.compile(r'(<body[^>]*>)', re.IGNORECASE)
    head_close_pattern = re.compile(r'(</head>)', re.IGNORECASE)
    css_check_pattern = re.compile(
        rf'<link\b[^>]*href=["\']{re.escape(CSS_PATH)}["\'][^>]*>',
        re.IGNORECASE
    )

    css_tag = f'    <link rel="stylesheet" href="{CSS_PATH}">\n'

    for page in pages:
        filepath = page["file"]
        with open(filepath, "r", encoding="utf-8") as f:
            html = f.read()

        # 1. Inject /styles.css before </head> if not already present
        if not css_check_pattern.search(html):
            if head_close_pattern.search(html):
                html = head_close_pattern.sub(css_tag + r'\1', html, count=1)
            else:
                print(f"[Warning] No </head> tag found in {filepath}; skipped CSS link.")

        # 2. Remove existing navbar if present (matches both .navbar and .horizontal_navbar)
        html = old_nav_pattern.sub("", html)

        # 3. Inject new horizontal_navbar right after opening <body> tag
        if body_pattern.search(html):
            html = body_pattern.sub(r'\1\n' + navbar_html, html, count=1)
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
        update_html_files(pages, navbar_html)
