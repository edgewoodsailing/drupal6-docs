#!/usr/bin/env python3
"""
Scan HTML files to find Drupal 6 API links that aren't in the registry.
"""

import sys
import os
import re
import argparse
import glob
from typing import List, Set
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
    normalize_to_archive_url
)


def extract_drupal_links(html_file: str) -> Set[str]:
    """Find all links matching Drupal API patterns."""
    links = set()
    
    try:
        with open(html_file, 'r', encoding='utf-8', errors='ignore') as f:
            soup = BeautifulSoup(f.read(), 'html.parser')
        
        for link in soup.find_all('a', href=True):
            href = link.get('href')
            if href:
                # Check if it's a Drupal API link
                if re.search(r'api\.drupal\.org', href) or re.search(r'/api/drupal/', href):
                    links.add(href)
    except Exception as e:
        print(f"Warning: Error reading {html_file}: {e}", file=sys.stderr)
    
    return links


def filter_drupal6_links(links: Set[str]) -> Set[str]:
    """Keep only Drupal 6 API links (/api/drupal/.../6)."""
    drupal6_links = set()
    
    for link in links:
        # Check for /6 at the end or in the path
        if re.search(r'/api/drupal/.+/6', link) or link.endswith('/6'):
            canonical = normalize_to_canonical_path(link)
            if canonical.endswith('/6') or '/6' in canonical:
                drupal6_links.add(link)
    
    return drupal6_links


def check_registry(links: Set[str], db) -> Set[str]:
    """Query database, return links not in registry."""
    missing = set()
    
    for link in links:
        canonical = normalize_to_canonical_path(link)
        page = get_page_by_canonical_path(db, canonical)
        
        if not page:
            missing.add(link)
    
    return missing


def discover_links(html_files: List[str], db_path: str, output_file: Optional[str] = None,
                  format_type: str = 'url', filter_drupal6: bool = True,
                  append: bool = False) -> Set[str]:
    """
    Main workflow: scan HTML files and find missing links.
    Returns set of missing link URLs.
    """
    db = get_db_connection(db_path)
    
    all_links: Set[str] = set()
    
    for html_file in html_files:
        if not os.path.exists(html_file):
            print(f"Warning: File not found: {html_file}", file=sys.stderr)
            continue
        
        print(f"Scanning: {html_file}")
        links = extract_drupal_links(html_file)
        
        if filter_drupal6:
            links = filter_drupal6_links(links)
        
        all_links.update(links)
        print(f"  Found {len(links)} Drupal 6 link(s)")
    
    print(f"\nTotal unique links found: {len(all_links)}")
    
    # Check registry
    missing = check_registry(all_links, db)
    print(f"Missing from registry: {len(missing)}")
    
    # Convert to output format
    if format_type == 'canonical':
        output_links = {normalize_to_canonical_path(link) for link in missing}
    else:  # 'url' format
        # Convert to archive.org URLs
        output_links = {normalize_to_archive_url(link) for link in missing}
    
    # Write to file or stdout
    if output_file:
        mode = 'a' if append else 'w'
        with open(output_file, mode, encoding='utf-8') as f:
            for link in sorted(output_links):
                f.write(f"{link}\n")
        print(f"Wrote {len(output_links)} link(s) to {output_file}")
    else:
        # Print to stdout
        for link in sorted(output_links):
            print(link)
    
    db.close()
    return output_links


def main():
    parser = argparse.ArgumentParser(
        description='Discover Drupal 6 API links from HTML files'
    )
    parser.add_argument('html_files', nargs='*', help='HTML files to scan')
    parser.add_argument('--db', default='url-registry.db', help='Database path (default: url-registry.db)')
    parser.add_argument('--output', help='Write missing links to file (default: stdout)')
    parser.add_argument('--append', action='store_true', help='Append to output file instead of overwriting')
    parser.add_argument('--scan-dir', help='Scan all HTML files in directory')
    parser.add_argument('--filter-drupal6', action='store_true', default=True,
                       help='Only output Drupal 6 API links (default: true)')
    parser.add_argument('--no-filter-drupal6', dest='filter_drupal6', action='store_false',
                       help='Include all Drupal API links, not just version 6')
    parser.add_argument('--format', choices=['url', 'canonical'], default='url',
                       help='Output format: url (archive.org URLs) or canonical (paths)')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.db):
        print(f"Error: Database not found: {args.db}", file=sys.stderr)
        sys.exit(1)
    
    # Collect HTML files
    html_files = list(args.html_files)
    
    if args.scan_dir:
        if not os.path.isdir(args.scan_dir):
            print(f"Error: Directory not found: {args.scan_dir}", file=sys.stderr)
            sys.exit(1)
        
        html_files.extend(glob.glob(os.path.join(args.scan_dir, '*.html')))
        html_files.extend(glob.glob(os.path.join(args.scan_dir, '**', '*.html'), recursive=True))
    
    if not html_files:
        print("Error: No HTML files specified. Use --scan-dir or provide file paths.", file=sys.stderr)
        sys.exit(1)
    
    # Remove duplicates
    html_files = list(set(html_files))
    
    discover_links(
        html_files, args.db,
        output_file=args.output,
        format_type=args.format,
        filter_drupal6=args.filter_drupal6,
        append=args.append
    )


if __name__ == '__main__':
    main()
