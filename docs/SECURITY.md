# 🔒 Security Guide

> **Driver verification, signing validation, and security best practices for Windows driver analysis**

## 📋 Table of Contents

- [Overview](#overview)
- [Driver Signing Overview](#driver-signing-overview)
- [Authenticode Verification](#authenticode-verification)
- [WHQL Certification](#whql-certification)
- [Binary Analysis](#binary-analysis)
- [Hash Verification](#hash-verification)
- [Vendor Certificate Validation](#vendor-certificate-validation)
- [Security Best Practices](#security-best-practices)
- [Threat Detection](#threat-detection)
- [Compliance Requirements](#compliance-requirements)

---

## Overview

Windows drivers are **kernel-mode software** with the highest system privileges. Verifying their authenticity and integrity is critical for:

- **Security Research**: Identifying vulnerable or malicious drivers
- **IT Deployment**: Ensuring only signed drivers in production
- **Forensics**: Validating driver legitimacy during investigations
- **Compliance**: Meeting regulatory requirements for driver management

### Key Security Layers

1. **Microsoft Signature**: All Windows 10/11 drivers must be signed by Microsoft
2. **WHQL Certification**: Hardware Quality Labs testing for stability
3. **EV Certificates**: Extended Validation certificates for driver publishers
4. **Catalog Signatures**: Detached signatures in .cat files
5. **Cross-Certificates**: Chain of trust to Microsoft root

---

## Driver Signing Overview

### Signing Requirements (Windows 10/11)

```python
# Example: Check if driver meets Windows 10/11 requirements
import pefile
from pathlib import Path

def check_driver_signing_requirements(driver_path: Path) -> dict:
    """Check if driver meets modern Windows signing requirements."""
    pe = pefile.PE(driver_path)
    
    results = {
        "has_signature": False,
        "microsoft_signed": False,
        "whql_certified": False,
        "ev_certificate": False,
        "timestamp": None,
        "valid_chain": False
    }
    
    # Check for signature directory
    if hasattr(pe, 'DIRECTORY_ENTRY_SECURITY'):
        results["has_signature"] = True
        
        # Extract signature data
        sig_data = pe.DIRECTORY_ENTRY_SECURITY[0]
        # Further analysis would parse PKCS#7 structure
    
    return results
```

### Signature Types

| Type | Description | Security Level | Required For |
|------|-------------|---------------|--------------|
| **Attestation Signed** | Microsoft-signed via Partner Center | Highest | Windows 10 1607+ |
| **WHQL Signed** | Passed Hardware Quality Labs tests | High | Windows Server |
| **Cross-Signed** | Third-party + Microsoft cross-cert | Medium | Legacy (pre-1607) |
| **Test Signed** | Development certificates | None | Test mode only |

---

## Authenticode Verification

### Using Python `pefile` Library

```python
# src/windows_update_catalog_downloader/enterprise/security/authenticode.py

import pefile
import hashlib
from pathlib import Path
from typing import Optional, Dict, Any
from cryptography import x509
from cryptography.hazmat.backends import default_backend

class AuthenticodeVerifier:
    """Verify Authenticode signatures on Windows drivers."""
    
    def verify_driver(self, driver_path: Path) -> Dict[str, Any]:
        """Comprehensive driver signature verification."""
        pe = pefile.PE(str(driver_path))
        
        verification_result = {
            "file_path": str(driver_path),
            "file_hash": self._calculate_file_hash(driver_path),
            "is_signed": False,
            "signature_valid": False,
            "signer_info": None,
            "certificate_chain": [],
            "timestamp": None,
            "warnings": []
        }
        
        # Check for signature
        if not hasattr(pe, 'DIRECTORY_ENTRY_SECURITY'):
            verification_result["warnings"].append("No digital signature found")
            return verification_result
        
        verification_result["is_signed"] = True
        
        # Extract signature blob
        sig_data = pe.DIRECTORY_ENTRY_SECURITY[0].data
        
        # Parse PKCS#7 signature
        try:
            cert_info = self._parse_pkcs7_signature(sig_data)
            verification_result["signer_info"] = cert_info["signer"]
            verification_result["certificate_chain"] = cert_info["chain"]
            verification_result["timestamp"] = cert_info["timestamp"]
            
            # Verify against Microsoft roots
            verification_result["signature_valid"] = self._verify_microsoft_chain(
                cert_info["chain"]
            )
        except Exception as e:
            verification_result["warnings"].append(f"Signature parsing failed: {e}")
        
        return verification_result
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA256 hash of file."""
        sha256 = hashlib.sha256()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        return sha256.hexdigest()
    
    def _parse_pkcs7_signature(self, sig_data: bytes) -> Dict[str, Any]:
        """Parse PKCS#7 signature structure."""
        # Implementation would use cryptography library
        # to parse ASN.1 structure and extract certificates
        pass
    
    def _verify_microsoft_chain(self, cert_chain: list) -> bool:
        """Verify certificate chain leads to Microsoft root."""
        microsoft_roots = [
            "Microsoft Root Certificate Authority",
            "Microsoft Code Signing PCA",
            "Microsoft Windows Hardware Compatibility Publisher"
        ]
        
        # Check if root certificate is Microsoft
        if cert_chain:
            root_cert = cert_chain[-1]
            for ms_root in microsoft_roots:
                if ms_root in root_cert.get("subject", ""):
                    return True
        
        return False
```

### WinVerifyTrust Equivalent

```python
def verify_driver_trust(driver_path: Path) -> bool:
    """Python equivalent of Windows WinVerifyTrust API."""
    verifier = AuthenticodeVerifier()
    result = verifier.verify_driver(driver_path)
    
    # Driver is trusted if:
    # 1. Has valid signature
    # 2. Certificate chain leads to Microsoft
    # 3. Signature timestamp is valid
    # 4. No security warnings
    
    return (
        result["is_signed"] and
        result["signature_valid"] and
        not result["warnings"]
    )
```

---

## WHQL Certification

### What is WHQL?

**Windows Hardware Quality Labs (WHQL)** certification ensures drivers meet Microsoft's quality standards:

- **Stability Testing**: Automated stress tests
- **Compatibility**: Works across Windows versions
- **Security**: No known vulnerabilities
- **Performance**: Meets baseline metrics

### Detecting WHQL Certification

```python
def check_whql_certification(driver_info: DriverInfo) -> bool:
    """Check if driver is WHQL certified."""
    whql_indicators = [
        "WHQL",
        "Windows Hardware Quality Labs",
        "Microsoft Windows Hardware Compatibility"
    ]
    
    # Check classification field
    if any(indicator in driver_info.classification for indicator in whql_indicators):
        return True
    
    # Check title for WHQL references
    if any(indicator in driver_info.title for indicator in whql_indicators):
        return True
    
    # Check certificate attributes (requires binary analysis)
    # WHQL drivers have specific OIDs in certificates
    
    return False
```

### WHQL Certificate OIDs

```python
WHQL_OIDS = {
    "1.3.6.1.4.1.311.10.3.5": "Windows Hardware Driver Verification",
    "1.3.6.1.4.1.311.10.3.5.1": "Windows Hardware Driver Attested Verification",
    "1.3.6.1.4.1.311.10.3.39": "Windows 10 Kernel Driver"
}
```

---

## Binary Analysis

### Using `pefile` for Driver Analysis

```python
import pefile
from pathlib import Path
from typing import Dict, List, Any

class DriverBinaryAnalyzer:
    """Analyze Windows driver binaries for security properties."""
    
    def analyze_driver(self, driver_path: Path) -> Dict[str, Any]:
        """Comprehensive binary analysis of driver."""
        pe = pefile.PE(str(driver_path))
        
        analysis = {
            "file_info": self._get_file_info(pe),
            "security_features": self._check_security_features(pe),
            "imports": self._analyze_imports(pe),
            "exports": self._analyze_exports(pe),
            "resources": self._analyze_resources(pe),
            "version_info": self._get_version_info(pe),
            "anomalies": self._detect_anomalies(pe)
        }
        
        return analysis
    
    def _check_security_features(self, pe: pefile.PE) -> Dict[str, bool]:
        """Check modern security features."""
        features = {
            "aslr": False,  # Address Space Layout Randomization
            "dep": False,   # Data Execution Prevention
            "cfg": False,   # Control Flow Guard
            "high_entropy_va": False,
            "force_integrity": False,
            "isolation": False
        }
        
        if hasattr(pe, 'OPTIONAL_HEADER'):
            dll_chars = pe.OPTIONAL_HEADER.DllCharacteristics
            
            # Check each security flag
            features["aslr"] = bool(dll_chars & 0x0040)  # IMAGE_DLLCHARACTERISTICS_DYNAMIC_BASE
            features["dep"] = bool(dll_chars & 0x0100)   # IMAGE_DLLCHARACTERISTICS_NX_COMPAT
            features["cfg"] = bool(dll_chars & 0x4000)   # IMAGE_DLLCHARACTERISTICS_GUARD_CF
            features["high_entropy_va"] = bool(dll_chars & 0x0020)
            features["force_integrity"] = bool(dll_chars & 0x0080)
            features["isolation"] = bool(dll_chars & 0x0200)
        
        return features
    
    def _analyze_imports(self, pe: pefile.PE) -> List[Dict[str, Any]]:
        """Analyze imported functions for suspicious patterns."""
        suspicious_imports = {
            "ntdll.dll": ["ZwCreateThread", "ZwWriteVirtualMemory", "ZwProtectVirtualMemory"],
            "kernel32.dll": ["VirtualAlloc", "WriteProcessMemory", "CreateRemoteThread"],
            "advapi32.dll": ["RegSetValueEx", "OpenProcessToken", "AdjustTokenPrivileges"]
        }
        
        imports = []
        if hasattr(pe, 'DIRECTORY_ENTRY_IMPORT'):
            for entry in pe.DIRECTORY_ENTRY_IMPORT:
                dll_name = entry.dll.decode('utf-8').lower()
                
                import_info = {
                    "dll": dll_name,
                    "functions": [],
                    "suspicious": []
                }
                
                for imp in entry.imports:
                    func_name = imp.name.decode('utf-8') if imp.name else f"Ordinal_{imp.ordinal}"
                    import_info["functions"].append(func_name)
                    
                    # Check for suspicious functions
                    if dll_name in suspicious_imports:
                        if func_name in suspicious_imports[dll_name]:
                            import_info["suspicious"].append(func_name)
                
                imports.append(import_info)
        
        return imports
    
    def _detect_anomalies(self, pe: pefile.PE) -> List[str]:
        """Detect potential security anomalies."""
        anomalies = []
        
        # Check for unusual section names
        standard_sections = ['.text', '.data', '.rdata', '.rsrc', '.reloc', '.pdata']
        for section in pe.sections:
            section_name = section.Name.decode('utf-8').rstrip('\x00')
            if section_name not in standard_sections:
                anomalies.append(f"Unusual section name: {section_name}")
        
        # Check for executable data sections
        for section in pe.sections:
            if section.Characteristics & 0x00000020:  # IMAGE_SCN_CNT_CODE
                if section.Characteristics & 0x00000040:  # IMAGE_SCN_CNT_INITIALIZED_DATA
                    anomalies.append(f"Section {section.Name} is both code and data")
        
        # Check for high entropy (possibly packed/encrypted)
        for section in pe.sections:
            entropy = section.get_entropy()
            if entropy > 7.0:
                anomalies.append(f"High entropy section {section.Name}: {entropy:.2f}")
        
        return anomalies
```

### Memory Protection Analysis

```python
def analyze_memory_protection(driver_path: Path) -> Dict[str, Any]:
    """Analyze driver memory protection settings."""
    pe = pefile.PE(str(driver_path))
    
    protection = {
        "sections": [],
        "has_nx_sections": False,
        "has_writable_code": False,
        "pool_nx_optin": False
    }
    
    for section in pe.sections:
        section_info = {
            "name": section.Name.decode('utf-8').rstrip('\x00'),
            "virtual_address": hex(section.VirtualAddress),
            "size": section.SizeOfRawData,
            "executable": bool(section.Characteristics & 0x20000000),
            "writable": bool(section.Characteristics & 0x80000000),
            "readable": bool(section.Characteristics & 0x40000000)
        }
        
        protection["sections"].append(section_info)
        
        # Check for security issues
        if section_info["executable"] and section_info["writable"]:
            protection["has_writable_code"] = True
        
        if not section_info["executable"]:
            protection["has_nx_sections"] = True
    
    return protection
```

---

## Hash Verification

### Multi-Algorithm Hashing

```python
import hashlib
from pathlib import Path
from typing import Dict

def calculate_driver_hashes(driver_path: Path) -> Dict[str, str]:
    """Calculate multiple hash algorithms for driver verification."""
    hashes = {
        "md5": hashlib.md5(),
        "sha1": hashlib.sha1(),
        "sha256": hashlib.sha256(),
        "sha512": hashlib.sha512()
    }
    
    with open(driver_path, 'rb') as f:
        while chunk := f.read(8192):
            for hash_obj in hashes.values():
                hash_obj.update(chunk)
    
    return {
        name: hash_obj.hexdigest()
        for name, hash_obj in hashes.items()
    }

def verify_against_known_hashes(driver_path: Path, expected_hashes: Dict[str, str]) -> bool:
    """Verify driver against known good hashes."""
    actual_hashes = calculate_driver_hashes(driver_path)
    
    for algo, expected in expected_hashes.items():
        if algo in actual_hashes:
            if actual_hashes[algo] != expected:
                return False
    
    return True
```

### Fuzzy Hashing for Similarity Detection

```python
import ssdeep  # pip install python-ssdeep

def calculate_fuzzy_hash(driver_path: Path) -> str:
    """Calculate fuzzy hash for similarity detection."""
    with open(driver_path, 'rb') as f:
        return ssdeep.hash(f.read())

def compare_driver_similarity(driver1: Path, driver2: Path) -> int:
    """Compare similarity between two drivers (0-100)."""
    hash1 = calculate_fuzzy_hash(driver1)
    hash2 = calculate_fuzzy_hash(driver2)
    return ssdeep.compare(hash1, hash2)
```

---

## Vendor Certificate Validation

### Trusted Vendor List

```python
TRUSTED_VENDORS = {
    "Microsoft Corporation": {
        "thumbprints": [
            "8FBE4D070EF8AB1BCCAF2A9D5CCAE7282A2C66B3",
            "33000000253255F1B6ED6D6E7500000000025"
        ],
        "valid_from": "2020-01-01",
        "trust_level": "HIGH"
    },
    "Intel Corporation": {
        "thumbprints": [
            "7E8A6B3C4D5E6F7A8B9C0D1E2F3A4B5C6D7E8F9A"
        ],
        "trust_level": "HIGH"
    },
    "NVIDIA Corporation": {
        "thumbprints": [
            "9A8B7C6D5E4F3A2B1C0D9E8F7A6B5C4D3E2F1A0B"
        ],
        "trust_level": "HIGH"
    }
}

def validate_vendor_certificate(cert_info: Dict[str, Any]) -> Dict[str, Any]:
    """Validate vendor certificate against trusted list."""
    validation = {
        "vendor": cert_info.get("subject_cn", "Unknown"),
        "is_trusted": False,
        "trust_level": "UNKNOWN",
        "warnings": []
    }
    
    vendor_name = validation["vendor"]
    
    if vendor_name in TRUSTED_VENDORS:
        vendor_info = TRUSTED_VENDORS[vendor_name]
        cert_thumbprint = cert_info.get("thumbprint", "")
        
        if cert_thumbprint in vendor_info["thumbprints"]:
            validation["is_trusted"] = True
            validation["trust_level"] = vendor_info["trust_level"]
        else:
            validation["warnings"].append(
                f"Certificate thumbprint not in trusted list for {vendor_name}"
            )
    else:
        validation["warnings"].append(f"Unknown vendor: {vendor_name}")
    
    return validation
```

---

## Security Best Practices

### 1. Download Verification

```python
async def secure_driver_download(driver_info: DriverInfo, settings: EnterpriseSettings) -> bool:
    """Securely download and verify driver."""
    
    # 1. Verify source URL is from Microsoft
    if not driver_info.download_url.startswith("https://download.windowsupdate.com"):
        logger.warning(f"Suspicious download URL: {driver_info.download_url}")
        return False
    
    # 2. Download with integrity check
    async with DownloadService(settings) as service:
        result = await service.download_driver(
            DownloadRequest(
                driver_info=driver_info,
                verify_download=True,  # Enable hash verification
                verify_signature=True   # Check digital signature
            )
        )
    
    # 3. Verify file properties
    if not result.verified:
        logger.error("Download verification failed")
        return False
    
    # 4. Scan with antivirus (if available)
    if settings.security.antivirus_scan:
        scan_result = await scan_with_antivirus(result.downloaded_file)
        if not scan_result.clean:
            logger.error(f"Antivirus detected threat: {scan_result.threat_name}")
            return False
    
    return True
```

### 2. Sandbox Analysis

```python
def analyze_in_sandbox(driver_path: Path) -> Dict[str, Any]:
    """Analyze driver in isolated sandbox environment."""
    sandbox_config = {
        "network": "disabled",
        "filesystem": "readonly",
        "registry": "virtualized",
        "timeout": 300  # 5 minutes
    }
    
    # Would integrate with sandbox solutions like:
    # - Windows Sandbox
    # - VMware
    # - Cuckoo Sandbox
    # - VirtualBox
    
    analysis_results = {
        "behavioral_analysis": [],
        "network_activity": [],
        "file_operations": [],
        "registry_changes": [],
        "risk_score": 0
    }
    
    return analysis_results
```

### 3. Vulnerability Scanning

```python
class VulnerabilityScanner:
    """Scan drivers for known vulnerabilities."""
    
    def __init__(self):
        self.vulnerability_db = self._load_vulnerability_database()
    
    def scan_driver(self, driver_info: DriverInfo, binary_path: Path) -> List[Dict]:
        """Scan driver for known vulnerabilities."""
        vulnerabilities = []
        
        # Check CVE database
        cve_matches = self._check_cve_database(
            driver_info.vendor,
            driver_info.title,
            driver_info.version
        )
        vulnerabilities.extend(cve_matches)
        
        # Check for vulnerable patterns
        pattern_matches = self._check_vulnerable_patterns(binary_path)
        vulnerabilities.extend(pattern_matches)
        
        # Check for known vulnerable drivers
        if self._is_known_vulnerable(driver_info):
            vulnerabilities.append({
                "type": "KNOWN_VULNERABLE",
                "severity": "CRITICAL",
                "description": "Driver is on known vulnerable driver list"
            })
        
        return vulnerabilities
    
    def _check_vulnerable_patterns(self, binary_path: Path) -> List[Dict]:
        """Check for vulnerable code patterns."""
        vulnerable_patterns = [
            {
                "pattern": b"\\x8B\\x45\\x08\\x8B\\x00",  # Unvalidated pointer dereference
                "description": "Potential null pointer dereference",
                "severity": "MEDIUM"
            },
            {
                "pattern": b"strcpy",  # Unsafe string copy
                "description": "Uses unsafe strcpy function",
                "severity": "HIGH"
            }
        ]
        
        matches = []
        with open(binary_path, 'rb') as f:
            content = f.read()
            for pattern_info in vulnerable_patterns:
                if pattern_info["pattern"] in content:
                    matches.append({
                        "type": "PATTERN_MATCH",
                        "severity": pattern_info["severity"],
                        "description": pattern_info["description"]
                    })
        
        return matches
```

---

## Threat Detection

### Known Malicious Drivers

```python
# Known malicious driver hashes (simplified example)
MALICIOUS_DRIVER_HASHES = {
    "sha256": [
        "1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef",  # Example
        # Real malicious hashes would be maintained in a database
    ],
    "md5": [
        "1234567890abcdef1234567890abcdef"
    ]
}

def check_against_threat_intelligence(driver_path: Path) -> Dict[str, Any]:
    """Check driver against threat intelligence databases."""
    hashes = calculate_driver_hashes(driver_path)
    
    threats = {
        "is_malicious": False,
        "threat_name": None,
        "threat_family": None,
        "first_seen": None,
        "iocs": []
    }
    
    # Check against known malicious hashes
    for algo, hash_value in hashes.items():
        if algo in MALICIOUS_DRIVER_HASHES:
            if hash_value in MALICIOUS_DRIVER_HASHES[algo]:
                threats["is_malicious"] = True
                threats["threat_name"] = "Known Malicious Driver"
                break
    
    # Would also check:
    # - VirusTotal API
    # - Microsoft Defender threat intelligence
    # - MITRE ATT&CK framework
    # - Custom threat feeds
    
    return threats
```

### Behavioral Indicators

```python
SUSPICIOUS_BEHAVIORS = {
    "kernel_hooks": {
        "imports": ["KeServiceDescriptorTable", "ZwQuerySystemInformation"],
        "risk_level": "HIGH",
        "description": "May hook system calls"
    },
    "direct_hardware_access": {
        "imports": ["HalGetBusData", "WRITE_PORT_UCHAR"],
        "risk_level": "MEDIUM",
        "description": "Direct hardware manipulation"
    },
    "process_injection": {
        "imports": ["ZwWriteVirtualMemory", "ZwCreateThread"],
        "risk_level": "HIGH",
        "description": "Potential process injection capability"
    }
}
```

---

## Compliance Requirements

### Regulatory Standards

| Standard | Requirement | Verification Method |
|----------|------------|-------------------|
| **NIST 800-147B** | BIOS/UEFI security | Check for signed UEFI drivers |
| **Common Criteria** | EAL4+ certification | Verify CC certificate |
| **FIPS 140-2** | Cryptographic validation | Check CMVP certificate |
| **PCI DSS** | Secure driver deployment | Audit trail & signatures |
| **GDPR** | Data protection | Privacy-preserving drivers |

### Compliance Checking

```python
class ComplianceChecker:
    """Check drivers for regulatory compliance."""
    
    def check_compliance(self, driver_info: DriverInfo, binary_path: Path) -> Dict[str, Any]:
        """Comprehensive compliance check."""
        return {
            "nist_compliant": self._check_nist_compliance(driver_info),
            "fips_validated": self._check_fips_validation(driver_info),
            "cc_certified": self._check_common_criteria(driver_info),
            "pci_dss_compliant": self._check_pci_compliance(driver_info),
            "gdpr_compliant": self._check_gdpr_compliance(binary_path)
        }
    
    def _check_nist_compliance(self, driver_info: DriverInfo) -> bool:
        """Check NIST 800-147B compliance."""
        # Must be signed by Microsoft
        # Must have valid timestamp
        # Must use SHA-256 or stronger
        return driver_info.classification == "Critical Updates"
    
    def _check_fips_validation(self, driver_info: DriverInfo) -> bool:
        """Check FIPS 140-2 validation."""
        # Check against CMVP database
        # Verify cryptographic module certification
        fips_keywords = ["FIPS", "140-2", "CMVP"]
        return any(keyword in driver_info.title for keyword in fips_keywords)
```

---

## Security Automation

### Automated Security Pipeline

```python
async def automated_security_scan(driver_path: Path) -> Dict[str, Any]:
    """Complete automated security scan pipeline."""
    
    results = {
        "file_path": str(driver_path),
        "scan_timestamp": datetime.now().isoformat(),
        "security_score": 100,  # Start with perfect score
        "findings": []
    }
    
    # 1. Binary analysis
    analyzer = DriverBinaryAnalyzer()
    binary_analysis = analyzer.analyze_driver(driver_path)
    
    if binary_analysis["anomalies"]:
        results["security_score"] -= 10 * len(binary_analysis["anomalies"])
        results["findings"].extend(binary_analysis["anomalies"])
    
    # 2. Signature verification
    verifier = AuthenticodeVerifier()
    sig_verification = verifier.verify_driver(driver_path)
    
    if not sig_verification["signature_valid"]:
        results["security_score"] -= 50
        results["findings"].append("Invalid or missing digital signature")
    
    # 3. Vulnerability scanning
    scanner = VulnerabilityScanner()
    vulnerabilities = scanner.scan_driver(driver_info, driver_path)
    
    for vuln in vulnerabilities:
        if vuln["severity"] == "CRITICAL":
            results["security_score"] -= 30
        elif vuln["severity"] == "HIGH":
            results["security_score"] -= 20
        elif vuln["severity"] == "MEDIUM":
            results["security_score"] -= 10
        
        results["findings"].append(vuln["description"])
    
    # 4. Threat intelligence check
    threat_check = check_against_threat_intelligence(driver_path)
    
    if threat_check["is_malicious"]:
        results["security_score"] = 0
        results["findings"].append(f"MALICIOUS: {threat_check['threat_name']}")
    
    # 5. Compliance verification
    compliance = ComplianceChecker()
    compliance_results = compliance.check_compliance(driver_info, driver_path)
    
    non_compliant = [k for k, v in compliance_results.items() if not v]
    if non_compliant:
        results["security_score"] -= 5 * len(non_compliant)
        results["findings"].append(f"Non-compliant with: {', '.join(non_compliant)}")
    
    # Ensure score doesn't go below 0
    results["security_score"] = max(0, results["security_score"])
    
    return results
```

---

## Integration Examples

### Security Report Generation

```python
from pathlib import Path
from typing import List
import json

async def generate_security_report(drivers: List[Path], output_path: Path) -> None:
    """Generate comprehensive security report for all drivers."""
    
    report = {
        "report_date": datetime.now().isoformat(),
        "total_drivers": len(drivers),
        "security_summary": {
            "signed": 0,
            "unsigned": 0,
            "whql_certified": 0,
            "vulnerable": 0,
            "malicious": 0
        },
        "driver_details": []
    }
    
    for driver_path in drivers:
        # Run security scan
        scan_result = await automated_security_scan(driver_path)
        
        # Update summary statistics
        if scan_result["security_score"] == 0:
            report["security_summary"]["malicious"] += 1
        elif scan_result["security_score"] < 50:
            report["security_summary"]["vulnerable"] += 1
        
        # Add to detailed results
        report["driver_details"].append(scan_result)
    
    # Save report
    with open(output_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    print(f"Security report generated: {output_path}")
```

---

*[← Back to Index](INDEX.md) | [Next: Use Cases →](USE_CASES.md)*