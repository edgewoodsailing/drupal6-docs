#!/usr/bin/env python3
"""
Download and manage resources (CSS, JS, images) from HTML pages.
Extracts resources, downloads them, updates HTML paths, and tracks in database.
"""

import sys
import os
import re
import hashlib
import argparse
import time
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from urllib.parse import urljoin, urlparse

# Check for required dependencies
try:
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: beautifulsoup4 is required. Install with: pip install beautifulsoup4", file=sys.stderr)
    sys.exit(1)

try:
    import requests
except ImportError:
    print("Error: requests is required. Install with: pip install requests", file=sys.stderr)
    sys.exit(1)

# Import registry module from same directory
# Handle both running from project root and from scripts/python directory
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

from registry import (
    get_db_connection, get_resource_by_url, get_resource_by_hash,
    register_resource, link_page_resource, get_page_by_filename,
    update_page_status, log_processing, normalize_to_archive_url
)


def check_dependencies():
    """Check if all required dependencies are available."""
    try:
        import bs4
        import requests
        return True
    except ImportError:
        return False


def extract_resources(html_file: str) -> List[Dict[str, str]]:
    """
    Parse HTML and find all resource references.
    Returns list of resource dicts: {url, type, context, tag}
    """
    resources = []
    
    with open(html_file, 'r', encoding='utf-8', errors='ignore') as f:
        soup = BeautifulSoup(f.read(), 'html.parser')
    
    # Find CSS links
    for link in soup.find_all('link', rel='stylesheet'):
        href = link.get('href')
        if href and not href.startswith('assets/') and not href.startswith('../assets/'):
            # Skip local paths that are already relative
            resources.append({
                'url': href,
                'type': 'css',
                'context': 'head',
                'tag': str(link)
            })
    
    # Find JavaScript scripts
    for script in soup.find_all('script', src=True):
        src = script.get('src')
        if src and not src.startswith('assets/') and not src.startswith('../assets/'):
            # Skip local paths that are already relative
            resources.append({
                'url': src,
                'type': 'js',
                'context': 'body' if script.parent and script.parent.name == 'body' else 'head',
                'tag': str(script)
            })
    
    # Find images
    for img in soup.find_all('img', src=True):
        src = img.get('src')
        if src and not src.startswith('assets/') and not src.startswith('../assets/'):
            # Skip local paths that are already relative
            resources.append({
                'url': src,
                'type': 'image',
                'context': 'body',
                'tag': str(img)
            })
    
    return resources


def normalize_resource_url(url: str, base_url: Optional[str] = None) -> str:
    """
    Convert archive.org resource URLs to downloadable format.
    
    Handles formats like:
    - /web/TIMESTAMPim_/https://... (images)
    - /web/TIMESTAMPcs_/https://... (CSS)
    - /web/TIMESTAMPjs_/https://... (JavaScript)
    - https://web.archive.org/web/TIMESTAMPim_/https://...
    """
    # Remove leading slash if present
    url = url.lstrip('/')
    
    # If already a full URL, return as-is
    if url.startswith('http://') or url.startswith('https://'):
        return url
    
    # Handle archive.org formats
    # Pattern: /web/TIMESTAMP[im_|cs_|js_]/https://...
    match = re.match(r'^web/(\d+)([im_|cs_|js_]+)/(https?://.+)$', url)
    if match:
        timestamp = match.group(1)
        suffix = match.group(2)
        original_url = match.group(3)
        return f"https://web.archive.org/web/{timestamp}{suffix}/{original_url}"
    
    # Try to construct from base URL if provided
    if base_url:
        return urljoin(base_url, url)
    
    # If it looks like an archive.org path, add the domain
    if url.startswith('web/'):
        return f"https://web.archive.org/{url}"
    
    return url


def compute_file_hash(file_path: str) -> str:
    """Compute SHA256 hash of file content."""
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256.update(chunk)
    return sha256.hexdigest()


def download_resource(url: str, local_path: str, db, max_retries: int = 3) -> Tuple[bool, Optional[str]]:
    """
    Download resource if not already exists.
    Returns (success, content_hash)
    """
    # Check if file already exists
    if os.path.exists(local_path):
        content_hash = compute_file_hash(local_path)
        return True, content_hash
    
    # Create directory if needed
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    
    # Download with retries
    for attempt in range(max_retries):
        try:
            response = requests.get(url, timeout=30, allow_redirects=True)
            response.raise_for_status()
            
            # Save file
            with open(local_path, 'wb') as f:
                f.write(response.content)
            
            # Compute hash
            content_hash = compute_file_hash(local_path)
            
            # Be nice to archive.org
            if attempt < max_retries - 1:
                time.sleep(0.5)
            
            return True, content_hash
            
        except Exception as e:
            if attempt == max_retries - 1:
                return False, None
            time.sleep(1 * (attempt + 1))  # Exponential backoff
    
    return False, None


def update_html_resources(html_file: str, resource_mappings: Dict[str, str], db, page_id: int) -> None:
    """
    Replace resource URLs in HTML with local paths.
    resource_mappings: {original_url: local_path}
    """
    with open(html_file, 'r', encoding='utf-8', errors='ignore') as f:
        content = f.read()
    
    soup = BeautifulSoup(content, 'html.parser')
    modified = False
    
    # Update CSS links
    for link in soup.find_all('link', rel='stylesheet'):
        href = link.get('href')
        if href and href in resource_mappings:
            # Make path relative to HTML file location
            html_dir = os.path.dirname(os.path.abspath(html_file))
            local_path = os.path.abspath(resource_mappings[href])
            relative_path = os.path.relpath(local_path, html_dir)
            link['href'] = relative_path.replace('\\', '/')  # Normalize for web
            modified = True
    
    # Update JavaScript scripts
    for script in soup.find_all('script', src=True):
        src = script.get('src')
        if src and src in resource_mappings:
            html_dir = os.path.dirname(os.path.abspath(html_file))
            local_path = os.path.abspath(resource_mappings[src])
            relative_path = os.path.relpath(local_path, html_dir)
            script['src'] = relative_path.replace('\\', '/')
            modified = True
    
    # Update images
    for img in soup.find_all('img', src=True):
        src = img.get('src')
        if src and src in resource_mappings:
            html_dir = os.path.dirname(os.path.abspath(html_file))
            local_path = os.path.abspath(resource_mappings[src])
            relative_path = os.path.relpath(local_path, html_dir)
            img['src'] = relative_path.replace('\\', '/')
            modified = True
    
    if modified:
        with open(html_file, 'w', encoding='utf-8') as f:
            f.write(str(soup))


def process_page_resources(html_file: str, db_path: str, assets_dir: str, 
                          dry_run: bool = False, update_status: bool = False) -> bool:
    """Main workflow: extract, download, and update resources for a page."""
    db = get_db_connection(db_path)
    
    # Get page info from database
    filename = os.path.basename(html_file)
    page = get_page_by_filename(db, filename)
    
    if not page:
        print(f"Warning: Page {filename} not found in database. Skipping resource processing.", file=sys.stderr)
        return False
    
    page_id = page['id']
    
    # Extract resources
    resources = extract_resources(html_file)
    
    if not resources:
        print(f"No resources found in {filename}")
        return True
    
    print(f"Found {len(resources)} resource(s) in {filename}")
    
    resource_mappings = {}  # original_url -> local_path
    downloaded_count = 0
    skipped_count = 0
    error_count = 0
    
    for resource in resources:
        original_url = resource['url']
        resource_type = resource['type']
        
        # Normalize URL to downloadable format
        normalized_url = normalize_resource_url(original_url)
        
        if dry_run:
            print(f"  Would download: {normalized_url} ({resource_type})")
            continue
        
        # Check if resource already in database
        existing = get_resource_by_url(db, normalized_url)
        
        if existing:
            # Resource already downloaded, use existing path
            local_path = existing['local_path']
            resource_id = existing['id']
            skipped_count += 1
            print(f"  ⊘ Already exists: {os.path.basename(local_path)}")
        else:
            # Check for duplicate content by hash (if we have it)
            # For now, download and check hash after
            
            # Determine local path
            url_path = urlparse(normalized_url).path
            ext = os.path.splitext(url_path)[1] or ('.css' if resource_type == 'css' else '.js' if resource_type == 'js' else '.png')
            
            # Create hash-based filename for deduplication
            url_hash = hashlib.md5(normalized_url.encode()).hexdigest()[:8]
            local_filename = f"{resource_type}_{url_hash}{ext}"
            
            if resource_type == 'css':
                local_path = os.path.join(assets_dir, 'css', local_filename)
            elif resource_type == 'js':
                local_path = os.path.join(assets_dir, 'js', local_filename)
            elif resource_type == 'image':
                local_path = os.path.join(assets_dir, 'images', local_filename)
            else:
                local_path = os.path.join(assets_dir, 'other', local_filename)
            
            # Download resource
            success, content_hash = download_resource(normalized_url, local_path, db)
            
            if success:
                # Check for duplicate content
                if content_hash:
                    duplicate = get_resource_by_hash(db, content_hash)
                    if duplicate and duplicate['original_url'] != normalized_url:
                        # Use existing file, delete duplicate
                        local_path = duplicate['local_path']
                        os.remove(local_path)  # Remove the duplicate we just downloaded
                        resource_id = duplicate['id']
                        print(f"  ⊘ Duplicate content, using: {os.path.basename(local_path)}")
                    else:
                        # Register new resource
                        file_size = os.path.getsize(local_path)
                        resource_id = register_resource(
                            db, normalized_url, local_path, resource_type,
                            file_size, content_hash
                        )
                        downloaded_count += 1
                        print(f"  ✓ Downloaded: {os.path.basename(local_path)}")
                else:
                    # No hash computed, register anyway
                    file_size = os.path.getsize(local_path) if os.path.exists(local_path) else None
                    resource_id = register_resource(
                        db, normalized_url, local_path, resource_type,
                        file_size, None
                    )
                    downloaded_count += 1
                    print(f"  ✓ Downloaded: {os.path.basename(local_path)}")
                
                log_processing(db, 'download', 'success', 
                             f"Downloaded {resource_type} resource", 
                             page_id=page_id, resource_id=resource_id)
            else:
                error_count += 1
                print(f"  ✗ Failed to download: {normalized_url}")
                log_processing(db, 'download', 'error',
                             f"Failed to download {resource_type} resource: {normalized_url}",
                             page_id=page_id)
                continue
        
        # Link page to resource
        link_page_resource(db, page_id, resource_id, resource_type, resource['context'])
        resource_mappings[original_url] = local_path
    
    # Update HTML with local paths
    if not dry_run and resource_mappings:
        update_html_resources(html_file, resource_mappings, db, page_id)
        print(f"  ✓ Updated HTML with local resource paths")
    
    # Update page status
    if update_status and not dry_run:
        update_page_status(db, page_id, 'resources_fetched')
        print(f"  ✓ Updated page status to 'resources_fetched'")
    
    print(f"Summary: {downloaded_count} downloaded, {skipped_count} skipped, {error_count} errors")
    
    db.close()
    return error_count == 0


def main():
    parser = argparse.ArgumentParser(
        description='Download and manage resources (CSS, JS, images) from HTML pages'
    )
    parser.add_argument('html_file', help='HTML file to process')
    parser.add_argument('--db', default='url-registry.db', help='Database path (default: url-registry.db)')
    parser.add_argument('--assets-dir', default='assets', help='Assets directory (default: assets)')
    parser.add_argument('--dry-run', action='store_true', help="Don't download, just report")
    parser.add_argument('--update-status', action='store_true', 
                       help="Update page processing_status to 'resources_fetched'")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.html_file):
        print(f"Error: File not found: {args.html_file}", file=sys.stderr)
        sys.exit(1)
    
    if not os.path.exists(args.db):
        print(f"Error: Database not found: {args.db}", file=sys.stderr)
        sys.exit(1)
    
    success = process_page_resources(
        args.html_file, args.db, args.assets_dir,
        dry_run=args.dry_run, update_status=args.update_status
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
