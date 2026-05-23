"""
Playwright-based search service for Windows Update Catalog.

Replaces the failed HTTP-based approach with proper browser automation.
"""

import asyncio
import hashlib
import os
import re
from datetime import datetime
from urllib.parse import quote

from playwright.async_api import Browser, Page, async_playwright

from ..config.settings import EnterpriseSettings
from ..exceptions import SearchError
from ..models.driver import DriverInfo, DriverStatus
from ..models.search import SearchBatch, SearchQuery, SearchResult, SearchStrategy
from ..utils.driver_parsing import determine_driver_type, parse_vendor_category


class PlaywrightSearchService:
    """Browser automation-based service for executing searches against Windows Update Catalog."""

    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.base_url = "https://catalog.update.microsoft.com"
        self.browser: Browser | None = None
        self.page: Page | None = None
        self._rate_limiter = asyncio.Semaphore(settings.search.concurrent_queries)

    async def __aenter__(self):
        """Async context manager entry."""
        self.playwright = await async_playwright().start()

        # Allow callers (or the environment) to point at a system Chromium when
        # Playwright's bundled download is unavailable. Order of precedence:
        #   1. settings.search.browser_executable_path
        #   2. WUCD_BROWSER_EXECUTABLE_PATH env var
        executable_path = (
            self.settings.search.browser_executable_path
            or os.environ.get("WUCD_BROWSER_EXECUTABLE_PATH")
        )

        launch_kwargs: dict = {
            "headless": True,
            "args": ['--no-sandbox', '--disable-dev-shm-usage'],
        }
        if executable_path:
            launch_kwargs["executable_path"] = executable_path

        self.browser = await self.playwright.chromium.launch(**launch_kwargs)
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

                # URLs are now fetched during parsing while on the results page
                # No need to call _fetch_download_urls anymore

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

    async def _search_catalog_browser(self, query_string: str) -> list[DriverInfo]:
        """Search the Windows Update Catalog using browser automation."""
        search_url = f"{self.base_url}/Search.aspx"

        try:
            # Navigate to search with query
            encoded_query = quote(query_string)
            full_url = f"{search_url}?q={encoded_query}"

            print(f"  🔍 Searching for: {query_string}")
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

            # Parse ALL results from ALL pages
            all_drivers = []
            page_num = 1

            while True:
                print(f"    📄 Processing page {page_num}...")

                # Parse results from current page
                page_drivers = await self._parse_results_table()
                all_drivers.extend(page_drivers)

                if not page_drivers:
                    break

                # Check for next page button
                try:
                    next_button = await self.page.query_selector('input[value="Next"]')
                    if next_button:
                        is_disabled = await next_button.get_attribute('disabled')
                        if not is_disabled:
                            print(f"    ➡️ Found more results, going to page {page_num + 1}...")
                            await next_button.click()
                            await self.page.wait_for_load_state('networkidle')
                            await asyncio.sleep(1)  # Small delay for page to settle
                            page_num += 1
                        else:
                            break
                    else:
                        break
                except Exception:
                    break

                # Safety limit to avoid infinite loops
                if page_num > 100:
                    print("    ⚠️ Reached page limit (100), stopping pagination")
                    break

            print(f"    ✅ Found {len(all_drivers)} drivers across {page_num} page(s)")
            return all_drivers

        except Exception as e:
            raise SearchError(f"Browser search failed: {e}", query_string) from e

    async def _parse_results_table(self) -> list[DriverInfo]:
        """Parse drivers from the results table."""
        drivers = []

        try:
            # Get all rows from results table (skip header row)
            rows = await self.page.query_selector_all('#ctl00_catalogBody_updateMatches tr')

            total_rows = len(rows) - 1  # Excluding header
            print(f"      🔢 Found {total_rows} drivers on this page")

            for i, row in enumerate(rows[1:], 1):  # Skip header row
                try:
                    driver = await self._parse_driver_row(row, i, total_rows)
                    if driver:
                        drivers.append(driver)
                except Exception as e:
                    # Log error but continue processing other rows
                    print(f"Warning: Failed to parse row {i}: {e}")
                    continue

        except Exception as e:
            raise SearchError(f"Failed to parse results table: {e}") from e

        return drivers

    async def _parse_driver_row(self, row, row_index: int, total_on_page: int = 25) -> DriverInfo | None:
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
            vendor, category = parse_vendor_category(title)

            # Generate driver hash for deduplication (using SHA-256 for better security)
            driver_hash = hashlib.sha256(f"{update_id}_{title}".encode()).hexdigest()

            # Determine driver type from title/classification
            driver_type = determine_driver_type(title, classification)

            # Fetch download URL if enabled (while we're still on the results page)
            download_url = None
            if self.settings.search.fetch_download_urls:
                try:
                    # Fetch URL for EVERY driver (this is what we actually want!)
                    print(f"    📥 Fetching URL for driver {row_index}/{total_on_page}: {title[:60]}...")
                    download_url = await self._get_download_url(update_id)
                    if download_url:
                        print(f"    ✅ Got URL for: {title[:60]}")
                except Exception as e:
                    print(f"    ⚠️ Failed to get URL for {title[:40]}: {e}")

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
                status=DriverStatus.DISCOVERED,
                download_url=download_url
            )

        except Exception as e:
            print(f"Error parsing driver row {row_index}: {e}")
            return None



    async def _get_all_download_urls(self, update_id: str) -> list[str]:
        """Return every payload URL surfaced for ``update_id``.

        A cumulative-update row in the catalog typically opens a download
        dialog that lists multiple files (the cumulative itself plus its SSU
        prereq, for example). Callers that need to disambiguate (e.g. pick
        the one whose filename matches a specific KB number) should use this
        method directly; ``_get_download_url`` keeps the legacy
        "return-the-first" behavior for back-compat.
        """
        try:
            download_button = await self.page.query_selector(
                f'input[id="{update_id}"][type="button"]'
            )
            if not download_button:
                return []

            await download_button.click()
            await self.page.wait_for_timeout(2000)

            download_page = None
            for p in self.page.context.pages:
                if 'DownloadDialog.aspx' in p.url:
                    download_page = p
                    break

            if not download_page:
                return []

            await download_page.wait_for_load_state('networkidle')
            content = await download_page.content()

            # Match by extension only -- Microsoft now serves payloads from
            # multiple hostnames (download.windowsupdate.com legacy,
            # catalog.sf.dl.delivery.mp.microsoft.com current).
            import re
            pattern = r'https?://[^\s"\';<>]+\.(?:cab|msu|exe|psf|msi)'
            urls = re.findall(pattern, content)

            # De-dupe while preserving order.
            seen: set[str] = set()
            urls = [u for u in urls if not (u in seen or seen.add(u))]

            await download_page.close()
            return urls

        except Exception as e:
            print(f"Warning: Failed to get download URLs for {update_id}: {e}")
            return []

    async def _get_download_url(self, update_id: str) -> str | None:
        """Get the first download URL for ``update_id`` (legacy behavior)."""
        try:
            urls = await self._get_all_download_urls(update_id)
            return urls[0] if urls else None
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
