import re
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

# 1. Read URLs from sitemap.xml in exact top-to-bottom order
tree = ET.parse("sitemap.xml")
root = tree.getroot()
ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

files = []
for loc in root.findall(".//sm:loc", ns):
    path = urlparse(loc.text.strip()).path.lstrip("/")
    if not path:
        path = "index.html"
    files.append(path)

# 2. Grab each file's <title> for the button label
pages = []
for filename in files:
    try:
        with open(filename, "r", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        print(f"File not found: {filename}")
        continue

    match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    title = match.group(1).strip() if match else filename
    pages.append((filename, title))

# 3. Build the exact same button bar once using root-relative links
buttons = "".join(
    f'<button type="button"><a href="/{file}">{title}</a></button>'
    for file, title in pages
)

# 4. Update only files that contain BOTH </head> and <body>
for target, _ in pages:
    with open(target, "r", encoding="utf-8") as f:
        html = f.read()

    has_head = re.search(r"</head>", html, re.IGNORECASE)
    has_body = re.search(r"<body[^>]*>", html, re.IGNORECASE)

    if not has_head or not has_body:
        print(f"SKIPPED {target} (missing </head> or <body>)")
        continue

    # Remove old buttons
    html = re.sub(r'[ \t]*<button[^>]*><a href="[^"]*">.*?</a></button>\r?\n?', '', html)

    # Insert right after <body> (which comes after </head>)
    html = re.sub(r'(<body[^>]*>)', rf'\1\n{buttons}', html, count=1, flags=re.IGNORECASE)

    with open(target, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Updated {target}")
