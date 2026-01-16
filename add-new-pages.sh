#!/bin/bash

# Registry-Based Page Downloader for Drupal 6 Documentation
# Uses SQLite registry to prevent duplicates and maintain canonical naming

set -e

DB="url-registry.db"

if [ ! -f "$DB" ]; then
    echo "Error: url-registry.db not found"
    echo "Run: ./init-registry.sh first"
    exit 1
fi

if [ ! -f pages-to-download.txt ]; then
    echo "Error: pages-to-download.txt not found"
    exit 1
fi

# Function to extract canonical Drupal API path from any URL format
get_canonical_path() {
    local url="$1"
    
    # Remove file:// prefix
    url="${url#file://}"
    # Remove local path prefixes
    url="${url#/Volumes/Campfire/Sites/drupal6-docs/}"
    url="${url#offline-archive/}"
    url="${url#originals/}"
    
    # Extract path after api.drupal.org/
    if [[ "$url" =~ api\.drupal\.org/(.+)$ ]]; then
        local path="${BASH_REMATCH[1]}"
    elif [[ "$url" =~ ^/web/[0-9]+/https://api\.drupal\.org/(.+)$ ]]; then
        local path="${BASH_REMATCH[1]}"
    else
        echo "$url"
        return
    fi
    
    # Normalize: ensure api/drupal/ prefix
    if [[ ! "$path" =~ ^api/drupal/ ]]; then
        path="api/drupal/${path#api/}"
    fi
    
    echo "$path"
}

# Function to convert canonical path to filename
canonical_to_filename() {
    local path="$1"
    local filename=$(echo "$path" | sed 's|/|_|g' | sed 's|!|_|g' | sed 's|%21|_|g' | sed 's|%|_|g')
    filename="${filename%.html}"
    echo "drupal6-${filename}.html"
}

# Function to normalize any URL to archive.org format
normalize_to_archive_url() {
    local url="$1"
    
    # Remove file:// and local paths
    url="${url#file://}"
    url="${url#/Volumes/Campfire/Sites/drupal6-docs/}"
    url="${url#offline-archive/}"
    url="${url#originals/}"
    
    # Case 1: Already proper archive URL
    if [[ "$url" =~ ^https://web\.archive\.org/web/[0-9]+/ ]]; then
        echo "$url"
        return
    fi
    
    # Case 2: /web/TIMESTAMP/URL format
    if [[ "$url" =~ ^/web/([0-9]+)/(.+)$ ]]; then
        echo "https://web.archive.org/web/${BASH_REMATCH[1]}/${BASH_REMATCH[2]}"
        return
    fi
    
    # Case 3: Clean URL or partial path
    local canonical=$(get_canonical_path "$url")
    echo "https://web.archive.org/web/2015/https://api.drupal.org/$canonical"
}

echo "=== Adding New Pages (Registry-Based) ==="
echo ""

# Count pages to download
new_count=$(grep -v '^#' pages-to-download.txt | grep -v '^[[:space:]]*$' | wc -l | tr -d ' ')

if [ "$new_count" -eq 0 ]; then
    echo "No new pages to download."
    echo "Add URLs to pages-to-download.txt"
    exit 0
fi

echo "Found $new_count URL(s) to process"
echo ""

mkdir -p temp-downloads
metadata_file="temp-downloads/.metadata.txt"
rm -f "$metadata_file"
touch "$metadata_file"

page_num=1
downloaded=0
skipped=0

while IFS= read -r raw_url; do
    [[ "$raw_url" =~ ^#.*$ ]] && continue
    [[ -z "$raw_url" ]] && continue
    
    echo "[$page_num/$new_count] Processing..."
    echo "  Input: $raw_url"
    
    # Get canonical path
    canonical_path=$(get_canonical_path "$raw_url")
    echo "  Canonical: $canonical_path"
    
    # Check if already in registry
    existing=$(sqlite3 "$DB" "SELECT filename FROM pages WHERE canonical_path='$canonical_path';" 2>/dev/null || echo "")
    
    if [ -n "$existing" ]; then
        echo "  ⊘ Already exists: $existing"
        echo "  Skipping download"
        skipped=$((skipped + 1))
        echo ""
        page_num=$((page_num + 1))
        continue
    fi
    
    # Generate filename
    filename=$(canonical_to_filename "$canonical_path")
    echo "  Filename: $filename"
    
    # Normalize to archive URL
    archive_url=$(normalize_to_archive_url "$raw_url")
    echo "  Archive URL: $archive_url"
    
    # Extract timestamp
    if [[ "$archive_url" =~ /web/([0-9]+)/ ]]; then
        timestamp="${BASH_REMATCH[1]}"
    else
        timestamp="unknown"
    fi
    
    # Download
    if curl -sL --max-time 30 "$archive_url" -o "temp-downloads/$filename" 2>/dev/null; then
        if [ -s "temp-downloads/$filename" ]; then
            file_size=$(wc -c < "temp-downloads/$filename" | tr -d ' ')
            echo "  ✓ Downloaded ($file_size bytes)"
            downloaded=$((downloaded + 1))
            
            # Store metadata for later processing
            echo "$filename|$canonical_path|$archive_url|$timestamp" >> "$metadata_file"
        else
            echo "  ✗ Failed (empty)"
            rm -f "temp-downloads/$filename"
        fi
    else
        echo "  ✗ Failed (timeout/error)"
    fi
    
    echo ""
    page_num=$((page_num + 1))
    sleep 1
done < <(grep -v '^#' pages-to-download.txt | grep -v '^[[:space:]]*$')

if [ $downloaded -eq 0 ]; then
    echo "No new files downloaded."
    echo "Skipped: $skipped (already in registry)"
    rm -rf temp-downloads
    rm -f "$metadata_file" 2>/dev/null || true
    exit 0
fi

echo "=== Processing Downloaded Files ==="
echo ""

# Process files using metadata stored during download
while IFS='|' read -r filename canonical_path archive_url timestamp; do
    [ -z "$filename" ] && continue
    [ ! -f "temp-downloads/$filename" ] && continue
    
    echo "Processing: $filename"
    
    # Copy to originals
    cp "temp-downloads/$filename" "originals/$filename"
    cp "temp-downloads/$filename" "offline-archive/$filename"
    
    # Clean up external resources
    perl -i -0pe 's/<script[^>]*src="https:\/\/web-static\.archive\.org[^"]*"[^>]*><\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<script[^>]*>.*?RufflePlayer.*?<\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<script[^>]*>.*?__wm\.init.*?<\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<link[^>]*href="https:\/\/web-static\.archive\.org[^"]*"[^>]*>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<!-- End Wayback Rewrite JS Include -->//gs' "offline-archive/$filename"
    perl -i -0pe 's/<script[^>]*>window\.NREUM.*?<\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<script[^>]*>.*?GoogleAnalyticsObject.*?<\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<link[^>]*href="https:\/\/web\.archive\.org[^"]*\.css"[^>]*>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<script[^>]*src="https:\/\/web\.archive\.org[^"]*\.js"[^>]*><\/script>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<link[^>]*href="https:\/\/web\.archive\.org[^"]*favicon[^>]*>//gs' "offline-archive/$filename"
    perl -i -0pe 's/<link[^>]*href="https:\/\/web\.archive\.org[^"]*opensearch[^>]*>//gs' "offline-archive/$filename"
    
    # Remove all archive.org hrefs
    sed -i '' 's|href="https://web\.archive\.org/[^"]*"|href="#"|g' "offline-archive/$filename"
    sed -i '' 's|href="http://web\.archive\.org/[^"]*"|href="#"|g' "offline-archive/$filename"
    
    # Fix cross-links to canonical names
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/6"|href="drupal6-api_drupal_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/groups/6"|href="drupal6-api_drupal_groups_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/classes/6"|href="drupal6-api_drupal_classes_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/functions/6"|href="drupal6-api_drupal_functions_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/files/6"|href="drupal6-api_drupal_files_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/constants/6"|href="drupal6-api_drupal_constants_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/globals/6"|href="drupal6-api_drupal_globals_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/developer[!%]21topics[!%]21forms_api\.html/6"|href="drupal6-api_drupal_developer_topics_forms_api.html_6.html"|g' "offline-archive/$filename"
    sed -i '' 's|href="/web/[0-9]*/https://api.drupal.org/api/drupal/developer[!%]21topics[!%]21forms_api_reference\.html/6"|href="drupal6-api_drupal_developer_topics_forms_api_reference.html_6.html"|g' "offline-archive/$filename"
    
    # Add consolidated resources
    perl -i -0pe 's|</head>|<link rel="stylesheet" href="assets/css/consolidated.css">\n<link rel="icon" href="assets/images/favicon.ico">\n</head>|gs' "offline-archive/$filename"
    perl -i -0pe 's|</body>|<script src="assets/js/consolidated.js"></script>\n</body>|gs' "offline-archive/$filename"
    
    # Get metadata for registry
    file_size=$(wc -c < "offline-archive/$filename" | tr -d ' ')
    title=$(grep -m1 '<title>' "offline-archive/$filename" 2>/dev/null | sed 's|.*<title>||' | sed 's|</title>.*||' | sed 's|^[[:space:]]*||' | sed "s|'|''|g" || echo "")
    
    # Escape single quotes for SQL
    escaped_title=$(echo "$title" | sed "s|'|''|g")
    escaped_canonical=$(echo "$canonical_path" | sed "s|'|''|g")
    escaped_archive_url=$(echo "$archive_url" | sed "s|'|''|g")
    escaped_timestamp=$(echo "$timestamp" | sed "s|'|''|g")
    
    # Insert into database
    sqlite3 "$DB" <<EOF
INSERT OR IGNORE INTO pages (canonical_path, filename, file_size, title, processing_status)
VALUES ('$escaped_canonical', '$filename', $file_size, '$escaped_title', 'downloaded');

INSERT OR IGNORE INTO archive_urls (page_id, archive_url, timestamp)
VALUES (
    (SELECT id FROM pages WHERE canonical_path = '$escaped_canonical'),
    '$escaped_archive_url',
    '$escaped_timestamp'
);
EOF
    
    echo "  ✓ Processed and registered"
done < "$metadata_file"

echo ""
echo "=== Downloading Resources ==="
echo ""

# Download resources for newly processed pages
for file in temp-downloads/*.html; do
    [ ! -f "$file" ] && continue
    filename=$(basename "$file")
    page_id=$(sqlite3 "$DB" "SELECT id FROM pages WHERE filename='$filename';" 2>/dev/null || echo "")
    
    if [ -n "$page_id" ]; then
        echo "Downloading resources for: $filename"
        # Use venv Python if available, otherwise system Python
        PYTHON_CMD="python3"
        if [ -f "venv/bin/python3" ]; then
            PYTHON_CMD="venv/bin/python3"
        fi
        
        if $PYTHON_CMD scripts/python/download_resources.py \
            --db "$DB" \
            --assets-dir "assets" \
            --update-status \
            "offline-archive/$filename" 2>/dev/null; then
            echo "  ✓ Resources downloaded"
        else
            echo "  ⚠ Resource download had errors (check output above)"
        fi
        echo ""
    fi
done

echo "=== Fixing Cross-Links ==="
echo ""

# Fix cross-links for newly processed pages
for file in temp-downloads/*.html; do
    [ ! -f "$file" ] && continue
    filename=$(basename "$file")
    
    echo "Fixing cross-links in: $filename"
    # Use venv Python if available, otherwise system Python
    PYTHON_CMD="python3"
    if [ -f "venv/bin/python3" ]; then
        PYTHON_CMD="venv/bin/python3"
    fi
    
    if $PYTHON_CMD scripts/python/fix_crosslinks.py \
        --db "$DB" \
        --update-status \
        "offline-archive/$filename" 2>/dev/null; then
        echo "  ✓ Cross-links fixed"
    else
        echo "  ⚠ Link fixing had errors (check output above)"
    fi
    echo ""
done

# Re-fix links in all existing pages (in case they now point to newly downloaded pages)
if [ $downloaded -gt 0 ]; then
    echo "=== Re-fixing Links in Existing Pages ==="
    echo ""
    
    # Use venv Python if available, otherwise system Python
    PYTHON_CMD="python3"
    if [ -f "venv/bin/python3" ]; then
        PYTHON_CMD="venv/bin/python3"
    fi
    
    fixed_count=0
    for file in offline-archive/drupal6-*.html; do
        [ ! -f "$file" ] && continue
        filename=$(basename "$file")
        
        # Skip if this was just downloaded (already fixed above)
        if [ -f "temp-downloads/$filename" ] 2>/dev/null; then
            continue
        fi
        
        # Check if any links were fixed
        output=$($PYTHON_CMD scripts/python/fix_crosslinks.py \
            --db "$DB" \
            "offline-archive/$filename" 2>/dev/null)
        
        if echo "$output" | grep -q "✓ Fixed"; then
            fixed_count=$((fixed_count + 1))
            fixed_links=$(echo "$output" | grep -c "✓ Fixed" || echo "0")
            echo "  ✓ Updated $fixed_links link(s) in $filename"
        fi
    done
    
    if [ $fixed_count -gt 0 ]; then
        echo ""
        echo "Updated links in $fixed_count existing page(s)"
    else
        echo "No links needed updating in existing pages"
    fi
    echo ""
fi

rm -rf temp-downloads
rm -f "$metadata_file" 2>/dev/null || true

echo ""
echo "=== Complete ==="
echo ""
echo "Downloaded: $downloaded"
echo "Skipped (duplicates): $skipped"
echo "Total pages: $(sqlite3 "$DB" "SELECT COUNT(*) FROM pages;")"
echo ""
