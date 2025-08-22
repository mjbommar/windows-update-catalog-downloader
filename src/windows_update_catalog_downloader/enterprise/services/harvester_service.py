"""
Main harvester service for enterprise driver collection.

Orchestrates search, download, and registry services for complete operations.
"""

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any

from ..models.driver import DriverMetadata
from ..models.search import SearchBatch
from ..models.download import DownloadBatch, DownloadRequest
from ..models.report import EnterpriseReport
from ..config.settings import EnterpriseSettings

from .playwright_search_service import PlaywrightSearchService
from .download_service import DownloadService
from .registry_service import RegistryService


class HarvesterService:
    """Main service for orchestrating enterprise driver harvesting."""
    
    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.registry = RegistryService(settings)
        
        # Operation tracking
        self.operation_start_time: Optional[datetime] = None
        self.current_search_batch: Optional[SearchBatch] = None
        self.current_download_batch: Optional[DownloadBatch] = None
        
        # Progress callbacks
        self.progress_callback: Optional[callable] = None
    
    def set_progress_callback(self, callback: callable) -> None:
        """Set callback for progress updates."""
        self.progress_callback = callback
    
    async def execute_comprehensive_harvest(self, strategy_name: str = "comprehensive") -> EnterpriseReport:
        """Execute a comprehensive driver harvesting operation."""
        self.operation_start_time = datetime.now()
        
        try:
            # Phase 1: Search for drivers
            self._report_progress("Starting comprehensive search phase...")
            search_batches = await self._execute_search_phase(strategy_name)
            
            # Phase 2: Download discovered drivers
            self._report_progress("Starting download phase...")
            download_batches = await self._execute_download_phase()
            
            # Phase 3: Generate report
            self._report_progress("Generating enterprise report...")
            report = self._generate_report(search_batches, download_batches)
            
            # Save report
            await self._save_report(report)
            
            self._report_progress("Harvesting operation completed successfully!")
            return report
            
        except Exception as e:
            self._report_progress(f"Harvesting operation failed: {e}")
            raise e
    
    async def resume_operations(self) -> EnterpriseReport:
        """Resume incomplete operations from registry."""
        self.operation_start_time = datetime.now()
        
        try:
            self._report_progress("Resuming incomplete operations...")
            
            # Get resumable operations
            resumable = self.registry.get_resumable_operations()
            
            pending_downloads = resumable.get("pending_downloads", [])
            failed_downloads = resumable.get("failed_downloads", [])
            
            if not pending_downloads and not failed_downloads:
                self._report_progress("No operations to resume.")
                return self._generate_report([], [])
            
            # Resume downloads
            download_batches = []
            if pending_downloads or failed_downloads:
                all_downloads = pending_downloads + failed_downloads
                self._report_progress(f"Resuming {len(all_downloads)} downloads...")
                
                download_batch = await self._download_drivers(all_downloads)
                download_batches.append(download_batch)
            
            # Generate report
            report = self._generate_report([], download_batches)
            await self._save_report(report)
            
            self._report_progress("Resume operation completed successfully!")
            return report
            
        except Exception as e:
            self._report_progress(f"Resume operation failed: {e}")
            raise e
    
    async def _execute_search_phase(self, strategy_name: str) -> List[SearchBatch]:
        """Execute the search phase."""
        async with PlaywrightSearchService(self.settings) as search_service:
            # Create search strategy
            strategy = search_service.create_strategy(strategy_name)
            
            # Generate queries
            queries = strategy.generate_queries()
            self._report_progress(f"Generated {len(queries)} search queries")
            
            # Execute searches in batches
            search_batches = []
            batch_size = self.settings.search.max_queries_per_batch
            
            for i in range(0, len(queries), batch_size):
                batch_queries = queries[i:i + batch_size]
                batch_id = f"search_batch_{i // batch_size + 1}"
                
                search_batch = SearchBatch(
                    batch_id=batch_id,
                    strategy=strategy,
                    queries=batch_queries
                )
                
                self._report_progress(f"Executing search batch {batch_id} ({len(batch_queries)} queries)...")
                
                # Execute batch
                completed_batch = await search_service.execute_batch(search_batch)
                search_batches.append(completed_batch)
                
                # Log to registry
                self.registry.log_search_batch(completed_batch)
                
                # Add results to registry
                new_drivers = self.registry.add_search_results(completed_batch.results)
                self._report_progress(f"Found {new_drivers} new drivers in batch {batch_id}")
            
            return search_batches
    
    async def _execute_download_phase(self) -> List[DownloadBatch]:
        """Execute the download phase."""
        # Get drivers pending download
        pending_drivers = self.registry.get_pending_downloads()
        
        if not pending_drivers:
            self._report_progress("No drivers to download")
            return []
        
        self._report_progress(f"Starting download of {len(pending_drivers)} drivers...")
        
        # Download in batches
        download_batches = []
        batch_size = self.settings.download.batch_size
        
        for i in range(0, len(pending_drivers), batch_size):
            batch_drivers = pending_drivers[i:i + batch_size]
            download_batch = await self._download_drivers(batch_drivers, i // batch_size + 1)
            download_batches.append(download_batch)
        
        return download_batches
    
    async def _download_drivers(self, drivers: List[DriverMetadata], batch_num: Optional[int] = None) -> DownloadBatch:
        """Download a batch of drivers."""
        batch_id = f"download_batch_{batch_num or 1}"
        
        # Create download requests
        requests = []
        for driver in drivers:
            if not driver.driver_info.download_url:
                continue
                
            request = DownloadRequest(
                driver_info=driver.driver_info,
                download_directory=Path(self.settings.download.base_directory),
                extract_cab=self.settings.download.extract_cab_files,
                verify_download=self.settings.download.verify_downloads,
                overwrite_existing=self.settings.download.overwrite_existing,
                request_id=f"req_{driver.driver_info.driver_hash}",
                timeout_seconds=self.settings.download.timeout_seconds
            )
            requests.append(request)
        
        # Create download batch
        download_batch = DownloadBatch(
            batch_id=batch_id,
            requests=requests,
            max_concurrent=self.settings.download.max_concurrent,
            batch_size=len(requests)
        )
        
        # Execute downloads
        async with DownloadService(self.settings) as download_service:
            self._report_progress(f"Downloading batch {batch_id} ({len(requests)} files)...")
            
            completed_batch = await download_service.download_batch(download_batch)
            
            # Update registry with results
            self.registry.update_download_results(completed_batch.results)
            
            # Log to registry
            self.registry.log_download_batch(completed_batch)
            
            success_count = len([r for r in completed_batch.results if r.is_successful()])
            self._report_progress(f"Completed batch {batch_id}: {success_count}/{len(requests)} successful")
            
            return completed_batch
    
    def _generate_report(self, search_batches: List[SearchBatch], download_batches: List[DownloadBatch]) -> EnterpriseReport:
        """Generate comprehensive enterprise report."""
        return EnterpriseReport.from_driver_collection(
            collection=self.registry.driver_collection,
            organization_name=self.settings.organization.name,
            operation_start=self.operation_start_time or datetime.now(),
            search_batches=search_batches,
            download_batches=download_batches
        )
    
    async def _save_report(self, report: EnterpriseReport) -> None:
        """Save report to configured locations."""
        reports_dir = Path(self.settings.organization.data_directory) / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        
        # Save JSON report
        json_path = reports_dir / f"harvest_report_{report.report_id}.json"
        report.save_to_json(json_path)
        
        # Save CSV summary
        csv_path = reports_dir / f"harvest_summary_{report.report_id}.csv"
        report.save_summary_to_csv(csv_path)
        
        self._report_progress(f"Report saved: {json_path}")
    
    def _report_progress(self, message: str) -> None:
        """Report progress to callback or console."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted_message = f"[{timestamp}] {message}"
        
        if self.progress_callback:
            self.progress_callback(formatted_message)
        else:
            print(formatted_message)
    
    def get_operation_status(self) -> Dict[str, Any]:
        """Get current operation status."""
        registry_summary = self.registry.get_collection_summary()
        
        status = {
            "operation_start": self.operation_start_time.isoformat() if self.operation_start_time else None,
            "current_time": datetime.now().isoformat(),
            "registry_summary": registry_summary,
            "search_history": self.registry.get_search_history(5),
            "download_history": self.registry.get_download_history(5)
        }
        
        # Add current batch status if available
        if self.current_search_batch:
            status["current_search_batch"] = {
                "batch_id": self.current_search_batch.batch_id,
                "progress": self.current_search_batch.get_progress_percentage()
            }
        
        if self.current_download_batch:
            status["current_download_batch"] = {
                "batch_id": self.current_download_batch.batch_id,
                "progress": self.current_download_batch.get_progress_percentage()
            }
        
        return status
    
    def cleanup_operations(self) -> Dict[str, int]:
        """Clean up failed operations and temporary files."""
        results = {
            "cleaned_failed_downloads": self.registry.cleanup_failed_downloads(),
            "registry_saved": 1 if self._save_registry_backup() else 0
        }
        
        return results
    
    def _save_registry_backup(self) -> bool:
        """Save a backup of the registry."""
        try:
            backup_dir = Path(self.settings.organization.data_directory) / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = backup_dir / f"registry_backup_{timestamp}.json"
            
            self.registry.export_collection(backup_path, "json")
            return True
            
        except Exception:
            return False
    
    async def validate_configuration(self) -> Dict[str, Any]:
        """Validate harvester configuration and dependencies."""
        validation = {
            "valid": True,
            "errors": [],
            "warnings": [],
            "dependencies": {}
        }
        
        # Check directories
        try:
            Path(self.settings.download.base_directory).mkdir(parents=True, exist_ok=True)
            Path(self.settings.organization.data_directory).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            validation["errors"].append(f"Directory creation failed: {e}")
            validation["valid"] = False
        
        # Check external dependencies
        import shutil
        validation["dependencies"]["7z"] = shutil.which("7z") is not None
        validation["dependencies"]["expand"] = shutil.which("expand") is not None
        
        if not validation["dependencies"]["7z"] and not validation["dependencies"]["expand"]:
            validation["warnings"].append("No extraction tool found (7z or expand)")
        
        # Test network connectivity
        try:
            async with PlaywrightSearchService(self.settings):
                # Test basic connectivity
                pass
            validation["dependencies"]["network"] = True
        except Exception as e:
            validation["errors"].append(f"Network test failed: {e}")
            validation["dependencies"]["network"] = False
            validation["valid"] = False
        
        return validation