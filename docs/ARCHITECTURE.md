# 🏗️ System Architecture

> **Comprehensive technical architecture of the Windows Update Catalog Downloader**

## 📋 Table of Contents

- [Overview](#overview)
- [System Components](#system-components)
- [Data Flow](#data-flow)
- [Service Layer](#service-layer)
- [Data Models](#data-models)
- [Configuration System](#configuration-system)
- [Browser Automation](#browser-automation)
- [Storage Architecture](#storage-architecture)
- [Error Handling](#error-handling)

---

## Overview

The Windows Update Catalog Downloader employs a **modular, service-oriented architecture** designed for enterprise-scale driver harvesting operations. The system uses **browser automation** (Playwright) to interact with Microsoft's JavaScript-heavy catalog, overcoming the limitations of simple HTTP requests.

### Key Design Principles

1. **Separation of Concerns**: Each service handles a specific domain
2. **Async-First**: Built on Python's asyncio for concurrent operations
3. **Fail-Safe**: Comprehensive error handling and resumable operations
4. **Configurable**: Extensive configuration options for different environments
5. **Observable**: Detailed logging and progress reporting

---

## System Components

```mermaid
graph TB
    CLI[CLI Interface]
    HS[Harvester Service]
    PS[Playwright Search Service]
    DS[Download Service]
    RS[Registry Service]
    
    CLI --> HS
    HS --> PS
    HS --> DS
    HS --> RS
    PS --> Browser[Chromium Browser]
    DS --> Storage[File System]
    RS --> Registry[JSON Registry]
    
    Browser --> MS[Microsoft Catalog]
    DS --> CAB[CAB Extraction]
```

### Component Responsibilities

| Component | File | Responsibility |
|-----------|------|----------------|
| **CLI** | [`cli.py:24-504`](../src/windows_update_catalog_downloader/enterprise/cli.py#L24) | Command parsing, user interaction |
| **HarvesterService** | [`harvester_service.py:23-335`](../src/windows_update_catalog_downloader/enterprise/services/harvester_service.py#L23) | Orchestration, workflow management |
| **PlaywrightSearchService** | [`playwright_search_service.py:22-389`](../src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py#L22) | Browser automation, search execution |
| **DownloadService** | [`download_service.py:19-227`](../src/windows_update_catalog_downloader/enterprise/services/download_service.py#L19) | File downloads, extraction |
| **RegistryService** | [`registry_service.py:18-283`](../src/windows_update_catalog_downloader/enterprise/services/registry_service.py#L18) | Deduplication, persistence |

---

## Data Flow

### 1. Search Phase
```python
# playwright_search_service.py:125-145
async def _search_catalog_browser(self, query_string: str) -> List[DriverInfo]:
    # Navigate to catalog with search query
    full_url = f"{self.search_url}?q={quote(query_string)}"
    await self.page.goto(full_url, timeout=60000, wait_until='networkidle')
    
    # Parse results from HTML table
    drivers = await self._parse_results_table()
    
    # Optionally fetch download URLs
    if self.settings.search.fetch_download_urls:
        await self._fetch_download_urls(drivers)
```

### 2. Download Phase
```python
# download_service.py:56-99
async def download_driver(self, request: DownloadRequest) -> DownloadResult:
    # Check if already downloaded
    if download_path.exists() and not request.overwrite_existing:
        result.status = DownloadStatus.SKIPPED
        return result
    
    # Download with semaphore control
    async with self._download_semaphore:
        downloaded_file = await self._download_file(
            request.driver_info.download_url,
            download_path
        )
        
        # Extract if CAB file
        if request.extract_cab:
            await self._extract_cab_file(result)
```

### 3. Registry Updates
```python
# registry_service.py:88-107
def add_driver(self, driver: DriverInfo) -> bool:
    # Check for duplicates
    if driver.driver_hash in self._known_hashes:
        return False
    
    # Add to collection
    driver_meta = DriverMetadata(
        driver_info=driver,
        discovered_at=datetime.now()
    )
    self.driver_collection.add_driver(driver_meta)
    self._known_hashes.add(driver.driver_hash)
```

---

## Service Layer

### PlaywrightSearchService

**Purpose**: Browser-based interaction with Microsoft's catalog

**Key Methods**:
- [`_search_catalog_browser()`](../src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py#L125): Execute search query
- [`_parse_results_table()`](../src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py#L147): Extract driver information from HTML
- [`_get_download_url()`](../src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py#L315): Extract download URL from popup dialog

**Browser Automation Flow**:
```python
# playwright_search_service.py:315-362
async def _get_download_url(self, update_id: str) -> Optional[str]:
    # Click download button (it has update_id as its ID)
    download_button = await self.page.query_selector(f'input[id="{update_id}"]')
    await download_button.click()
    
    # Wait for DownloadDialog.aspx to open in new page
    for page in self.page.context.pages:
        if 'DownloadDialog.aspx' in page.url:
            # Extract URL from dialog content
            content = await page.content()
            pattern = r'https://[^\s"\';]+\.windowsupdate\.com/[^\s"\';]+\.cab'
            urls = re.findall(pattern, content)
            return urls[0] if urls else None
```

### DownloadService

**Purpose**: Manage file downloads and extraction

**Key Features**:
- Concurrent downloads with semaphore control ([line 38](../src/windows_update_catalog_downloader/enterprise/services/download_service.py#L38))
- Automatic retry with exponential backoff
- CAB/MSU extraction support ([lines 190-227](../src/windows_update_catalog_downloader/enterprise/services/download_service.py#L190))

**Storage Organization**:
```python
# download_service.py:125-146
def _get_download_path(self, driver_info: DriverInfo) -> Path:
    # Create vendor/category/hash structure
    vendor_dir = self.base_download_dir / self._sanitize_filename(driver_info.vendor)
    category_dir = vendor_dir / self._sanitize_filename(driver_info.category)
    filename = f"{driver_info.driver_hash}{extension}"
    return category_dir / filename
```

### HarvesterService

**Purpose**: Orchestrate the complete harvesting workflow

**Workflow Phases**:
1. **Search Phase** ([`_execute_search_phase()`](../src/windows_update_catalog_downloader/enterprise/services/harvester_service.py#L106))
2. **Download Phase** ([`_execute_download_phase()`](../src/windows_update_catalog_downloader/enterprise/services/harvester_service.py#L145))
3. **Report Generation** ([`_generate_report()`](../src/windows_update_catalog_downloader/enterprise/services/harvester_service.py#L213))

```python
# harvester_service.py:42-66
async def execute_comprehensive_harvest(self, strategy_name: str) -> EnterpriseReport:
    self.operation_start_time = datetime.now()
    
    # Phase 1: Search
    search_batches = await self._execute_search_phase(strategy_name)
    
    # Phase 2: Download
    download_batches = await self._execute_download_phase()
    
    # Phase 3: Report
    report = self._generate_report(search_batches, download_batches)
    
    return report
```

---

## Data Models

### Core Model Relationships

```mermaid
classDiagram
    DriverInfo --|> DriverMetadata
    DriverMetadata --|> DriverCollection
    SearchQuery --|> SearchResult
    SearchResult --|> SearchBatch
    DownloadRequest --|> DownloadResult
    DownloadResult --|> DownloadBatch
    
    class DriverInfo {
        +str update_id
        +str title
        +str vendor
        +str category
        +get_size_mb()
    }
    
    class DriverMetadata {
        +DriverInfo driver_info
        +datetime discovered_at
        +Path downloaded_file
        +mark_downloaded()
    }
    
    class SearchBatch {
        +List~SearchQuery~ queries
        +List~SearchResult~ results
        +get_progress_percentage()
    }
```

### Model Validation

All models use **Pydantic v2** for validation:

```python
# driver.py:35-66
class DriverInfo(BaseModel):
    update_id: str = Field(description="Unique update identifier")
    title: str = Field(description="Driver title/name")
    vendor: str = Field(description="Hardware vendor")
    
    @validator('size_bytes', pre=True, always=True)
    def parse_size_bytes(cls, v, values):
        """Parse size string to bytes."""
        if 'size' in values:
            return parse_size_string(values['size'])
```

---

## Configuration System

### Configuration Hierarchy

```yaml
EnterpriseSettings:
  organization:
    name: str
    description: str
    data_directory: Path
  harvesting:
    base_directory: Path
    max_concurrent_downloads: int (1-10)
    batch_size: int (1-500)
  search:
    max_queries_per_batch: int
    rate_limit_delay: float (0.1-5.0)
    fetch_download_urls: bool
  download:
    max_concurrent: int
    extract_cab_files: bool
    max_file_size_mb: int
```

### Environment-Specific Configs

```python
# defaults.py:208-259
def get_default_config(environment: str = "production") -> Dict[str, Any]:
    config = {
        "organization": {...},
        "harvesting": {...},
        "search": {...},
        "download": {...}
    }
    
    if environment == "development":
        # Reduced limits for testing
        config["search"]["max_queries_per_batch"] = 20
        config["download"]["max_concurrent"] = 2
    elif environment == "production":
        # Full scale operations
        config["search"]["max_queries_per_batch"] = 200
        config["download"]["max_concurrent"] = 10
```

---

## Browser Automation

### Playwright Configuration

```python
# playwright_search_service.py:28-47
async def __aenter__(self):
    self.playwright = await async_playwright().start()
    self.browser = await self.playwright.chromium.launch(
        headless=True,
        args=['--disable-blink-features=AutomationControlled']
    )
    self.context = await self.browser.new_context(
        viewport={'width': 1920, 'height': 1080},
        user_agent='Mozilla/5.0 Windows NT 10.0'
    )
    self.page = await self.context.new_page()
```

### JavaScript Challenges

Microsoft's catalog requires JavaScript for:
1. **Dynamic content loading**: Results loaded via AJAX
2. **Download dialogs**: Popup windows with download URLs
3. **Form submissions**: POST requests with ViewState

### URL Extraction Process

```python
# playwright_search_service.py:319-357
async def _get_download_url(self, update_id: str):
    # 1. Click download button
    button = await self.page.query_selector(f'input[id="{update_id}"]')
    await button.click()
    
    # 2. Wait for popup dialog
    await self.page.wait_for_timeout(2000)
    
    # 3. Find DownloadDialog.aspx page
    for page in self.page.context.pages:
        if 'DownloadDialog.aspx' in page.url:
            # 4. Extract URL from content
            content = await page.content()
            urls = re.findall(r'https://.*\.cab', content)
            return urls[0]
```

---

## Storage Architecture

### Directory Structure

```
enterprise_drivers/
├── Intel/
│   ├── Graphics/
│   │   ├── a1b2c3d4e5f6.cab
│   │   └── a1b2c3d4e5f6_extracted/
│   │       ├── igdkmd64.sys
│   │       └── igdkmd64.inf
│   └── Network/
│       └── b2c3d4e5f6g7.cab
├── NVIDIA/
│   └── Graphics/
└── registry.json
```

### Deduplication Strategy

```python
# registry_service.py:88-94
def add_driver(self, driver: DriverInfo) -> bool:
    # Generate hash from update_id + title
    driver_hash = hashlib.md5(
        f"{driver.update_id}_{driver.title}".encode()
    ).hexdigest()
    
    # Skip if already processed
    if driver_hash in self._known_hashes:
        return False
```

---

## Error Handling

### Exception Hierarchy

```python
# exceptions.py:10-221
EnterpriseHarvesterError (Base)
├── ConfigurationError    # Invalid configuration
├── SearchError           # Search operation failures
├── DownloadError         # Download failures
├── ExtractionError       # CAB extraction issues
├── RegistryError         # Registry operations
└── NetworkError          # Connectivity issues
```

### Error Recovery

```python
# download_service.py:154-189
async def _download_with_retry(self, url: str, path: Path) -> Optional[Path]:
    for attempt in range(self.settings.download.retry_attempts):
        try:
            return await self._download_file(url, path)
        except Exception as e:
            if attempt < self.settings.download.retry_attempts - 1:
                delay = 2 ** attempt  # Exponential backoff
                await asyncio.sleep(delay)
            else:
                raise DownloadError(f"Failed after {attempt + 1} attempts")
```

### Resumable Operations

```python
# harvester_service.py:69-104
async def resume_operations(self) -> EnterpriseReport:
    # Get incomplete operations from registry
    resumable = self.registry.get_resumable_operations()
    
    pending_downloads = resumable.get("pending_downloads", [])
    failed_downloads = resumable.get("failed_downloads", [])
    
    # Resume downloads
    if pending_downloads or failed_downloads:
        all_downloads = pending_downloads + failed_downloads
        download_batch = await self._download_drivers(all_downloads)
```

---

## Performance Optimizations

### Concurrent Operations

- **Search**: Up to 5 concurrent browser tabs
- **Downloads**: Configurable 1-20 concurrent downloads
- **Extraction**: Sequential (I/O bound)

### Rate Limiting

```python
# playwright_search_service.py:106-110
async def execute_query(self, query: SearchQuery) -> SearchResult:
    # Rate limiting
    await asyncio.sleep(self.settings.search.rate_limit_delay)
    
    # Execute search
    drivers = await self._search_catalog_browser(query.query_string)
```

### Memory Management

- Stream large file downloads
- Process results in batches
- Clean up extracted files after processing

---

## Security Considerations

### Input Validation

- All user inputs validated via Pydantic
- Path traversal prevention in file operations
- SQL injection not applicable (no database)

### Network Security

- HTTPS only for catalog access
- Certificate validation for downloads
- Configurable timeout values

### File System Security

```python
# download_service.py:148-152
def _sanitize_filename(self, name: str) -> str:
    """Sanitize filename to prevent path traversal."""
    # Remove dangerous characters
    safe_name = re.sub(r'[<>:"/\\|?*]', '_', name)
    return safe_name[:255]  # Filesystem limit
```

---

*[← Back to Index](INDEX.md) | [Next: API Reference →](API_REFERENCE.md)*