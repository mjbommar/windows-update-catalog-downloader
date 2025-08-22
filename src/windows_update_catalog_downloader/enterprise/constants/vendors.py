"""
Hardware vendor constants for enterprise environments.

Organized by vendor categories to support diverse enterprise hardware
from acquisitions, legacy systems, and current deployments.
"""

from typing import Dict, List

# Tier 1 Priority Vendors (Core enterprise hardware)
TIER_1_VENDORS = [
    "Intel",
    "AMD", 
    "NVIDIA",
    "Microsoft",
    "Realtek",
    "Broadcom",
    "Qualcomm"
]

# OEM Partners (Major system manufacturers)
OEM_VENDORS = [
    "Dell",
    "HP", 
    "Lenovo",
    "ASUS",
    "Acer",
    "MSI",
    "Sony",
    "Toshiba",
    "Fujitsu",
    "Samsung",
    "LG"
]

# Legacy Vendors (From acquisitions and older systems)
LEGACY_VENDORS = [
    "IBM",
    "Sun Microsystems", 
    "Compaq",
    "Gateway",
    "eMachines",
    "Digital Equipment",
    "3Com",
    "Nortel",
    "Xerox",
    "Wang",
    "Unisys"
]

# Specialized Hardware Vendors
SPECIALIZED_VENDORS = [
    "Wacom",
    "Logitech",
    "Creative",
    "VIA",
    "Marvell",
    "Atheros",
    "Ralink",
    "MediaTek",
    "Synaptics",
    "Elan",
    "Alps",
    "Cypress",
    "Microchip"
]

# Audio Vendors
AUDIO_VENDORS = [
    "Realtek",
    "Creative",
    "VIA",
    "Intel",
    "AMD",
    "C-Media",
    "ESS Technology",
    "Yamaha",
    "Conexant"
]

# Network Vendors
NETWORK_VENDORS = [
    "Intel",
    "Realtek", 
    "Broadcom",
    "Qualcomm",
    "Marvell",
    "Atheros",
    "Ralink",
    "MediaTek",
    "3Com",
    "Cisco"
]

# Graphics Vendors
GRAPHICS_VENDORS = [
    "NVIDIA",
    "AMD",
    "Intel",
    "ATI",
    "Matrox",
    "S3 Graphics",
    "3dfx",
    "SiS",
    "VIA"
]

# Storage Vendors
STORAGE_VENDORS = [
    "Intel",
    "AMD",
    "Marvell",
    "LSI",
    "Adaptec",
    "Promise",
    "HighPoint",
    "JMicron"
]

# Input Device Vendors
INPUT_VENDORS = [
    "Synaptics",
    "Elan",
    "Alps",
    "Wacom",
    "Logitech",
    "Microsoft",
    "Razer",
    "Corsair"
]

# Complete vendor list (all categories combined)
ALL_VENDORS = (
    TIER_1_VENDORS + 
    OEM_VENDORS + 
    LEGACY_VENDORS + 
    SPECIALIZED_VENDORS +
    AUDIO_VENDORS +
    NETWORK_VENDORS +
    GRAPHICS_VENDORS +
    STORAGE_VENDORS +
    INPUT_VENDORS
)

# Remove duplicates while preserving order
HARDWARE_VENDORS = list(dict.fromkeys(ALL_VENDORS))

# Vendor categorization for organizational purposes
VENDOR_CATEGORIES: Dict[str, List[str]] = {
    "tier_1": TIER_1_VENDORS,
    "oem": OEM_VENDORS,
    "legacy": LEGACY_VENDORS,
    "specialized": SPECIALIZED_VENDORS,
    "audio": AUDIO_VENDORS,
    "network": NETWORK_VENDORS,
    "graphics": GRAPHICS_VENDORS,
    "storage": STORAGE_VENDORS,
    "input": INPUT_VENDORS,
}

# Vendor aliases (common variations)
VENDOR_ALIASES: Dict[str, List[str]] = {
    "Intel": ["Intel Corporation", "Intel Corp", "Intel(R)"],
    "AMD": ["Advanced Micro Devices", "ATI", "ATI Technologies"],
    "NVIDIA": ["NVIDIA Corporation", "nVidia"],
    "Microsoft": ["Microsoft Corporation", "Microsoft Corp"],
    "Realtek": ["Realtek Semiconductor", "Realtek Semiconductor Corp"],
    "Broadcom": ["Broadcom Corporation", "Broadcom Inc"],
    "Dell": ["Dell Inc.", "Dell Computer Corporation"],
    "HP": ["Hewlett-Packard", "Hewlett Packard", "HP Inc"],
    "Lenovo": ["Lenovo Group", "IBM"],
    "ASUS": ["ASUSTeK Computer Inc.", "ASUSTek COMPUTER INC.", "ASUS Computer Inc"],
    "Creative": ["Creative Technology", "Creative Labs"],
    "Synaptics": ["Synaptics Incorporated"],
    "Logitech": ["Logitech Inc", "Logitech International"],
}

# Priority order for vendor matching (higher priority vendors matched first)
VENDOR_PRIORITY_ORDER = [
    "Microsoft",
    "Intel", 
    "AMD",
    "NVIDIA",
    "Dell",
    "HP",
    "Lenovo",
    "ASUS",
    "Realtek",
    "Broadcom",
] + [v for v in HARDWARE_VENDORS if v not in [
    "Microsoft", "Intel", "AMD", "NVIDIA", "Dell", "HP", "Lenovo", "ASUS", "Realtek", "Broadcom"
]]