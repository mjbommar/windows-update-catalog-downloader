"""
Main harvester service for enterprise driver collection.

Orchestrates search, download, and registry services for complete operations.
"""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from ..config.settings import EnterpriseSettings
from ..models.download import DownloadBatch, DownloadRequest
from ..models.driver import DriverMetadata, DriverStatus
from ..models.report import EnterpriseReport
from ..models.search import SearchBatch
from .download_service import DownloadService
from .playwright_search_service import PlaywrightSearchService
from .registry_service import RegistryService
from .shard_manager import ExhaustiveHarvester, ShardManager


class HarvesterService:
    """Main service for orchestrating enterprise driver harvesting."""

    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.registry = RegistryService(settings)

        # Operation tracking
        self.operation_start_time: datetime | None = None
        self.current_search_batch: SearchBatch | None = None
        self.current_download_batch: DownloadBatch | None = None

        # Progress callbacks
        self.progress_callback: Callable[[str], None] | None = None

    def set_progress_callback(self, callback: Callable[[str], None]) -> None:
        """Set callback for progress updates."""
        self.progress_callback = callback

    async def execute_exhaustive_harvest(
        self,
        shard_type: str = "hex3",
        resume: bool = False,
        max_shards: int | None = None,
        download_drivers: bool = False
    ) -> EnterpriseReport:
        """Execute exhaustive catalog harvest using shard-based enumeration.

        This is the new default - uses substring matching for complete coverage.

        Args:
            shard_type: Type of shards (hex3=4096 queries, hex4=65536 queries, smart=mixed)
            resume: Resume from checkpoint if available
            max_shards: Maximum shards to process (for testing)
            download_drivers: Whether to download drivers after discovery
        """
        self.operation_start_time = datetime.now()

        # Initialize shard manager
        data_dir = Path(self.settings.organization.data_directory)
        data_dir.mkdir(parents=True, exist_ok=True)
        checkpoint_path = data_dir / "harvest_checkpoint.json"

        shard_manager = ShardManager(
            checkpoint_path=checkpoint_path,
            shard_type=shard_type,
            rate_limit_seconds=self.settings.search.rate_limit_delay
        )

        # Initialize harvest
        if not shard_manager.initialize_harvest(resume=resume):
            raise RuntimeError("Failed to initialize harvest")

        # Create exhaustive harvester
        async with PlaywrightSearchService(self.settings) as search_service:
            # Create download service if downloads are enabled
            if download_drivers:
                from .download_service import DownloadService
                async with DownloadService(self.settings) as download_service:
                    harvester = ExhaustiveHarvester(
                        shard_manager=shard_manager,
                        search_service=search_service,
                        registry_service=self.registry,
                        download_service=download_service  # Pass download service for downloading
                    )

                    # Execute harvest with downloads
                    await harvester.harvest(
                        download=download_drivers,
                        max_shards=max_shards
                    )
            else:
                # No downloads - discovery only
                harvester = ExhaustiveHarvester(
                    shard_manager=shard_manager,
                    search_service=search_service,
                    registry_service=self.registry,
                    download_service=None  # No download service - discovery only
                )

                # Execute harvest without downloads
                await harvester.harvest(
                    download=download_drivers,
                    max_shards=max_shards
                )

        # Generate report
        progress = shard_manager.calculate_progress()

        from uuid import uuid4
        report = EnterpriseReport(
            report_id=str(uuid4()),
            organization_name=self.settings.organization.name,
            operation_started_at=shard_manager.start_time or datetime.now(),
            operation_completed_at=datetime.now(),
            operation_status="completed",
            total_drivers_discovered=progress["drivers_found"],
            total_drivers_downloaded=0,  # We're not downloading in exhaustive mode by default
            total_vendors_covered=0,  # Would need to calculate from registry
            total_categories_covered=0  # Would need to calculate from registry
        )

        # Save registry
        self.registry.save_registry()

        return report

    async def execute_targeted_search(self, strategy_name: str = "comprehensive") -> EnterpriseReport:
        """Execute targeted search with specific search terms."""
        self.operation_start_time = datetime.now()

        try:
            # Phase 1: Search for drivers
            self._report_progress("Starting targeted search phase...")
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

    async def _execute_search_phase(self, strategy_name: str) -> list[SearchBatch]:
        """Execute the search phase."""
        async with PlaywrightSearchService(self.settings) as search_service:
            # Create search strategy
            strategy = search_service.create_strategy(strategy_name)

            # For quick/legacy mode, generate limited queries
            from ..constants.search_patterns import CLASSIFICATION_PATTERNS
            from ..constants.vendors import HARDWARE_VENDORS
            from ..models.search import SearchQuery, SearchType

            queries = []

            # Add classification patterns (limited)
            for pattern in CLASSIFICATION_PATTERNS[:12]:
                queries.append(SearchQuery(
                    query_string=pattern,
                    search_type=SearchType.CLASSIFICATION
                ))

            # Add top vendors
            for vendor in HARDWARE_VENDORS[:10]:
                queries.append(SearchQuery(
                    query_string=vendor,
                    search_type=SearchType.VENDOR
                ))

            # Add common categories
            categories = ["Graphics", "Network", "Audio", "Storage", "USB"]
            for category in categories:
                queries.append(SearchQuery(
                    query_string=f"driver {category}",
                    search_type=SearchType.CATEGORY
                ))

            self._report_progress(f"Generated {len(queries)} quick search queries")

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

    async def _execute_download_phase(self) -> list[DownloadBatch]:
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

    async def _download_drivers(self, drivers: list[DriverMetadata], batch_num: int | None = None) -> DownloadBatch:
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

    def _generate_report(self, search_batches: list[SearchBatch], download_batches: list[DownloadBatch]) -> EnterpriseReport:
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

        # Add current stats to progress messages
        stats = self.registry.get_collection_summary()
        total_discovered = stats.get('total_drivers', 0)
        downloaded = stats.get('by_status', {}).get('downloaded', 0)
        pending_urls = len([d for d in self.registry.driver_collection.drivers
                           if d.driver_info.download_url and d.driver_info.status == DriverStatus.DISCOVERED])

        stats_str = f"📊 Discovered: {total_discovered} | Downloaded: {downloaded} | Ready: {pending_urls}"
        formatted_message = f"[{timestamp}] {stats_str}\n    ➜ {message}"

        if self.progress_callback:
            self.progress_callback(formatted_message)
        else:
            print(formatted_message)

    def get_operation_status(self) -> dict[str, Any]:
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

    def cleanup_operations(self) -> dict[str, int]:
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

    async def validate_configuration(self) -> dict[str, Any]:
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
            async with PlaywrightSearchService(self.settings) as service:
                # Test basic connectivity by navigating to the catalog
                await service.page.goto("https://catalog.update.microsoft.com", timeout=10000)
                await service.page.wait_for_selector('body', timeout=5000)
            validation["dependencies"]["network"] = True
        except Exception as e:
            validation["errors"].append(f"Network test failed: {e}")
            validation["dependencies"]["network"] = False
            validation["valid"] = False

        return validation
