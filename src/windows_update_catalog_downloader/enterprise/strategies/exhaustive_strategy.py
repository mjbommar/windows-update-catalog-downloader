"""
Exhaustive search strategies for complete catalog harvesting.

WARNING: These strategies will generate MILLIONS of queries.
Use with extreme caution and respect rate limits!
"""

import itertools
from collections.abc import Generator
from datetime import date, timedelta


class ExhaustiveHarvester:
    """Generate exhaustive search queries for complete catalog coverage."""

    @staticmethod
    def generate_kb_queries(start: int = 1000000, end: int = 9999999) -> Generator[str, None, None]:
        """
        Generate all possible KB article queries.

        WARNING: This generates ~9 million queries!
        """
        for kb_num in range(start, end + 1):
            yield f"KB{kb_num}"

    @staticmethod
    def generate_date_queries(
        start_date: date = date(2000, 1, 1),
        end_date: date | None = None
    ) -> Generator[str, None, None]:
        """
        Generate queries for every date.

        ~9000 queries for 25 years of dates.
        """
        if end_date is None:
            end_date = date.today()

        current = start_date
        while current <= end_date:
            # Multiple date formats Microsoft uses
            yield current.strftime("%m/%d/%Y")  # 01/15/2025
            yield current.strftime("%Y-%m-%d")  # 2025-01-15
            yield current.strftime("%B %d, %Y")  # January 15, 2025
            yield current.strftime("%Y.%m.%d")  # 2025.01.15

            current += timedelta(days=1)

    @staticmethod
    def generate_hardware_id_queries() -> Generator[str, None, None]:
        """
        Generate PCI hardware ID queries.

        WARNING: This generates 4+ BILLION queries (65536 * 65536)!
        Only use with filtering!
        """
        # Known vendor IDs to limit scope
        known_vendors = [
            0x8086,  # Intel
            0x10DE,  # NVIDIA
            0x1002,  # AMD/ATI
            0x10EC,  # Realtek
            0x14E4,  # Broadcom
            0x1969,  # Atheros
            0x168C,  # Qualcomm Atheros
            0x1B21,  # ASMedia
            0x1022,  # AMD
            0x1106,  # VIA
        ]

        for vendor_id in known_vendors:
            # Common device ID ranges
            for device_id in range(0x0000, 0x0100):  # First 256 devices
                yield f"PCI\\VEN_{vendor_id:04X}&DEV_{device_id:04X}"

            # Known high-usage ranges
            for device_id in range(0x1000, 0x1100):  # Common graphics
                yield f"PCI\\VEN_{vendor_id:04X}&DEV_{device_id:04X}"

            for device_id in range(0x8000, 0x8100):  # Common network
                yield f"PCI\\VEN_{vendor_id:04X}&DEV_{device_id:04X}"

    @staticmethod
    def generate_version_queries() -> Generator[str, None, None]:
        """
        Generate version number queries.

        Common driver version patterns.
        """
        # Major.Minor.Build.Revision patterns
        for major in range(1, 40):  # Major versions 1-39
            for minor in range(0, 20):  # Minor versions 0-19
                # Common patterns
                yield f"{major}.{minor}.0.0"
                yield f"{major}.{minor}.1.0"
                yield f"{major}.{minor}.100.0"
                yield f"{major}.{minor}.1000.0"

                # Date-based versions
                for year in range(2015, 2026):
                    yield f"{major}.{minor}.{year-2000}.0"

    @staticmethod
    def generate_guid_patterns() -> Generator[str, None, None]:
        """
        Generate GUID search patterns.

        Note: Full GUID space is impossibly large (2^128).
        This generates patterns based on observed Microsoft GUIDs.
        """
        # Microsoft often uses certain prefixes
        prefixes = [
            "8e1f9854",
            "be221042",
            "f58e5a21",
            "bd854984",
            "68965f01",
            "e9e6ba31",
        ]

        # Common suffixes observed
        suffixes = [
            "0000-0000-0000-000000000000",
            "1111-1111-1111-111111111111",
            "dead-beef-dead-beefdeadbeef",
        ]

        for prefix in prefixes:
            for suffix in suffixes:
                # Generate plausible GUIDs
                for middle in range(0x0000, 0x0100):
                    yield f"{prefix}-{middle:04x}-{suffix[:4]}-{suffix[5:]}"

    @staticmethod
    def generate_size_queries() -> Generator[str, None, None]:
        """
        Generate queries based on file sizes.

        Drivers often have specific size ranges.
        """
        # Common size values
        sizes = [
            "100 KB", "200 KB", "500 KB",
            "1 MB", "2 MB", "5 MB", "10 MB",
            "20 MB", "50 MB", "100 MB",
            "200 MB", "500 MB", "1 GB"
        ]

        for size in sizes:
            yield f"driver {size}"
            yield f"size:{size}"

    @staticmethod
    def generate_manufacturer_model_combinations() -> Generator[str, None, None]:
        """
        Generate all manufacturer/model combinations.
        """
        manufacturers = [
            "Dell", "HP", "Lenovo", "ASUS", "Acer",
            "MSI", "Gigabyte", "Intel", "AMD", "NVIDIA"
        ]

        model_patterns = [
            "Latitude", "Inspiron", "OptiPlex", "Precision",
            "ProBook", "EliteBook", "Pavilion", "ThinkPad",
            "IdeaPad", "ROG", "TUF", "Aspire", "Predator"
        ]

        for manufacturer in manufacturers:
            for model in model_patterns:
                yield f"{manufacturer} {model}"
                yield f"{manufacturer} {model} driver"

    @classmethod
    def generate_all_queries(
        cls,
        include_kb: bool = False,  # 9M queries
        include_dates: bool = True,  # 36K queries
        include_hardware: bool = False,  # 100K+ queries
        include_versions: bool = True,  # 30K queries
        include_guids: bool = False,  # Millions
        max_queries: int = 100000
    ) -> list[str]:
        """
        Generate exhaustive query list.

        WARNING: Can generate MILLIONS of queries!
        Use max_queries to limit.
        """
        all_queries = []

        generators = []

        if include_dates:
            generators.append(cls.generate_date_queries())

        if include_versions:
            generators.append(cls.generate_version_queries())

        if include_hardware:
            generators.append(cls.generate_hardware_id_queries())

        if include_kb:
            generators.append(cls.generate_kb_queries())

        if include_guids:
            generators.append(cls.generate_guid_patterns())

        # Always include basic patterns
        generators.append(cls.generate_manufacturer_model_combinations())
        generators.append(cls.generate_size_queries())

        # Interleave queries from all generators
        for query in itertools.chain(*generators):
            all_queries.append(query)
            if len(all_queries) >= max_queries:
                break

        return all_queries


def estimate_catalog_size():
    """
    Estimate the total size of the Windows Update Catalog.

    Based on observed patterns and Microsoft's numbering schemes.
    """
    estimates = {
        "KB Articles": 9_000_000,  # KB1000000 to KB9999999
        "Hardware IDs": 4_294_967_296,  # 65536 vendors * 65536 devices
        "GUIDs": 2**128,  # Theoretical GUID space
        "Date combinations": 9_125,  # 25 years of daily updates
        "Version patterns": 1_000_000,  # Conservative estimate

        # Realistic estimate based on:
        # - Microsoft's actual catalog size
        # - ~20 years of Windows updates
        # - Thousands of hardware vendors
        "Realistic Total": 500_000,  # Actual unique drivers
    }

    print("Windows Update Catalog Size Estimates:")
    print("-" * 50)

    for category, count in estimates.items():
        formatted = f"{count:,.0f} (effectively infinite)" if count > 1000000000 else f"{count:,}"
        print(f"{category:20} : {formatted}")

    print("\nConclusion:")
    print("Full enumeration would require hundreds of millions of queries.")
    print("Microsoft likely has ~500,000 unique drivers in the catalog.")
    print("Smart filtering and targeting is essential!")


# Example usage
if __name__ == "__main__":
    # Show scale of the problem
    estimate_catalog_size()

    # Generate a reasonable subset
    harvester = ExhaustiveHarvester()

    print("\nGenerating sample queries...")

    # Just dates for last month (reasonable)
    recent_dates = list(harvester.generate_date_queries(
        start_date=date.today() - timedelta(days=30),
        end_date=date.today()
    ))
    print(f"Last 30 days: {len(recent_dates)} queries")

    # Common hardware IDs (filtered)
    hardware_ids = list(itertools.islice(
        harvester.generate_hardware_id_queries(),
        1000
    ))
    print(f"First 1000 hardware IDs: {len(hardware_ids)} queries")

    # Would need millions of queries for true exhaustive search!
