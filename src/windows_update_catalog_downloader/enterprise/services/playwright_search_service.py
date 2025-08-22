"""
Playwright-based search service for Windows Update Catalog.

Replaces the failed HTTP-based approach with proper browser automation.
"""

import asyncio
import hashlib
import re
from datetime import datetime
from typing import List, Optional
from urllib.parse import quote

from playwright.async_api import async_playwright, Browser, Page

from ..models.search import SearchQuery, SearchResult, SearchBatch, SearchStrategy
from ..models.driver import DriverInfo, DriverType, DriverStatus
from ..config.settings import EnterpriseSettings
from ..exceptions import SearchError


class PlaywrightSearchService:
    """Browser automation-based service for executing searches against Windows Update Catalog."""
    
    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.base_url = "https://catalog.update.microsoft.com"
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self._rate_limiter = asyncio.Semaphore(settings.search.concurrent_queries)
    
    async def __aenter__(self):
        """Async context manager entry."""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']  # Better for containers
        )
        self.page = await self.browser.new_page()
        
        # Set user agent
        await self.page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.page:
            await self.page.close()
        if self.browser:
            await self.browser.close()
        if hasattr(self, 'playwright'):
            await self.playwright.stop()
    
    async def execute_query(self, query: SearchQuery) -> SearchResult:
        """Execute a single search query using Playwright."""
        if not self.page:
            raise RuntimeError("PlaywrightSearchService must be used as async context manager")
        
        query.mark_started()
        
        try:
            async with self._rate_limiter:
                drivers = await self._search_catalog_browser(query.query_string)
                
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
                if self.settings.search.fetch_download_urls and drivers:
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
            # Execute queries sequentially to avoid overwhelming Microsoft
            for query in batch.queries:
                result = await self.execute_query(query)
                batch.add_result(result)
                
                # Rate limiting delay between queries
                if self.settings.search.rate_limit_delay > 0:
                    await asyncio.sleep(self.settings.search.rate_limit_delay)
            
            batch.complete_batch()
            return batch
            
        except Exception as e:
            batch.complete_batch()
            raise e
    
    async def _search_catalog_browser(self, query_string: str) -> List[DriverInfo]:
        """Search the Windows Update Catalog using browser automation."""
        search_url = f"{self.base_url}/Search.aspx"
        
        try:
            # Navigate to search with query
            encoded_query = quote(query_string)
            full_url = f"{search_url}?q={encoded_query}"
            
            await self.page.goto(
                full_url, 
                timeout=self.settings.search.timeout_seconds * 1000,
                wait_until='networkidle'
            )
            
            # Wait for results table to load
            try:
                await self.page.wait_for_selector('#ctl00_catalogBody_updateMatches', timeout=10000)
            except Exception:
                # Table might not exist if no results
                return []
            
            # Parse results from the table
            drivers = await self._parse_results_table()
            
            return drivers
            
        except Exception as e:
            raise SearchError(f"Browser search failed: {e}", query_string)
    
    async def _parse_results_table(self) -> List[DriverInfo]:
        """Parse drivers from the results table."""
        drivers = []
        
        try:
            # Get all rows from results table (skip header row)
            rows = await self.page.query_selector_all('#ctl00_catalogBody_updateMatches tr')
            
            for i, row in enumerate(rows[1:], 1):  # Skip header row
                try:
                    driver = await self._parse_driver_row(row, i)
                    if driver:
                        drivers.append(driver)
                except Exception as e:
                    # Log error but continue processing other rows
                    print(f"Warning: Failed to parse row {i}: {e}")
                    continue
            
        except Exception as e:
            raise SearchError(f"Failed to parse results table: {e}")
        
        return drivers
    
    async def _parse_driver_row(self, row, row_index: int) -> Optional[DriverInfo]:
        """Parse a single driver row from the results table."""
        try:
            cells = await row.query_selector_all('td')
            
            if len(cells) < 6:
                return None
            
            # Extract title and update ID from cell 1 (title cell)
            title_cell = cells[1]
            title_link = await title_cell.query_selector('a')
            
            if not title_link:
                return None
            
            title = await title_link.inner_text()
            title = title.strip()
            
            if not title:
                return None
            
            # Extract update ID from onclick attribute
            onclick = await title_link.get_attribute('onclick') or ""
            update_id_match = re.search(r"goToDetails\(['\"]([^'\"]*)['\"]", onclick)
            
            if not update_id_match:
                return None
            
            update_id = update_id_match.group(1)
            
            # Extract other fields from remaining cells
            products = await cells[2].inner_text() if len(cells) > 2 else ""
            classification = await cells[3].inner_text() if len(cells) > 3 else ""
            last_updated = await cells[4].inner_text() if len(cells) > 4 else ""
            version = await cells[5].inner_text() if len(cells) > 5 else ""
            size = await cells[6].inner_text() if len(cells) > 6 else ""
            
            # Clean up extracted text
            products = products.strip()
            classification = classification.strip()
            last_updated = last_updated.strip()
            version = version.strip()
            size = size.strip()
            
            # Parse vendor and category from title
            vendor, category = self._parse_vendor_category(title)
            
            # Generate driver hash for deduplication
            driver_hash = hashlib.md5(f"{update_id}_{title}".encode()).hexdigest()
            
            # Determine driver type from title/classification
            driver_type = self._determine_driver_type(title, classification)
            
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
                driver_type=driver_type,
                status=DriverStatus.DISCOVERED
            )
            
        except Exception as e:
            print(f"Error parsing driver row {row_index}: {e}")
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
        
        # Additional vendor detection patterns
        if "intel" in title_lower:
            vendor = "Intel"
        elif "nvidia" in title_lower or "geforce" in title_lower:
            vendor = "NVIDIA"
        elif "amd" in title_lower or "radeon" in title_lower:
            vendor = "AMD"
        elif "realtek" in title_lower:
            vendor = "Realtek"
        elif "microsoft" in title_lower:
            vendor = "Microsoft"
        
        # Find category
        category = "Unknown"
        for cat_name, keywords in DEVICE_CATEGORIES:
            if any(keyword.lower() in title_lower for keyword in keywords):
                category = cat_name
                break
        
        # Additional category detection patterns
        if any(word in title_lower for word in ["graphics", "display", "video", "vga"]):
            category = "Graphics"
        elif any(word in title_lower for word in ["audio", "sound"]):
            category = "Audio"
        elif any(word in title_lower for word in ["network", "ethernet", "wifi", "wireless"]):
            category = "Network"
        elif any(word in title_lower for word in ["usb", "controller"]):
            category = "USB"
        elif any(word in title_lower for word in ["chipset", "management engine"]):
            category = "Chipset"
        
        return vendor, category
    
    def _determine_driver_type(self, title: str, classification: str) -> DriverType:
        """Determine driver file type from title and classification."""
        title_lower = title.lower()
        class_lower = classification.lower()
        
        # Most Windows drivers are CAB files
        if any(word in title_lower for word in ["driver", "drivers"]):
            return DriverType.CAB
        
        # Some system updates are MSU
        if any(word in class_lower for word in ["update", "cumulative", "security"]):
            return DriverType.MSU
        
        return DriverType.CAB  # Default assumption
    
    async def _fetch_download_urls(self, drivers: List[DriverInfo]) -> None:
        """Fetch download URLs for drivers using browser automation."""
        for driver in drivers[:5]:  # Limit to first 5 to avoid overloading
            try:
                download_url = await self._get_download_url(driver.update_id)
                if download_url:
                    driver.download_url = download_url
            except Exception as e:
                print(f"Warning: Failed to get download URL for {driver.update_id}: {e}")
                continue
    
    async def _get_download_url(self, update_id: str) -> Optional[str]:
        """Get download URL for a specific update using browser automation."""
        try:
            # Find the download button by update_id (it's an input with the update_id as its ID)
            download_button = await self.page.query_selector(f'input[id="{update_id}"][type="button"]')
            
            if not download_button:
                return None
            
            # Click the download button - this opens DownloadDialog.aspx in new page
            await download_button.click()
            
            # Wait for the download dialog page to open
            await self.page.wait_for_timeout(2000)
            
            # Get all pages and find the download dialog
            all_pages = self.page.context.pages
            download_page = None
            
            for p in all_pages:
                if 'DownloadDialog.aspx' in p.url:
                    download_page = p
                    break
            
            if download_page:
                # Wait for the dialog to load
                await download_page.wait_for_load_state('networkidle')
                
                # Get the page content
                content = await download_page.content()
                
                # Extract download URLs using regex
                import re
                pattern = r'https://[^\s"\';]+\.windowsupdate\.com/[^\s"\';]+\.cab'
                urls = re.findall(pattern, content)
                
                # Close the download dialog page
                await download_page.close()
                
                if urls:
                    # Return the first clean URL
                    return urls[0]
            
            return None
            
        except Exception as e:
            print(f"Warning: Failed to get download URL for {update_id}: {e}")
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
                concurrent_queries=1,  # Sequential for browser automation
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
                max_queries=50,
                concurrent_queries=1,
                rate_limit_delay=self.settings.search.rate_limit_delay
            )
        else:
            raise ValueError(f"Unknown strategy: {strategy_name}")