# 📚 API Reference

> **Complete reference for all public classes, methods, and configuration options**

## 📋 Table of Contents

- [Services](#services)
  - [PlaywrightSearchService](#playwrightsearchservice)
  - [DownloadService](#downloadservice)
  - [RegistryService](#registryservice)
  - [HarvesterService](#harvesterservice)
- [Models](#models)
  - [Driver Models](#driver-models)
  - [Search Models](#search-models)
  - [Download Models](#download-models)
- [Configuration](#configuration)
  - [EnterpriseSettings](#enterprisesettings)
- [CLI Interface](#cli-interface)
- [Exceptions](#exceptions)

---

## Services

### PlaywrightSearchService

**Location**: [`src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py`](../src/windows_update_catalog_downloader/enterprise/services/playwright_search_service.py)

Browser automation service for searching Windows Update Catalog.

#### Class Definition

```python
class PlaywrightSearchService:
    def __init__(self, settings: EnterpriseSettings)
```

**Parameters**:
- `settings`: Enterprise configuration settings

#### Methods

##### `async execute_query(query: SearchQuery) -> SearchResult`

Execute a single search query against the catalog.

**Parameters**:
- `query`: `SearchQuery` object containing search parameters

**Returns**:
- `SearchResult` object with found drivers

**Example**:
```python
async with PlaywrightSearchService(settings) as service:
    query = SearchQuery(query_string="Intel Graphics")
    result = await service.execute_query(query)
    print(f"Found {len(result.drivers)} drivers")
```

##### `async execute_batch(batch: SearchBatch) -> SearchBatch`

Execute multiple search queries in sequence.

**Parameters**:
- `batch`: `SearchBatch` containing multiple queries

**Returns**:
- Updated `SearchBatch` with results

##### `create_strategy(strategy_name: str) -> SearchStrategy`

Create a predefined search strategy.

**Parameters**:
- `strategy_name`: Either "comprehensive" or "targeted"

**Returns**:
- `SearchStrategy` object

---

### DownloadService

**Location**: [`src/windows_update_catalog_downloader/enterprise/services/download_service.py`](../src/windows_update_catalog_downloader/enterprise/services/download_service.py)

Service for downloading and extracting driver files.

#### Class Definition

```python
class DownloadService:
    def __init__(self, settings: EnterpriseSettings)
```

#### Methods

##### `async download_driver(request: DownloadRequest) -> DownloadResult`

Download a single driver file.

**Parameters**:
- `request`: `DownloadRequest` with download parameters

**Returns**:
- `DownloadResult` with download status and file information

**Example**:
```python
async with DownloadService(settings) as service:
    request = DownloadRequest(
        driver_info=driver,
        extract_cab=True,
        verify_download=True
    )
    result = await service.download_driver(request)
    
    if result.is_successful():
        print(f"Downloaded to: {result.downloaded_file}")
```

##### `async download_batch(batch: DownloadBatch) -> DownloadBatch`

Download multiple drivers concurrently.

**Parameters**:
- `batch`: `DownloadBatch` with multiple download requests

**Returns**:
- Updated `DownloadBatch` with results

##### `get_download_statistics(results: List[DownloadResult]) -> Dict[str, Any]`

Calculate download statistics from results.

**Returns**:
```python
{
    "total_downloads": int,
    "successful_downloads": int,
    "failed_downloads": int,
    "success_rate": float,
    "total_size_mb": float,
    "total_duration_minutes": float,
    "average_speed_mbps": float,
    "total_driver_files": int
}
```

---

### RegistryService

**Location**: [`src/windows_update_catalog_downloader/enterprise/services/registry_service.py`](../src/windows_update_catalog_downloader/enterprise/services/registry_service.py)

Service for managing driver registry and deduplication.

#### Class Definition

```python
class RegistryService:
    def __init__(self, settings: EnterpriseSettings)
```

#### Methods

##### `add_search_results(search_results: List[SearchResult]) -> int`

Add search results to registry, deduplicating drivers.

**Parameters**:
- `search_results`: List of search results to add

**Returns**:
- Number of new drivers added

##### `update_download_results(download_results: List[DownloadResult]) -> None`

Update registry with download results.

##### `is_duplicate(driver_info: DriverInfo) -> bool`

Check if driver already exists in registry.

**Returns**:
- `True` if driver is duplicate

##### `get_pending_downloads() -> List[DriverMetadata]`

Get drivers that need to be downloaded.

##### `get_collection_summary() -> Dict[str, Any]`

Get summary statistics of driver collection.

**Returns**:
```python
{
    "total_drivers": int,
    "vendors": int,
    "categories": int,
    "by_status": dict,
    "total_size_mb": float,
    "last_updated": str  # ISO format
}
```

##### `export_collection(export_path: Path, format: str = "json") -> None`

Export driver collection to file.

**Parameters**:
- `export_path`: Path for export file
- `format`: Either "json" or "csv"

---

### HarvesterService

**Location**: [`src/windows_update_catalog_downloader/enterprise/services/harvester_service.py`](../src/windows_update_catalog_downloader/enterprise/services/harvester_service.py)

Orchestration service for complete harvesting workflow.

#### Class Definition

```python
class HarvesterService:
    def __init__(self, settings: EnterpriseSettings)
```

#### Methods

##### `async execute_comprehensive_harvest(strategy_name: str) -> EnterpriseReport`

Execute complete harvest workflow.

**Parameters**:
- `strategy_name`: "comprehensive" or "targeted"

**Returns**:
- `EnterpriseReport` with complete operation results

**Example**:
```python
harvester = HarvesterService(settings)
report = await harvester.execute_comprehensive_harvest("targeted")
print(f"Harvested {report.summary.total_drivers} drivers")
```

##### `async resume_operations() -> EnterpriseReport`

Resume incomplete operations from previous run.

---

## Models

### Driver Models

**Location**: [`src/windows_update_catalog_downloader/enterprise/models/driver.py`](../src/windows_update_catalog_downloader/enterprise/models/driver.py)

#### DriverInfo

Core driver information model.

```python
class DriverInfo(BaseModel):
    update_id: str              # Unique Microsoft update ID
    title: str                  # Driver title/name
    vendor: str                 # Hardware vendor
    category: str               # Device category
    products: str = ""          # Supported products
    classification: str = ""    # Update classification
    last_updated: str = ""      # Last update date
    version: str = ""           # Driver version
    size: str = ""              # File size string
    size_bytes: Optional[int]   # Size in bytes
    driver_hash: str            # MD5 hash for dedup
    driver_type: DriverType     # CAB/MSU/EXE
    status: DriverStatus        # Processing status
    download_url: Optional[str] # Download URL
```

**Methods**:
- `get_size_mb() -> float`: Get size in megabytes
- `is_whql_certified() -> bool`: Check WHQL certification
- `is_critical() -> bool`: Check if critical update

#### DriverMetadata

Extended driver metadata with file information.

```python
class DriverMetadata(BaseModel):
    driver_info: DriverInfo
    discovered_at: datetime
    downloaded_at: Optional[datetime]
    local_path: Optional[Path]
    extracted_path: Optional[Path]
    extracted_files: List[str]
    error_message: Optional[str]
```

**Methods**:
- `mark_downloaded(file_path: Path) -> None`
- `mark_extracted(extract_path: Path, files: List[str]) -> None`
- `mark_failed(error: str) -> None`
- `is_complete() -> bool`

#### DriverCollection

Collection of drivers with indexing.

```python
class DriverCollection(BaseModel):
    drivers: List[DriverMetadata]
    total_count: int
    by_vendor: Dict[str, List[DriverMetadata]]
    by_category: Dict[str, List[DriverMetadata]]
    by_status: Dict[DriverStatus, int]
```

**Methods**:
- `add_driver(driver: DriverMetadata) -> None`
- `get_by_vendor(vendor: str) -> List[DriverMetadata]`
- `get_by_category(category: str) -> List[DriverMetadata]`
- `get_failed_drivers() -> List[DriverMetadata]`
- `get_successful_drivers() -> List[DriverMetadata]`
- `get_total_size_mb() -> float`

---

### Search Models

**Location**: [`src/windows_update_catalog_downloader/enterprise/models/search.py`](../src/windows_update_catalog_downloader/enterprise/models/search.py)

#### SearchQuery

Individual search query.

```python
class SearchQuery(BaseModel):
    query_string: str
    search_type: SearchType = SearchType.GENERIC
    max_results: int = 50
    include_superseded: bool = False
    status: QueryStatus = QueryStatus.PENDING
    executed_at: Optional[datetime]
    execution_duration_seconds: Optional[float]
    result_count: int = 0
    driver_count: int = 0
    error_message: Optional[str]
```

**Methods**:
- `mark_started() -> None`
- `mark_completed(results: int, drivers: int, duration: float) -> None`
- `mark_failed(error: str) -> None`

#### SearchResult

Results from a search query.

```python
class SearchResult(BaseModel):
    query: SearchQuery
    drivers: List[DriverInfo]
    total_results: int
    driver_results: int
    fetch_details: bool = False
```

**Methods**:
- `get_unique_vendors() -> Set[str]`
- `get_unique_categories() -> Set[str]`
- `filter_by_vendor(vendor: str) -> List[DriverInfo]`
- `filter_by_size(max_mb: float) -> List[DriverInfo]`

#### SearchBatch

Batch of search queries.

```python
class SearchBatch(BaseModel):
    batch_id: str
    strategy: SearchStrategy
    queries: List[SearchQuery]
    results: List[SearchResult]
    status: BatchStatus
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
```

**Methods**:
- `start_batch() -> None`
- `add_result(result: SearchResult) -> None`
- `complete_batch() -> None`
- `get_progress_percentage() -> float`
- `get_summary() -> Dict[str, Any]`

---

### Download Models

**Location**: [`src/windows_update_catalog_downloader/enterprise/models/download.py`](../src/windows_update_catalog_downloader/enterprise/models/download.py)

#### DownloadRequest

Request to download a driver.

```python
class DownloadRequest(BaseModel):
    request_id: str
    driver_info: DriverInfo
    download_directory: Optional[Path]
    extract_cab: bool = True
    verify_download: bool = False
    overwrite_existing: bool = False
    organize_by_vendor: bool = True
```

#### DownloadResult

Result of a download operation.

```python
class DownloadResult(BaseModel):
    request: DownloadRequest
    status: DownloadStatus
    downloaded_file: Optional[Path]
    file_size_bytes: Optional[int]
    file_hash: Optional[str]
    download_started_at: Optional[datetime]
    download_completed_at: Optional[datetime]
    download_duration_seconds: Optional[float]
    download_speed_mbps: Optional[float]
    extracted_directory: Optional[Path]
    extracted_files: List[str]
    sys_files: List[str]
    inf_files: List[str]
    verified: bool
    error_message: Optional[str]
```

**Methods**:
- `is_successful() -> bool`
- `mark_download_started() -> None`
- `mark_download_completed(file: Path, size: int) -> None`
- `mark_download_failed(error: str) -> None`
- `mark_extraction_started() -> None`
- `mark_extraction_completed(dir: Path, files: List[str]) -> None`
- `mark_extraction_failed(error: str) -> None`

---

## Configuration

### EnterpriseSettings

**Location**: [`src/windows_update_catalog_downloader/enterprise/config/settings.py`](../src/windows_update_catalog_downloader/enterprise/config/settings.py)

Main configuration class for the enterprise harvester.

```python
class EnterpriseSettings(BaseSettings):
    organization: OrganizationSettings
    harvesting: HarvestingSettings
    search: SearchSettings
    download: DownloadSettings
    reporting: ReportingSettings
    security: SecuritySettings
```

#### OrganizationSettings

```python
class OrganizationSettings(BaseModel):
    name: str = "Enterprise IT"
    description: str = ""
    contact_email: Optional[str]
    data_directory: Path = Path("./enterprise_data")
```

#### HarvestingSettings

```python
class HarvestingSettings(BaseModel):
    base_directory: Path = Path("./enterprise_drivers")
    max_concurrent_downloads: int = 5  # Range: 1-10
    batch_size: int = 100              # Range: 1-500
    enable_deduplication: bool = True
    cleanup_on_failure: bool = False
```

#### SearchSettings

```python
class SearchSettings(BaseModel):
    max_queries_per_batch: int = 100
    concurrent_queries: int = 1         # Sequential for browser
    rate_limit_delay: float = 2.0       # Seconds between queries
    timeout_seconds: float = 60.0
    fetch_download_urls: bool = True
    include_legacy: bool = False
```

#### DownloadSettings

```python
class DownloadSettings(BaseModel):
    base_directory: Path = Path("./downloads")
    max_concurrent: int = 5
    chunk_size: int = 8192
    timeout_seconds: float = 300.0
    retry_attempts: int = 3
    retry_delay: float = 5.0
    extract_cab_files: bool = True
    extract_msu_files: bool = True
    verify_signatures: bool = False
    max_file_size_mb: int = 1024
    organize_by_vendor: bool = True
```

#### Loading Configuration

```python
# From defaults
settings = EnterpriseSettings.from_defaults()

# From JSON file
settings = EnterpriseSettings.load_from_json(Path("config.json"))

# From environment variables
settings = EnterpriseSettings.from_env()

# Save to JSON
settings.save_to_json(Path("config.json"))
```

---

## CLI Interface

**Location**: [`src/windows_update_catalog_downloader/enterprise/cli.py`](../src/windows_update_catalog_downloader/enterprise/cli.py)

### Main Commands

#### harvest

Execute driver harvesting operation.

```bash
PYTHONPATH=src python -m windows_update_catalog_downloader harvest [OPTIONS]
```

**Options**:
- `--strategy`: Search strategy ("comprehensive" or "targeted")
- `--max-downloads`: Maximum drivers to download
- `--skip-download`: Search only, don't download
- `--config`: Path to configuration file
- `--output-dir`: Output directory for drivers

**Example**:
```bash
PYTHONPATH=src python -m windows_update_catalog_downloader harvest \
    --strategy targeted \
    --max-downloads 50 \
    --output-dir ./drivers
```

#### search

Search catalog without downloading.

```bash
PYTHONPATH=src python -m windows_update_catalog_downloader search "Intel Graphics"
```

**Options**:
- `--limit`: Maximum results to return
- `--format`: Output format (json, csv, table)
- `--output`: Output file path

#### download

Download specific driver by Update ID.

```bash
PYTHONPATH=src python -m windows_update_catalog_downloader download UPDATE_ID
```

**Options**:
- `--extract`: Extract CAB files
- `--verify`: Verify signatures
- `--output-dir`: Download directory

#### config

Manage configuration.

```bash
# Show current config
PYTHONPATH=src python -m windows_update_catalog_downloader config show

# Generate default config
PYTHONPATH=src python -m windows_update_catalog_downloader config generate

# Validate config file
PYTHONPATH=src python -m windows_update_catalog_downloader config validate config.json
```

---

## Exceptions

**Location**: [`src/windows_update_catalog_downloader/enterprise/exceptions.py`](../src/windows_update_catalog_downloader/enterprise/exceptions.py)

### Exception Hierarchy

```python
EnterpriseHarvesterError (Base)
├── ConfigurationError
│   ├── InvalidSettingsError
│   ├── MissingConfigError
│   └── ConfigValidationError
├── SearchError
│   ├── QueryTimeoutError
│   ├── NoResultsError
│   └── SearchParsingError
├── DownloadError
│   ├── DownloadTimeoutError
│   ├── FileSizeExceededError
│   └── VerificationError
├── ExtractionError
│   ├── CABExtractionError
│   └── MSUExtractionError
├── RegistryError
│   ├── DuplicateDriverError
│   └── RegistryCorruptError
└── NetworkError
    ├── ConnectionError
    └── RateLimitError
```

### Common Exceptions

#### ConfigurationError

Raised when configuration is invalid or missing.

```python
class ConfigurationError(EnterpriseHarvesterError):
    """Configuration-related errors."""
    
    def __init__(self, message: str, config_path: Optional[Path] = None):
        self.config_path = config_path
        super().__init__(message)
```

#### SearchError

Raised when search operation fails.

```python
class SearchError(EnterpriseHarvesterError):
    """Search operation errors."""
    
    def __init__(self, message: str, query: Optional[str] = None):
        self.query = query
        super().__init__(message)
```

#### DownloadError

Raised when download fails.

```python
class DownloadError(EnterpriseHarvesterError):
    """Download operation errors."""
    
    def __init__(
        self, 
        message: str, 
        url: Optional[str] = None,
        driver_id: Optional[str] = None
    ):
        self.url = url
        self.driver_id = driver_id
        super().__init__(message)
```

### Error Handling Examples

```python
from windows_update_catalog_downloader.enterprise.exceptions import (
    SearchError,
    DownloadError,
    ConfigurationError
)

try:
    async with PlaywrightSearchService(settings) as service:
        result = await service.execute_query(query)
except SearchError as e:
    print(f"Search failed for query '{e.query}': {e}")
except ConfigurationError as e:
    print(f"Configuration error: {e}")
    if e.config_path:
        print(f"Check config file: {e.config_path}")
```

---

## Utility Functions

### Hash Utilities

**Location**: `src/windows_update_catalog_downloader/enterprise/utils/hash.py`

```python
def calculate_file_hash(file_path: Path, algorithm: str = "sha256") -> str:
    """Calculate hash of file."""

def verify_file_hash(file_path: Path, expected_hash: str, algorithm: str = "sha256") -> bool:
    """Verify file matches expected hash."""
```

### Size Parsing

**Location**: `src/windows_update_catalog_downloader/enterprise/utils/parse.py`

```python
def parse_size_string(size_str: str) -> int:
    """Parse size string like '762.2 MB' to bytes."""
    
def format_size(size_bytes: int) -> str:
    """Format bytes to human readable string."""
```

### Path Utilities

**Location**: `src/windows_update_catalog_downloader/enterprise/utils/path.py`

```python
def sanitize_filename(name: str) -> str:
    """Sanitize filename for filesystem."""
    
def ensure_directory(path: Path) -> Path:
    """Ensure directory exists, create if needed."""
```

---

## Type Definitions

### Enums

```python
class DriverType(str, Enum):
    CAB = "cab"
    MSU = "msu"
    EXE = "exe"
    UNKNOWN = "unknown"

class DriverStatus(str, Enum):
    DISCOVERED = "discovered"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    VERIFIED = "verified"
    FAILED = "failed"

class SearchType(str, Enum):
    VENDOR = "vendor"
    CATEGORY = "category"
    CLASSIFICATION = "classification"
    GENERIC = "generic"
    HARDWARE_ID = "hardware_id"
    VERSION = "version"
    LEGACY = "legacy"

class DownloadStatus(str, Enum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
```

---

## Async Context Managers

All services implement async context manager protocol:

```python
async with PlaywrightSearchService(settings) as search_service:
    # Service is initialized and ready
    result = await search_service.execute_query(query)
# Service is automatically cleaned up

async with DownloadService(settings) as download_service:
    # HTTP client is initialized
    result = await download_service.download_driver(request)
# HTTP client is closed
```

---

*[← Back to Index](INDEX.md) | [Next: Deployment →](DEPLOYMENT.md)*