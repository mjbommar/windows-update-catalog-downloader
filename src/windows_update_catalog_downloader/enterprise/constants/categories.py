"""
Device category constants for driver classification.

Comprehensive categorization system for enterprise hardware diversity.
"""

from typing import Dict, List, Tuple

# Core system device categories
CORE_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Audio", [
        "Audio", "Sound", "Realtek Audio", "Intel Audio", "HD Audio",
        "Creative", "VIA Audio", "C-Media", "ESS Technology",
        "Sound Blaster", "AC97", "HDA", "Microphone", "Speaker"
    ]),
    
    ("Graphics", [
        "Display", "Video", "Graphics", "Intel HD", "Intel Graphics", 
        "NVIDIA", "AMD", "Radeon", "GeForce", "Quadro", "Tesla",
        "VGA", "SVGA", "DirectX", "OpenGL", "WDDM"
    ]),
    
    ("Network", [
        "Network", "Ethernet", "WiFi", "Wireless", "LAN", "WAN",
        "Broadcom", "Intel Network", "Realtek Network", "Atheros",
        "802.11", "Gigabit", "Fast Ethernet", "NIC"
    ]),
    
    ("Storage", [
        "Storage", "AHCI", "SATA", "IDE", "SCSI", "NVMe", "SSD", "HDD",
        "Intel RST", "RAID", "Mass Storage", "Disk Drive", "CD-ROM", "DVD"
    ]),
    
    ("Chipset", [
        "Chipset", "Intel Chipset", "AMD Chipset", "Northbridge", "Southbridge",
        "Management Engine", "Platform Controller", "PCH", "System Management"
    ])
]

# Input and interface categories
INPUT_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Input", [
        "Mouse", "Keyboard", "Touchpad", "HID", "Human Interface Device",
        "Synaptics", "Elan", "Alps", "Pointing Device", "Gaming Device"
    ]),
    
    ("Touchscreen", [
        "Touch", "Touchscreen", "Touch Screen", "Wacom", "N-trig",
        "Digitizer", "Stylus", "Multi-touch", "Pen", "Tablet"
    ]),
    
    ("USB", [
        "USB", "USB 2.0", "USB 3.0", "USB 3.1", "USB-C", "Thunderbolt",
        "xHCI", "EHCI", "OHCI", "UHCI", "USB Controller", "USB Hub"
    ]),
    
    ("Serial", [
        "Serial", "COM Port", "RS232", "RS485", "UART", "Parallel",
        "LPT", "IEEE 1394", "FireWire"
    ])
]

# Communication categories
COMMUNICATION_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Bluetooth", [
        "Bluetooth", "Intel Bluetooth", "Broadcom Bluetooth", "BT",
        "Wireless Personal Area Network", "WPAN", "BLE", "Bluetooth LE"
    ]),
    
    ("Wireless", [
        "Wireless", "WiFi", "Wi-Fi", "WLAN", "802.11", "WiMAX",
        "Cellular", "3G", "4G", "LTE", "5G", "Mobile Broadband"
    ]),
    
    ("Modem", [
        "Modem", "Dialup", "Dial-up", "56K", "V.90", "V.92",
        "Fax Modem", "Data Modem"
    ])
]

# System and security categories
SYSTEM_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Security", [
        "Security", "TPM", "Trusted Platform Module", "Fingerprint",
        "Smart Card", "Card Reader", "Biometric", "Security Device"
    ]),
    
    ("Sensor", [
        "Sensor", "Accelerometer", "Gyroscope", "Magnetometer",
        "Ambient Light", "Proximity", "Temperature", "GPS"
    ]),
    
    ("Power", [
        "Power", "Battery", "Power Management", "ACPI", "Thermal",
        "Cooling", "Fan Control", "UPS"
    ]),
    
    ("System", [
        "System", "Motherboard", "BIOS", "UEFI", "Firmware",
        "System Management", "IPMI", "BMC"
    ])
]

# Legacy and specialized categories
LEGACY_CATEGORIES: List[Tuple[str, List[str]]] = [
    ("Legacy", [
        "Legacy", "ISA", "PCI", "EISA", "VLB", "MCA",
        "Game Port", "MIDI", "Joystick"
    ]),
    
    ("Printer", [
        "Printer", "Print", "Scanner", "Imaging", "Fax",
        "All-in-One", "Multifunction", "Plotter"
    ]),
    
    ("Camera", [
        "Camera", "Webcam", "Video", "Imaging", "USB Camera",
        "IP Camera", "Security Camera", "Video Capture"
    ]),
    
    ("Card_Reader", [
        "Card Reader", "SD Card", "MMC", "CF Card", "Memory Card",
        "Flash Card", "PCMCIA", "Express Card"
    ])
]

# Complete device categories (all combined)
DEVICE_CATEGORIES = (
    CORE_CATEGORIES + 
    INPUT_CATEGORIES + 
    COMMUNICATION_CATEGORIES + 
    SYSTEM_CATEGORIES + 
    LEGACY_CATEGORIES
)

# Flatten categories for easy lookup
CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    category: keywords for category, keywords in DEVICE_CATEGORIES
}

# Windows Update Catalog classification mappings
CLASSIFICATION_MAPPINGS: Dict[str, str] = {
    "Drivers (Video)": "Graphics",
    "Drivers (Audio)": "Audio", 
    "Drivers (Network)": "Network",
    "Drivers (Storage)": "Storage",
    "Drivers (System)": "System",
    "Drivers (Input)": "Input",
    "Drivers (Other Hardware)": "Other",
    "Critical Updates": "System",
    "Security Updates": "Security",
    "Driver Sets": "System",
    "Hardware - Other": "Other",
    "Hardware - Audio": "Audio",
    "Hardware - Video": "Graphics",
    "Hardware - Network": "Network",
    "Hardware - Storage": "Storage",
}

# Priority order for category matching
CATEGORY_PRIORITY_ORDER = [
    "Graphics", "Audio", "Network", "Storage", "Chipset",
    "USB", "Bluetooth", "Input", "Touchscreen", "Security",
    "System", "Sensor", "Power", "Wireless", "Camera",
    "Card_Reader", "Printer", "Serial", "Legacy", "Other"
]

# Category aliases for flexible matching
CATEGORY_ALIASES: Dict[str, List[str]] = {
    "Graphics": ["Video", "Display", "VGA", "GPU"],
    "Audio": ["Sound", "Speaker", "Microphone"],
    "Network": ["LAN", "Ethernet", "NIC"],
    "Storage": ["Disk", "Drive", "HDD", "SSD"],
    "Input": ["HID", "Pointing", "Gaming"],
    "System": ["Motherboard", "Platform"],
    "Security": ["TPM", "Biometric"],
    "Wireless": ["WiFi", "WLAN", "Cellular"],
}

# Size categories for drivers (helps with download planning)
SIZE_CATEGORIES: Dict[str, Tuple[int, int]] = {
    "small": (0, 5),           # 0-5 MB
    "medium": (5, 50),         # 5-50 MB  
    "large": (50, 200),        # 50-200 MB
    "xlarge": (200, 1000),     # 200MB-1GB
    "huge": (1000, 10000),     # 1GB+
}

def get_size_category(size_mb: float) -> str:
    """Get size category for a driver based on size in MB."""
    for category, (min_size, max_size) in SIZE_CATEGORIES.items():
        if min_size <= size_mb < max_size:
            return category
    return "huge"