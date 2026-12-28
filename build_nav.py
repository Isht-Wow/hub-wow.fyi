import csv
import re

with open("list.csv", newline="", encoding="utf-8") as f:
    pages = [
        (row[0].strip().strip('"'), row[1].strip().strip('"'))
        for row in csv.reader(f)
        if len(row) >= 2
    ]

# Build the exact same button bar once for all pages
buttons = "".join(
    f'<button type="button"><a href="{file}">{title}</a></button>'
    for file, title in pages
)

for target, _ in pages:
    try:
        with open(target, "r", encoding="utf-8") as f:
            html = f.read()
    except FileNotFoundError:
        print(f"File not found: {target}")
        continue

    # Remove old buttons
    html = re.sub(r'[ \t]*<button[^>]*><a href="[^"]*">.*?</a></button>\r?\n?', '', html)

    # Insert right after </head>
    html = re.sub(r'(</head>)', rf'\1\n{buttons}', html, count=1, flags=re.IGNORECASE)

    with open(target, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Updated {target}")
