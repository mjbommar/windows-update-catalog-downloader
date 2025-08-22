"""
Driver-related Pydantic models.

Models for representing driver information, metadata, and collections
in the enterprise harvesting system.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationInfo,
    field_serializer,
    field_validator,
)


class DriverType(str, Enum):
    """Driver file types."""
    CAB = "cab"
    MSU = "msu"
    EXE = "exe"
    UNKNOWN = "unknown"


class DriverStatus(str, Enum):
    """Driver processing status."""
    DISCOVERED = "discovered"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    FAILED = "failed"
    SKIPPED = "skipped"


class DriverInfo(BaseModel):
    """
    Core driver information model.

    Represents a single driver with all essential metadata.
    """

    update_id: str = Field(description="Unique update identifier from Microsoft")
    title: str = Field(description="Driver title/name")
    vendor: str = Field(description="Hardware vendor")
    category: str = Field(description="Device category")

    # Microsoft catalog information
    products: str = Field(default="", description="Supported products")
    classification: str = Field(default="", description="Microsoft classification")
    last_updated: str = Field(default="", description="Last update date")
    version: str = Field(default="", description="Driver version")
    size: str = Field(default="", description="Driver size")

    # Additional metadata
    kb_article: str = Field(default="", description="KB article number")
    description: str = Field(default="", description="Driver description")
    download_url: HttpUrl | None = Field(default=None, description="Download URL")

    # Enterprise metadata
    driver_hash: str = Field(description="Unique hash for deduplication")
    driver_type: DriverType = Field(default=DriverType.UNKNOWN, description="File type")
    status: DriverStatus = Field(default=DriverStatus.DISCOVERED, description="Processing status")

    # Size in bytes (parsed from size string)
    size_bytes: int | None = Field(default=None, description="Size in bytes")

    @field_validator('size_bytes', mode='before')
    @classmethod
    def parse_size_bytes(cls, v, info: ValidationInfo):
        """Parse size string to bytes."""
        if v is not None:
            return v

        size_str = info.data.get('size', '')
        if not size_str:
            return None

        try:
            # Remove units and parse
            size_clean = size_str.replace(' MB', '').replace(' KB', '').replace(' GB', '')
            size_num = float(size_clean)

            if 'KB' in size_str:
                return int(size_num * 1024)
            elif 'MB' in size_str:
                return int(size_num * 1024 * 1024)
            elif 'GB' in size_str:
                return int(size_num * 1024 * 1024 * 1024)
            else:
                return int(size_num)
        except (ValueError, TypeError):
            return None

    @field_validator('driver_type', mode='before')
    @classmethod
    def determine_driver_type(cls, v, info: ValidationInfo):
        """Determine driver type from URL or title."""
        if v != DriverType.UNKNOWN:
            return v

        download_url = info.data.get('download_url')
        if download_url:
            url_str = str(download_url).lower()
            if url_str.endswith('.cab'):
                return DriverType.CAB
            elif url_str.endswith('.msu'):
                return DriverType.MSU
            elif url_str.endswith('.exe'):
                return DriverType.EXE

        return DriverType.UNKNOWN

    def get_size_mb(self) -> float:
        """Get size in megabytes."""
        if self.size_bytes is None:
            return 0.0
        return self.size_bytes / (1024 * 1024)

    def get_size_category(self) -> str:
        """Get size category for the driver."""
        from ..constants.categories import get_size_category
        return get_size_category(self.get_size_mb())

    def is_large_driver(self, threshold_mb: float = 100.0) -> bool:
        """Check if driver is considered large."""
        return self.get_size_mb() > threshold_mb


class DriverMetadata(BaseModel):
    """
    Extended driver metadata for enterprise tracking.
    """

    driver_info: DriverInfo = Field(description="Core driver information")

    # File system metadata
    local_path: Path | None = Field(default=None, description="Local file path")
    extracted_path: Path | None = Field(default=None, description="Extracted CAB path")

    # Processing metadata
    discovered_at: datetime = Field(default_factory=datetime.now, description="Discovery timestamp")
    downloaded_at: datetime | None = Field(default=None, description="Download timestamp")
    extracted_at: datetime | None = Field(default=None, description="Extraction timestamp")

    # File verification
    file_hash: str | None = Field(default=None, description="File hash for integrity")
    verified: bool = Field(default=False, description="File integrity verified")

    # Extraction results
    extracted_files: list[str] = Field(default_factory=list, description="List of extracted files")
    sys_files: list[str] = Field(default_factory=list, description="Extracted .sys files")
    inf_files: list[str] = Field(default_factory=list, description="Extracted .inf files")

    # Error tracking
    errors: list[str] = Field(default_factory=list, description="Processing errors")
    retry_count: int = Field(default=0, description="Number of retry attempts")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_serializer('local_path', 'extracted_path')
    def serialize_path(self, v: Path | None) -> str | None:
        """Serialize Path to string."""
        return str(v) if v else None

    @field_serializer('discovered_at', 'downloaded_at', 'extracted_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    def add_error(self, error: str) -> None:
        """Add an error to the error list."""
        self.errors.append(f"{datetime.now().isoformat()}: {error}")

    def mark_downloaded(self, file_path: Path) -> None:
        """Mark driver as downloaded."""
        self.driver_info.status = DriverStatus.DOWNLOADED
        self.local_path = file_path
        self.downloaded_at = datetime.now()

    def mark_extracted(self, extract_path: Path, extracted_files: list[str]) -> None:
        """Mark driver as extracted."""
        self.driver_info.status = DriverStatus.EXTRACTED
        self.extracted_path = extract_path
        self.extracted_at = datetime.now()
        self.extracted_files = extracted_files

        # Categorize extracted files
        self.sys_files = [f for f in extracted_files if f.lower().endswith('.sys')]
        self.inf_files = [f for f in extracted_files if f.lower().endswith('.inf')]

    def mark_failed(self, error: str) -> None:
        """Mark driver as failed."""
        self.driver_info.status = DriverStatus.FAILED
        self.add_error(error)


class DriverCollection(BaseModel):
    """
    Collection of drivers with enterprise metadata.
    """

    drivers: list[DriverMetadata] = Field(default_factory=list, description="Driver collection")
    total_count: int = Field(default=0, description="Total driver count")

    # Collection metadata
    created_at: datetime = Field(default_factory=datetime.now, description="Collection creation time")
    updated_at: datetime = Field(default_factory=datetime.now, description="Last update time")

    # Statistics
    by_vendor: dict[str, int] = Field(default_factory=dict, description="Count by vendor")
    by_category: dict[str, int] = Field(default_factory=dict, description="Count by category")
    by_status: dict[str, int] = Field(default_factory=dict, description="Count by status")

    total_size_bytes: int = Field(default=0, description="Total size in bytes")

    @field_serializer('created_at', 'updated_at')
    def serialize_datetime(self, v: datetime) -> str:
        """Serialize datetime to ISO format."""
        return v.isoformat()

    def add_driver(self, driver: DriverMetadata) -> None:
        """Add a driver to the collection."""
        self.drivers.append(driver)
        self.total_count += 1
        self.updated_at = datetime.now()
        self._update_statistics()

    def _update_statistics(self) -> None:
        """Update collection statistics."""
        self.by_vendor.clear()
        self.by_category.clear()
        self.by_status.clear()
        self.total_size_bytes = 0

        for driver in self.drivers:
            # Vendor stats
            vendor = driver.driver_info.vendor
            self.by_vendor[vendor] = self.by_vendor.get(vendor, 0) + 1

            # Category stats
            category = driver.driver_info.category
            self.by_category[category] = self.by_category.get(category, 0) + 1

            # Status stats
            status = driver.driver_info.status
            self.by_status[status] = self.by_status.get(status, 0) + 1

            # Size stats
            if driver.driver_info.size_bytes:
                self.total_size_bytes += driver.driver_info.size_bytes

    def get_by_vendor(self, vendor: str) -> list[DriverMetadata]:
        """Get drivers by vendor."""
        return [d for d in self.drivers if d.driver_info.vendor == vendor]

    def get_by_category(self, category: str) -> list[DriverMetadata]:
        """Get drivers by category."""
        return [d for d in self.drivers if d.driver_info.category == category]

    def get_by_status(self, status: DriverStatus) -> list[DriverMetadata]:
        """Get drivers by status."""
        return [d for d in self.drivers if d.driver_info.status == status]

    def get_total_size_mb(self) -> float:
        """Get total collection size in MB."""
        return self.total_size_bytes / (1024 * 1024)

    def get_failed_drivers(self) -> list[DriverMetadata]:
        """Get drivers that failed processing."""
        return self.get_by_status(DriverStatus.FAILED)

    def get_successful_drivers(self) -> list[DriverMetadata]:
        """Get successfully processed drivers."""
        return [d for d in self.drivers
                if d.driver_info.status in [DriverStatus.DOWNLOADED, DriverStatus.EXTRACTED]]
