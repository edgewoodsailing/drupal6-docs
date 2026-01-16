# Drupal 6 API Documentation - Local Archive

Complete local archive of Drupal 6 API documentation with fast loading and preserved formatting.

## Quick Start

**Open `offline-archive/index.html` in your browser** to access the documentation.

All pages load instantly with full CSS styling and JavaScript functionality preserved.

## What's Included

### Documentation Pages

The archive contains Drupal 6 API documentation pages, all fully processed for offline use:
- All pages have Internet Archive scripts removed
- All CSS and JavaScript resources downloaded locally
- All internal cross-links updated to point to local files
- All external tracking scripts removed

### Local Resources

- **CSS files** - All styling downloaded and stored in `assets/css/`
- **JavaScript files** - All scripts downloaded and stored in `assets/js/`
- **Images** - All images downloaded and stored in `assets/images/`

## Folder Structure

```
drupal6-docs/
├── offline-archive/          # ← START HERE - Cleaned documentation
│   ├── index.html            # Landing page with navigation
│   └── drupal6-*.html        # Documentation pages (canonical naming)
├── originals/                # Unmodified files from Internet Archive
│   └── drupal6-*.html        # Original downloaded files
├── assets/
│   ├── css/                  # Local CSS stylesheets
│   ├── js/                   # Local JavaScript files
│   └── images/               # Local images
├── scripts/
│   └── python/               # Python utilities for processing
│       ├── registry.py       # Database utilities
│       ├── download_resources.py  # Resource management
│       ├── fix_crosslinks.py # Link fixing
│       └── discover_links.py # Link discovery
├── url-registry.db           # SQLite database (tracks all pages)
├── url-registry.sql          # Database schema
├── pages-to-download.txt     # Input queue (add URLs here)
├── add-new-pages.sh          # Main workflow script
├── init-registry.sh          # Initialize database
├── migrate-schema.sh         # Migrate database schema
└── requirements.txt          # Python dependencies
```

## How It Works

### Adding New Pages

1. **Add URLs** to `pages-to-download.txt` (one per line, any format accepted)
2. **Run** `./add-new-pages.sh`
3. The script will:
   - Download new pages from Internet Archive
   - Download all CSS/JS/images referenced by the pages
   - Fix internal cross-links automatically
   - Update links in existing pages to point to newly downloaded pages
   - Register everything in the SQLite database

### Finding Missing Pages

Use the link discovery utility:
```bash
source venv/bin/activate
python3 scripts/python/discover_links.py --scan-dir offline-archive --output pages-to-download.txt --append
```

This scans all HTML files and finds links to pages not yet in your archive.

## What Was Fixed

### Problem
The original downloaded files had:
- Slow loading (5-10 second delay before display)
- Internet Archive scripts blocking page render
- External CSS/JS resources timing out
- Google Analytics and tracking scripts

### Solution
1. **Downloaded all CSS and JavaScript locally** - No external dependencies
2. **Removed blocking scripts** - Internet Archive playback, NewRelic, Google Analytics
3. **Fixed all cross-links** - Navigation between pages works locally (using SQLite registry)
4. **Preserved formatting** - All original styling and functionality intact

### Result
- **Instant page loads** - No waiting for external resources
- **Full formatting** - CSS and JavaScript work perfectly
- **Working navigation** - All internal links updated for local use using registry-based mapping
- **Original files preserved** - Kept in `originals/` for reference

## Technical Details

### Resources Management

Resources (CSS, JS, images) are:
- Automatically extracted from HTML pages
- Downloaded and stored locally in `assets/` directory
- Tracked in SQLite database with content hashing (prevents duplicates)
- Linked to pages via `page_resources` junction table

### Link Fixing

Cross-links are fixed using the SQLite registry:
- All links are normalized to canonical paths
- Registry maps canonical paths to local filenames
- Both URL-encoded and decoded paths are handled
- Missing pages are reported in summary (count only)

### Database Schema

The SQLite database tracks:
- **pages** - All documentation pages with canonical paths
- **archive_urls** - Which archive.org URLs were used
- **resources** - All downloaded CSS/JS/images
- **page_resources** - Which resources each page uses
- **processing_log** - Audit trail of all operations

## Archive Information

- **Source:** api.drupal.org via Internet Archive (2015-2016 snapshots)
- **Drupal 6 EOL:** February 2016
- **System:** Incremental registry-based download system with automatic resource management

## Scripts Reference

### Main Workflow
- **`add-new-pages.sh`** - Main script to add new pages:
  - Reads URLs from `pages-to-download.txt`
  - Downloads pages from Internet Archive
  - Processes HTML (removes blocking scripts)
  - Downloads resources (CSS/JS/images)
  - Fixes cross-links using registry
  - Updates links in existing pages

### Database Management
- **`init-registry.sh`** - Initialize database and import existing files
- **`migrate-schema.sh`** - Migrate database to new schema (creates backup)

### Python Utilities
- **`scripts/python/download_resources.py`** - Extract and download resources
- **`scripts/python/fix_crosslinks.py`** - Fix internal links using registry
- **`scripts/python/discover_links.py`** - Find missing pages in HTML files
- **`scripts/python/registry.py`** - Shared database utilities

## Notes

- Drupal 6 is no longer supported - this archive is for legacy projects only
- The system uses SQLite to prevent duplicate downloads and maintain consistent naming
- All processing is logged to `processing_log` table for debugging
- Python virtual environment required: `python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt`
