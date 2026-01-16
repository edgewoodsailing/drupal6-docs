#!/bin/bash

# Initialize the URL registry database and import existing files

set -e

DB="url-registry.db"

echo "=== Initializing URL Registry ==="
echo ""

# Create database
if [ -f "$DB" ]; then
    echo "Database exists. Backing up to $DB.backup"
    cp "$DB" "$DB.backup"
    rm "$DB"
fi

echo "Creating database schema..."
sqlite3 "$DB" < url-registry.sql
echo "✓ Schema created"
echo ""

# Function to convert canonical path to deterministic filename
canonical_to_filename() {
    local path="$1"

    # Replace /, !, %21, % with underscore
    local filename=$(echo "$path" | sed 's|/|_|g' | sed 's|!|_|g' | sed 's|%21|_|g' | sed 's|%|_|g')

    # Remove any .html that might be in the path
    filename="${filename%.html}"

    # Add prefix and suffix
    echo "drupal6-${filename}.html"
}

echo "Importing existing files..."
echo ""

# Process each existing file with its canonical path
process_file() {
    local old_filename="$1"
    local canonical_path="$2"

    if [ ! -f "offline-archive/$old_filename" ]; then
        echo "⊘ $old_filename not found, skipping"
        return
    fi

    local new_filename=$(canonical_to_filename "$canonical_path")

    # Get file info
    local file_size=$(wc -c < "offline-archive/$old_filename" | tr -d ' ')
    local title=$(grep -m1 '<title>' "offline-archive/$old_filename" 2>/dev/null | sed 's|.*<title>||' | sed 's|</title>.*||' | sed 's|^[[:space:]]*||' | sed "s|'|''|g" || echo "")

    echo "Processing: $old_filename"
    echo "  Canonical: $canonical_path"
    echo "  New name:  $new_filename"
    echo "  Size:      $file_size bytes"

    # Rename files
    if [ "$old_filename" != "$new_filename" ]; then
        echo "  Renaming..."
        mv "offline-archive/$old_filename" "offline-archive/$new_filename"
        [ -f "originals/$old_filename" ] && mv "originals/$old_filename" "originals/$new_filename"
    fi

    # Escape single quotes for SQL
    local escaped_title=$(echo "$title" | sed "s|'|''|g")

    # Insert into database
    sqlite3 "$DB" <<EOF
INSERT INTO pages (canonical_path, filename, file_size, title, processing_status)
VALUES ('$canonical_path', '$new_filename', $file_size, '$escaped_title', 'complete');

INSERT INTO archive_urls (page_id, archive_url, timestamp)
VALUES (
    (SELECT id FROM pages WHERE canonical_path = '$canonical_path'),
    'https://web.archive.org/web/20150924130824/https://api.drupal.org/$canonical_path',
    '20150924130824'
);
EOF

    echo "  ✓ Registered in database"
    echo ""
}

# Process all existing files
process_file "drupal6-main.html" "api/drupal/6"
process_file "drupal6-topics.html" "api/drupal/groups/6"
process_file "drupal6-classes.html" "api/drupal/classes/6"
process_file "drupal6-functions.html" "api/drupal/functions/6"
process_file "drupal6-files.html" "api/drupal/files/6"
process_file "drupal6-constants.html" "api/drupal/constants/6"
process_file "drupal6-globals.html" "api/drupal/globals/6"
process_file "drupal6-forms-api-quickstart.html" "api/drupal/developer!topics!forms_api.html/6"
process_file "drupal6-forms-api-reference.html" "api/drupal/developer!topics!forms_api_reference.html/6"

echo "=== Registry Initialized ==="
echo ""
echo "Database: $DB"
echo "Pages registered: $(sqlite3 "$DB" "SELECT COUNT(*) FROM pages;")"
echo ""
echo "Query examples:"
echo "  sqlite3 $DB \"SELECT canonical_path, filename FROM pages;\""
echo "  sqlite3 $DB \"SELECT p.filename, COUNT(a.id) as snapshots FROM pages p LEFT JOIN archive_urls a ON p.id = a.page_id GROUP BY p.id;\""
echo ""
