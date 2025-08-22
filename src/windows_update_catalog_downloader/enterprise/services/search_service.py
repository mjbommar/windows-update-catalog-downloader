"""
Search service for Windows Update Catalog.

Handles search queries, result processing, and batch operations.
"""

import asyncio
import hashlib
import re
from datetime import datetime
from typing import List, Optional

import httpx
from lxml import html

from ..models.search import SearchQuery, SearchResult, SearchBatch, SearchStrategy
from ..models.driver import DriverInfo, DriverStatus
from ..config.settings import EnterpriseSettings


class SearchService:
    """Service for executing searches against Windows Update Catalog."""
    
    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.base_url = "https://catalog.update.microsoft.com"
        self.session: Optional[httpx.AsyncClient] = None
        self._rate_limiter = asyncio.Semaphore(settings.search.concurrent_queries)
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.session = httpx.AsyncClient(
            timeout=httpx.Timeout(self.settings.search.timeout_seconds),
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.aclose()
    
    async def execute_query(self, query: SearchQuery) -> SearchResult:
        """Execute a single search query."""
        if not self.session:
            raise RuntimeError("SearchService must be used as async context manager")
        
        query.mark_started()
        
        try:
            async with self._rate_limiter:
                drivers = await self._search_catalog(query.query_string)
                
                # Calculate duration
                duration = (datetime.now() - query.executed_at).total_seconds()
                query.mark_completed(len(drivers), len(drivers), duration)
                
                # Create search result
                result = SearchResult(
                    query=query,
                    drivers=drivers,
                    total_results=len(drivers),
                    driver_results=len(drivers),
                    fetch_details=self.settings.search.fetch_download_urls
                )
                
                # Fetch download URLs if enabled
                if self.settings.search.fetch_download_urls:
                    await self._fetch_download_urls(result.drivers)
                
                return result
                
        except Exception as e:
            query.mark_failed(str(e))
            return SearchResult(
                query=query,
                drivers=[],
                total_results=0,
                driver_results=0
            )
    
    async def execute_batch(self, batch: SearchBatch) -> SearchBatch:
        """Execute a batch of search queries."""
        batch.start_batch()
        
        try:
            # Execute queries with concurrency control
            semaphore = asyncio.Semaphore(self.settings.search.concurrent_queries)
            
            async def execute_with_limit(query: SearchQuery) -> SearchResult:
                async with semaphore:
                    result = await self.execute_query(query)
                    # Add rate limiting delay
                    await asyncio.sleep(self.settings.search.rate_limit_delay)
                    return result
            
            # Execute all queries
            tasks = [execute_with_limit(query) for query in batch.queries]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for result in results:
                if isinstance(result, SearchResult):
                    batch.add_result(result)
                elif isinstance(result, Exception):
                    # Create failed result
                    failed_result = SearchResult(
                        query=SearchQuery(query_string="failed", search_type="generic"),
                        drivers=[],
                        total_results=0,
                        driver_results=0
                    )
                    batch.add_result(failed_result)
            
            batch.complete_batch()
            return batch
            
        except Exception as e:
            batch.complete_batch()
            raise e
    
    async def _search_catalog(self, query_string: str) -> List[DriverInfo]:
        """Search the Windows Update Catalog for drivers."""
        search_url = f"{self.base_url}/Search.aspx"
        
        # Initial search request
        response = await self.session.get(search_url, params={"q": query_string})
        response.raise_for_status()
        
        # Parse search results
        tree = html.fromstring(response.content)
        drivers = []
        
        # Find update rows
        rows = tree.xpath("//table[@id='ctl00_catalogBody_updateMatches']//tr[position()>1]")
        
        for row in rows:
            try:
                driver = await self._parse_driver_row(row, query_string)
                if driver:
                    drivers.append(driver)
            except Exception:
                # Log error but continue processing
                continue
        
        return drivers
    
    async def _parse_driver_row(self, row, query_string: str) -> Optional[DriverInfo]:
        """Parse a driver row from search results."""
        try:
            cells = row.xpath(".//td")
            if len(cells) < 6:
                return None
            
            # Extract basic information
            title_cell = cells[1]
            title_link = title_cell.xpath(".//a")
            if not title_link:
                return None
            
            title = title_link[0].text_content().strip()
            
            # Extract update ID from onclick
            onclick = title_link[0].get("onclick", "")
            update_id_match = re.search(r"goToDetails\(['\"]([^'\"]*)['\"]", onclick)
            if not update_id_match:
                return None
            
            update_id = update_id_match.group(1)
            
            # Extract other fields
            products = cells[2].text_content().strip()
            classification = cells[3].text_content().strip()
            last_updated = cells[4].text_content().strip()
            version = cells[5].text_content().strip()
            size = cells[6].text_content().strip() if len(cells) > 6 else ""
            
            # Parse vendor and category from title
            vendor, category = self._parse_vendor_category(title)
            
            # Generate driver hash for deduplication
            driver_hash = hashlib.md5(f"{update_id}_{title}".encode()).hexdigest()
            
            return DriverInfo(
                update_id=update_id,
                title=title,
                vendor=vendor,
                category=category,
                products=products,
                classification=classification,
                last_updated=last_updated,
                version=version,
                size=size,
                driver_hash=driver_hash,
                status=DriverStatus.DISCOVERED
            )
            
        except Exception:
            return None
    
    def _parse_vendor_category(self, title: str) -> tuple[str, str]:
        """Parse vendor and category from driver title."""
        from ..constants.vendors import HARDWARE_VENDORS
        from ..constants.categories import DEVICE_CATEGORIES
        
        title_lower = title.lower()
        
        # Find vendor
        vendor = "Unknown"
        for hw_vendor in HARDWARE_VENDORS:
            if hw_vendor.lower() in title_lower:
                vendor = hw_vendor
                break
        
        # Find category
        category = "Unknown"
        for cat_name, keywords in DEVICE_CATEGORIES.items():
            if any(keyword.lower() in title_lower for keyword in keywords):
                category = cat_name
                break
        
        return vendor, category
    
    async def _fetch_download_urls(self, drivers: List[DriverInfo]) -> None:
        """Fetch download URLs for drivers."""
        for driver in drivers:
            try:
                download_url = await self._get_download_url(driver.update_id)
                if download_url:
                    driver.download_url = download_url
            except Exception:
                # Continue if URL fetch fails
                continue
    
    async def _get_download_url(self, update_id: str) -> Optional[str]:
        """Get download URL for a specific update."""
        try:
            download_dialog_url = f"{self.base_url}/DownloadDialog.aspx"
            
            # POST to get download dialog
            form_data = {
                "updateIDs": f"[{{\"size\":0,\"updateID\":\"{update_id}\",\"uidInfo\":\"{update_id}\"}}]"
            }
            
            response = await self.session.post(download_dialog_url, data=form_data)
            response.raise_for_status()
            
            # Parse download URL from response
            tree = html.fromstring(response.content)
            download_links = tree.xpath("//a[contains(@href, 'download.windowsupdate.com')]")
            
            if download_links:
                return download_links[0].get("href")
            
            return None
            
        except Exception:
            return None
    
    def create_strategy(self, strategy_name: str) -> SearchStrategy:
        """Create a search strategy based on configuration."""
        from ..models.search import SearchType
        
        if strategy_name == "comprehensive":
            return SearchStrategy(
                name="Comprehensive Driver Search",
                description="Exhaustive search across all vendors and categories",
                search_types=[
                    SearchType.CLASSIFICATION,
                    SearchType.VENDOR,
                    SearchType.CATEGORY,
                    SearchType.GENERIC,
                    SearchType.LEGACY
                ],
                include_vendor_combinations=True,
                include_legacy_searches=True,
                max_queries=self.settings.search.max_queries_per_batch,
                concurrent_queries=self.settings.search.concurrent_queries,
                rate_limit_delay=self.settings.search.rate_limit_delay
            )
        elif strategy_name == "targeted":
            return SearchStrategy(
                name="Targeted Driver Search", 
                description="Focused search on priority vendors and categories",
                search_types=[
                    SearchType.CLASSIFICATION,
                    SearchType.VENDOR,
                    SearchType.CATEGORY
                ],
                include_vendor_combinations=False,
                include_legacy_searches=False,
                max_queries=100,
                concurrent_queries=self.settings.search.concurrent_queries,
                rate_limit_delay=self.settings.search.rate_limit_delay
            )
        else:
            raise ValueError(f"Unknown strategy: {strategy_name}")