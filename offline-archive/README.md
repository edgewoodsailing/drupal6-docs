# Drupal 6 API Documentation - 100% Offline Archive

**✓ Complete offline archive with zero external dependencies**

## Quick Start

Open `index.html` in your browser. All pages work completely offline.

## What's Included

- **9 HTML documentation pages** - Main API, Topics, Classes, Functions, Files, Constants, Globals, Forms API Quickstart & Reference
- **20 CSS files** (1 MB total) - All styling consolidated
- **27 JavaScript files** (653 KB total) - All functionality consolidated
- **Favicon** - Local copy

## Verification

**Zero external requests:**
```bash
grep -c "web.archive.org" *.html
# Returns: 0 (for all files)
```

All resources load from:
- `assets/css/consolidated.css` (1 MB)
- `assets/js/consolidated.js` (653 KB)
- `assets/images/favicon.ico`

## What Was Removed

1. **Internet Archive infrastructure:**
   - Wayback Machine playback scripts
   - Archive.org banner/toolbar
   - All archive.org URLs

2. **Tracking & monitoring:**
   - Google Analytics
   - NewRelic monitoring
   - External beacons

3. **External navigation:**
   - Links to drupal.org → Changed to `#`
   - Links to php.net → Changed to `#`
   - Links to other external sites → Changed to `#`

4. **Blocking resources:**
   - External CSS files → Downloaded locally
   - External JS files → Downloaded locally
   - External fonts/icons → Removed
   - Favicon/opensearch → Local or removed

## Testing Offline

To verify it works completely offline:

1. **Disconnect from internet**
2. Open `index.html` in browser
3. Navigate through all pages
4. Check browser Network tab - should show 0 external requests

Or use Chrome DevTools:
- Open DevTools (F12)
- Go to Network tab
- Clear and reload page
- All requests should be to `assets/` folder only

## Technical Details

### Consolidated Resources

The script combined all CSS and JS files from multiple archive.org snapshots:
- CSS files from snapshots: 20150906, 20150920, 20150924, 20180330
- JS files from same snapshots
- Each snapshot had slightly different resource hashes

### Cross-Links

All internal navigation works:
- Sidebar "API Navigation" links → Local HTML files
- Breadcrumb links → Local HTML files
- In-page cross-references → Local HTML files

External documentation links (to drupal.org, php.net) changed to `#` to prevent external requests.

## File Sizes

```
Total documentation: ~950 KB (9 HTML files)
Consolidated CSS: 1.0 MB
Consolidated JS: 653 KB
Total archive: ~2.6 MB
```

## Browser Compatibility

Works in all modern browsers:
- Chrome/Edge
- Firefox
- Safari

No internet connection required.
No external fonts, CDNs, or resources.

## Created

- Date: 2026-01-15
- Source: Internet Archive snapshots from 2015-2016
- Original site: api.drupal.org
- Drupal 6 EOL: February 2016

## Scripts Used

See parent directory for:
- `complete-offline-with-resume.sh` - Main creation script with timeouts and resume capability
- Downloads all resources with 15-second timeouts
- Continues on failure, consolidates all resources
- Can be re-run to complete any failed downloads
