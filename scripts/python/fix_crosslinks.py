#!/usr/bin/env python3
"""
Fix internal links in HTML using the registry to map URLs to local filenames.
"""

import sys
import os
import re
import argparse
from typing import List, Optional, Set
from urllib.parse import urlparse

# Check for required dependencies
try:
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: beautifulsoup4 is required. Install with: pip install beautifulsoup4", file=sys.stderr)
    sys.exit(1)

# Import registry module from same directory
# Handle both running from project root and from scripts/python directory
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

from registry import (
    get_db_connection, get_page_by_canonical_path, normalize_to_canonical_path,
    update_page_status, log_processing, get_page_by_filename
)


def extract_links(soup: BeautifulSoup) -> List[dict]:
    """Find all <a href=""> tags in HTML soup."""
    links = []
    
    for link in soup.find_all('a', href=True):
        href = link.get('href')
        if href:
            links.append({
                'href': href,
                'tag': link,
                'text': link.get_text(strip=True)
            })
    
    return links


def is_drupal6_link(url: str) -> bool:
    """Check if URL is a Drupal 6 API link."""
    # Check for /api/drupal/.../6 pattern
    if re.search(r'/api/drupal/.+/6', url):
        return True
    
    # Check canonical path normalization result
    canonical = normalize_to_canonical_path(url)
    if canonical.endswith('/6') or '/6' in canonical:
        return True
    
    return False


def is_local_link(href: str) -> bool:
    """Check if link is already local (drupal6-*.html)."""
    return bool(re.match(r'^drupal6-.*\.html', href))


def fix_link(href: str, db) -> Optional[str]:
    """
    Query registry for link, return local filename if found.
    Returns None if not found in registry.
    """
    # Skip if already local
    if is_local_link(href):
        return None
    
    # Skip if not a Drupal 6 link
    if not is_drupal6_link(href):
        return None
    
    # Normalize to canonical path
    canonical_path = normalize_to_canonical_path(href)
    
    # Query registry
    page = get_page_by_canonical_path(db, canonical_path)
    
    if page:
        return page['filename']
    
    return None


def fix_crosslinks(html_file: str, db_path: str, missing_file: Optional[str] = None,
                   dry_run: bool = False, update_status: bool = False) -> List[str]:
    """
    Fix all internal links in HTML file.
    Returns list of missing page URLs.
    """
    db = get_db_connection(db_path)
    
    # Get page info
    filename = os.path.basename(html_file)
    page = get_page_by_filename(db, filename)
    
    if not page:
        print(f"Warning: Page {filename} not found in database.", file=sys.stderr)
        db.close()
        return []
    
    page_id = page['id']
    
    # Read HTML
    with open(html_file, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    soup = BeautifulSoup(content, 'html.parser')
    
    links = extract_links(soup)
    fixed_count = 0
    skipped_count = 0
    missing_links: Set[str] = set()
    
    for link_info in links:
        href = link_info['href']
        tag = link_info['tag']
        
        # Skip if already local
        if is_local_link(href):
            skipped_count += 1
            continue
        
        # Skip if not Drupal 6 link
        if not is_drupal6_link(href):
            skipped_count += 1
            continue
        
        # Try to fix link
        local_filename = fix_link(href, db)
        
        if local_filename:
            if not dry_run:
                tag['href'] = local_filename
                fixed_count += 1
                print(f"  ✓ Fixed: {href[:60]}... -> {local_filename}")
            else:
                print(f"  Would fix: {href[:60]}... -> {local_filename}")
        else:
            # Link not found in registry
            missing_links.add(href)
            # Don't print individual missing links - too verbose
    
    # Write updated HTML
    if not dry_run and fixed_count > 0:
        with open(html_file, 'w', encoding='utf-8') as f:
            f.write(str(soup))
        print(f"  ✓ Updated HTML file")
    
    # Write missing links to file
    missing_list = sorted(missing_links)
    if missing_file and missing_list:
        mode = 'a' if os.path.exists(missing_file) else 'w'
        with open(missing_file, mode, encoding='utf-8') as f:
            for link in missing_list:
                f.write(f"{link}\n")
        print(f"  ✓ Wrote {len(missing_list)} missing link(s) to {missing_file}")
    
    # Update page status
    if update_status and not dry_run and fixed_count > 0:
        update_page_status(db, page_id, 'links_fixed')
        print(f"  ✓ Updated page status to 'links_fixed'")
    
    # Log processing
    if not dry_run:
        log_processing(db, 'fix_links', 'success',
                      f"Fixed {fixed_count} links, {skipped_count} skipped, {len(missing_list)} missing",
                      page_id=page_id)
    
    print(f"Summary: {fixed_count} fixed, {skipped_count} skipped, {len(missing_list)} missing")
    
    db.close()
    return list(missing_list)


def main():
    parser = argparse.ArgumentParser(
        description='Fix internal links in HTML using the registry'
    )
    parser.add_argument('html_file', help='HTML file to process')
    parser.add_argument('--db', default='url-registry.db', help='Database path (default: url-registry.db)')
    parser.add_argument('--missing-file', help='Write missing page URLs to file')
    parser.add_argument('--dry-run', action='store_true', help="Don't modify HTML, just report")
    parser.add_argument('--update-status', action='store_true',
                       help="Update page processing_status to 'links_fixed'")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.html_file):
        print(f"Error: File not found: {args.html_file}", file=sys.stderr)
        sys.exit(1)
    
    if not os.path.exists(args.db):
        print(f"Error: Database not found: {args.db}", file=sys.stderr)
        sys.exit(1)
    
    missing = fix_crosslinks(
        args.html_file, args.db,
        missing_file=args.missing_file,
        dry_run=args.dry_run,
        update_status=args.update_status
    )
    
    sys.exit(0)

if __name__ == '__main__':
    main()
