"""Common driver parsing utilities."""

from ..constants.categories import DEVICE_CATEGORIES
from ..constants.vendors import HARDWARE_VENDORS
from ..models.driver import DriverType


def parse_vendor_category(title: str) -> tuple[str, str]:
    """Parse vendor and category from driver title.

    Args:
        title: Driver title string

    Returns:
        Tuple of (vendor, category) strings
    """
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


def determine_driver_type(title: str, classification: str) -> DriverType:
    """Determine driver file type from title and classification.

    Args:
        title: Driver title
        classification: Driver classification

    Returns:
        DriverType enum value
    """
    title_lower = title.lower()
    class_lower = classification.lower()

    # Most Windows drivers are CAB files
    if any(word in title_lower for word in ["driver", "drivers"]):
        return DriverType.CAB

    # Some system updates are MSU
    if any(word in class_lower for word in ["update", "cumulative", "security"]):
        return DriverType.MSU

    return DriverType.CAB  # Default assumption

