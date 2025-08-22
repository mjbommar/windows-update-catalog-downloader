"""
Report-related Pydantic models.

Models for enterprise reporting, analytics, and summaries.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from pathlib import Path

from pydantic import BaseModel, Field

from .driver import DriverCollection
from .search import SearchBatch
from .download import DownloadBatch


class VendorSummary(BaseModel):
    """
    Summary statistics for a specific vendor.
    """
    
    vendor_name: str = Field(description="Vendor name")
    
    # Driver counts
    total_drivers: int = Field(default=0, description="Total drivers found")
    downloaded_drivers: int = Field(default=0, description="Successfully downloaded drivers")
    failed_drivers: int = Field(default=0, description="Failed driver downloads")
    
    # Categories covered
    categories: List[str] = Field(default_factory=list, description="Device categories covered")
    category_counts: Dict[str, int] = Field(default_factory=dict, description="Driver count per category")
    
    # Size statistics
    total_size_bytes: int = Field(default=0, description="Total size of vendor drivers")
    average_size_mb: float = Field(default=0.0, description="Average driver size in MB")
    largest_driver_mb: float = Field(default=0.0, description="Largest driver size in MB")
    
    # File statistics
    total_sys_files: int = Field(default=0, description="Total .sys files extracted")
    total_inf_files: int = Field(default=0, description="Total .inf files extracted")
    total_extracted_files: int = Field(default=0, description="Total files extracted")
    
    def get_total_size_mb(self) -> float:
        """Get total size in MB."""
        return self.total_size_bytes / (1024 * 1024)
    
    def get_success_rate(self) -> float:
        """Get download success rate."""
        if self.total_drivers == 0:
            return 0.0
        return (self.downloaded_drivers / self.total_drivers) * 100.0


class CategorySummary(BaseModel):
    """
    Summary statistics for a device category.
    """
    
    category_name: str = Field(description="Category name")
    
    # Driver counts
    total_drivers: int = Field(default=0, description="Total drivers in category")
    downloaded_drivers: int = Field(default=0, description="Successfully downloaded drivers")
    failed_drivers: int = Field(default=0, description="Failed driver downloads")
    
    # Vendors in category
    vendors: List[str] = Field(default_factory=list, description="Vendors with drivers in category")
    vendor_counts: Dict[str, int] = Field(default_factory=dict, description="Driver count per vendor")
    
    # Size statistics
    total_size_bytes: int = Field(default=0, description="Total size of category drivers")
    average_size_mb: float = Field(default=0.0, description="Average driver size in MB")
    size_distribution: Dict[str, int] = Field(default_factory=dict, description="Size distribution")
    
    # Driver file statistics
    total_sys_files: int = Field(default=0, description="Total .sys files")
    has_large_drivers: bool = Field(default=False, description="Has drivers > 100MB")
    
    def get_total_size_mb(self) -> float:
        """Get total size in MB."""
        return self.total_size_bytes / (1024 * 1024)
    
    def get_success_rate(self) -> float:
        """Get download success rate."""
        if self.total_drivers == 0:
            return 0.0
        return (self.downloaded_drivers / self.total_drivers) * 100.0


class PerformanceMetrics(BaseModel):
    """
    Performance metrics for the harvesting operation.
    """
    
    # Timing metrics
    total_duration_hours: float = Field(default=0.0, description="Total operation duration")
    search_duration_hours: float = Field(default=0.0, description="Search phase duration")
    download_duration_hours: float = Field(default=0.0, description="Download phase duration")
    
    # Throughput metrics
    drivers_per_hour: float = Field(default=0.0, description="Drivers processed per hour")
    mb_per_hour: float = Field(default=0.0, description="Megabytes downloaded per hour")
    queries_per_minute: float = Field(default=0.0, description="Search queries per minute")
    
    # Success rates
    search_success_rate: float = Field(default=0.0, description="Search success rate %")
    download_success_rate: float = Field(default=0.0, description="Download success rate %")
    extraction_success_rate: float = Field(default=0.0, description="Extraction success rate %")
    
    # Resource utilization
    peak_concurrent_downloads: int = Field(default=0, description="Peak concurrent downloads")
    average_download_speed_mbps: float = Field(default=0.0, description="Average download speed")
    
    # Error statistics
    total_errors: int = Field(default=0, description="Total errors encountered")
    timeout_errors: int = Field(default=0, description="Timeout errors")
    network_errors: int = Field(default=0, description="Network errors")
    extraction_errors: int = Field(default=0, description="Extraction errors")


class StorageAnalysis(BaseModel):
    """
    Storage utilization analysis.
    """
    
    # Storage paths
    base_directory: Path = Field(description="Base storage directory")
    total_directories: int = Field(default=0, description="Total directories created")
    
    # Size breakdown
    total_size_bytes: int = Field(default=0, description="Total storage used")
    msu_files_size_bytes: int = Field(default=0, description="Size of MSU files")
    cab_files_size_bytes: int = Field(default=0, description="Size of CAB files")
    extracted_files_size_bytes: int = Field(default=0, description="Size of extracted files")
    
    # File counts
    total_files: int = Field(default=0, description="Total files stored")
    msu_files: int = Field(default=0, description="Number of MSU files")
    cab_files: int = Field(default=0, description="Number of CAB files") 
    sys_files: int = Field(default=0, description="Number of .sys files")
    inf_files: int = Field(default=0, description="Number of .inf files")
    
    # Organization metrics
    vendors_with_drivers: int = Field(default=0, description="Vendors with stored drivers")
    categories_with_drivers: int = Field(default=0, description="Categories with stored drivers")
    
    # Storage efficiency
    compression_ratio: float = Field(default=1.0, description="Compression ratio (original/compressed)")
    duplication_ratio: float = Field(default=0.0, description="Duplication ratio %")
    
    class Config:
        arbitrary_types_allowed = True
        json_encoders = {
            Path: str,
        }
    
    def get_total_size_gb(self) -> float:
        """Get total size in GB."""
        return self.total_size_bytes / (1024 ** 3)
    
    def get_average_file_size_mb(self) -> float:
        """Get average file size in MB."""
        if self.total_files == 0:
            return 0.0
        return (self.total_size_bytes / self.total_files) / (1024 * 1024)


class EnterpriseReport(BaseModel):
    """
    Comprehensive enterprise harvesting report.
    """
    
    # Report metadata
    report_id: str = Field(description="Unique report identifier")
    generated_at: datetime = Field(default_factory=datetime.now, description="Report generation time")
    organization_name: str = Field(description="Organization name")
    
    # Operation summary
    operation_started_at: datetime = Field(description="Operation start time")
    operation_completed_at: Optional[datetime] = Field(default=None, description="Operation completion time")
    operation_status: str = Field(description="Overall operation status")
    
    # High-level statistics
    total_drivers_discovered: int = Field(default=0, description="Total drivers discovered")
    total_drivers_downloaded: int = Field(default=0, description="Total drivers downloaded")
    total_vendors_covered: int = Field(default=0, description="Total vendors covered")
    total_categories_covered: int = Field(default=0, description="Total categories covered")
    
    # Detailed summaries
    vendor_summaries: List[VendorSummary] = Field(default_factory=list, description="Per-vendor summaries")
    category_summaries: List[CategorySummary] = Field(default_factory=list, description="Per-category summaries")
    
    # Performance and storage
    performance_metrics: PerformanceMetrics = Field(default_factory=PerformanceMetrics, description="Performance metrics")
    storage_analysis: StorageAnalysis = Field(default_factory=StorageAnalysis, description="Storage analysis")
    
    # Search and download batches
    search_batches: List[SearchBatch] = Field(default_factory=list, description="Search batch summaries")
    download_batches: List[DownloadBatch] = Field(default_factory=list, description="Download batch summaries")
    
    # Recommendations
    recommendations: List[str] = Field(default_factory=list, description="Recommendations for improvement")
    warnings: List[str] = Field(default_factory=list, description="Warnings and alerts")
    
    # Configuration snapshot
    configuration_used: Dict[str, Any] = Field(default_factory=dict, description="Configuration snapshot")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
        }
    
    @classmethod
    def from_driver_collection(
        cls,
        collection: DriverCollection,
        organization_name: str,
        operation_start: datetime,
        search_batches: List[SearchBatch] = None,
        download_batches: List[DownloadBatch] = None,
    ) -> "EnterpriseReport":
        """Create report from driver collection."""
        
        # Create storage analysis with base directory
        from pathlib import Path
        storage_analysis = StorageAnalysis(
            base_directory=Path("./test_downloads"),
            total_size_bytes=collection.total_size_bytes,
            total_files=collection.total_count,
            vendors_with_drivers=len(collection.by_vendor),
            categories_with_drivers=len(collection.by_category)
        )
        
        report = cls(
            report_id=f"rpt_{int(datetime.now().timestamp())}",
            organization_name=organization_name,
            operation_started_at=operation_start,
            operation_completed_at=datetime.now(),
            operation_status="completed",
            total_drivers_discovered=collection.total_count,
            total_drivers_downloaded=len(collection.get_successful_drivers()),
            total_vendors_covered=len(collection.by_vendor),
            total_categories_covered=len(collection.by_category),
            search_batches=search_batches or [],
            download_batches=download_batches or [],
            storage_analysis=storage_analysis,
        )
        
        # Generate vendor summaries
        for vendor, count in collection.by_vendor.items():
            vendor_drivers = collection.get_by_vendor(vendor)
            
            total_size = sum(d.driver_info.size_bytes or 0 for d in vendor_drivers)
            successful_drivers = [d for d in vendor_drivers if d.driver_info.status in ["downloaded", "extracted"]]
            
            summary = VendorSummary(
                vendor_name=vendor,
                total_drivers=count,
                downloaded_drivers=len(successful_drivers),
                failed_drivers=len([d for d in vendor_drivers if d.driver_info.status == "failed"]),
                categories=list(set(d.driver_info.category for d in vendor_drivers)),
                total_size_bytes=total_size,
                average_size_mb=(total_size / count / (1024 * 1024)) if count > 0 else 0.0,
                total_sys_files=sum(len(d.sys_files) for d in vendor_drivers),
                total_inf_files=sum(len(d.inf_files) for d in vendor_drivers),
            )
            
            report.vendor_summaries.append(summary)
        
        # Generate category summaries
        for category, count in collection.by_category.items():
            category_drivers = collection.get_by_category(category)
            
            total_size = sum(d.driver_info.size_bytes or 0 for d in category_drivers)
            successful_drivers = [d for d in category_drivers if d.driver_info.status in ["downloaded", "extracted"]]
            
            summary = CategorySummary(
                category_name=category,
                total_drivers=count,
                downloaded_drivers=len(successful_drivers),
                failed_drivers=len([d for d in category_drivers if d.driver_info.status == "failed"]),
                vendors=list(set(d.driver_info.vendor for d in category_drivers)),
                total_size_bytes=total_size,
                average_size_mb=(total_size / count / (1024 * 1024)) if count > 0 else 0.0,
                total_sys_files=sum(len(d.sys_files) for d in category_drivers),
                has_large_drivers=any(d.driver_info.get_size_mb() > 100 for d in category_drivers),
            )
            
            report.category_summaries.append(summary)
        
        # Generate recommendations
        report._generate_recommendations()
        
        return report
    
    def _generate_recommendations(self) -> None:
        """Generate recommendations based on report data."""
        
        # Performance recommendations
        if self.performance_metrics.download_success_rate < 90:
            self.recommendations.append("Consider reducing concurrent downloads to improve success rate")
        
        if self.performance_metrics.average_download_speed_mbps < 1.0:
            self.recommendations.append("Network optimization may be needed for better download speeds")
        
        # Coverage recommendations
        if self.total_vendors_covered < 20:
            self.recommendations.append("Consider expanding vendor search patterns for better coverage")
        
        if self.total_categories_covered < 10:
            self.recommendations.append("Add more device categories to search patterns")
        
        # Storage recommendations
        if self.storage_analysis.get_total_size_gb() > 50:
            self.warnings.append(f"Large storage usage: {self.storage_analysis.get_total_size_gb():.1f}GB")
        
        if self.storage_analysis.duplication_ratio > 10:
            self.recommendations.append("Enable more aggressive deduplication to save storage")
    
    def get_executive_summary(self) -> Dict[str, Any]:
        """Get high-level executive summary."""
        return {
            "organization": self.organization_name,
            "operation_date": self.operation_started_at.date().isoformat(),
            "total_drivers": self.total_drivers_discovered,
            "successful_downloads": self.total_drivers_downloaded,
            "success_rate": (self.total_drivers_downloaded / self.total_drivers_discovered * 100) 
                           if self.total_drivers_discovered > 0 else 0,
            "vendors_covered": self.total_vendors_covered,
            "categories_covered": self.total_categories_covered,
            "storage_used_gb": self.storage_analysis.get_total_size_gb(),
            "duration_hours": self.performance_metrics.total_duration_hours,
            "top_vendors": [v.vendor_name for v in sorted(self.vendor_summaries, 
                                                         key=lambda x: x.total_drivers, reverse=True)[:5]],
            "recommendations_count": len(self.recommendations),
            "warnings_count": len(self.warnings),
        }
    
    def save_to_json(self, file_path: Path) -> None:
        """Save report to JSON file."""
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(self.model_dump_json(indent=2))
    
    def save_summary_to_csv(self, file_path: Path) -> None:
        """Save vendor/category summaries to CSV."""
        import csv
        
        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Vendor summary
            writer.writerow(["Vendor Summary"])
            writer.writerow(["Vendor", "Total Drivers", "Downloaded", "Failed", "Categories", "Size (MB)"])
            
            for vendor in self.vendor_summaries:
                writer.writerow([
                    vendor.vendor_name,
                    vendor.total_drivers,
                    vendor.downloaded_drivers,
                    vendor.failed_drivers,
                    len(vendor.categories),
                    f"{vendor.get_total_size_mb():.1f}"
                ])
            
            writer.writerow([])  # Empty row
            
            # Category summary
            writer.writerow(["Category Summary"])
            writer.writerow(["Category", "Total Drivers", "Downloaded", "Failed", "Vendors", "Size (MB)"])
            
            for category in self.category_summaries:
                writer.writerow([
                    category.category_name,
                    category.total_drivers,
                    category.downloaded_drivers,
                    category.failed_drivers,
                    len(category.vendors),
                    f"{category.get_total_size_mb():.1f}"
                ])