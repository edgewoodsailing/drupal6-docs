#!/usr/bin/env python3
"""
Shared SQLite database utilities for Drupal 6 documentation archive.
Provides centralized database access and URL normalization functions.
"""

import sqlite3
import re
import os
from datetime import datetime
from typing import Optional, Dict, Tuple, Any
from urllib.parse import unquote


def get_db_connection(db_path: str) -> sqlite3.Connection:
    """Get SQLite connection with foreign keys enabled."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def normalize_to_canonical_path(url: str) -> str:
    """
    Convert any URL format to canonical Drupal API path.
    
    Examples:
        https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/globals/6
        -> api/drupal/globals/6
        
        /web/20150924130824/https://api.drupal.org/api/drupal/includes!common.inc/6
        -> api/drupal/includes!common.inc/6
    """
    # Remove file:// prefix
    url = url.replace("file://", "")
    
    # Remove local path prefixes (workspace-agnostic)
    url = re.sub(r'^.*?/(offline-archive|originals|docs)/', '', url)
    
    # Extract path after api.drupal.org/
    match = re.search(r'api\.drupal\.org/(.+)$', url)
    if match:
        path = match.group(1)
    else:
        # Try /web/TIMESTAMP/https://api.drupal.org/... format
        match = re.search(r'/web/\d+/(?:https?://)?api\.drupal\.org/(.+)$', url)
        if match:
            path = match.group(1)
        else:
            # If no match, return as-is (might already be a path)
            return url
    
    # Normalize: ensure api/drupal/ prefix
    if not path.startswith('api/drupal/'):
        if path.startswith('api/'):
            path = 'api/drupal/' + path[4:]
        else:
            path = 'api/drupal/' + path
    
    # URL-decode the path to normalize %21 to !, etc.
    # But keep it as-is if it's already in the database with encoded form
    # We'll try both encoded and decoded versions when querying
    return unquote(path)


def canonical_to_filename(canonical_path: str) -> str:
    """
    Convert canonical path to deterministic filename.
    
    Example:
        api/drupal/globals/6 -> drupal6-api_drupal_globals_6.html
    """
    # Replace /, !, %21, % with underscore
    filename = canonical_path.replace('/', '_').replace('!', '_').replace('%21', '_').replace('%', '_')
    
    # Remove any .html that might be in the path
    if filename.endswith('.html'):
        filename = filename[:-5]
    
    # Add prefix and suffix
    return f"drupal6-{filename}.html"


def get_page_by_canonical_path(db: sqlite3.Connection, canonical_path: str) -> Optional[Dict[str, Any]]:
    """Query pages table by canonical path. Tries both encoded and decoded versions."""
    # Try exact match first
    cursor = db.execute(
        "SELECT id, canonical_path, filename, processing_status, file_size, title FROM pages WHERE canonical_path = ?",
        (canonical_path,)
    )
    row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'canonical_path': row[1],
            'filename': row[2],
            'processing_status': row[3],
            'file_size': row[4],
            'title': row[5]
        }
    
    # Try URL-encoded version (if canonical_path is decoded)
    from urllib.parse import quote
    encoded_path = quote(canonical_path, safe='/!')
    # Replace ! with %21 for the encoded version
    encoded_path = encoded_path.replace('!', '%21')
    cursor = db.execute(
        "SELECT id, canonical_path, filename, processing_status, file_size, title FROM pages WHERE canonical_path = ?",
        (encoded_path,)
    )
    row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'canonical_path': row[1],
            'filename': row[2],
            'processing_status': row[3],
            'file_size': row[4],
            'title': row[5]
        }
    
    # Try decoded version (if canonical_path is encoded)
    decoded_path = unquote(canonical_path)
    if decoded_path != canonical_path:
        cursor = db.execute(
            "SELECT id, canonical_path, filename, processing_status, file_size, title FROM pages WHERE canonical_path = ?",
            (decoded_path,)
        )
        row = cursor.fetchone()
        if row:
            return {
                'id': row[0],
                'canonical_path': row[1],
                'filename': row[2],
                'processing_status': row[3],
                'file_size': row[4],
                'title': row[5]
            }
    
    return None


def get_page_by_filename(db: sqlite3.Connection, filename: str) -> Optional[Dict[str, Any]]:
    """Query pages table by filename."""
    cursor = db.execute(
        "SELECT id, canonical_path, filename, processing_status, file_size, title FROM pages WHERE filename = ?",
        (filename,)
    )
    row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'canonical_path': row[1],
            'filename': row[2],
            'processing_status': row[3],
            'file_size': row[4],
            'title': row[5]
        }
    return None


def register_page(db: sqlite3.Connection, canonical_path: str, filename: str, 
                  file_size: Optional[int] = None, title: Optional[str] = None,
                  processing_status: str = 'downloaded') -> int:
    """Insert new page into database. Returns page ID."""
    cursor = db.execute(
        """INSERT OR IGNORE INTO pages 
           (canonical_path, filename, file_size, title, processing_status)
           VALUES (?, ?, ?, ?, ?)""",
        (canonical_path, filename, file_size, title, processing_status)
    )
    db.commit()
    
    # Get the ID
    page = get_page_by_canonical_path(db, canonical_path)
    return page['id'] if page else cursor.lastrowid


def update_page_status(db: sqlite3.Connection, page_id: int, status: str, 
                      timestamp: Optional[datetime] = None) -> None:
    """Update page processing status."""
    if timestamp is None:
        timestamp = datetime.now()
    
    # Update status and appropriate timestamp field
    if status == 'resources_fetched':
        db.execute(
            "UPDATE pages SET processing_status = ?, resources_fetched = ? WHERE id = ?",
            (status, timestamp, page_id)
        )
    elif status == 'links_fixed':
        db.execute(
            "UPDATE pages SET processing_status = ?, links_fixed = ? WHERE id = ?",
            (status, timestamp, page_id)
        )
    elif status == 'complete':
        db.execute(
            "UPDATE pages SET processing_status = ? WHERE id = ?",
            (status, page_id)
        )
    else:
        db.execute(
            "UPDATE pages SET processing_status = ? WHERE id = ?",
            (status, page_id)
        )
    
    db.commit()


def register_resource(db: sqlite3.Connection, original_url: str, local_path: str,
                     resource_type: str, file_size: Optional[int] = None,
                     content_hash: Optional[str] = None) -> int:
    """Insert resource into database. Returns resource ID."""
    cursor = db.execute(
        """INSERT OR IGNORE INTO resources 
           (original_url, local_path, resource_type, file_size, content_hash)
           VALUES (?, ?, ?, ?, ?)""",
        (original_url, local_path, resource_type, file_size, content_hash)
    )
    db.commit()
    
    # Get the ID
    cursor = db.execute("SELECT id FROM resources WHERE original_url = ?", (original_url,))
    row = cursor.fetchone()
    return row[0] if row else cursor.lastrowid


def get_resource_by_url(db: sqlite3.Connection, url: str) -> Optional[Dict[str, Any]]:
    """Query resources table by original URL."""
    cursor = db.execute(
        "SELECT id, original_url, local_path, resource_type, file_size, content_hash FROM resources WHERE original_url = ?",
        (url,)
    )
    row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'original_url': row[1],
            'local_path': row[2],
            'resource_type': row[3],
            'file_size': row[4],
            'content_hash': row[5]
        }
    return None


def get_resource_by_hash(db: sqlite3.Connection, content_hash: str) -> Optional[Dict[str, Any]]:
    """Find resource by content hash (for deduplication)."""
    cursor = db.execute(
        "SELECT id, original_url, local_path, resource_type, file_size, content_hash FROM resources WHERE content_hash = ?",
        (content_hash,)
    )
    row = cursor.fetchone()
    if row:
        return {
            'id': row[0],
            'original_url': row[1],
            'local_path': row[2],
            'resource_type': row[3],
            'file_size': row[4],
            'content_hash': row[5]
        }
    return None


def link_page_resource(db: sqlite3.Connection, page_id: int, resource_id: int,
                       reference_type: str, context: Optional[str] = None) -> None:
    """Create page-resource relationship."""
    db.execute(
        """INSERT OR IGNORE INTO page_resources 
           (page_id, resource_id, reference_type, reference_context)
           VALUES (?, ?, ?, ?)""",
        (page_id, resource_id, reference_type, context)
    )
    db.commit()
    
    # Update resource last_used timestamp
    db.execute(
        "UPDATE resources SET last_used = ? WHERE id = ?",
        (datetime.now(), resource_id)
    )
    db.commit()


def log_processing(db: sqlite3.Connection, action: str, status: str, message: str,
                   page_id: Optional[int] = None, resource_id: Optional[int] = None) -> None:
    """Add entry to processing_log table."""
    db.execute(
        """INSERT INTO processing_log (page_id, resource_id, action, status, message)
           VALUES (?, ?, ?, ?, ?)""",
        (page_id, resource_id, action, status, message)
    )
    db.commit()


def normalize_to_archive_url(url: str, default_timestamp: str = "2015") -> str:
    """
    Normalize any URL to archive.org format.
    
    Examples:
        /web/20150924130824/https://api.drupal.org/api/drupal/globals/6
        -> https://web.archive.org/web/20150924130824/https://api.drupal.org/api/drupal/globals/6
        
        api/drupal/globals/6
        -> https://web.archive.org/web/2015/https://api.drupal.org/api/drupal/globals/6
    """
    # Remove file:// and local paths
    url = url.replace("file://", "")
    url = re.sub(r'^.*?/(offline-archive|originals|docs)/', '', url)
    
    # Already proper archive URL
    if re.match(r'^https?://web\.archive\.org/web/\d+/', url):
        return url
    
    # /web/TIMESTAMP/URL format
    match = re.match(r'^/web/(\d+)/(.+)$', url)
    if match:
        return f"https://web.archive.org/web/{match.group(1)}/{match.group(2)}"
    
    # Clean URL or partial path - convert to canonical and add archive wrapper
    canonical = normalize_to_canonical_path(url)
    return f"https://web.archive.org/web/{default_timestamp}/https://api.drupal.org/{canonical}"
