# Iterative Documentation Download Workflow

This guide explains how to continuously expand your offline Drupal 6 documentation archive.

## The Process

```
1. Browse offline-archive/
2. Find links to missing pages
3. Add URLs to pages-to-download.txt
4. Run ./add-new-pages.sh
5. Repeat!
```

## Step-by-Step

### 1. Browse the Documentation

Open `offline-archive/index.html` (or any HTML file in `offline-archive/`) and explore the documentation. As you browse, you'll find:
- Function references that aren't downloaded yet
- API documentation pages
- Tutorial pages
- Module documentation

### 2. Find URLs to Download

When you find a link to a page you want, you have several options:

**Option A: Copy from the link directly**
Right-click on the link and copy the URL. The system accepts various formats:
- Full archive.org URLs: `https://web.archive.org/web/20150924130824/https://api.drupal.org/api/drupal/includes!common.inc/6`
- Archive path format: `/web/20160322030204/https://api.drupal.org/api/drupal/includes%21menu.inc/group/menu/6`
- Clean URLs: `https://api.drupal.org/api/drupal/includes!common.inc/6`
- File paths: `file:///web/20160322030204/https://api.drupal.org/api/drupal/includes%21module.inc/group/hooks/6`

**Option B: Use the link discovery tool**
Run the discovery script to find all missing pages:
```bash
source venv/bin/activate
python3 scripts/python/discover_links.py --scan-dir offline-archive --output pages-to-download.txt --append
```

This scans all HTML files and finds links to pages not yet in your archive.

**Option C: Construct the URL manually**
Internet Archive format:
```
https://web.archive.org/web/YYYYMMDD/https://api.drupal.org/PATH
```

For Drupal 6 API, use timestamp `20150924130824` or just `2015`:
```
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!common.inc/function/drupal_set_message/6
```

### 3. Add URLs to pages-to-download.txt

Edit `pages-to-download.txt` and add one URL per line:

```bash
# Add this new page I want
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!common.inc/6

# And this one
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!database.inc/6

# Archive path format also works
/web/20160322030204/https://api.drupal.org/api/drupal/includes%21menu.inc/group/menu/6
```

The script accepts various URL formats and will normalize them automatically.

### 4. Run the Script

```bash
./add-new-pages.sh
```

The script will:
1. **Check registry** - Skip pages already downloaded (using SQLite database)
2. **Download new pages** - Fetch from Internet Archive
3. **Save originals** - Copy to `originals/` directory for reference
4. **Process HTML** - Remove Internet Archive scripts and tracking code
5. **Download resources** - Extract and download all CSS/JS/images
6. **Fix cross-links** - Update links using registry mapping
7. **Update existing pages** - Fix links in existing pages to point to newly downloaded pages
8. **Register in database** - Track everything in SQLite for future reference

### 5. Browse Again

Open the new pages in `offline-archive/` and continue exploring!

## Tips

### Finding Common Pages

**Function Documentation:**
```
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!common.inc/function/FUNCTION_NAME/6
```

**File Documentation:**
```
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!FILE_NAME.inc/6
```

**Module Documentation:**
```
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/modules!MODULE_NAME!MODULE_NAME.module/6
```

**Topic Documentation:**
```
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/developer!topics!TOPIC_NAME.html/6
```

### Batch Downloads

You can add many URLs at once to `pages-to-download.txt`:

```bash
# Database functions
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!database.inc/6
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!database.mysql.inc/6
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!database.pgsql.inc/6

# Common functions
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!common.inc/6
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!theme.inc/6
https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!menu.inc/6
```

Then run the script once to get them all.

### URL Formats in Drupal 6 API

Note the `!` character in URLs:
- In Archive URLs: Use `!` (the script handles this)
- Example: `developer!topics!forms_api.html`

The `!` is used instead of `/` in the API documentation paths. The script normalizes URL-encoded versions (`%21`) as well.

### Checking What You Have

List all pages in your archive:
```bash
ls offline-archive/drupal6-*.html
```

Count them:
```bash
ls offline-archive/drupal6-*.html | wc -l
```

Query the database:
```bash
sqlite3 url-registry.db "SELECT COUNT(*) FROM pages;"
sqlite3 url-registry.db "SELECT filename, canonical_path FROM pages ORDER BY filename;"
```

### Understanding the Database

The SQLite database (`url-registry.db`) tracks:
- **pages** - All documentation pages with canonical paths and filenames
- **archive_urls** - Which archive.org URLs were used for each page
- **resources** - All downloaded CSS/JS/images (with content hashing for deduplication)
- **page_resources** - Which resources each page uses
- **processing_log** - Audit trail of all operations

### Resume After Errors

The script has timeout protection and continues on errors. If some downloads fail:
1. The script continues with other pages
2. Failed pages are reported in the output
3. You can add the failed URLs back to `pages-to-download.txt`
4. Run the script again (it will skip pages already downloaded)

### Link Fixing

The script automatically:
1. **Fixes links in new pages** - Updates all internal links to point to local files
2. **Fixes links in existing pages** - Updates links that now point to newly downloaded pages
3. **Uses registry for mapping** - Ensures consistent filename mapping across all pages
4. **Handles URL encoding** - Works with both encoded (`%21`) and decoded (`!`) paths

### Resource Management

Resources (CSS, JS, images) are:
- **Automatically extracted** from HTML during processing
- **Downloaded once** - Content hashing prevents duplicates
- **Stored in `assets/`** - Organized by type (css/, js/, images/)
- **Tracked in database** - Linked to pages via `page_resources` table

## Example Session

```bash
# 1. Browse and find pages you want
# Open offline-archive/drupal6-api_drupal_6.html in your browser
# Find a link to a function or file you need

# 2. Add URLs to pages-to-download.txt
nano pages-to-download.txt

# Add some URLs:
# /web/20160322030204/https://api.drupal.org/api/drupal/includes%21menu.inc/group/menu/6
# https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/includes!database.inc/6

# 3. Run the script
./add-new-pages.sh

# Output:
# === Adding New Pages (Registry-Based) ===
# Found 2 URL(s) to process
# [1/2] Processing...
#   Input: /web/20160322030204/https://api.drupal.org/api/drupal/includes%21menu.inc/group/menu/6
#   Canonical: api/drupal/includes!menu.inc/group/menu/6
#   Filename: drupal6-api_drupal_includes_menu.inc_group_menu_6.html
#   ✓ Downloaded
# ...
# === Processing Downloaded Files ===
# ...
# === Downloading Resources ===
# ...
# === Fixing Cross-Links ===
# ...
# === Re-fixing Links in Existing Pages ===
# ...
# === Complete ===
# Downloaded: 2
# Skipped (duplicates): 0
# Total pages: 19

# 4. Browse the new pages
open offline-archive/drupal6-api_drupal_includes_menu.inc_group_menu_6.html

# 5. Repeat!
```

## Getting Help

If you're not sure what URL format to use:
1. Check existing files in `originals/` to see URL patterns
2. Query the database: `sqlite3 url-registry.db "SELECT archive_url FROM archive_urls LIMIT 5;"`
3. Search the Internet Archive directly: https://web.archive.org

## System Architecture

The workflow uses:
- **Bash scripts** - Main orchestration (`add-new-pages.sh`)
- **Python utilities** - Complex processing (HTML parsing, database operations)
- **SQLite database** - Registry for deduplication and link mapping
- **Content hashing** - Prevents duplicate resource downloads

## Notes

- The system prevents duplicate downloads using the SQLite registry
- All links are automatically fixed using canonical path mapping
- Resources are deduplicated using SHA256 content hashing
- Processing is logged to `processing_log` table for debugging
- Original files are preserved in `originals/` for reference/reprocessing
