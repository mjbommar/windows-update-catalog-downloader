"""
Search pattern constants for comprehensive driver discovery.

Defines search strategies and query patterns for exhaustive driver harvesting.
"""

from typing import Dict, List

# Generic driver search patterns
GENERIC_PATTERNS = [
    "driver",
    "drivers", 
    "device driver",
    "Windows driver",
    "hardware driver",
    "system driver",
    "device"
]

# Classification-based search patterns
CLASSIFICATION_PATTERNS = [
    "Drivers (Video)",
    "Drivers (Audio)", 
    "Drivers (Network)",
    "Drivers (Other Hardware)",
    "Drivers (Storage)",
    "Drivers (System)",
    "Drivers (Input)",
    "Hardware - Video",
    "Hardware - Audio",
    "Hardware - Network", 
    "Hardware - Other",
    "Hardware - Storage"
]

# OEM model patterns (for acquisition hardware diversity)
OEM_MODEL_PATTERNS = {
    "Dell": [
        "Latitude", "OptiPlex", "Precision", "Inspiron", "Vostro",
        "PowerEdge", "Alienware", "XPS", "Dimension"
    ],
    "HP": [
        "ProBook", "EliteBook", "Pavilion", "Omen", "Envy", 
        "Compaq", "Presario", "ProLiant", "WorkStation"
    ],
    "Lenovo": [
        "ThinkPad", "ThinkCentre", "IdeaPad", "Legion", "Yoga",
        "ThinkStation", "ThinkServer"
    ],
    "ASUS": [
        "ROG", "ZenBook", "VivoBook", "Transformer", "Republic of Gamers",
        "PRIME", "TUF", "ProArt"
    ],
    "Acer": [
        "Predator", "Aspire", "TravelMate", "Extensa", "Swift",
        "Spin", "Nitro"
    ],
    "MSI": [
        "Gaming", "Creator", "Business", "Workstation", "Modern"
    ],
    "Sony": [
        "VAIO", "PlayStation"  # Legacy systems
    ],
    "Toshiba": [
        "Satellite", "Portégé", "Tecra", "Qosmio"  # Legacy
    ],
    "IBM": [
        "ThinkPad", "ThinkCentre", "xSeries", "pSeries"  # Legacy
    ]
}

# Hardware component patterns
COMPONENT_PATTERNS = {
    "Audio": [
        "Audio", "Sound", "Realtek Audio", "Intel Audio", "Creative",
        "HD Audio", "Sound Blaster", "AC97", "HDA", "Codec"
    ],
    "Graphics": [
        "Graphics", "Display", "Video", "Intel HD", "Intel Graphics",
        "NVIDIA", "AMD", "Radeon", "GeForce", "GTX", "RTX", "Quadro"
    ],
    "Network": [
        "Network", "Ethernet", "WiFi", "Wireless", "LAN", "Broadcom",
        "Intel Network", "Realtek Network", "802.11", "Gigabit"
    ],
    "Storage": [
        "Storage", "SATA", "NVMe", "AHCI", "Intel RST", "RAID",
        "SSD", "Hard Drive", "Mass Storage"
    ],
    "Input": [
        "Mouse", "Keyboard", "Touchpad", "HID", "Synaptics", "Elan",
        "Alps", "Pointing Device", "Touch"
    ],
    "USB": [
        "USB", "USB 3.0", "USB 3.1", "USB-C", "xHCI", "USB Controller"
    ],
    "Bluetooth": [
        "Bluetooth", "Intel Bluetooth", "Broadcom Bluetooth", "BT"
    ],
    "Chipset": [
        "Chipset", "Intel Chipset", "AMD Chipset", "Management Engine"
    ]
}

# Date-based patterns for recent updates
DATE_PATTERNS = [
    "2024-01", "2024-02", "2024-03", "2024-04", "2024-05", "2024-06",
    "2024-07", "2024-08", "2024-09", "2024-10", "2024-11", "2024-12",
    "2023-01", "2023-02", "2023-03", "2023-04", "2023-05", "2023-06",
    "2023-07", "2023-08", "2023-09", "2023-10", "2023-11", "2023-12",
    "cumulative", "security update", "feature update"
]

# Legacy system patterns (for older acquisitions)
LEGACY_PATTERNS = [
    "Windows 7", "Windows 8", "Windows 8.1", "Windows XP",
    "Legacy", "Compatible", "Migration", "Upgrade"
]

# Architecture patterns
ARCHITECTURE_PATTERNS = [
    "x64", "x86", "ARM64", "ARM", "64-bit", "32-bit", "AMD64", "IA64"
]

# Complete search pattern collection
SEARCH_PATTERNS: Dict[str, List[str]] = {
    "generic": GENERIC_PATTERNS,
    "classification": CLASSIFICATION_PATTERNS,
    "oem_models": [model for models in OEM_MODEL_PATTERNS.values() for model in models],
    "components": [comp for comps in COMPONENT_PATTERNS.values() for comp in comps],
    "dates": DATE_PATTERNS,
    "legacy": LEGACY_PATTERNS,
    "architecture": ARCHITECTURE_PATTERNS,
}

# Search strategies configuration
SEARCH_STRATEGIES: Dict[str, Dict] = {
    "exhaustive": {
        "description": "Comprehensive search across all patterns",
        "patterns": list(SEARCH_PATTERNS.keys()),
        "vendor_combinations": True,
        "model_combinations": True,
        "estimated_queries": 500,
        "estimated_time_hours": 6
    },
    
    "standard": {
        "description": "Standard enterprise search",
        "patterns": ["generic", "classification", "components"],
        "vendor_combinations": True,
        "model_combinations": False,
        "estimated_queries": 200,
        "estimated_time_hours": 3
    },
    
    "targeted": {
        "description": "Focused search for specific hardware",
        "patterns": ["classification", "components"],
        "vendor_combinations": False,
        "model_combinations": False,
        "estimated_queries": 100,
        "estimated_time_hours": 1
    },
    
    "legacy_focused": {
        "description": "Focus on legacy hardware from acquisitions",
        "patterns": ["legacy", "oem_models", "generic"],
        "vendor_combinations": True,
        "model_combinations": True,
        "estimated_queries": 150,
        "estimated_time_hours": 2
    },
    
    "recent_only": {
        "description": "Focus on recent updates and drivers",
        "patterns": ["dates", "classification"],
        "vendor_combinations": False,
        "model_combinations": False,
        "estimated_queries": 75,
        "estimated_time_hours": 1
    }
}

# Priority ordering for search execution
SEARCH_PRIORITY_ORDER = [
    # High priority - core system drivers
    "Intel", "AMD", "NVIDIA", "Microsoft",
    "Graphics", "Audio", "Network", "Storage",
    
    # Medium priority - common hardware
    "Dell", "HP", "Lenovo", "ASUS", "Realtek", "Broadcom",
    "USB", "Bluetooth", "Chipset", "Input",
    
    # Lower priority - specialized/legacy
    "Wacom", "Creative", "Legacy", "Serial"
]

def generate_vendor_queries(vendors: List[str]) -> List[str]:
    """Generate search queries for specific vendors."""
    queries = []
    for vendor in vendors:
        queries.extend([
            vendor,
            f"{vendor} driver",
            f"{vendor} Corporation", 
            f"{vendor} Inc"
        ])
    return queries

def generate_component_queries(components: Dict[str, List[str]]) -> List[str]:
    """Generate search queries for hardware components."""
    queries = []
    for category, keywords in components.items():
        queries.extend(keywords)
    return queries

def generate_combination_queries(vendors: List[str], components: List[str], limit: int = 50) -> List[str]:
    """Generate vendor + component combination queries."""
    queries = []
    count = 0
    
    for vendor in vendors[:10]:  # Limit vendors to prevent explosion
        for component in components[:5]:  # Limit components
            if count >= limit:
                break
            queries.append(f"{vendor} {component}")
            count += 1
            
    return queries