#!/bin/bash

# Migrate existing database to new schema
# Adds resource tracking, processing status, and related tables

set -e

DB="url-registry.db"

echo "=== Migrating Database Schema ==="
echo ""

if [ ! -f "$DB" ]; then
    echo "Error: $DB not found"
    echo "This script migrates an existing database. If starting fresh, use init-registry.sh"
    exit 1
fi

# Backup existing database
backup_file="${DB}.backup-$(date +%Y%m%d-%H%M%S)"
echo "Step 1: Backing up database..."
cp "$DB" "$backup_file"
echo "  ✓ Backup created: $backup_file"
echo ""

# Check if migration already done
existing_resources=$(sqlite3 "$DB" "SELECT name FROM sqlite_master WHERE type='table' AND name='resources';" 2>/dev/null || echo "")

if [ -n "$existing_resources" ]; then
    echo "Warning: Resources table already exists. This migration may have already been run."
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Migration cancelled."
        exit 0
    fi
fi

echo "Step 2: Adding new columns to pages table..."
# SQLite doesn't support IF NOT EXISTS for ALTER TABLE
# So we check if columns exist first, then add them
# We'll suppress errors if columns already exist

# Check and add processing_status
status_exists=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pragma_table_info('pages') WHERE name='processing_status';" 2>/dev/null || echo "0")
if [ "$status_exists" = "0" ]; then
    sqlite3 "$DB" "ALTER TABLE pages ADD COLUMN processing_status TEXT DEFAULT 'downloaded' CHECK(processing_status IN ('downloaded', 'resources_fetched', 'links_fixed', 'complete', 'error'));" 2>/dev/null
    echo "  ✓ Added processing_status column"
else
    echo "  ⊘ processing_status column already exists"
fi

# Check and add resources_fetched
resources_exists=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pragma_table_info('pages') WHERE name='resources_fetched';" 2>/dev/null || echo "0")
if [ "$resources_exists" = "0" ]; then
    sqlite3 "$DB" "ALTER TABLE pages ADD COLUMN resources_fetched DATETIME;" 2>/dev/null
    echo "  ✓ Added resources_fetched column"
else
    echo "  ⊘ resources_fetched column already exists"
fi

# Check and add links_fixed
links_exists=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pragma_table_info('pages') WHERE name='links_fixed';" 2>/dev/null || echo "0")
if [ "$links_exists" = "0" ]; then
    sqlite3 "$DB" "ALTER TABLE pages ADD COLUMN links_fixed DATETIME;" 2>/dev/null
    echo "  ✓ Added links_fixed column"
else
    echo "  ⊘ links_fixed column already exists"
fi

# Check and add error_message
error_exists=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pragma_table_info('pages') WHERE name='error_message';" 2>/dev/null || echo "0")
if [ "$error_exists" = "0" ]; then
    sqlite3 "$DB" "ALTER TABLE pages ADD COLUMN error_message TEXT;" 2>/dev/null
    echo "  ✓ Added error_message column"
else
    echo "  ⊘ error_message column already exists"
fi

# Add index for processing_status
sqlite3 "$DB" "CREATE INDEX IF NOT EXISTS idx_processing_status ON pages(processing_status);" 2>/dev/null
echo "  ✓ Created processing_status index"
echo ""

echo "Step 3: Creating resources table..."
sqlite3 "$DB" <<'EOF'
CREATE TABLE IF NOT EXISTS resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_url TEXT UNIQUE NOT NULL,
    local_path TEXT NOT NULL,
    resource_type TEXT NOT NULL CHECK(resource_type IN ('css', 'js', 'image', 'font', 'other')),
    file_size INTEGER,
    content_hash TEXT,
    first_downloaded DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_used DATETIME,
    download_count INTEGER DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_resources_type ON resources(resource_type);
CREATE INDEX IF NOT EXISTS idx_resources_hash ON resources(content_hash);
CREATE INDEX IF NOT EXISTS idx_resources_local_path ON resources(local_path);
EOF
echo "  ✓ Created resources table"
echo ""

echo "Step 4: Creating page_resources junction table..."
sqlite3 "$DB" <<'EOF'
CREATE TABLE IF NOT EXISTS page_resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    resource_id INTEGER NOT NULL,
    reference_type TEXT NOT NULL CHECK(reference_type IN ('css', 'js', 'image', 'font', 'other')),
    reference_context TEXT,
    first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE,
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE CASCADE,
    UNIQUE(page_id, resource_id, reference_type)
);

CREATE INDEX IF NOT EXISTS idx_page_resources_page ON page_resources(page_id);
CREATE INDEX IF NOT EXISTS idx_page_resources_resource ON page_resources(resource_id);
EOF
echo "  ✓ Created page_resources table"
echo ""

echo "Step 5: Creating processing_log table..."
sqlite3 "$DB" <<'EOF'
CREATE TABLE IF NOT EXISTS processing_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER,
    resource_id INTEGER,
    action TEXT NOT NULL,
    status TEXT NOT NULL,
    message TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE,
    FOREIGN KEY (resource_id) REFERENCES resources(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_processing_log_page ON processing_log(page_id);
CREATE INDEX IF NOT EXISTS idx_processing_log_timestamp ON processing_log(timestamp);
EOF
echo "  ✓ Created processing_log table"
echo ""

echo "Step 6: Setting default status for existing pages..."
sqlite3 "$DB" <<'EOF'
-- Update existing pages to 'complete' status (assume they're already processed)
UPDATE pages 
SET processing_status = 'complete' 
WHERE processing_status IS NULL OR processing_status = 'downloaded';
EOF
echo "  ✓ Updated existing pages status"
echo ""

echo "Step 7: Validating schema..."
table_count=$(sqlite3 "$DB" "SELECT COUNT(*) FROM sqlite_master WHERE type='table';")
index_count=$(sqlite3 "$DB" "SELECT COUNT(*) FROM sqlite_master WHERE type='index';")
pages_with_status=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pages WHERE processing_status IS NOT NULL;")
total_pages=$(sqlite3 "$DB" "SELECT COUNT(*) FROM pages;")

echo "  Tables: $table_count"
echo "  Indexes: $index_count"
echo "  Pages with status: $pages_with_status / $total_pages"

if [ "$pages_with_status" -eq "$total_pages" ] && [ "$total_pages" -gt 0 ]; then
    echo "  ✓ All pages have processing status"
else
    echo "  ⚠ Some pages missing status (this is OK if database was empty)"
fi

echo ""
echo "=== Migration Complete ==="
echo ""
echo "Database: $DB"
echo "Backup: $backup_file"
echo ""
echo "New tables created:"
echo "  - resources (for CSS/JS/images)"
echo "  - page_resources (page-resource relationships)"
echo "  - processing_log (audit trail)"
echo ""
echo "Enhanced tables:"
echo "  - pages (added processing_status, resources_fetched, links_fixed, error_message)"
echo ""
echo "Validation queries:"
echo "  sqlite3 $DB \"SELECT name FROM sqlite_master WHERE type='table';\""
echo "  sqlite3 $DB \"SELECT canonical_path, filename, processing_status FROM pages;\""
echo "  sqlite3 $DB \"SELECT COUNT(*) FROM resources;\""
echo ""
