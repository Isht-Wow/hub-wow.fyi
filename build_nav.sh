#!/usr/bin/env bash
CSV="list.csv"

while IFS=, read -r target _ || [[ -n "$target" ]]; do
    target=$(echo "$target" | tr -d ' "\r')
    [[ -z "$target" || ! -f "$target" ]] && continue

    nav=""
    while IFS=, read -r file title || [[ -n "$file" ]]; do
        file=$(echo "$file" | tr -d ' "\r')
        title=$(echo "$title" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's/^"//' -e 's/"$//')
        [[ -z "$file" || "$file" == "$target" ]] && continue
        nav+="    <button type=\"button\"><a href=\"$file\">$title</a></button>\n"
    done < "$CSV"

    sed -i '/<button.*href=.*<\/button>/d' "$target"
    sed -i "s|<body>|<body>\n${nav}|" "$target"
    echo "Updated $target"
done < "$CSV"
