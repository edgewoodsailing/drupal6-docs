-- Drupal 6 Documentation URL Registry
-- Tracks canonical paths to prevent duplicates and enable smart cross-linking

CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_path TEXT UNIQUE NOT NULL,
    filename TEXT NOT NULL,
    first_downloaded DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
    file_size INTEGER,
    title TEXT,
    processing_status TEXT DEFAULT 'downloaded' 
        CHECK(processing_status IN ('downloaded', 'resources_fetched', 'links_fixed', 'complete', 'error')),
    resources_fetched DATETIME,
    links_fixed DATETIME,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_canonical_path ON pages(canonical_path);
CREATE INDEX IF NOT EXISTS idx_filename ON pages(filename);
CREATE INDEX IF NOT EXISTS idx_processing_status ON pages(processing_status);

CREATE TABLE IF NOT EXISTS archive_urls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    page_id INTEGER NOT NULL,
    archive_url TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    downloaded DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (page_id) REFERENCES pages(id),
    UNIQUE(page_id, timestamp)
);

CREATE INDEX IF NOT EXISTS idx_page_id ON archive_urls(page_id);
CREATE INDEX IF NOT EXISTS idx_timestamp ON archive_urls(timestamp);

-- Resources table: Track all downloaded resources (CSS, JS, images)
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

-- Page-resources junction table: Track which pages use which resources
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

-- Processing log table: Track processing history for debugging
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
