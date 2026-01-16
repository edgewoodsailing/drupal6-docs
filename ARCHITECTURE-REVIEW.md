# Architecture Review: Drupal 6 Documentation Archive

## Executive Summary

Your current implementation using **bash scripts + SQLite + curl** is a solid foundation, but it has some gaps that prevent it from fully meeting your goals. The approach is **worth continuing**, but needs enhancements to handle:

1. **Automatic resource discovery and downloading** (CSS, JS, images)
2. **Comprehensive cross-link fixing** (currently limited to hardcoded patterns)
3. **Link extraction and queue management** (discover new pages from existing ones)

## Current Architecture Analysis

### ✅ What's Working Well

1. **SQLite Registry System**
   - Excellent choice for tracking canonical paths
   - Prevents duplicate downloads
   - Enables deterministic filename mapping
   - Good schema design with `pages` and `archive_urls` tables

2. **Canonical Path Normalization**
   - Smart URL parsing that handles multiple formats
   - Handles archive.org timestamps correctly
   - Normalizes path variations (`/api/drupal/` vs `/api/`)

3. **HTML Cleaning**
   - Comprehensive removal of blocking scripts
   - Removes Internet Archive wrappers
   - Removes analytics and tracking

4. **Incremental Workflow**
   - Registry prevents re-downloading
   - Simple text file input (`pages-to-download.txt`)
   - Preserves originals for reference

### ⚠️ Current Limitations

1. **Resource Downloading is Not Integrated**
   - CSS/JS downloading exists in separate scripts (`create-complete-offline-archive.sh`)
   - Not automatically triggered when new pages are added
   - Resources are hardcoded to specific filenames (`css_1.css`, `js_1.js`)
   - No automatic discovery of new resources in new pages

2. **Cross-Link Fixing is Limited**
   - Only handles ~9 hardcoded patterns (main navigation pages)
   - Doesn't use the registry to automatically map URLs to filenames
   - Can't fix links to pages that haven't been downloaded yet
   - Manual pattern matching with `sed` is brittle

3. **No Link Discovery**
   - Doesn't extract links from downloaded pages
   - Can't automatically add referenced pages to download queue
   - Manual process to find and add URLs

4. **Resource Path Management**
   - References to `assets/css/consolidated.css` and `assets/js/consolidated.js` but these may not exist
   - No verification that resources are actually downloaded
   - Hardcoded resource paths in HTML processing

## Recommendations

### Option 1: Enhance Current Approach (Recommended)

**Keep bash + SQLite, but add:**
- Python helper script for complex parsing
- Better resource management
- Automatic link extraction

**Pros:**
- Minimal changes to existing code
- Leverages your SQLite investment
- Keeps simple bash workflow
- Easy to understand and maintain

**Cons:**
- Still requires some manual work
- HTML parsing in bash is limited

### Option 2: Migrate to Python-Based System

**Replace bash scripts with Python:**
- Use `requests` for downloads
- Use `BeautifulSoup` for HTML parsing
- Use SQLite (keep your database)
- Better error handling and logging

**Pros:**
- More robust HTML parsing
- Easier to maintain complex logic
- Better resource discovery
- Can handle edge cases better

**Cons:**
- Requires rewriting existing scripts
- More dependencies (Python packages)
- Steeper learning curve if you're not familiar with Python

### Option 3: Hybrid Approach (Best of Both Worlds)

**Keep bash for orchestration, add Python utilities:**
- Bash scripts call Python utilities for complex tasks
- Python handles HTML parsing, link extraction, resource discovery
- Bash handles workflow, file management, registry queries

**Pros:**
- Best of both worlds
- Incremental migration path
- Can keep existing scripts working
- Python utilities are reusable

**Cons:**
- Two languages to maintain
- Slightly more complex architecture

## Detailed Recommendations

### 1. Resource Management System

**Current Problem:** Resources (CSS/JS/images) are downloaded separately and not tracked.

**Solution:** Add resource tracking to SQLite:

```sql
CREATE TABLE resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT UNIQUE NOT NULL,
    local_path TEXT NOT NULL,
    resource_type TEXT NOT NULL,  -- 'css', 'js', 'image'
    downloaded DATETIME DEFAULT CURRENT_TIMESTAMP,
    file_size INTEGER
);
```

**Implementation:**
- When processing HTML, extract all `href` and `src` attributes
- Check if resource is already in database
- Download if missing
- Update HTML to use local paths
- Store mapping in database

### 2. Comprehensive Cross-Link Fixing

**Current Problem:** Only fixes hardcoded patterns.

**Solution:** Use registry-based link fixing:

1. Extract all `href` attributes from HTML
2. Normalize each URL to canonical path
3. Query registry: `SELECT filename FROM pages WHERE canonical_path = ?`
4. If found, replace with local filename
5. If not found, optionally add to `pages-to-download.txt`

**Implementation:**
- Python script: `fix-links.py` that:
  - Parses HTML with BeautifulSoup
  - Queries SQLite for each link
  - Updates HTML with local paths
  - Reports broken/missing links

### 3. Automatic Link Discovery

**Current Problem:** Manual process to find new pages.

**Solution:** Extract links from downloaded pages:

1. After downloading a page, parse it for links
2. Filter for Drupal 6 API links (`/api/drupal/.../6`)
3. Normalize to canonical paths
4. Check registry - if not exists, add to queue
5. Optionally auto-download or just report

**Implementation:**
- Python script: `extract-links.py`
- Can run after each download or as separate step
- Outputs to `pages-to-download.txt` or separate queue file

### 4. Resource Consolidation

**Current Problem:** Resources are downloaded individually, hard to manage.

**Solution:** 
- Download all unique resources once
- Store in organized directory structure
- Update HTML to reference local paths
- Track in database for deduplication

**Better Structure:**
```
assets/
  css/
    consolidated.css  (or individual files with hash names)
  js/
    consolidated.js
  images/
    [hash-based filenames]
```

## Recommended Implementation Plan

### Phase 1: Enhance Resource Management (High Priority)

1. Add `resources` table to SQLite
2. Create Python script `download-resources.py`:
   - Extracts resources from HTML
   - Downloads and stores locally
   - Updates HTML with local paths
   - Tracks in database

3. Integrate into `add-new-pages.sh`:
   - After downloading HTML, run resource downloader
   - Process resources before fixing links

### Phase 2: Improve Cross-Link Fixing (High Priority)

1. Create Python script `fix-crosslinks.py`:
   - Uses BeautifulSoup to parse HTML
   - Queries registry for each link
   - Updates links to local filenames
   - Reports missing pages

2. Replace hardcoded `sed` patterns in `add-new-pages.sh`
3. Run after resource downloading

### Phase 3: Add Link Discovery (Medium Priority)

1. Create Python script `discover-links.py`:
   - Scans all HTML files for links
   - Extracts Drupal 6 API links
   - Checks registry
   - Outputs missing pages to queue

2. Add optional flag to `add-new-pages.sh` to auto-discover

### Phase 4: Polish and Optimization (Low Priority)

1. Add progress bars
2. Better error handling
3. Resume capability for failed downloads
4. Validation and testing utilities

## Code Structure Recommendation

```
drupal6-docs/
├── scripts/
│   ├── bash/
│   │   ├── add-new-pages.sh      # Main workflow
│   │   ├── init-registry.sh      # Database setup
│   │   └── fix-crosslinks.sh     # Wrapper (calls Python)
│   └── python/
│       ├── download_resources.py # Resource management
│       ├── fix_crosslinks.py     # Link fixing
│       ├── discover_links.py     # Link extraction
│       └── registry.py           # SQLite utilities
├── url-registry.db               # SQLite database
├── pages-to-download.txt         # Input queue
└── ...
```

## Specific Technical Improvements

### 1. Resource Download Script

```python
# download_resources.py
import sqlite3
from bs4 import BeautifulSoup
import requests
import hashlib
import os

def extract_resources(html_file, db):
    """Extract all CSS, JS, and image resources from HTML"""
    # Parse HTML
    # Find all <link>, <script>, <img> tags
    # Return list of resource URLs
    
def download_resource(url, db):
    """Download resource if not already in database"""
    # Check database
    # Download if missing
    # Store with hash-based filename
    # Update database
    # Return local path
```

### 2. Cross-Link Fixing Script

```python
# fix_crosslinks.py
import sqlite3
from bs4 import BeautifulSoup

def fix_links(html_file, db):
    """Fix all internal links using registry"""
    # Parse HTML
    # For each <a href>:
    #   - Normalize URL to canonical path
    #   - Query registry for filename
    #   - Replace href with local filename
    #   - If not found, mark for download
```

### 3. Link Discovery Script

```python
# discover_links.py
import sqlite3
from bs4 import BeautifulSoup
import re

def discover_links(html_file, db):
    """Extract Drupal 6 API links from HTML"""
    # Parse HTML
    # Find all links matching /api/drupal/.../6
    # Normalize to canonical paths
    # Check registry
    # Return list of missing pages
```

## Migration Path

1. **Week 1:** Add Python utilities, keep bash scripts
2. **Week 2:** Integrate resource downloading into workflow
3. **Week 3:** Replace hardcoded link fixing with registry-based
4. **Week 4:** Add link discovery as optional feature
5. **Week 5:** Testing and refinement

## Conclusion

**Recommendation: Continue with current approach, but enhance it.**

Your SQLite registry system is excellent and should be kept. The main improvements needed are:

1. **Better HTML parsing** (Python + BeautifulSoup)
2. **Integrated resource management** (track in database)
3. **Registry-based link fixing** (use database instead of hardcoded patterns)
4. **Link discovery** (extract from pages automatically)

The hybrid approach (bash + Python utilities) gives you the best of both worlds:
- Keep your simple bash workflow
- Add powerful Python tools for complex tasks
- Incremental migration path
- Easy to understand and maintain

Would you like me to implement any of these improvements?
