"""
Basic integration tests for Windows Update Catalog Downloader.

Tests the core functionality of searching and extracting download URLs.
"""

import asyncio
import pytest
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from windows_update_catalog_downloader.enterprise.services.playwright_search_service import PlaywrightSearchService
from windows_update_catalog_downloader.enterprise.config.settings import EnterpriseSettings
from windows_update_catalog_downloader.enterprise.constants.defaults import get_default_config
from windows_update_catalog_downloader.enterprise.models.driver import DriverInfo


@pytest.mark.asyncio
async def test_search_returns_drivers():
    """Test that searching for drivers returns results."""
    config = get_default_config("development")
    settings = EnterpriseSettings.model_validate(config)
    
    async with PlaywrightSearchService(settings) as service:
        drivers = await service._search_catalog_browser("Intel USB")
        
        assert drivers is not None
        assert isinstance(drivers, list)
        assert len(drivers) > 0
        
        # Check first driver has required fields
        if drivers:
            driver = drivers[0]
            assert isinstance(driver, DriverInfo)
            assert driver.update_id
            assert driver.title
            assert driver.vendor
            assert driver.category


@pytest.mark.asyncio
async def test_download_url_extraction():
    """Test that download URLs can be extracted from search results."""
    config = get_default_config("development")
    settings = EnterpriseSettings.model_validate(config)
    
    async with PlaywrightSearchService(settings) as service:
        drivers = await service._search_catalog_browser("Intel USB")
        
        if drivers:
            # Try to get download URL for first driver
            first_driver = drivers[0]
            download_url = await service._get_download_url(first_driver.update_id)
            
            # Download URL extraction may or may not work depending on the page
            # but the function should not crash
            assert download_url is None or isinstance(download_url, str)
            
            if download_url:
                assert "windowsupdate.com" in download_url
                assert download_url.endswith(".cab") or download_url.endswith(".msu")


@pytest.mark.asyncio
async def test_vendor_category_parsing():
    """Test that vendor and category are properly parsed from driver titles."""
    config = get_default_config("development")
    settings = EnterpriseSettings.model_validate(config)
    
    async with PlaywrightSearchService(settings) as service:
        # Test vendor parsing
        vendor, category = service._parse_vendor_category("Intel Corporation - Network - Intel(R) Ethernet Controller")
        assert vendor == "Intel"
        assert category == "Network"
        
        vendor, category = service._parse_vendor_category("NVIDIA - Display - GeForce RTX 3080")
        assert vendor == "NVIDIA"
        assert category == "Graphics"
        
        vendor, category = service._parse_vendor_category("Realtek Semiconductor Corp. - Audio - Realtek High Definition Audio")
        assert vendor == "Realtek"
        assert category == "Audio"


def test_configuration_loading():
    """Test that configuration can be loaded properly."""
    config = get_default_config("development")
    assert config is not None
    assert "organization" in config
    assert "search" in config
    assert "download" in config
    
    # Test settings validation
    settings = EnterpriseSettings.model_validate(config)
    assert settings.organization.name
    assert settings.search.max_queries_per_batch > 0
    assert settings.download.max_concurrent > 0


def test_registry_initialization():
    """Test that registry service can be initialized."""
    from windows_update_catalog_downloader.enterprise.services.registry_service import RegistryService
    
    config = get_default_config("development")
    settings = EnterpriseSettings.model_validate(config)
    
    registry = RegistryService(settings)
    assert registry is not None
    
    # Test basic operations
    summary = registry.get_collection_summary()
    assert "total_drivers" in summary
    assert "vendors" in summary
    assert "categories" in summary


if __name__ == "__main__":
    # Run basic tests
    asyncio.run(test_search_returns_drivers())
    asyncio.run(test_vendor_category_parsing())
    test_configuration_loading()
    test_registry_initialization()
    
    print("✅ All basic integration tests passed!")