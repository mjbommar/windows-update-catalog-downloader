# Windows Update Catalog Downloader

**Automatically harvest Windows drivers from Microsoft's Update Catalog for security research and enterprise deployment.**

## Why This Exists

Microsoft's Windows Update Catalog requires JavaScript and complex interactions to download drivers. This tool uses browser automation (Playwright) to:
- Search for drivers across all vendors and categories
- Extract download URLs from JavaScript-rendered pages
- Download and organize CAB files containing real .sys drivers
- Build a driver repository for analysis or offline deployment

Perfect for:
- **Security Researchers**: Analyze driver vulnerabilities, build detection rules, study driver behavior
- **IT Departments**: Manage diverse hardware from acquisitions, create deployment images
- **Forensic Analysts**: Collect driver samples for malware analysis and incident response

## Quick Start

```bash
# Clone and setup
git clone <repo-url>
cd windows-update-catalog-downloader
uv sync
uv run playwright install chromium

# Run demo - proves it works with real Microsoft drivers
uv run python demo.py

# Use the CLI
PYTHONPATH=src uv run python -m windows_update_catalog_downloader --help
```

## Proven to Work

This tool successfully downloads **real Windows drivers** from Microsoft:

```bash
# Example: Download Intel Bluetooth driver
$ uv run python demo.py
✅ Found 25 drivers
✅ Download URL: https://catalog.s.download.windowsupdate.com/.../driver.cab
✅ Extracted: ibtusb.sys (1.5MB) - Real Windows driver file
```

## Core Features

### 🔍 Smart Search
- Query by vendor (Intel, NVIDIA, AMD, Realtek)
- Search by category (Graphics, Network, Audio, Storage)
- Batch operations for comprehensive harvesting

### 📦 Automated Download
- Concurrent downloads with retry logic
- Automatic CAB extraction to get .sys files
- Organized storage: `vendor/category/driver_hash/`
- Preserve original Microsoft signatures and metadata

### 🔬 Research Ready
- Extract driver binaries for reverse engineering
- Maintain version history for vulnerability tracking
- Export metadata for threat intelligence platforms
- Deduplicated registry for sample management

## Use Cases

### Security Research Example
```python
# Collect network drivers for vulnerability research
import asyncio
from windows_update_catalog_downloader.enterprise.services.playwright_search_service import PlaywrightSearchService
from windows_update_catalog_downloader.enterprise.config.settings import EnterpriseSettings
from windows_update_catalog_downloader.enterprise.constants.defaults import get_default_config

async def collect_network_drivers():
    config = get_default_config("production")
    settings = EnterpriseSettings.model_validate(config)
    
    async with PlaywrightSearchService(settings) as service:
        # Search for network drivers
        drivers = await service._search_catalog_browser("Realtek Network")
        
        # Collect samples for analysis
        for driver in drivers[:5]:
            download_url = await service._get_download_url(driver.update_id)
            if download_url:
                print(f"Sample: {driver.title}")
                print(f"Hash: {driver.driver_hash}")
                print(f"URL: {download_url}")
                # Download for reverse engineering/fuzzing

asyncio.run(collect_network_drivers())
```

### IT Deployment Example
```bash
# Build driver repository for deployment images
PYTHONPATH=src uv run python -m windows_update_catalog_downloader harvest \
    --strategy comprehensive \
    --hardware-type laptops \
    --max-downloads 500
```

## CLI Commands

```bash
# Validate your setup
PYTHONPATH=src uv run python -m windows_update_catalog_downloader validate

# Check current status
PYTHONPATH=src uv run python -m windows_update_catalog_downloader status

# Harvest drivers (dry run first)
PYTHONPATH=src uv run python -m windows_update_catalog_downloader harvest --dry-run

# Full harvest with limits
PYTHONPATH=src uv run python -m windows_update_catalog_downloader harvest \
    --strategy comprehensive \
    --max-downloads 100

# Resume interrupted operation
PYTHONPATH=src uv run python -m windows_update_catalog_downloader resume
```

## Architecture

```
enterprise/
├── services/
│   ├── playwright_search_service.py  # Browser automation (core)
│   ├── download_service.py          # Concurrent downloads
│   └── registry_service.py          # Deduplication
├── models/                           # Driver, Search, Download models
└── cli.py                           # Command interface
```

**Key Design**: Uses Playwright because Microsoft's catalog requires JavaScript. Previous HTTP-only attempts failed.

## Configuration

Create `enterprise_config.json`:

```json
{
  "organization": {
    "name": "Your Company",
    "description": "Driver harvesting",
    "data_directory": "./enterprise_data"
  },
  "search": {
    "max_queries_per_batch": 10,
    "rate_limit_delay": 2.0
  },
  "download": {
    "base_directory": "./drivers",
    "max_concurrent": 3,
    "extract_cab_files": true
  }
}
```

## Requirements

- Python 3.10+
- [uv](https://github.com/astral-sh/uv) package manager
- 7z or expand (for CAB extraction)
- Chromium (installed via Playwright)
- 50GB+ disk space for large harvests

## Testing

```bash
# Run integration tests
uv run pytest tests/test_integration.py

# Test with real Microsoft catalog (slow)
uv run python tests/test_real_integration.py
```

## License

MIT - Use freely for legitimate security research and IT operations.

## Important Notes

- **Rate Limiting**: Be respectful of Microsoft's servers (default 2s delay between searches)
- **Legal Use Only**: 
  - ✅ Security research, vulnerability analysis, detection engineering
  - ✅ Enterprise IT driver management and deployment
  - ✅ Forensic analysis and incident response
  - ❌ DO NOT use for malicious purposes or exploit development
- **Network**: Requires access to `catalog.update.microsoft.com` and `download.windowsupdate.com`

---

**Built for security researchers and IT professionals** who need legitimate access to Windows drivers for analysis, detection, and deployment purposes.