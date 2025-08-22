"""
Search-related Pydantic models.

Models for search queries, results, and strategies in the enterprise system.
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, ValidationInfo, field_serializer, field_validator

from .driver import DriverInfo


class SearchType(str, Enum):
    """Types of searches."""
    VENDOR = "vendor"
    CATEGORY = "category"
    MODEL = "model"
    GENERIC = "generic"
    CLASSIFICATION = "classification"
    DATE = "date"
    LEGACY = "legacy"
    COMBINATION = "combination"


class SearchStatus(str, Enum):
    """Search execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class SearchQuery(BaseModel):
    """
    Individual search query model.
    """

    query_string: str = Field(description="Search query string")
    search_type: SearchType = Field(description="Type of search")
    priority: int = Field(default=5, ge=1, le=10, description="Query priority (1=highest, 10=lowest)")

    # Query metadata
    expected_results: int | None = Field(default=None, description="Expected number of results")
    timeout_seconds: int = Field(default=30, description="Query timeout")

    # Execution tracking
    status: SearchStatus = Field(default=SearchStatus.PENDING, description="Execution status")
    executed_at: datetime | None = Field(default=None, description="Execution timestamp")
    duration_seconds: float | None = Field(default=None, description="Execution duration")

    # Results
    results_found: int = Field(default=0, description="Number of results found")
    drivers_found: int = Field(default=0, description="Number of driver results")

    # Error tracking
    error_message: str | None = Field(default=None, description="Error message if failed")
    retry_count: int = Field(default=0, description="Number of retries")

    @field_serializer('executed_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    def mark_started(self) -> None:
        """Mark query as started."""
        self.status = SearchStatus.RUNNING
        self.executed_at = datetime.now()

    def mark_completed(self, results_found: int, drivers_found: int, duration: float) -> None:
        """Mark query as completed."""
        self.status = SearchStatus.COMPLETED
        self.results_found = results_found
        self.drivers_found = drivers_found
        self.duration_seconds = duration

    def mark_failed(self, error: str) -> None:
        """Mark query as failed."""
        self.status = SearchStatus.FAILED
        self.error_message = error
        self.retry_count += 1


class SearchResult(BaseModel):
    """
    Search result collection for a single query.
    """

    query: SearchQuery = Field(description="Original search query")
    drivers: list[DriverInfo] = Field(default_factory=list, description="Found drivers")

    # Result metadata
    total_results: int = Field(default=0, description="Total results from catalog")
    driver_results: int = Field(default=0, description="Driver-specific results")

    # Processing metadata
    processed_at: datetime = Field(default_factory=datetime.now, description="Processing timestamp")
    fetch_details: bool = Field(default=False, description="Whether download URLs were fetched")

    # Statistics
    unique_vendors: list[str] = Field(default_factory=list, description="Unique vendors found")
    unique_categories: list[str] = Field(default_factory=list, description="Unique categories found")

    @field_serializer('processed_at')
    def serialize_datetime(self, v: datetime) -> str:
        """Serialize datetime to ISO format."""
        return v.isoformat()

    @field_validator('unique_vendors', 'unique_categories', mode='before')
    @classmethod
    def update_unique_lists(cls, v, info: ValidationInfo):
        """Update unique vendor and category lists."""
        drivers = info.data.get('drivers', [])
        field_name = 'vendor' if info.field_name and 'vendor' in info.field_name else 'category'
        return list({getattr(driver, field_name, '') for driver in drivers if getattr(driver, field_name, '')})

    def add_driver(self, driver: DriverInfo) -> None:
        """Add a driver to the results."""
        self.drivers.append(driver)
        self.driver_results += 1

        # Update unique lists
        if driver.vendor and driver.vendor not in self.unique_vendors:
            self.unique_vendors.append(driver.vendor)
        if driver.category and driver.category not in self.unique_categories:
            self.unique_categories.append(driver.category)


class SearchStrategy(BaseModel):
    """
    Search strategy configuration.
    """

    name: str = Field(description="Strategy name")
    description: str = Field(description="Strategy description")

    # Strategy configuration
    search_types: list[SearchType] = Field(description="Types of searches to perform")
    include_vendor_combinations: bool = Field(default=True, description="Include vendor combinations")
    include_model_combinations: bool = Field(default=False, description="Include model combinations")
    include_legacy_searches: bool = Field(default=True, description="Include legacy hardware searches")

    # Execution limits
    max_queries: int = Field(default=500, description="Maximum number of queries")
    max_results_per_query: int = Field(default=100, description="Maximum results per query")
    concurrent_queries: int = Field(default=1, description="Concurrent query execution")

    # Timing configuration
    rate_limit_delay: float = Field(default=0.5, description="Delay between queries in seconds")
    timeout_per_query: int = Field(default=30, description="Timeout per query in seconds")

    # Estimated metrics
    estimated_queries: int = Field(default=0, description="Estimated total queries")
    estimated_duration_hours: float = Field(default=0.0, description="Estimated duration in hours")

    def generate_queries(self) -> list[SearchQuery]:
        """Generate search queries based on strategy."""
        from ..constants.search_patterns import SEARCH_PATTERNS, generate_vendor_queries
        from ..constants.vendors import HARDWARE_VENDORS

        queries = []
        priority_map = {
            SearchType.VENDOR: 2,
            SearchType.CATEGORY: 3,
            SearchType.CLASSIFICATION: 1,
            SearchType.GENERIC: 4,
            SearchType.MODEL: 5,
            SearchType.DATE: 6,
            SearchType.LEGACY: 7,
            SearchType.COMBINATION: 8,
        }

        # Generate queries based on search types
        for search_type in self.search_types:
            if search_type == SearchType.VENDOR:
                vendor_queries = generate_vendor_queries(HARDWARE_VENDORS[:20])  # Limit vendors
                for query_str in vendor_queries[:50]:  # Limit queries
                    queries.append(SearchQuery(
                        query_string=query_str,
                        search_type=search_type,
                        priority=priority_map[search_type],
                        timeout_seconds=self.timeout_per_query
                    ))

            elif search_type == SearchType.CLASSIFICATION:
                for pattern in SEARCH_PATTERNS.get("classification", []):
                    queries.append(SearchQuery(
                        query_string=pattern,
                        search_type=search_type,
                        priority=priority_map[search_type],
                        timeout_seconds=self.timeout_per_query
                    ))

            elif search_type == SearchType.GENERIC:
                for pattern in SEARCH_PATTERNS.get("generic", []):
                    queries.append(SearchQuery(
                        query_string=pattern,
                        search_type=search_type,
                        priority=priority_map[search_type],
                        timeout_seconds=self.timeout_per_query
                    ))

        # Sort by priority and limit
        queries.sort(key=lambda q: q.priority)
        return queries[:self.max_queries]


class SearchBatch(BaseModel):
    """
    Batch of search operations.
    """

    batch_id: str = Field(description="Unique batch identifier")
    strategy: SearchStrategy = Field(description="Search strategy used")
    queries: list[SearchQuery] = Field(description="Search queries in batch")

    # Batch metadata
    created_at: datetime = Field(default_factory=datetime.now, description="Batch creation time")
    started_at: datetime | None = Field(default=None, description="Batch start time")
    completed_at: datetime | None = Field(default=None, description="Batch completion time")

    # Batch statistics
    total_queries: int = Field(default=0, description="Total queries in batch")
    completed_queries: int = Field(default=0, description="Completed queries")
    failed_queries: int = Field(default=0, description="Failed queries")
    total_drivers_found: int = Field(default=0, description="Total drivers found")

    # Results collection
    results: list[SearchResult] = Field(default_factory=list, description="Search results")

    @field_serializer('created_at', 'started_at', 'completed_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    @field_validator('total_queries', mode='before')
    @classmethod
    def set_total_queries(cls, v, info: ValidationInfo):
        """Set total queries from queries list."""
        queries = info.data.get('queries', [])
        return len(queries)

    def start_batch(self) -> None:
        """Mark batch as started."""
        self.started_at = datetime.now()

    def complete_batch(self) -> None:
        """Mark batch as completed."""
        self.completed_at = datetime.now()

        # Update statistics
        self.completed_queries = len([q for q in self.queries if q.status == SearchStatus.COMPLETED])
        self.failed_queries = len([q for q in self.queries if q.status == SearchStatus.FAILED])
        self.total_drivers_found = sum(len(result.drivers) for result in self.results)

    def add_result(self, result: SearchResult) -> None:
        """Add a search result to the batch."""
        self.results.append(result)

    def get_progress_percentage(self) -> float:
        """Get batch progress as percentage."""
        if self.total_queries == 0:
            return 0.0

        completed = len([q for q in self.queries if q.status in [SearchStatus.COMPLETED, SearchStatus.FAILED]])
        return (completed / self.total_queries) * 100.0

    def get_summary(self) -> dict[str, Any]:
        """Get batch summary statistics."""
        return {
            "batch_id": self.batch_id,
            "strategy": self.strategy.name,
            "total_queries": self.total_queries,
            "completed_queries": self.completed_queries,
            "failed_queries": self.failed_queries,
            "success_rate": (self.completed_queries / self.total_queries * 100) if self.total_queries > 0 else 0,
            "total_drivers_found": self.total_drivers_found,
            "unique_vendors": len({driver.vendor for result in self.results for driver in result.drivers}),
            "unique_categories": len({driver.category for result in self.results for driver in result.drivers}),
            "progress_percentage": self.get_progress_percentage(),
            "duration_minutes": ((self.completed_at or datetime.now()) - (self.started_at or datetime.now())).total_seconds() / 60 if self.started_at else 0,
        }
