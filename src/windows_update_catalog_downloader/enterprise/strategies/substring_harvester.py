"""
Substring-based exhaustive harvesting strategy.

Uses the fact that the catalog searches for substrings to dramatically
reduce the search space from billions to thousands of queries.
"""

import itertools
from collections.abc import Generator


class SubstringHarvester:
    """Generate substring queries for exhaustive catalog coverage."""

    @staticmethod
    def generate_hex_patterns(length: int = 4) -> Generator[str, None, None]:
        """
        Generate all possible hex patterns of given length.

        Args:
            length: Pattern length (3 = 4,096 queries, 4 = 65,536 queries)

        Yields:
            Hex pattern strings like "8e1f", "0000", "ffff"
        """
        hex_chars = '0123456789abcdef'

        for pattern in itertools.product(hex_chars, repeat=length):
            yield ''.join(pattern)

    @staticmethod
    def generate_numeric_patterns(length: int = 4) -> Generator[str, None, None]:
        """
        Generate numeric patterns (for KB numbers, versions, years).

        Args:
            length: Pattern length (4 = 10,000 queries)

        Yields:
            Numeric strings like "2024", "5001", "1234"
        """
        for num in range(10 ** length):
            yield str(num).zfill(length)

    @staticmethod
    def generate_alphanumeric_patterns(length: int = 3) -> Generator[str, None, None]:
        """
        Generate alphanumeric patterns.

        WARNING: 36^3 = 46,656 queries for length=3
                 36^4 = 1,679,616 queries for length=4

        Args:
            length: Pattern length (use 3 or less!)
        """
        # Lowercase only to avoid duplicates
        chars = '0123456789abcdefghijklmnopqrstuvwxyz'

        for pattern in itertools.product(chars, repeat=length):
            yield ''.join(pattern)

    @staticmethod
    def generate_year_month_patterns() -> Generator[str, None, None]:
        """
        Generate year-month patterns for date-based searching.

        Yields patterns like "2024-01", "2024-02", etc.
        ~300 queries for 25 years of months
        """
        for year in range(2000, 2026):
            for month in range(1, 13):
                # Different date formats
                yield f"{year}-{month:02d}"
                yield f"{year}/{month:02d}"
                yield f"{month:02d}/{year}"

    @staticmethod
    def generate_version_patterns() -> Generator[str, None, None]:
        """
        Generate common version number patterns.

        Yields patterns like "10.0", "27.20", "31.0"
        """
        # Common major version numbers
        for major in range(1, 50):
            yield f"{major}.0"
            yield f"{major}.1"

            # Common minor versions
            for minor in [0, 1, 10, 15, 20, 50, 100]:
                yield f"{major}.{minor}"

    @staticmethod
    def generate_kb_patterns() -> Generator[str, None, None]:
        """
        Generate KB number patterns.

        KB numbers are typically 7 digits: KB1234567
        We can search for 4-digit segments.
        """
        # Recent KB ranges (2020s)
        for prefix in range(400, 600):  # KB4xxxxxx to KB5xxxxxx
            yield f"KB{prefix}"

        # Specific year patterns
        for year in range(20, 26):  # 2020-2025
            yield f"KB50{year}"
            yield f"KB40{year}"

    @classmethod
    def calculate_search_space(cls, strategy: str = "hex4") -> dict:
        """
        Calculate the search space for different strategies.

        Returns:
            Dictionary with strategy details and estimates
        """
        strategies = {
            "hex3": {
                "generator": lambda: cls.generate_hex_patterns(3),
                "total": 16 ** 3,
                "description": "3-character hex patterns"
            },
            "hex4": {
                "generator": lambda: cls.generate_hex_patterns(4),
                "total": 16 ** 4,
                "description": "4-character hex patterns"
            },
            "numeric4": {
                "generator": lambda: cls.generate_numeric_patterns(4),
                "total": 10 ** 4,
                "description": "4-digit numbers"
            },
            "alphanum3": {
                "generator": lambda: cls.generate_alphanumeric_patterns(3),
                "total": 36 ** 3,
                "description": "3-character alphanumeric"
            },
            "dates": {
                "generator": lambda: cls.generate_year_month_patterns(),
                "total": 25 * 12 * 3,  # 25 years * 12 months * 3 formats
                "description": "Year-month patterns"
            },
            "combined": {
                "generator": lambda: itertools.chain(
                    cls.generate_hex_patterns(3),
                    cls.generate_year_month_patterns(),
                    cls.generate_kb_patterns(),
                    cls.generate_version_patterns()
                ),
                "total": 16**3 + 900 + 200 + 500,  # Approximate
                "description": "Combined smart patterns"
            }
        }

        if strategy not in strategies:
            strategy = "hex4"

        strat = strategies[strategy]

        # Calculate time estimates
        seconds_per_query = 2  # With rate limiting
        total_seconds = strat["total"] * seconds_per_query

        return {
            "strategy": strategy,
            "description": strat["description"],
            "total_queries": strat["total"],
            "time_hours": total_seconds / 3600,
            "time_days": total_seconds / 86400,
            "results_per_query": 25,  # Observed max
            "max_possible_results": strat["total"] * 25,
            "storage_estimate_gb": (strat["total"] * 25 * 50) / 1024,  # Assume 50MB avg
        }

    @classmethod
    def generate_exhaustive_queries(
        cls,
        use_hex: bool = True,
        hex_length: int = 3,
        use_dates: bool = True,
        use_kb: bool = True,
        use_versions: bool = True,
        max_queries: int = 10000
    ) -> list[str]:
        """
        Generate exhaustive query list using substring matching.

        This is MUCH more efficient than blind enumeration!

        Args:
            use_hex: Include hex patterns (for GUIDs)
            hex_length: Length of hex patterns (3 or 4 recommended)
            use_dates: Include date patterns
            use_kb: Include KB number patterns
            use_versions: Include version patterns
            max_queries: Maximum queries to generate

        Returns:
            List of query strings
        """
        generators = []

        if use_hex:
            generators.append(cls.generate_hex_patterns(hex_length))

        if use_dates:
            generators.append(cls.generate_year_month_patterns())

        if use_kb:
            generators.append(cls.generate_kb_patterns())

        if use_versions:
            generators.append(cls.generate_version_patterns())

        queries = []
        for query in itertools.chain(*generators):
            queries.append(query)
            if len(queries) >= max_queries:
                break

        return queries


def demonstrate_substring_efficiency():
    """Show how substring matching makes exhaustive harvesting feasible."""

    print("Substring-Based Exhaustive Harvesting")
    print("=" * 60)
    print()

    harvester = SubstringHarvester()

    # Show different strategies
    strategies = ["hex3", "hex4", "numeric4", "dates", "combined"]

    print("Strategy Comparison:")
    print("-" * 60)

    for strategy in strategies:
        stats = harvester.calculate_search_space(strategy)
        print(f"\n{stats['description']}:")
        print(f"  Total queries: {stats['total_queries']:,}")
        print(f"  Time estimate: {stats['time_hours']:.1f} hours ({stats['time_days']:.1f} days)")
        print(f"  Max results: {stats['max_possible_results']:,}")
        print(f"  Storage estimate: {stats['storage_estimate_gb']:.1f} GB")

    print("\n" + "=" * 60)
    print("Recommendation: Use 'hex3' strategy for exhaustive coverage")
    print("  - Only 4,096 queries (vs billions with naive approach)")
    print("  - ~2.3 hours with rate limiting")
    print("  - Will find ALL drivers with GUIDs")
    print()
    print("This is actually feasible for exhaustive harvesting!")


if __name__ == "__main__":
    demonstrate_substring_efficiency()

    # Generate sample queries
    print("\nSample queries from hex3 pattern:")
    print("-" * 40)
    harvester = SubstringHarvester()

    for i, query in enumerate(harvester.generate_hex_patterns(3)):
        if i < 10:
            print(f"  {query}")
        elif i == 10:
            print(f"  ... ({16**3 - 10} more)")
            break
