#!/usr/bin/env python3
"""
Oracle Explorer Support Bundle Analyzer - Enhanced Version
Analyzes Oracle Solaris Explorer support bundles with comprehensive disk event tracking,
VxVM cross-referencing, and trend analysis.
"""

import os
import re
import sys
import tarfile
import zipfile
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, field
from collections import defaultdict, Counter


@dataclass
class SystemInfo:
    """Basic system information extracted from Explorer data"""
    hostname: str = ""
    os_version: str = ""
    kernel_version: str = ""
    platform: str = ""
    hardware_model: str = ""  # Hardware model from prtdiag/sysconfig
    num_cpus: int = 0
    uptime: str = ""
    last_reboot: str = ""
    # Extended information from README
    explorer_version: str = ""
    explorer_patch: str = ""
    hostid: str = ""
    serial_number: str = ""
    domain: str = ""
    architecture: str = ""
    kernel_arch: str = ""
    collection_date: str = ""
    customer_name: str = ""
    modules_selected: str = ""


@dataclass
class DiskEvent:
    """Individual disk error event"""
    timestamp: str
    device_name: str  # e.g., ssd1613, c1t5006016D48E00F85d0
    wwn: str = ""  # WWN if available
    event_type: str = ""  # offline, error, warning, etc.
    message: str = ""
    source_file: str = ""
    explanation: str = ""  # Why this event was flagged as notable
    context_before: List[str] = field(default_factory=list)  # Lines before the event
    context_after: List[str] = field(default_factory=list)   # Lines after the event


@dataclass
class VxVMDisk:
    """Veritas Volume Manager disk"""
    dm_name: str  # disk media name
    da_name: str  # disk access name
    device_path: str = ""
    disk_group: str = ""
    status: str = ""
    size: int = 0


@dataclass
class VxVMSubdisk:
    """Veritas Volume Manager subdisk"""
    name: str
    plex: str = ""
    disk: str = ""  # dm_name
    disk_offset: int = 0
    length: int = 0
    col_offset: int = 0
    device: str = ""  # da_name
    state: str = ""  # ENA, NDEV, etc.


@dataclass
class VxVMPlex:
    """Veritas Volume Manager plex"""
    name: str
    volume: str = ""
    kstate: str = ""  # ENABLED, DISABLED
    state: str = ""  # ACTIVE, NODEVICE
    length: int = 0
    layout: str = ""  # CONCAT, STRIPE, etc.
    ncol_wid: str = ""  # Number of columns/width for striped
    mode: str = ""  # RW, RO
    subdisks: List['VxVMSubdisk'] = field(default_factory=list)


@dataclass
class VxVMVolume:
    """Veritas Volume Manager volume"""
    name: str
    disk_group: str
    type: str = ""  # fsgen, etc.
    kstate: str = ""  # ENABLED, DISABLED
    state: str = ""  # ACTIVE, NODEVICE
    length: int = 0
    readpol: str = ""  # SELECT, ROUND, etc.
    prefplex: str = ""
    utype: str = ""  # fsgen, etc.
    plexes: List['VxVMPlex'] = field(default_factory=list)


@dataclass
class VxVMDiskGroup:
    """Veritas Volume Manager disk group"""
    name: str
    dgid: str = ""
    group_id: str = ""
    volumes: List[VxVMVolume] = field(default_factory=list)
    disks: List[VxVMDisk] = field(default_factory=list)
    status: str = ""


@dataclass
class HBALinkError:
    """FC HBA link error statistics"""
    device_path: str
    wwn: str
    link_failures: int = 0
    sync_loss: int = 0
    signal_loss: int = 0
    sequence_errors: int = 0
    invalid_words: int = 0
    crc_errors: int = 0


@dataclass
class DiskAnalysis:
    """Comprehensive analysis for a specific disk"""
    device_name: str
    wwn: str = ""
    total_events: int = 0
    event_types: Dict[str, int] = field(default_factory=dict)
    events: List[DiskEvent] = field(default_factory=list)
    vxvm_disks: List[VxVMDisk] = field(default_factory=list)
    volumes_using_disk: List[VxVMVolume] = field(default_factory=list)
    disk_groups: Set[str] = field(default_factory=set)
    hba_errors: Optional[HBALinkError] = None
    first_seen: str = ""
    last_seen: str = ""
    severity: str = "info"  # critical, warning, info


@dataclass
class HealthIssue:
    """Represents a health issue found during analysis"""
    severity: str  # 'critical', 'warning', 'info'
    category: str  # 'system', 'disk', 'network', 'patch', etc.
    title: str
    description: str
    recommendation: str = ""
    details: List[str] = field(default_factory=list)
    affected_components: List[str] = field(default_factory=list)


@dataclass
class SVMSlice:
    """SVM disk slice"""
    device: str  # e.g., c0t0d0s0
    size: str = ""
    state: str = ""
    physical_disk: str = ""  # e.g., c0t0d0


@dataclass
class SVMSubmirror:
    """SVM submirror"""
    name: str  # e.g., d11
    parent: str = ""  # e.g., d1
    size: str = ""
    state: str = ""
    state_timestamp: str = ""
    slices: List[SVMSlice] = field(default_factory=list)


@dataclass
class SVMDevice:
    """Solaris Volume Manager device"""
    name: str  # e.g., d1
    type: str = ""  # mirror, stripe, raid5
    size: str = ""
    state: str = ""
    read_option: str = ""
    write_option: str = ""
    submirrors: List[SVMSubmirror] = field(default_factory=list)
    usage: str = ""  # e.g., "swap", "dump", "filesystem: /", "raw"
    usage_details: str = ""  # Additional details about usage


@dataclass
class SVMReplica:
    """SVM state database replica (metadb)"""
    device: str  # e.g., /dev/dsk/c0t0d0s7
    flags: str = ""  # e.g., "a m  p  luo" (active, master, powered, locator, unknown, ok)
    first_block: int = 0
    block_count: int = 0
    is_active: bool = False
    is_master: bool = False


@dataclass
class FilesystemUsage:
    """Filesystem disk space usage from df"""
    filesystem: str  # device name
    size_kb: int = 0
    used_kb: int = 0
    avail_kb: int = 0
    capacity_pct: int = 0
    mount_point: str = ""


@dataclass
class Filesystem:
    """Filesystem mount point"""
    mount_point: str
    device: str  # /dev/md/dsk/d1 or /dev/vx/dsk/...
    fs_type: str  # ufs, vxfs, zfs
    mount_options: str = ""
    fsck_pass: str = ""
    mount_at_boot: str = ""

    # Storage backend (one of these will be populated)
    svm_device: Optional[SVMDevice] = None
    vxvm_volume: Optional[VxVMVolume] = None
    vxvm_disk_group: Optional[VxVMDiskGroup] = None

    # Physical components
    physical_disks: List[str] = field(default_factory=list)

    # Disk space usage
    usage: Optional[FilesystemUsage] = None


@dataclass
class FCPath:
    """Fibre Channel path to a LUN"""
    os_device: str  # e.g., c1t5006016D48E00F85d0
    logical_path: str  # e.g., /dev/rdsk/c1t5006016D48E00F85d0s2
    physical_path: str  # e.g., /devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0/ssd@w5006016d48e00f85,0:c,raw
    hba_device_path: str  # e.g., /devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0
    hba_port_wwn: str = ""  # Port WWN of HBA
    target_port_wwn: str = ""  # Target port WWN on SAN (from cXtYYYdZ)
    lun_hex: str = ""  # LUN number in hex (0, 1, a, b, etc from physical path)


@dataclass
class SANLun:
    """Physical SAN LUN with multipath information (grouped by Node WWN + LUN number)"""
    node_wwn: str  # Node WWN of the storage device (identifies the physical LUN)
    lun_hex: str  # LUN number in hex (0, 1, a, b, c, d, e, f, 10, 11, etc.)
    lun_decimal: int = 0  # LUN number in decimal
    vendor: str = ""  # e.g., EMC
    product: str = ""  # e.g., SYMMETRIX
    model: str = ""  # e.g., 5874
    size_mb: float = 0.0  # Size in MB
    cylinders: int = 0
    heads: int = 0
    sectors: int = 0
    is_gatekeeper: bool = False  # True if this is a gatekeeper LUN
    is_failed: bool = False  # True if disk failed (drive type unknown with no geometry)
    ssd_instance: str = ""  # ssd instance number (e.g., "ssd1613")
    paths: List[FCPath] = field(default_factory=list)  # All OS paths to this physical LUN
    os_devices: List[str] = field(default_factory=list)  # All OS device names (c1t..d0, c2t..d0, etc.)
    total_path_count: int = 0  # Total path count from mpathadm
    operational_path_count: int = 0  # Operational path count from mpathadm


@dataclass
class LocalDisk:
    """Local disk (non-SAN) information"""
    device_name: str  # e.g., c1t0d0
    vendor: str = ""  # e.g., LSILOGIC
    product: str = ""  # e.g., LogicalVolume
    model: str = ""  # e.g., 3000
    size_gb: float = 0.0  # Size in GB
    cylinders: int = 0
    heads: int = 0
    sectors: int = 0
    device_path: str = ""  # Physical device path
    is_hardware_raid: bool = False  # True if this is a hardware RAID volume
    raid_type: str = ""  # e.g., "Hardware RAID (LSILOGIC)", "SVM", "ZFS", "Unknown"
    paths: List[str] = field(default_factory=list)  # Device paths (usually 1-2 for local)


@dataclass
class ZPoolDevice:
    """ZFS pool device (vdev)"""
    name: str  # Device name (e.g., c0t5002538B03143CF0d0 or mirror-0)
    type: str = ""  # disk, mirror, raidz, raidz2, spare, log, cache
    state: str = ""  # ONLINE, DEGRADED, FAULTED, OFFLINE
    read_errors: int = 0
    write_errors: int = 0
    cksum_errors: int = 0
    devices: List[str] = field(default_factory=list)  # Child devices for mirror/raidz


@dataclass
class ZPool:
    """ZFS storage pool"""
    name: str
    pool_id: str = ""
    state: str = ""  # ONLINE, DEGRADED, FAULTED
    health: str = ""  # ONLINE, DEGRADED, FAULTED, UNAVAIL
    scan_status: str = ""  # Last scrub/resilver status
    size_gb: float = 0.0  # Total pool size
    allocated_gb: float = 0.0  # Used space
    free_gb: float = 0.0  # Free space
    capacity_pct: float = 0.0  # Percentage used
    errors: str = ""  # Error message if any
    devices: List[ZPoolDevice] = field(default_factory=list)  # Pool vdevs


@dataclass
class ZFSDataset:
    """ZFS dataset (filesystem or volume)"""
    name: str  # Full dataset name (e.g., rpool/ROOT/11.4.55.138.3)
    pool_name: str = ""  # Parent pool name (e.g., rpool)
    used_gb: float = 0.0  # Space used by this dataset
    available_gb: float = 0.0  # Space available
    referenced_gb: float = 0.0  # Space referenced by this dataset
    mountpoint: str = ""  # Mount point (or "none" or "-")
    is_filesystem: bool = True  # True for filesystem, False for volume


@dataclass
class HBAPort:
    """HBA Port information"""
    device_path: str  # e.g., /devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0
    port_wwn: str  # Port WWN
    node_wwn: str  # Node WWN
    status: str = "UNKNOWN"  # CONNECTED, NOT CONNECTED
    port_number: int = 0  # Port number (0, 1, etc.)
    pci_slot: str = ""  # PCI slot identifier
    cfg_device: str = ""  # /dev/cfg device (e.g., /dev/cfg/c1)


@dataclass
class StorageTopology:
    """Complete storage topology mapping"""
    filesystems: List[Filesystem] = field(default_factory=list)
    svm_devices: List[SVMDevice] = field(default_factory=list)
    svm_replicas: List[SVMReplica] = field(default_factory=list)
    vxvm_disk_groups: List[VxVMDiskGroup] = field(default_factory=list)
    filesystem_usage: List[FilesystemUsage] = field(default_factory=list)
    san_luns: List[SANLun] = field(default_factory=list)  # SAN LUN mapping
    local_disks: List[LocalDisk] = field(default_factory=list)  # Local (non-SAN) disks
    hba_ports: List[HBAPort] = field(default_factory=list)  # HBA ports
    vxvm_os_device_map: Dict[str, str] = field(default_factory=dict)  # da_name -> os_device (without slice)
    zpools: List[ZPool] = field(default_factory=list)  # ZFS pools
    zfs_datasets: List[ZFSDataset] = field(default_factory=list)  # ZFS datasets/filesystems


@dataclass
class LDOMVCpu:
    """LDOM Virtual CPU"""
    vid: int  # Virtual CPU ID
    pid: int  # Physical CPU ID
    cid: int  # Core ID
    util_pct: float = 0.0  # Utilization percentage
    norm_pct: float = 0.0  # Normalized utilization
    strand_pct: float = 0.0  # Strand percentage


@dataclass
class LDOMCore:
    """LDOM Core allocation"""
    cid: int  # Core ID
    cpuset: List[int] = field(default_factory=list)  # Physical CPU IDs in this core


@dataclass
class LDOMMemory:
    """LDOM Memory allocation"""
    ra: str = ""  # Real address
    pa: str = ""  # Physical address
    size_gb: float = 0.0  # Size in GB


@dataclass
class LDOMNetwork:
    """LDOM Network device"""
    name: str
    service: str = ""  # Service domain
    mac_address: str = ""
    pvid: str = ""  # Primary VLAN ID
    pvlan: str = ""
    vids: str = ""


@dataclass
class LDOMDisk:
    """LDOM Virtual Disk"""
    name: str
    volume: str = ""  # Volume name
    timeout: str = ""
    device_id: str = ""
    device: str = ""
    server: str = ""  # Service domain
    mpgroup: str = ""


@dataclass
class LDOMIODevice:
    """LDOM I/O Device"""
    device: str
    pseudonym: str = ""
    options: str = ""


@dataclass
class LDOMVSwitch:
    """LDOM Virtual Switch (in primary domain)"""
    name: str
    mac_address: str = ""
    net_dev: str = ""  # Physical network device (e.g., aggr0)
    dvid: str = ""
    pvid: str = ""
    vids: str = ""


@dataclass
class LDOMVDiskService:
    """LDOM Virtual Disk Service entry (in primary domain)"""
    volume_name: str
    options: str = ""
    mpgroup: str = ""
    device: str = ""  # Backend device path


@dataclass
class LDOM:
    """Logical Domain (LDOM) configuration"""
    name: str
    state: str = ""  # active, inactive, bound
    flags: str = ""  # -n-cv-, etc.
    cons: str = ""  # Console type (UART, port number)
    vcpu_count: int = 0  # Number of virtual CPUs
    memory_str: str = ""  # Memory as string (e.g., "32G")
    memory_gb: float = 0.0  # Memory in GB
    util_pct: float = 0.0  # Utilization percentage
    norm_pct: float = 0.0  # Normalized utilization
    uptime: str = ""  # Uptime string

    # Extended attributes
    softstate: str = ""  # e.g., "Solaris running"
    uuid: str = ""
    mac_address: str = ""  # Primary MAC
    hostid: str = ""

    # Control settings
    failure_policy: str = ""
    extended_mapin_space: str = ""
    cpu_arch: str = ""
    shutdown_group: str = ""
    boot_policy: str = ""

    # Dependency
    master: str = ""  # Master domain (empty for primary)

    # Resources
    cores: List[LDOMCore] = field(default_factory=list)
    vcpus: List[LDOMVCpu] = field(default_factory=list)
    memory_blocks: List[LDOMMemory] = field(default_factory=list)

    # Devices
    io_devices: List[LDOMIODevice] = field(default_factory=list)
    network_devices: List[LDOMNetwork] = field(default_factory=list)
    disk_devices: List[LDOMDisk] = field(default_factory=list)

    # Virtual services (for primary domain)
    vswitches: List[LDOMVSwitch] = field(default_factory=list)
    vdisk_services: List[LDOMVDiskService] = field(default_factory=list)

    # Console
    vcons_name: str = ""
    vcons_service: str = ""
    vcons_port: str = ""
    vcons_logging: str = ""

    # Helper to identify primary domain
    is_primary: bool = False


@dataclass
class ZoneFilesystem:
    """Zone filesystem mount"""
    dir: str
    special: str
    type: str = "lofs"


@dataclass
class ZoneNetwork:
    """Zone network configuration"""
    physical: str = ""
    address: str = ""
    defrouter: str = ""


@dataclass
class Zone:
    """Solaris Zone configuration"""
    zone_id: str = ""  # ID when running
    name: str = ""
    status: str = ""  # running, configured, installed, etc.
    path: str = ""
    brand: str = "native"
    ip_type: str = "shared"
    autoboot: str = "false"
    pool: str = ""
    parent_ldom: str = ""  # Name of parent LDOM (empty if running on physical host)
    filesystems: List[ZoneFilesystem] = field(default_factory=list)
    networks: List[ZoneNetwork] = field(default_factory=list)
    ip_addresses: List[str] = field(default_factory=list)
    dns_servers: List[str] = field(default_factory=list)
    search_domains: List[str] = field(default_factory=list)
    ntp_servers: List[str] = field(default_factory=list)


@dataclass
class NetworkInterface:
    """Network interface information"""
    name: str
    type: str = ""
    status: str = ""
    speed: str = ""
    duplex: str = ""
    mtu: str = ""
    ip_address: str = ""  # IPv4 address
    ipv6_address: str = ""  # IPv6 address
    mac_address: str = ""
    netmask: str = ""
    zone: str = ""  # Zone name if interface is attached to a zone
    parent_interface: str = ""  # Parent interface name for virtual interfaces (e.g., "bge0" for "bge0:1")
    aggregation_key: int = 0  # Aggregation key if this is an aggregation
    slave_interfaces: List[str] = field(default_factory=list)  # Slave interfaces for aggregations


@dataclass
class PerformanceMetrics:
    """System performance metrics"""
    load_avg_1min: float = 0.0
    load_avg_5min: float = 0.0
    load_avg_15min: float = 0.0
    cpu_user: float = 0.0
    cpu_system: float = 0.0
    cpu_idle: float = 0.0
    memory_free_gb: float = 0.0
    swap_free_gb: float = 0.0
    vmstat_summary: str = ""
    iostat_summary: str = ""
    ipcs_summary: str = ""
    # Boot-time statistics (since last reboot)
    boot_cpu_user: float = 0.0
    boot_cpu_system: float = 0.0
    boot_cpu_idle: float = 0.0
    boot_runnable_avg: float = 0.0
    boot_blocked_avg: float = 0.0
    boot_swap_in: int = 0  # pages swapped in
    boot_swap_out: int = 0  # pages swapped out
    boot_context_switches: int = 0
    boot_system_calls: int = 0
    boot_interrupts: int = 0
    boot_analysis: str = ""  # Human-readable analysis
    # Iostat boot-time statistics
    iostat_disk_errors: Dict[str, Dict[str, int]] = field(default_factory=dict)


@dataclass
class SecurityEvent:
    """Security-related event"""
    timestamp: str
    event_type: str  # failed_login, security_violation, audit_event
    user: str
    source: str
    message: str
    severity: str = "info"  # info, warning, critical


@dataclass
class Package:
    """Software package information"""
    pkginst: str
    name: str
    category: str = ""
    arch: str = ""
    version: str = ""
    vendor: str = ""
    install_date: str = ""
    status: str = ""
    description: str = ""
    files_count: str = ""
    blocks_used: str = ""


@dataclass
class HealthReport:
    """Complete health check report"""
    system_info: SystemInfo
    issues: List[HealthIssue] = field(default_factory=list)
    disk_analyses: List[DiskAnalysis] = field(default_factory=list)
    storage_topology: Optional[StorageTopology] = None
    network_interfaces: List[NetworkInterface] = field(default_factory=list)
    ldoms: List[LDOM] = field(default_factory=list)
    zones: List[Zone] = field(default_factory=list)
    performance_metrics: Optional[PerformanceMetrics] = None
    security_events: List[SecurityEvent] = field(default_factory=list)
    packages: List[Package] = field(default_factory=list)
    analysis_date: datetime = field(default_factory=datetime.now)
    bundle_path: str = ""


class ExplorerParser:
    """Parses Oracle Explorer support bundle files"""

    def __init__(self, bundle_path: str):
        self.bundle_path = Path(bundle_path)
        self.collect_dir = self.bundle_path / "rda" / "collect"

        if not self.collect_dir.exists():
            raise ValueError(f"Invalid bundle path: {bundle_path}")

    def parse_verbatim_block(self, content: str, start_line: int = 0) -> Tuple[str, int]:
        """Extract content from <verbatim> blocks"""
        lines = content.split('\n')
        result = []
        in_verbatim = False
        current_line = start_line

        for i, line in enumerate(lines[start_line:], start=start_line):
            if '<verbatim>' in line:
                in_verbatim = True
                continue
            elif '</verbatim>' in line:
                in_verbatim = False
                return '\n'.join(result), i + 1
            elif in_verbatim:
                result.append(line)

        return '\n'.join(result), len(lines)

    def parse_sections(self, content: str) -> Dict[str, str]:
        """Parse content into sections based on ---+ markers"""
        sections = {}
        lines = content.split('\n')
        current_section = None
        current_content = []

        for line in lines:
            if line.startswith('---+'):
                if current_section:
                    sections[current_section] = '\n'.join(current_content)
                # Remove ---+ markers and clean up section name
                current_section = re.sub(r'^---\++\s*(!!)?\s*', '', line).strip()
                current_content = []
            else:
                current_content.append(line)

        if current_section:
            sections[current_section] = '\n'.join(current_content)

        return sections

    def read_file(self, filename: str) -> Optional[str]:
        """Read a file from the collect directory (supports glob patterns)"""
        # Check if filename contains wildcards
        if '*' in filename or '?' in filename:
            # Use glob to find matching file
            matches = list(self.collect_dir.glob(filename))
            if matches:
                # Use the first match
                file_path = matches[0]
            else:
                return None
        else:
            file_path = self.collect_dir / filename

        if file_path.exists():
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()
            except Exception as e:
                print(f"Error reading {filename}: {e}", file=sys.stderr)
                return None
        return None

    def find_files(self, pattern: str) -> List[str]:
        """Find files matching a glob pattern"""
        try:
            matches = list(self.collect_dir.glob(pattern))
            return [m.name for m in matches]
        except Exception as e:
            print(f"Error finding files with pattern {pattern}: {e}", file=sys.stderr)
            return []

    def parse_system_info(self) -> SystemInfo:
        """Extract basic system information"""
        info = SystemInfo()

        # First, try to read hostname from /etc/nodename (most reliable)
        nodename_file = self.bundle_path / "etc" / "nodename"
        if nodename_file.exists():
            try:
                with open(nodename_file, 'r', encoding='utf-8', errors='ignore') as f:
                    hostname = f.read().strip()
                    if hostname:
                        info.hostname = hostname
            except Exception:
                pass  # Fall back to uname if this fails

        # Parse cfg_z_global.txt for system info
        content = self.read_file("EXPLORER_XPLR_cfg_z_global.txt")
        if not content:
            return info

        sections = self.parse_sections(content)

        # Extract hostname (if not already set) and OS version from uname output
        for section_name, section_content in sections.items():
            if 'System Name' in section_name or 'uname -a' in section_content:
                verbatim, _ = self.parse_verbatim_block(section_content)
                if verbatim:
                    # Parse: SunOS hsd0003 5.10 Generic_144488-17 sun4u sparc SUNW,SPARC-Enterprise
                    parts = verbatim.strip().split()
                    if len(parts) >= 7:
                        # Only set hostname from uname if not already set from /etc/nodename
                        if not info.hostname:
                            info.hostname = parts[1]
                        info.os_version = f"{parts[0]} {parts[2]}"
                        info.kernel_version = parts[3]
                        info.platform = parts[6] if len(parts) > 6 else parts[4]

            elif 'Uptime' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)
                info.uptime = verbatim.strip()

            elif 'Last Reboot' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)
                info.last_reboot = verbatim.strip()

            elif 'NumCPU' in section_content or 'Expanded System Information' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)
                match = re.search(r'NumCPU\s*=\s*(\d+)', verbatim)
                if match:
                    info.num_cpus = int(match.group(1))

        # Parse README for extended explorer information
        readme_file = self.bundle_path / "README"
        if readme_file.exists():
            try:
                with open(readme_file, 'r', encoding='utf-8', errors='ignore') as f:
                    readme_content = f.read()

                    # Extract Explorer version
                    match = re.search(r'ORACLE EXPLORER DATA COLLECTOR \(Version ([^\)]+)\)', readme_content)
                    if match:
                        info.explorer_version = match.group(1)

                    # Extract patch level
                    match = re.search(r'Patch level:\s+([^\s]+)', readme_content)
                    if match:
                        info.explorer_patch = match.group(1)

                    # Extract hostid
                    match = re.search(r'Hostid:\s+(\S+)', readme_content)
                    if match:
                        info.hostid = match.group(1)

                    # Extract serial number
                    match = re.search(r'System Serial number:\s+(.+)', readme_content)
                    if match:
                        info.serial_number = match.group(1).strip()

                    # Extract domain
                    match = re.search(r'Domain:\s+(.+)', readme_content)
                    if match:
                        info.domain = match.group(1).strip()

                    # Extract architecture info
                    match = re.search(r'Application architecture:\s+(\S+)', readme_content)
                    if match:
                        info.architecture = match.group(1)

                    match = re.search(r'Kernel architecture:\s+(\S+)', readme_content)
                    if match:
                        info.kernel_arch = match.group(1)

                    # Extract collection date
                    match = re.search(r'Date:\s+(.+)', readme_content)
                    if match:
                        info.collection_date = match.group(1).strip()

                    # Extract customer name
                    match = re.search(r'Customer Name:\s+(.+)', readme_content)
                    if match:
                        info.customer_name = match.group(1).strip()

                    # Extract modules (first 10 for display)
                    match = re.search(r'Modules selected:\s+(.+)', readme_content)
                    if match:
                        modules = match.group(1).strip().split(',')
                        info.modules_selected = ', '.join(modules[:10])
                        if len(modules) > 10:
                            info.modules_selected += f' ... (+{len(modules)-10} more)'

            except Exception as e:
                pass  # README parsing is optional, don't fail if it errors

        # Extract hardware model from sysconfig/prtdiag files
        prtdiag_paths = [
            self.bundle_path / "sysconfig" / "prtdiag-v.out",
            self.bundle_path / "sysconfig" / "prtdiag.out",
        ]

        for prtdiag_path in prtdiag_paths:
            if prtdiag_path.exists():
                try:
                    with open(prtdiag_path, 'r', encoding='utf-8', errors='ignore') as f:
                        prtdiag_content = f.read()
                        lines = prtdiag_content.split('\n')

                        # Extract hardware model from first line
                        first_line = lines[0].strip() if lines else ""
                        # Format: "System Configuration:  Sun Microsystems  sun4u SPARC Enterprise M5000 Server"
                        # Format: "System Configuration:  Oracle Corporation  sun4v Sun Netra T5220"
                        if first_line.startswith('System Configuration:'):
                            # Remove the prefix
                            config_line = first_line.replace('System Configuration:', '').strip()
                            # Split by spaces and skip manufacturer and architecture
                            parts = config_line.split()
                            # Skip manufacturer (e.g., "Sun Microsystems" or "Oracle Corporation")
                            # and architecture (e.g., "sun4u" or "sun4v")
                            # The hardware model is everything after those
                            if len(parts) >= 3:
                                # Find the architecture (sun4u or sun4v)
                                arch_idx = -1
                                for idx, part in enumerate(parts):
                                    if part.lower() in ['sun4u', 'sun4v']:
                                        arch_idx = idx
                                        break

                                if arch_idx >= 0 and arch_idx + 1 < len(parts):
                                    # Everything after the architecture is the hardware model
                                    info.hardware_model = ' '.join(parts[arch_idx + 1:])

                        # Extract chassis serial number if not already found
                        if not info.serial_number:
                            for line in lines:
                                # Look for chassis serial number patterns
                                # Format: "Chassis Serial Number: 0123456789"
                                # Format: "System Serial#: ABCD1234"
                                if 'chassis serial' in line.lower() or 'system serial' in line.lower():
                                    # Try to extract the serial number
                                    match = re.search(r'serial\s*(?:number|#)?:\s*(\S+)', line, re.IGNORECASE)
                                    if match:
                                        info.serial_number = match.group(1).strip()
                                        break

                    # If we found what we need, break out of the loop
                    if info.hardware_model and info.serial_number:
                        break

                except Exception:
                    pass  # Hardware model and serial extraction is optional

        return info

    def parse_vxvm_disk_groups(self) -> List[VxVMDiskGroup]:
        """Parse VxVM disk group configurations"""
        disk_groups = []

        # Find all vxvm_cmd_dg_*.txt files
        dg_files = self.find_files("EXPLORER_XPLR_vxvm_cmd_dg_*.txt")

        for dg_file in dg_files:
            content = self.read_file(dg_file)
            if not content:
                continue

            # Extract disk group name from filename
            match = re.search(r'vxvm_cmd_dg_(.+)\.txt', dg_file)
            if not match:
                continue

            dg_name = match.group(1)
            dg = VxVMDiskGroup(name=dg_name)

            sections = self.parse_sections(content)

            # Parse disk group info
            for section_name, section_content in sections.items():
                if 'vxdg list' in section_content or 'Status and Configuration' in section_name:
                    verbatim, _ = self.parse_verbatim_block(section_content)
                    # Extract dgid
                    dgid_match = re.search(r'dgid:\s+(.+)', verbatim)
                    if dgid_match:
                        dg.dgid = dgid_match.group(1).strip()

                # Parse volumes
                elif 'vxprint -mvrGg' in section_content or 'Disk Group' in section_name:
                    verbatim, _ = self.parse_verbatim_block(section_content)
                    # Parse volume entries
                    current_vol = None
                    for line in verbatim.split('\n'):
                        if line.startswith('vol '):
                            parts = line.split()
                            if len(parts) >= 2:
                                vol_name = parts[1]
                                current_vol = VxVMVolume(name=vol_name, disk_group=dg_name)
                                dg.volumes.append(current_vol)
                        elif current_vol and 'kstate=' in line:
                            match = re.search(r'kstate=(\S+)', line)
                            if match:
                                current_vol.state = match.group(1)
                        elif current_vol and 'use_type=' in line:
                            match = re.search(r'use_type=(\S+)', line)
                            if match:
                                current_vol.type = match.group(1)

                # Parse disks
                elif 'vxprint -mdg' in section_content or 'Disk Media' in section_name:
                    verbatim, _ = self.parse_verbatim_block(section_content)
                    current_disk = None
                    for line in verbatim.split('\n'):
                        if line.startswith('dm '):
                            parts = line.split()
                            if len(parts) >= 2:
                                dm_name = parts[1]
                                current_disk = VxVMDisk(dm_name=dm_name, da_name="", disk_group=dg_name)
                                dg.disks.append(current_disk)
                        elif current_disk and 'da_name=' in line:
                            match = re.search(r'da_name=(\S+)', line)
                            if match:
                                current_disk.da_name = match.group(1)
                        elif current_disk and 'pub_bpath=' in line:
                            match = re.search(r'pub_bpath="([^"]+)', line)
                            if match:
                                current_disk.device_path = match.group(1)

            disk_groups.append(dg)

        return disk_groups

    def parse_vxvm_detailed_hierarchy(self) -> List[VxVMDiskGroup]:
        """Parse detailed VxVM hierarchy from vxprint-Ath.out"""
        disk_groups = []

        # Read vxprint-Ath.out file
        vxprint_file = self.bundle_path / "disks" / "vxvm" / "vxprint-Ath.out"
        if not vxprint_file.exists():
            return disk_groups

        with open(vxprint_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Split by disk groups
        current_dg = None
        current_vol = None
        current_plex = None

        for line in content.split('\n'):
            line = line.strip()

            # New disk group
            if line.startswith('Disk group:'):
                if current_dg:
                    disk_groups.append(current_dg)
                dg_name = line.replace('Disk group:', '').strip()
                current_dg = VxVMDiskGroup(name=dg_name)
                current_vol = None
                current_plex = None
                continue

            if not current_dg:
                continue

            # Disk group line: dg <name> <nconfig> <nlog> <minors> <group-id>
            if line.startswith('dg '):
                parts = line.split()
                if len(parts) >= 5:
                    current_dg.group_id = parts[4]

            # Disk media line: dm <dm_name> <da_name> <type> <privlen> <publen> <state>
            elif line.startswith('dm '):
                parts = line.split()
                if len(parts) >= 2:
                    dm_name = parts[1]
                    da_name = parts[2] if len(parts) > 2 and parts[2] != '-' else ""
                    status = parts[6] if len(parts) > 6 else ""
                    disk = VxVMDisk(
                        dm_name=dm_name,
                        da_name=da_name,
                        disk_group=current_dg.name,
                        status=status
                    )
                    current_dg.disks.append(disk)

            # Volume line: v  <name> <rvg/vset/co> <kstate> <state> <length> <readpol> <prefplex> <utype>
            elif line.startswith('v  '):
                parts = line.split()
                if len(parts) >= 6:
                    vol_name = parts[1]
                    kstate = parts[3]
                    state = parts[4]
                    length = int(parts[5]) if parts[5].isdigit() else 0
                    readpol = parts[6] if len(parts) > 6 else ""
                    prefplex = parts[7] if len(parts) > 7 else ""
                    utype = parts[8] if len(parts) > 8 else ""

                    current_vol = VxVMVolume(
                        name=vol_name,
                        disk_group=current_dg.name,
                        kstate=kstate,
                        state=state,
                        length=length,
                        readpol=readpol,
                        prefplex=prefplex,
                        utype=utype
                    )
                    current_dg.volumes.append(current_vol)
                    current_plex = None

            # Plex line: pl <name> <volume> <kstate> <state> <length> <layout> <ncol/wid> <mode>
            elif line.startswith('pl ') and current_vol:
                parts = line.split()
                if len(parts) >= 6:
                    plex_name = parts[1]
                    kstate = parts[3]
                    state = parts[4]
                    length = int(parts[5]) if parts[5].isdigit() else 0
                    layout = parts[6] if len(parts) > 6 else ""
                    ncol_wid = parts[7] if len(parts) > 7 else ""
                    mode = parts[8] if len(parts) > 8 else ""

                    current_plex = VxVMPlex(
                        name=plex_name,
                        volume=current_vol.name,
                        kstate=kstate,
                        state=state,
                        length=length,
                        layout=layout,
                        ncol_wid=ncol_wid,
                        mode=mode
                    )
                    current_vol.plexes.append(current_plex)

            # Subdisk line: sd <name> <plex> <disk> <diskoffs> <length> <col/off> <device> <mode>
            elif line.startswith('sd ') and current_plex:
                parts = line.split()
                if len(parts) >= 7:
                    sd_name = parts[1]
                    disk = parts[3]
                    disk_offset = int(parts[4]) if parts[4].isdigit() else 0
                    length = int(parts[5]) if parts[5].isdigit() else 0
                    col_offset = int(parts[6]) if parts[6].isdigit() else 0
                    device = parts[7] if len(parts) > 7 else ""
                    state = parts[8] if len(parts) > 8 else ""

                    subdisk = VxVMSubdisk(
                        name=sd_name,
                        plex=current_plex.name,
                        disk=disk,
                        disk_offset=disk_offset,
                        length=length,
                        col_offset=col_offset,
                        device=device,
                        state=state
                    )
                    current_plex.subdisks.append(subdisk)

        # Add last disk group
        if current_dg:
            disk_groups.append(current_dg)

        return disk_groups

    def parse_hba_link_errors(self) -> List[HBALinkError]:
        """Parse FC HBA link error statistics"""
        errors = []
        content = self.read_file("EXPLORER_XPLR_disks_z_global.txt")
        if not content:
            return errors

        sections = self.parse_sections(content)

        for section_name, section_content in sections.items():
            if 'rdls' in section_content or 'Link Error Status' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)

                # Parse the link error table
                lines = verbatim.split('\n')
                for line in lines:
                    # Skip header and empty lines
                    if not line.strip() or 'al_pa' in line or 'NOTE:' in line or 'Link Error' in line:
                        continue

                    # Parse error line: al_pa   lnk fail    sync loss   signal loss   sequence err   invalid word   CRC
                    parts = line.split()
                    if len(parts) >= 7:
                        error = HBALinkError(
                            device_path="",
                            wwn=parts[0],
                            link_failures=int(parts[1]) if parts[1].isdigit() else 0,
                            sync_loss=int(parts[2]) if parts[2].isdigit() else 0,
                            signal_loss=int(parts[3]) if parts[3].isdigit() else 0,
                            sequence_errors=int(parts[4]) if parts[4].isdigit() else 0,
                            invalid_words=int(parts[5]) if parts[5].isdigit() else 0,
                            crc_errors=int(parts[6]) if parts[6].isdigit() else 0
                        )
                        errors.append(error)

        return errors

    def parse_svm_configuration(self) -> List[SVMDevice]:
        """Parse SVM (Solaris Volume Manager) configuration"""
        svm_devices = []
        content = self.read_file("EXPLORER_XPLR_lvm_cmd.txt")
        if not content:
            return svm_devices

        sections = self.parse_sections(content)

        # Parse metastat -t output for full details
        for section_name, section_content in sections.items():
            if 'metastat -t' in section_content or 'Status and Timestamp' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)
                svm_devices = self._parse_metastat_detailed(verbatim)
                break

        # If detailed parse failed, try concise format
        if not svm_devices:
            for section_name, section_content in sections.items():
                if 'metastat -c' in section_content:
                    verbatim, _ = self.parse_verbatim_block(section_content)
                    svm_devices = self._parse_metastat_concise(verbatim)
                    break

        return svm_devices

    def _parse_metastat_detailed(self, verbatim: str) -> List[SVMDevice]:
        """Parse metastat -t detailed output"""
        devices = []
        device_map = {}  # Map device name to SVMDevice object
        current_device = None
        current_submirror = None

        for line in verbatim.split('\n'):
            if not line.strip():
                continue

            # Check if line is indented (starts with space/tab) BEFORE stripping
            is_indented = line.startswith(' ') or line.startswith('\t')
            line = line.strip()

            # Match non-indented lines with colons (device or submirror definitions)
            if ':' in line and not is_indented:
                parts = line.split(':', 1)
                if len(parts) >= 2:
                    device_name = parts[0].strip()
                    device_type_full = parts[1].strip()

                    # Check if this is a submirror detail section: "d11: Submirror of d1"
                    if 'submirror of' in device_type_full.lower():
                        submirror_name = device_name
                        # Extract parent device name
                        match = re.search(r'submirror of\s+(\S+)', device_type_full, re.IGNORECASE)
                        if match:
                            parent_name = match.group(1)
                            # Find the parent device and the submirror within it
                            parent_device = device_map.get(parent_name)
                            if parent_device:
                                current_device = parent_device
                                # Find the existing submirror by name
                                current_submirror = next(
                                    (sm for sm in parent_device.submirrors if sm.name == submirror_name),
                                    None
                                )
                                # If not found, create it
                                if not current_submirror:
                                    current_submirror = SVMSubmirror(name=submirror_name, parent=parent_name)
                                    parent_device.submirrors.append(current_submirror)

                    # Main device line: "d1: Mirror"
                    elif device_name.startswith('d') and len(device_name) > 1 and device_name[1].isdigit():
                        device_type = device_type_full.lower()
                        current_device = SVMDevice(name=device_name, type=device_type)
                        devices.append(current_device)
                        device_map[device_name] = current_device
                        current_submirror = None

            # Match submirror reference line: "Submirror 0: d11" (indented)
            elif is_indented and 'Submirror' in line and ':' in line and current_device:
                match = re.search(r'Submirror\s+\d+:\s+(\S+)', line)
                if match:
                    submirror_name = match.group(1)
                    # Check if this submirror already exists
                    existing = next((sm for sm in current_device.submirrors if sm.name == submirror_name), None)
                    if not existing:
                        current_submirror = SVMSubmirror(name=submirror_name, parent=current_device.name)
                        current_device.submirrors.append(current_submirror)
                    else:
                        current_submirror = existing

            # Match state line: State: Okay         Mon May 16 21:40:22 2011
            elif is_indented and 'State:' in line and current_submirror:
                match = re.search(r'State:\s+(\S+)\s+(.*)', line)
                if match:
                    current_submirror.state = match.group(1)
                    current_submirror.state_timestamp = match.group(2).strip()

            # Match size line: Size: 41945472 blocks (20 GB)
            elif is_indented and 'Size:' in line:
                match = re.search(r'Size:.*\(([^)]+)\)', line)
                if match:
                    size = match.group(1)
                    if current_submirror:
                        current_submirror.size = size
                    elif current_device:
                        current_device.size = size

            # Match read/write options (device-level only, reset current_submirror)
            elif is_indented and 'Read option:' in line and current_device:
                current_submirror = None  # Device-level property
                match = re.search(r'Read option:\s+(.+)', line)
                if match:
                    current_device.read_option = match.group(1).strip()

            elif is_indented and 'Write option:' in line and current_device:
                current_submirror = None  # Device-level property
                match = re.search(r'Write option:\s+(.+)', line)
                if match:
                    current_device.write_option = match.group(1).strip()

            # Pass is also device-level
            elif is_indented and 'Pass:' in line and current_device:
                current_submirror = None  # Device-level property

            # Match device/slice line: c0t0d0s0       0 No    Okay        Yes
            elif current_submirror and re.match(r'c\d+t\d+d\d+s\d+', line):
                parts = line.split()
                if len(parts) >= 4:
                    slice_device = parts[0]
                    slice_state = parts[3] if len(parts) > 3 else "Unknown"
                    physical_disk = re.sub(r's\d+$', '', slice_device)  # c0t0d0s0 -> c0t0d0
                    slice_obj = SVMSlice(
                        device=slice_device,
                        state=slice_state,
                        physical_disk=physical_disk,
                        size=current_submirror.size
                    )
                    current_submirror.slices.append(slice_obj)

        return devices

    def _parse_metastat_concise(self, verbatim: str) -> List[SVMDevice]:
        """Parse metastat -c concise output"""
        devices = []
        current_device = None

        for line in verbatim.split('\n'):
            if not line.strip():
                continue

            # Check if line starts with whitespace (submirror) or not (main device)
            is_indented = line.startswith(' ') or line.startswith('\t')
            line = line.strip()
            parts = line.split()

            if not is_indented and len(parts) >= 2 and parts[0].startswith('d'):
                # This is a main device line: d1               m   20GB d11 d12
                device_name = parts[0]
                device_type = parts[1] if len(parts) > 1 else ""
                size = parts[2] if len(parts) > 2 else ""

                # Map type codes
                type_map = {'m': 'mirror', 's': 'stripe', 'r': 'raid5', 't': 'trans'}
                device_type_name = type_map.get(device_type, device_type)

                current_device = SVMDevice(name=device_name, type=device_type_name, size=size)
                devices.append(current_device)

                # Submirrors are the remaining parts (e.g., d11 d12 in "d1 m 20GB d11 d12")
                if len(parts) > 3:
                    for submirror_name in parts[3:]:
                        if submirror_name.startswith('d'):
                            submirror = SVMSubmirror(name=submirror_name, parent=device_name)
                            current_device.submirrors.append(submirror)

            elif is_indented and len(parts) >= 3 and parts[0].startswith('d') and current_device:
                # This is a submirror line:     d11          s   20GB c0t0d0s0
                submirror_name = parts[0]
                size = parts[2] if len(parts) > 2 else ""
                slice_device = parts[3] if len(parts) > 3 else ""

                # Find or create this submirror
                submirror = next((s for s in current_device.submirrors if s.name == submirror_name), None)
                if not submirror:
                    submirror = SVMSubmirror(name=submirror_name, parent=current_device.name, size=size)
                    current_device.submirrors.append(submirror)
                else:
                    submirror.size = size

                # Add slice
                if slice_device and re.match(r'c\d+t\d+d\d+s\d+', slice_device):
                    physical_disk = re.sub(r's\d+$', '', slice_device)
                    slice_obj = SVMSlice(
                        device=slice_device,
                        physical_disk=physical_disk,
                        size=size
                    )
                    submirror.slices.append(slice_obj)

        return devices

    def parse_metadb(self) -> List[SVMReplica]:
        """Parse SVM state database replicas (metadb)"""
        replicas = []
        content = self.read_file("EXPLORER_XPLR_lvm_cmd.txt")
        if not content:
            return replicas

        sections = self.parse_sections(content)

        # Find the metadb section
        for section_name, section_content in sections.items():
            if 'metadb' in section_content or 'Database Replicas' in section_name:
                verbatim, _ = self.parse_verbatim_block(section_content)
                if not verbatim:
                    continue

                # Parse metadb output
                # Format:	flags		first blk	block count
                #          a m  p  luo    	16		8192		/dev/dsk/c0t0d0s7
                for line in verbatim.split('\n'):
                    line = line.strip()
                    if not line or 'flags' in line or 'first' in line:
                        continue

                    parts = line.split()
                    if len(parts) >= 4:
                        # Extract flags (first part)
                        flags = parts[0]

                        # Try to find the device path (starts with /dev/)
                        device = ""
                        first_block = 0
                        block_count = 0

                        for i, part in enumerate(parts):
                            if part.startswith('/dev/'):
                                device = part
                                # Previous two parts should be first_block and block_count
                                if i >= 2:
                                    try:
                                        block_count = int(parts[i-1])
                                        first_block = int(parts[i-2])
                                    except ValueError:
                                        pass
                                break

                        if device:
                            replica = SVMReplica(
                                device=device,
                                flags=flags,
                                first_block=first_block,
                                block_count=block_count,
                                is_active='a' in flags,
                                is_master='m' in flags
                            )
                            replicas.append(replica)

        return replicas

    def parse_vfstab(self) -> List[Filesystem]:
        """Parse /etc/vfstab for filesystem definitions"""
        filesystems = []
        # Try to find vfstab file - handle different explorer versions
        content = self.read_file("EXPLORER_XPLR_R*_etc_vfstab.lin")
        if not content:
            # Fallback to direct file
            vfstab_path = self.bundle_path / "etc" / "vfstab"
            if vfstab_path.exists():
                try:
                    with open(vfstab_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                except Exception:
                    pass
        if not content:
            return filesystems

        for line in content.split('\n'):
            line = line.strip()

            # Skip comments and empty lines
            if not line or line.startswith('#'):
                continue

            # Split by whitespace
            parts = line.split()
            if len(parts) < 7:
                continue

            device = parts[0]
            mount_point = parts[2]
            fs_type = parts[3]
            fsck_pass = parts[4]
            mount_at_boot = parts[5]
            mount_options = parts[6] if len(parts) > 6 else "-"

            # Skip special filesystems
            if mount_point in ['/', '/proc', '/dev/fd', '/devices', '-'] and device in ['fd', '/proc', '/devices', 'swap', 'sharefs', 'ctfs', 'objfs']:
                continue

            # Only process real filesystems
            if device.startswith('/dev/'):
                fs = Filesystem(
                    mount_point=mount_point,
                    device=device,
                    fs_type=fs_type,
                    mount_options=mount_options,
                    fsck_pass=fsck_pass,
                    mount_at_boot=mount_at_boot
                )
                filesystems.append(fs)

        return filesystems

    def parse_swap_devices(self) -> Dict[str, str]:
        """Parse swap -l output to find swap devices"""
        swap_devices = {}  # device -> size info

        # Look in cfg_z_global.txt for swap output
        content = self.read_file("EXPLORER_XPLR_cfg_z_global.txt")
        if not content:
            return swap_devices

        # Parse swap table
        # Format: swapfile             dev  swaplo blocks   free
        #         /dev/md/dsk/d2      85,2      16 67120880 67119312
        in_swap_section = False
        for line in content.split('\n'):
            if 'swap files' in line.lower():
                in_swap_section = True
                continue
            if in_swap_section:
                if line.strip().startswith('/dev/'):
                    parts = line.split()
                    if len(parts) >= 4:
                        device = parts[0]
                        blocks = parts[3] if len(parts) > 3 else ""
                        swap_devices[device] = f"{blocks} blocks"
                elif line.strip().startswith('*'):
                    break  # End of swap section

        return swap_devices

    def parse_dump_device(self) -> Optional[str]:
        """Parse dumpadm output to find dump device"""
        # Try sysconfig/dumpadm.out file
        dumpadm_file = self.bundle_path / "sysconfig" / "dumpadm.out"
        if not dumpadm_file.exists():
            return None

        try:
            with open(dumpadm_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                # Format: Dump device: /dev/dsk/c0t0d0s1 (dedicated)
                match = re.search(r'Dump device:\s+(\S+)', content)
                if match:
                    return match.group(1)
        except Exception:
            pass

        return None

    def parse_mnttab(self) -> Dict[str, str]:
        """Parse /etc/mnttab to find currently mounted devices"""
        mounted_devices = {}  # device -> mount_point

        mnttab_file = self.bundle_path / "etc" / "mnttab"
        if not mnttab_file.exists():
            return mounted_devices

        try:
            with open(mnttab_file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        device = parts[0]
                        mount_point = parts[1]
                        if device.startswith('/dev/'):
                            mounted_devices[device] = mount_point
        except Exception:
            pass

        return mounted_devices

    def parse_df(self) -> List[FilesystemUsage]:
        """Parse df output for filesystem disk space usage"""
        usage_list = []

        # Try to find df output file in the bundle
        # Look for df-kl.out (most common format with KB sizes)
        df_files = self.bundle_path.glob("disks/df-kl.out")
        df_file = None
        for f in df_files:
            df_file = f
            break

        if not df_file:
            return usage_list

        try:
            with open(df_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except Exception:
            return usage_list

        # Parse df output
        # Format: Filesystem            kbytes    used   avail capacity  Mounted on
        #         /dev/md/dsk/d1       20655025 14112204 6336271    70%    /
        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('Filesystem') or 'kbytes' in line:
                continue

            parts = line.split()
            if len(parts) >= 6:
                filesystem = parts[0]
                mount_point = parts[5] if len(parts) > 5 else ""

                # Only process real filesystems (skip pseudo filesystems)
                if not filesystem.startswith('/dev/'):
                    continue

                try:
                    size_kb = int(parts[1])
                    used_kb = int(parts[2])
                    avail_kb = int(parts[3])
                    capacity_str = parts[4].rstrip('%')
                    capacity_pct = int(capacity_str) if capacity_str.isdigit() else 0

                    usage = FilesystemUsage(
                        filesystem=filesystem,
                        size_kb=size_kb,
                        used_kb=used_kb,
                        avail_kb=avail_kb,
                        capacity_pct=capacity_pct,
                        mount_point=mount_point
                    )
                    usage_list.append(usage)
                except (ValueError, IndexError):
                    continue

        return usage_list

    def build_storage_topology(self, filesystems: List[Filesystem],
                               svm_devices: List[SVMDevice],
                               svm_replicas: List[SVMReplica],
                               vxvm_disk_groups: List[VxVMDiskGroup],
                               filesystem_usage: List[FilesystemUsage]) -> StorageTopology:
        """Build complete storage topology by mapping filesystems to storage"""

        # Parse additional device usage information
        swap_devices = self.parse_swap_devices()
        dump_device = self.parse_dump_device()
        mounted_devices = self.parse_mnttab()

        # Build device name maps
        svm_map = {f"/dev/md/dsk/{dev.name}": dev for dev in svm_devices}
        svm_map.update({f"/dev/md/rdsk/{dev.name}": dev for dev in svm_devices})

        # Build reverse map: SVM device -> filesystems using it
        svm_to_fs_map = {dev.name: [] for dev in svm_devices}

        # First pass: Identify SVM device usage from various sources
        for device in svm_devices:
            # Check if it's a swap device
            swap_dev_path = f"/dev/md/dsk/{device.name}"
            if swap_dev_path in swap_devices:
                device.usage = "swap"
                device.usage_details = swap_devices[swap_dev_path]

            # Check if it's a dump device (could be raw slice, not likely metadevice but check anyway)
            if dump_device and device.name in dump_device:
                if device.usage:
                    device.usage += ", dump"
                else:
                    device.usage = "dump"
                device.usage_details = dump_device

            # Check if mounted in mnttab
            if swap_dev_path in mounted_devices:
                mount_point = mounted_devices[swap_dev_path]
                if device.usage:
                    device.usage += f", filesystem"
                else:
                    device.usage = "filesystem"
                device.usage_details = mount_point

        vxvm_volume_map = {}
        vxvm_dg_map = {}
        for dg in vxvm_disk_groups:
            for vol in dg.volumes:
                vxvm_volume_map[f"/dev/vx/dsk/{dg.name}/{vol.name}"] = (vol, dg)
                vxvm_volume_map[f"/dev/vx/rdsk/{dg.name}/{vol.name}"] = (vol, dg)
            vxvm_dg_map[dg.name] = dg

        # Build usage map by mount point and device
        usage_by_mount = {u.mount_point: u for u in filesystem_usage}
        usage_by_device = {u.filesystem: u for u in filesystem_usage}

        # Map filesystems to their storage backends
        for fs in filesystems:
            # Check if it's an SVM device
            if fs.device in svm_map:
                fs.svm_device = svm_map[fs.device]
                # Add to reverse map
                if fs.svm_device and fs.svm_device.name in svm_to_fs_map:
                    svm_to_fs_map[fs.svm_device.name].append(fs)
                    # Update device usage with actual filesystem mount point
                    if not fs.svm_device.usage or fs.svm_device.usage == "filesystem":
                        fs.svm_device.usage = "filesystem"
                        fs.svm_device.usage_details = fs.mount_point
                # Collect physical disks
                if fs.svm_device:
                    for submirror in fs.svm_device.submirrors:
                        for slice in submirror.slices:
                            if slice.physical_disk and slice.physical_disk not in fs.physical_disks:
                                fs.physical_disks.append(slice.physical_disk)

            # Check if it's a VxVM volume
            elif fs.device in vxvm_volume_map:
                vol, dg = vxvm_volume_map[fs.device]
                fs.vxvm_volume = vol
                fs.vxvm_disk_group = dg
                # Collect physical disks from VxVM
                for disk in dg.disks:
                    if disk.device_path and disk.device_path not in fs.physical_disks:
                        # Extract disk name from device path if possible
                        fs.physical_disks.append(disk.da_name)

            # Map disk usage to filesystem
            if fs.mount_point in usage_by_mount:
                fs.usage = usage_by_mount[fs.mount_point]
            elif fs.device in usage_by_device:
                fs.usage = usage_by_device[fs.device]

        # Parse VxVM OS device mapping (da_name -> os_device without slice)
        vxvm_os_device_map = self.parse_vxvm_os_device_map()

        # Parse ZFS pools and datasets
        zpools = self.parse_zpools()
        zfs_datasets = self.parse_zfs_datasets()

        topology = StorageTopology(
            filesystems=filesystems,
            svm_devices=svm_devices,
            svm_replicas=svm_replicas,
            vxvm_disk_groups=vxvm_disk_groups,
            filesystem_usage=filesystem_usage,
            vxvm_os_device_map=vxvm_os_device_map,
            zpools=zpools,
            zfs_datasets=zfs_datasets
        )

        # Store the SVM->FS mapping as a helper attribute (not in dataclass)
        topology.svm_to_fs_map = svm_to_fs_map

        return topology

    def generate_topology_visualization(self, topology: StorageTopology) -> str:
        """Generate a text-based visualization of the storage topology"""
        output = []
        output.append("=" * 80)
        output.append("STORAGE TOPOLOGY VISUALIZATION")
        output.append("=" * 80)
        output.append("")

        # SVM Devices Section
        if topology.svm_devices:
            output.append("SVM (Solaris Volume Manager) Devices")
            output.append("-" * 80)
            for device in topology.svm_devices:
                # Build title with usage
                title = f"{device.name}: {device.type.upper()}"
                if device.usage and device.usage_details:
                    if device.usage == "filesystem":
                        title = f"{device.usage_details} ({device.name}: {device.type.upper()})"
                    else:
                        title = f"{device.usage.upper()}: {device.usage_details} ({device.name}: {device.type.upper()})"
                elif device.usage:
                    title = f"{device.usage.upper()} ({device.name}: {device.type.upper()})"

                output.append(f"\n{title}")
                if device.size:
                    output.append(f"  Size: {device.size}")
                if device.read_option:
                    output.append(f"  Read: {device.read_option}")
                if device.write_option:
                    output.append(f"  Write: {device.write_option}")

                output.append(f"  Submirrors ({len(device.submirrors)}):")
                for i, submirror in enumerate(device.submirrors, 1):
                    prefix = "\u2514\u2500" if i == len(device.submirrors) else "\u251c\u2500"
                    status = f"[{submirror.state}]" if submirror.state else "[Unknown]"
                    output.append(f"    {prefix} {submirror.name} {status}")
                    if submirror.size:
                        output.append(f"       Size: {submirror.size}")
                    if submirror.state_timestamp:
                        output.append(f"       Last: {submirror.state_timestamp}")
                    if submirror.slices:
                        output.append(f"       Slices:")
                        for slice in submirror.slices:
                            slice_status = f"[{slice.state}]" if slice.state else ""
                            output.append(f"         \u2022 {slice.device} \u2192 {slice.physical_disk} {slice_status}")
            output.append("")

        # SVM State Database Replicas
        if topology.svm_replicas:
            output.append("\nSVM State Database Replicas (metadb)")
            output.append("-" * 80)
            for replica in topology.svm_replicas:
                status = []
                if replica.is_active:
                    status.append("ACTIVE")
                if replica.is_master:
                    status.append("MASTER")
                status_str = ", ".join(status) if status else "INACTIVE"
                output.append(f"  {replica.device}")
                output.append(f"    Status: {status_str} | Flags: {replica.flags}")
                output.append(f"    Blocks: {replica.first_block} - {replica.first_block + replica.block_count} ({replica.block_count} blocks)")
            output.append("")

        # VxVM Disk Groups
        if topology.vxvm_disk_groups:
            output.append("\nVxVM (Veritas Volume Manager) Disk Groups")
            output.append("-" * 80)
            for dg in topology.vxvm_disk_groups:
                output.append(f"\n{dg.name} (ID: {dg.dgid})")
                output.append(f"  Volumes: {len(dg.volumes)}, Disks: {len(dg.disks)}")
                for vol in dg.volumes:
                    output.append(f"    \u251c\u2500 Volume: {vol.name} ({vol.type}) - {vol.state}")
                for disk in dg.disks:
                    output.append(f"    \u2514\u2500 Disk: {disk.dm_name} ({disk.da_name}) - {disk.device_path}")
            output.append("")

        # Filesystem Mappings
        if topology.filesystems:
            output.append("\nFilesystem to Storage Mappings")
            output.append("-" * 80)
            for fs in topology.filesystems:
                usage_str = ""
                if fs.usage:
                    size_gb = fs.usage.size_kb / 1024 / 1024
                    used_gb = fs.usage.used_kb / 1024 / 1024
                    usage_str = f" [{used_gb:.1f}GB / {size_gb:.1f}GB used ({fs.usage.capacity_pct}%)]"

                output.append(f"\n{fs.mount_point}{usage_str}")
                output.append(f"  Device: {fs.device} ({fs.fs_type})")

                # Show SVM mapping
                if fs.svm_device:
                    output.append(f"  \u251c\u2500 SVM Device: {fs.svm_device.name} ({fs.svm_device.type})")
                    for submirror in fs.svm_device.submirrors:
                        output.append(f"    \u251c\u2500 Submirror: {submirror.name}")
                        for slice in submirror.slices:
                            output.append(f"      \u2514\u2500 Slice: {slice.device} on {slice.physical_disk}")

                # Show VxVM mapping
                elif fs.vxvm_volume:
                    output.append(f"  \u251c\u2500 VxVM Volume: {fs.vxvm_volume.name}")
                    output.append(f"    \u2514\u2500 Disk Group: {fs.vxvm_disk_group.name if fs.vxvm_disk_group else 'Unknown'}")

                # Show physical disks
                if fs.physical_disks:
                    output.append(f"  \u2514\u2500 Physical Disks: {', '.join(fs.physical_disks)}")

            output.append("")

        # Filesystem Usage Summary
        if topology.filesystem_usage:
            output.append("\nFilesystem Disk Usage Summary")
            output.append("-" * 80)
            output.append(f"{'Filesystem':<40} {'Size':<12} {'Used':<12} {'Avail':<12} {'Capacity':<10} {'Mount Point':<20}")
            output.append("-" * 80)
            for usage in sorted(topology.filesystem_usage, key=lambda x: x.capacity_pct, reverse=True):
                size_gb = usage.size_kb / 1024 / 1024
                used_gb = usage.used_kb / 1024 / 1024
                avail_gb = usage.avail_kb / 1024 / 1024
                filesystem_short = usage.filesystem[-39:] if len(usage.filesystem) > 39 else usage.filesystem
                mount_short = usage.mount_point[-19:] if len(usage.mount_point) > 19 else usage.mount_point
                output.append(f"{filesystem_short:<40} {size_gb:>10.1f}G {used_gb:>10.1f}G {avail_gb:>10.1f}G {usage.capacity_pct:>8}% {mount_short:<20}")

        output.append("")
        output.append("=" * 80)
        return "\n".join(output)

    def parse_network_config(self) -> List[NetworkInterface]:
        """Parse network configuration from ifconfig-a.out file"""
        interfaces = []

        # Parse ifconfig-a.out from sysconfig folder
        ifconfig_file = self.bundle_path / "sysconfig" / "ifconfig-a.out"
        if not ifconfig_file.exists():
            return interfaces

        with open(ifconfig_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        current_iface = None
        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # Check if this is an interface definition line
            # Format: bge0: flags=1000843<UP,BROADCAST,RUNNING,MULTICAST,IPv4> mtu 1500 index 4
            if ':' in line and 'flags=' in line:
                parts = line.split()
                iface_name = parts[0].rstrip(':')

                # Determine parent interface for virtual interfaces
                parent_interface = ""
                if ':' in iface_name:
                    # This is a virtual interface like bge0:1
                    parent_interface = iface_name.split(':')[0]

                # Extract status from flags
                # RUNNING indicates the interface is operationally up
                # UP indicates administratively up (less reliable indicator)
                status = "down"
                if 'RUNNING' in line or 'UP' in line:
                    status = "up"

                # Extract MTU
                mtu = ""
                for j, part in enumerate(parts):
                    if part == "mtu" and j+1 < len(parts):
                        mtu = parts[j+1]
                        break

                # Determine interface type
                iface_type = "physical"
                if ':' in iface_name:
                    iface_type = "virtual"
                elif iface_name.startswith('lo'):
                    iface_type = "loopback"
                elif iface_name.startswith('aggr'):
                    iface_type = "aggregation"
                elif iface_name.startswith('sppp'):
                    iface_type = "point-to-point"

                current_iface = NetworkInterface(
                    name=iface_name,
                    type=iface_type,
                    status=status,
                    mtu=mtu,
                    parent_interface=parent_interface
                )
                interfaces.append(current_iface)

                # Look ahead for zone, inet, and ether lines
                i += 1
                while i < len(lines):
                    next_line = lines[i].strip()

                    # Stop if we hit another interface definition
                    if ':' in next_line and 'flags=' in next_line:
                        i -= 1  # Back up so we process this line in the main loop
                        break

                    # Check for zone line
                    if next_line.startswith('zone '):
                        current_iface.zone = next_line.split()[1]

                    # Check for inet line (IPv4)
                    elif next_line.startswith('inet ') and not next_line.startswith('inet6'):
                        parts = next_line.split()
                        if len(parts) >= 2:
                            current_iface.ip_address = parts[1]
                        # Extract netmask
                        if 'netmask' in parts:
                            idx = parts.index('netmask')
                            if idx + 1 < len(parts):
                                current_iface.netmask = parts[idx + 1]

                    # Check for inet6 line (IPv6)
                    elif next_line.startswith('inet6 '):
                        parts = next_line.split()
                        if len(parts) >= 2:
                            current_iface.ipv6_address = parts[1]

                    # Check for ether line
                    elif next_line.startswith('ether '):
                        parts = next_line.split()
                        if len(parts) >= 2:
                            current_iface.mac_address = parts[1]

                    # Empty line might indicate end of this interface block
                    elif not next_line:
                        break

                    i += 1

            i += 1

        # Merge IPv4 and IPv6 entries for the same interface
        merged_interfaces = {}
        for iface in interfaces:
            if iface.name in merged_interfaces:
                # Merge this interface with the existing one
                existing = merged_interfaces[iface.name]
                # Merge IPv4 address
                if iface.ip_address and not existing.ip_address:
                    existing.ip_address = iface.ip_address
                # Merge IPv6 address
                if iface.ipv6_address and not existing.ipv6_address:
                    existing.ipv6_address = iface.ipv6_address
                # Merge netmask
                if iface.netmask and not existing.netmask:
                    existing.netmask = iface.netmask
                # Merge MAC address
                if iface.mac_address and not existing.mac_address:
                    existing.mac_address = iface.mac_address
                # Merge zone
                if iface.zone and not existing.zone:
                    existing.zone = iface.zone
                # Keep status as "up" if either entry shows up
                if iface.status == "up":
                    existing.status = "up"
            else:
                # First time seeing this interface
                merged_interfaces[iface.name] = iface

        interfaces = list(merged_interfaces.values())

        # Parse aggregation configuration from dladm files
        self._enrich_aggregations(interfaces)

        return interfaces

    def _enrich_aggregations(self, interfaces: List[NetworkInterface]) -> None:
        """Enrich aggregation interfaces with slave interface information"""
        # Parse dladm show-aggr output to get slave interfaces for each aggregation key
        aggr_file = self.bundle_path / "netinfo" / "dladm" / "dladm_show-aggr_-L.out"
        if not aggr_file.exists():
            return

        # Map of aggregation name to list of slave interfaces
        aggr_slaves = {}  # aggr_name -> [slave1, slave2, ...]

        try:
            with open(aggr_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            # Parse the output - format:
            # LINK                PORT         AGGREGATABLE SYNC COLL DIST DEFAULTED EXPIRED
            # aggr0               net4         yes          yes  yes  yes  no        no
            # --                  net10        yes          yes  yes  yes  no        no
            # aggr1               net5         yes          yes  yes  yes  no        no
            # --                  net11        yes          yes  yes  yes  no        no

            current_aggr = None
            for line in lines:
                line = line.strip()
                if not line or line.startswith('LINK'):
                    continue

                parts = line.split()
                if len(parts) < 2:
                    continue

                link_name = parts[0]
                port_name = parts[1]

                # If link name is not "--", it's a new aggregation
                if link_name != '--':
                    current_aggr = link_name
                    if current_aggr not in aggr_slaves:
                        aggr_slaves[current_aggr] = []
                    aggr_slaves[current_aggr].append(port_name)
                # If link name is "--", it's a continuation of the current aggregation
                elif current_aggr is not None:
                    aggr_slaves[current_aggr].append(port_name)

        except Exception as e:
            print(f"Warning: Could not parse aggregation configuration: {e}")
            return

        # Also parse dladm show-link to get aggregation key for each aggr interface
        # This maps aggr interface name to key
        link_file = self.bundle_path / "netinfo" / "dladm" / "dladm_show-link.out"
        aggr_keys = {}  # aggr_name -> key
        if link_file.exists():
            try:
                with open(link_file, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        # Format: aggr1    	type: non-vlan	mtu: 1500	aggregation: key 1
                        if 'aggregation:' in line and 'key' in line:
                            parts = line.split()
                            aggr_name = parts[0]
                            # Find key number
                            key_idx = parts.index('key')
                            if key_idx + 1 < len(parts):
                                try:
                                    key = int(parts[key_idx + 1])
                                    aggr_keys[aggr_name] = key
                                except ValueError:
                                    pass
            except Exception as e:
                print(f"Warning: Could not parse dladm show-link: {e}")

        # Update interface objects with aggregation information
        for iface in interfaces:
            if iface.type == "aggregation":
                # Get base aggregation name (without VLAN suffix)
                base_name = iface.name

                # First, try direct match
                if base_name in aggr_slaves:
                    iface.slave_interfaces = aggr_slaves[base_name]
                    # Also try to get aggregation key from dladm show-link
                    if base_name in aggr_keys:
                        iface.aggregation_key = aggr_keys[base_name]
                else:
                    # Check if this might be a VLAN on an aggregation
                    # Format: aggr<number><vlan_id> where base is aggr<number>
                    # Example: aggr92002 is VLAN 92 on aggr2
                    # We need to find the base aggregation
                    for aggr_name, key in aggr_keys.items():
                        if base_name.startswith(aggr_name) or aggr_name.startswith('aggr'):
                            # This might be the base - check if they share the key
                            iface.aggregation_key = key
                            if key in aggr_slaves:
                                iface.slave_interfaces = aggr_slaves[key]
                            break

    def parse_performance_metrics(self) -> PerformanceMetrics:
        """Parse performance metrics from sysconfig folder"""
        metrics = PerformanceMetrics()

        # Parse uptime for load averages
        uptime_file = self.bundle_path / "sysconfig" / "uptime.out"
        if uptime_file.exists():
            with open(uptime_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().strip()
                # Format: "10:02pm  up 253 day(s), 18:17,  0 users,  load average: 5.37, 4.77, 4.45"
                if 'load average:' in content:
                    load_part = content.split('load average:')[1].strip()
                    load_values = load_part.split(',')
                    if len(load_values) >= 3:
                        try:
                            metrics.load_avg_1min = float(load_values[0].strip())
                            metrics.load_avg_5min = float(load_values[1].strip())
                            metrics.load_avg_15min = float(load_values[2].strip())
                        except ValueError:
                            pass

        # Parse vmstat for CPU and memory
        vmstat_file = self.bundle_path / "sysconfig" / "vmstat_3_3.out"
        if vmstat_file.exists():
            with open(vmstat_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                # Skip header lines, get data lines
                data_lines = [l for l in lines if l.strip() and not l.strip().startswith('kthr') and not l.strip().startswith('r b w')]

                if data_lines:
                    # FIRST data line = boot-time averages (since last reboot)
                    first_line = data_lines[0].split()
                    if len(first_line) >= 21:
                        try:
                            # vmstat format:
                            # r b w   swap  free  re  mf pi po fr de sr m1 m2 m3 m4   in   sy   cs us sy id
                            # 0 1 2    3      4    5   6  7  8  9 10 11 12 13 14 15   16   17   18 19 20 21
                            metrics.boot_runnable_avg = float(first_line[0])
                            metrics.boot_blocked_avg = float(first_line[1])
                            metrics.boot_swap_in = int(first_line[7])   # pi = pages in
                            metrics.boot_swap_out = int(first_line[8])  # po = pages out
                            metrics.boot_interrupts = int(first_line[16])  # in = interrupts
                            metrics.boot_system_calls = int(first_line[17])  # sy = system calls
                            metrics.boot_context_switches = int(first_line[18])  # cs = context switches
                            metrics.boot_cpu_user = float(first_line[19])  # us = user CPU %
                            metrics.boot_cpu_system = float(first_line[20])  # sy = system CPU %
                            metrics.boot_cpu_idle = float(first_line[21])  # id = idle CPU %

                            # Generate analysis
                            analysis = []
                            if metrics.boot_cpu_idle < 20:
                                analysis.append(f"System has been heavily loaded since boot with only {metrics.boot_cpu_idle:.1f}% average idle CPU.")
                            elif metrics.boot_cpu_idle < 50:
                                analysis.append(f"System has been moderately loaded since boot with {metrics.boot_cpu_idle:.1f}% average idle CPU.")
                            else:
                                analysis.append(f"System has been lightly loaded since boot with {metrics.boot_cpu_idle:.1f}% average idle CPU.")

                            if metrics.boot_swap_in > 1000 or metrics.boot_swap_out > 1000:
                                analysis.append(f"Significant memory pressure detected: {metrics.boot_swap_in} pages swapped in, {metrics.boot_swap_out} pages swapped out.")

                            if metrics.boot_runnable_avg > 2:
                                analysis.append(f"Average runnable process count ({metrics.boot_runnable_avg:.1f}) indicates CPU contention.")

                            if metrics.boot_blocked_avg > 1:
                                analysis.append(f"Average blocked process count ({metrics.boot_blocked_avg:.1f}) indicates I/O bottlenecks.")

                            metrics.boot_analysis = " ".join(analysis) if analysis else "System performance has been normal since boot."
                        except (ValueError, IndexError):
                            pass

                    # LAST data line = current snapshot
                    last_line = data_lines[-1].split()
                    if len(last_line) >= 21:
                        try:
                            metrics.cpu_user = float(last_line[-3])
                            metrics.cpu_system = float(last_line[-2])
                            metrics.cpu_idle = float(last_line[-1])
                            # Memory in KB, convert to GB
                            metrics.memory_free_gb = float(last_line[4]) / 1024 / 1024
                            metrics.swap_free_gb = float(last_line[3]) / 1024 / 1024
                        except (ValueError, IndexError):
                            pass

                metrics.vmstat_summary = ''.join(lines[-5:]) if len(lines) >= 5 else ''.join(lines)

        # Parse iostat-En.out for disk error statistics
        iostat_file = self.bundle_path / "sysconfig" / "iostat-En.out"
        if iostat_file.exists():
            with open(iostat_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                metrics.iostat_summary = content[:1000]  # First 1000 chars

                # Parse disk errors
                current_disk = None
                for line in content.split('\n'):
                    # Look for disk name lines
                    if 'Soft Errors:' in line and 'Hard Errors:' in line:
                        parts = line.split()
                        if len(parts) >= 9:
                            disk_name = parts[0]
                            try:
                                soft_errors = int(parts[3])
                                hard_errors = int(parts[6])
                                transport_errors = int(parts[9])

                                if soft_errors > 0 or hard_errors > 0 or transport_errors > 0:
                                    metrics.iostat_disk_errors[disk_name] = {
                                        'soft': soft_errors,
                                        'hard': hard_errors,
                                        'transport': transport_errors
                                    }
                            except (ValueError, IndexError):
                                pass

        # Parse ipcs summary - NO LONGER NEEDED PER USER REQUEST
        # ipcs_file = self.bundle_path / "sysconfig" / "ipcs-a.out"
        # if ipcs_file.exists():
        #     with open(ipcs_file, 'r', encoding='utf-8', errors='ignore') as f:
        #         metrics.ipcs_summary = f.read()[:1000]

        return metrics

    def parse_security_events(self) -> List[SecurityEvent]:
        """Parse security events from logs"""
        events = []

        # Parse message files for failed logins and security events
        messages_dir = self.bundle_path / "messages"
        if messages_dir.exists():
            for msg_file in messages_dir.glob("*"):
                if msg_file.is_file():
                    with open(msg_file, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            line_lower = line.lower()
                            # Look for failed login attempts
                            if 'failed' in line_lower and 'login' in line_lower:
                                parts = line.split()
                                timestamp = ' '.join(parts[:3]) if len(parts) >= 3 else "unknown"
                                events.append(SecurityEvent(
                                    timestamp=timestamp,
                                    event_type="failed_login",
                                    user="unknown",
                                    source=msg_file.name,
                                    message=line.strip(),
                                    severity="warning"
                                ))
                            # Look for security violations
                            elif 'security' in line_lower or 'violation' in line_lower:
                                parts = line.split()
                                timestamp = ' '.join(parts[:3]) if len(parts) >= 3 else "unknown"
                                events.append(SecurityEvent(
                                    timestamp=timestamp,
                                    event_type="security_violation",
                                    user="unknown",
                                    source=msg_file.name,
                                    message=line.strip(),
                                    severity="critical"
                                ))
                            # Look for audit events
                            elif 'audit' in line_lower and ('fail' in line_lower or 'error' in line_lower):
                                parts = line.split()
                                timestamp = ' '.join(parts[:3]) if len(parts) >= 3 else "unknown"
                                events.append(SecurityEvent(
                                    timestamp=timestamp,
                                    event_type="audit_event",
                                    user="unknown",
                                    source=msg_file.name,
                                    message=line.strip(),
                                    severity="warning"
                                ))

        return events[:100]  # Limit to 100 most recent

    def parse_packages(self) -> List[Package]:
        """Parse package information from pkginfo-l.out"""
        packages = []
        pkginfo_file = self.bundle_path / "patch+pkg" / "pkginfo-l.out"

        if not pkginfo_file.exists():
            return packages

        current_pkg = None
        with open(pkginfo_file, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()

                # New package starts
                if line.startswith('PKGINST:'):
                    if current_pkg:
                        packages.append(current_pkg)
                    pkginst = line.split(':', 1)[1].strip()
                    current_pkg = Package(pkginst=pkginst, name="")

                elif current_pkg:
                    if line.startswith('NAME:'):
                        current_pkg.name = line.split(':', 1)[1].strip()
                    elif line.startswith('CATEGORY:'):
                        current_pkg.category = line.split(':', 1)[1].strip()
                    elif line.startswith('ARCH:'):
                        current_pkg.arch = line.split(':', 1)[1].strip()
                    elif line.startswith('VERSION:'):
                        current_pkg.version = line.split(':', 1)[1].strip()
                    elif line.startswith('VENDOR:'):
                        current_pkg.vendor = line.split(':', 1)[1].strip()
                    elif line.startswith('INSTDATE:'):
                        current_pkg.install_date = line.split(':', 1)[1].strip()
                    elif line.startswith('STATUS:'):
                        current_pkg.status = line.split(':', 1)[1].strip()
                    elif line.startswith('DESC:'):
                        current_pkg.description = line.split(':', 1)[1].strip()
                    elif 'installed pathnames' in line.lower() or 'installed pathname' in line.lower():
                        # Line format variations:
                        # "FILES:     1218 installed pathnames"
                        # "   FILES:        1218 installed pathname"
                        # "1218 installed pathnames"
                        parts = line.split()
                        # Find the number before "installed"
                        for i, part in enumerate(parts):
                            if part.isdigit() and i + 1 < len(parts) and 'installed' in parts[i + 1].lower():
                                current_pkg.files_count = part
                                break
                        # If not found, try the second element (after FILES:)
                        if not current_pkg.files_count and len(parts) >= 2:
                            if parts[0].startswith('FILES:') and parts[1].isdigit():
                                current_pkg.files_count = parts[1]
                            elif parts[1].isdigit():
                                current_pkg.files_count = parts[1]
                    elif 'blocks used' in line.lower() or 'block used' in line.lower():
                        # Line format variations:
                        # "195176 blocks used (approx)"
                        # "   BLOCKS:    195176"
                        # "195176 block used (approx)"
                        parts = line.split()
                        # First, try to find a number at the beginning
                        if len(parts) >= 1 and parts[0].isdigit():
                            current_pkg.blocks_used = parts[0]
                        else:
                            # Try to find number after "BLOCKS:" or similar
                            for i, part in enumerate(parts):
                                cleaned = part.rstrip(':')
                                if cleaned.isdigit():
                                    current_pkg.blocks_used = cleaned
                                    break

        # Add last package
        if current_pkg:
            packages.append(current_pkg)

        return packages

    def parse_ldoms(self) -> List[LDOM]:
        """Parse LDOM configuration from ldm list -l output"""
        ldoms = []

        ldm_file = self.bundle_path / "ldom" / "ldm_list_-l.out"
        if not ldm_file.exists():
            return ldoms

        try:
            with open(ldm_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            current_ldom = None
            current_section = None
            i = 0

            while i < len(lines):
                line = lines[i].strip()

                # Check for LDOM start (separator line or header line)
                if line.startswith('------') or (line.startswith('NAME') and 'STATE' in line and 'VCPU' in line):
                    # Save previous LDOM
                    if current_ldom and current_ldom.name:
                        ldoms.append(current_ldom)
                    current_ldom = None
                    current_section = None
                    i += 1
                    continue

                # Parse LDOM header line
                if not current_ldom and line and not line.startswith('NAME'):
                    parts = line.split()
                    if len(parts) >= 6:
                        # NAME STATE FLAGS CONS VCPU MEMORY UTIL NORM UPTIME
                        ldom = LDOM(name=parts[0])
                        ldom.state = parts[1] if len(parts) > 1 else ""
                        ldom.flags = parts[2] if len(parts) > 2 else ""
                        ldom.cons = parts[3] if len(parts) > 3 else ""

                        # Parse VCPU count
                        if len(parts) > 4:
                            try:
                                ldom.vcpu_count = int(parts[4])
                            except ValueError:
                                pass

                        # Parse memory
                        if len(parts) > 5:
                            ldom.memory_str = parts[5]
                            ldom.memory_gb = self._parse_size_to_gb(parts[5])

                        # Parse utilization
                        if len(parts) > 6 and '%' in parts[6]:
                            try:
                                ldom.util_pct = float(parts[6].rstrip('%'))
                            except ValueError:
                                pass

                        # Parse normalized utilization
                        if len(parts) > 7 and '%' in parts[7]:
                            try:
                                ldom.norm_pct = float(parts[7].rstrip('%'))
                            except ValueError:
                                pass

                        # Parse uptime (rest of line)
                        if len(parts) > 8:
                            ldom.uptime = ' '.join(parts[8:])

                        # Check if this is the primary domain
                        ldom.is_primary = (ldom.name == 'primary')

                        current_ldom = ldom
                    i += 1
                    continue

                if not current_ldom:
                    i += 1
                    continue

                # Parse section headers
                if line in ['SOFTSTATE', 'UUID', 'MAC', 'HOSTID', 'CONTROL', 'DEPENDENCY',
                           'CORE', 'VCPU', 'MEMORY', 'CONSTRAINT', 'VARIABLES', 'IO',
                           'VCC', 'VSW', 'VDS', 'NETWORK', 'DISK', 'VCONS']:
                    current_section = line
                    i += 1
                    continue

                # Parse section content
                if current_section == 'SOFTSTATE' and line:
                    current_ldom.softstate = line

                elif current_section == 'UUID' and line:
                    current_ldom.uuid = line

                elif current_section == 'MAC' and line:
                    current_ldom.mac_address = line

                elif current_section == 'HOSTID' and line:
                    current_ldom.hostid = line

                elif current_section == 'CONTROL' and '=' in line:
                    key, value = line.split('=', 1)
                    if key == 'failure-policy':
                        current_ldom.failure_policy = value
                    elif key == 'extended-mapin-space':
                        current_ldom.extended_mapin_space = value
                    elif key == 'cpu-arch':
                        current_ldom.cpu_arch = value
                    elif key == 'shutdown-group':
                        current_ldom.shutdown_group = value
                    elif key == 'boot-policy':
                        current_ldom.boot_policy = value

                elif current_section == 'DEPENDENCY' and '=' in line:
                    if line.startswith('master='):
                        current_ldom.master = line.split('=', 1)[1].strip()

                elif current_section == 'CORE' and line and not line.startswith('CID'):
                    parts = line.split()
                    if len(parts) >= 2:
                        try:
                            cid = int(parts[0])
                            # Parse cpuset like "(0, 1, 2, 3, 4, 5, 6, 7)"
                            cpuset_str = ' '.join(parts[1:])
                            cpuset = []
                            if '(' in cpuset_str and ')' in cpuset_str:
                                cpuset_str = cpuset_str.strip('()')
                                cpuset = [int(x.strip()) for x in cpuset_str.split(',')]
                            current_ldom.cores.append(LDOMCore(cid=cid, cpuset=cpuset))
                        except ValueError:
                            pass

                elif current_section == 'VCPU' and line and not line.startswith('VID'):
                    parts = line.split()
                    if len(parts) >= 3:
                        try:
                            vid = int(parts[0])
                            pid = int(parts[1])
                            cid = int(parts[2])
                            util = float(parts[3].rstrip('%')) if len(parts) > 3 and '%' in parts[3] else 0.0
                            norm = float(parts[4].rstrip('%')) if len(parts) > 4 and '%' in parts[4] else 0.0
                            strand = float(parts[5].rstrip('%')) if len(parts) > 5 and '%' in parts[5] else 0.0
                            current_ldom.vcpus.append(LDOMVCpu(vid=vid, pid=pid, cid=cid, util_pct=util, norm_pct=norm, strand_pct=strand))
                        except ValueError:
                            pass

                elif current_section == 'MEMORY' and line and not line.startswith('RA'):
                    parts = line.split()
                    if len(parts) >= 3:
                        mem = LDOMMemory(ra=parts[0], pa=parts[1])
                        mem.size_gb = self._parse_size_to_gb(parts[2])
                        current_ldom.memory_blocks.append(mem)

                elif current_section == 'IO' and line and not line.startswith('DEVICE'):
                    parts = line.split()
                    if parts:
                        device = LDOMIODevice(device=parts[0])
                        device.pseudonym = parts[1] if len(parts) > 1 else ""
                        device.options = parts[2] if len(parts) > 2 else ""
                        current_ldom.io_devices.append(device)

                elif current_section == 'VSW' and line and not line.startswith('NAME') and not line.startswith('----'):
                    parts = line.split()
                    if parts:
                        vsw = LDOMVSwitch(name=parts[0])
                        vsw.mac_address = parts[1] if len(parts) > 1 else ""
                        vsw.net_dev = parts[2] if len(parts) > 2 else ""
                        if len(parts) > 3 and '|' in parts[3]:
                            vlan_parts = parts[3].split('|')
                            vsw.dvid = vlan_parts[0] if len(vlan_parts) > 0 else ""
                            vsw.pvid = vlan_parts[1] if len(vlan_parts) > 1 else ""
                            vsw.vids = vlan_parts[2] if len(vlan_parts) > 2 else ""
                        current_ldom.vswitches.append(vsw)

                elif current_section == 'VDS' and line and not line.startswith('NAME'):
                    # VDS lines can be indented (continuation) or new volume
                    if line and not line[0].isspace():
                        # New volume entry
                        parts = line.split()
                        if parts:
                            vds = LDOMVDiskService(volume_name=parts[0])
                            vds.options = parts[1] if len(parts) > 1 else ""
                            vds.mpgroup = parts[2] if len(parts) > 2 else ""
                            vds.device = parts[3] if len(parts) > 3 else ""
                            current_ldom.vdisk_services.append(vds)
                    else:
                        # Continuation - this is the device path
                        if current_ldom.vdisk_services:
                            current_ldom.vdisk_services[-1].device = line.strip()

                elif current_section == 'NETWORK' and line and not line.startswith('NAME') and not line.startswith('----'):
                    parts = line.split()
                    if parts:
                        net = LDOMNetwork(name=parts[0])
                        net.service = parts[1] if len(parts) > 1 else ""
                        net.mac_address = parts[2] if len(parts) > 2 else ""
                        if len(parts) > 3 and '|' in parts[3]:
                            vlan_parts = parts[3].split('|')
                            net.pvid = vlan_parts[0] if len(vlan_parts) > 0 else ""
                            net.pvlan = vlan_parts[1] if len(vlan_parts) > 1 else ""
                            net.vids = vlan_parts[2] if len(vlan_parts) > 2 else ""
                        current_ldom.network_devices.append(net)

                elif current_section == 'DISK' and line and not line.startswith('NAME'):
                    parts = line.split()
                    if len(parts) >= 2:
                        disk = LDOMDisk(name=parts[0], volume=parts[1])
                        disk.timeout = parts[2] if len(parts) > 2 else ""
                        disk.device_id = parts[3] if len(parts) > 3 else ""
                        disk.device = parts[4] if len(parts) > 4 else ""
                        disk.server = parts[5] if len(parts) > 5 else ""
                        disk.mpgroup = parts[6] if len(parts) > 6 else ""
                        current_ldom.disk_devices.append(disk)

                elif current_section == 'VCONS' and line and not line.startswith('NAME'):
                    parts = line.split()
                    if len(parts) >= 1:
                        current_ldom.vcons_name = parts[0] if parts[0] != 'UART' else ""
                        current_ldom.vcons_service = parts[1] if len(parts) > 1 and parts[1] != 'UART' else ""
                        current_ldom.vcons_port = parts[2] if len(parts) > 2 else ""
                        current_ldom.vcons_logging = parts[3] if len(parts) > 3 else ""

                i += 1

            # Add last LDOM
            if current_ldom and current_ldom.name:
                ldoms.append(current_ldom)

        except Exception as e:
            pass  # Return what we have so far

        return ldoms

    def calculate_ldom_total_resources(self, ldoms: List[LDOM], system_info: SystemInfo) -> dict:
        """
        Calculate total system resources across all LDOMs.

        When running in a control domain (primary LDOM), the OS-reported resources
        (CPUs from psrinfo, memory from prtconf, storage from df) only reflect what's
        allocated to the control domain itself, NOT the total physical resources.

        Resources allocated to guest domains are not visible at the OS level in the
        control domain. To get accurate total system resources, we need to sum up
        allocations across all LDOMs.

        Args:
            ldoms: List of all LDOMs configured on the system
            system_info: System info from OS commands (reflects control domain only)

        Returns:
            Dictionary with total resource calculations:
            {
                'total_vcpus': Total vCPUs across all LDOMs,
                'total_memory_gb': Total memory across all LDOMs,
                'control_domain_vcpus': vCPUs allocated to control domain,
                'control_domain_memory_gb': Memory allocated to control domain,
                'guest_domain_vcpus': vCPUs allocated to guest domains,
                'guest_domain_memory_gb': Memory allocated to guest domains,
                'is_control_domain': True if running on primary/control domain,
                'ldom_count': Total number of LDOMs,
                'note': Explanatory note about resource allocation
            }
        """
        if not ldoms:
            return {
                'total_vcpus': system_info.num_cpus,
                'total_memory_gb': 0,
                'control_domain_vcpus': 0,
                'control_domain_memory_gb': 0,
                'guest_domain_vcpus': 0,
                'guest_domain_memory_gb': 0,
                'is_control_domain': False,
                'ldom_count': 0,
                'note': 'No LDOM configuration detected - using OS-reported values'
            }

        # Find primary domain
        primary_ldom = next((ldom for ldom in ldoms if ldom.is_primary), None)

        # Calculate totals across all LDOMs
        total_vcpus = sum(ldom.vcpu_count for ldom in ldoms)
        total_memory_gb = sum(ldom.memory_gb for ldom in ldoms)

        # Calculate guest domain totals
        guest_ldoms = [ldom for ldom in ldoms if not ldom.is_primary]
        guest_vcpus = sum(ldom.vcpu_count for ldom in guest_ldoms)
        guest_memory_gb = sum(ldom.memory_gb for ldom in guest_ldoms)

        # Control domain values
        control_vcpus = primary_ldom.vcpu_count if primary_ldom else 0
        control_memory_gb = primary_ldom.memory_gb if primary_ldom else 0

        return {
            'total_vcpus': total_vcpus,
            'total_memory_gb': total_memory_gb,
            'control_domain_vcpus': control_vcpus,
            'control_domain_memory_gb': control_memory_gb,
            'guest_domain_vcpus': guest_vcpus,
            'guest_domain_memory_gb': guest_memory_gb,
            'is_control_domain': primary_ldom is not None,
            'ldom_count': len(ldoms),
            'note': f'LDOM system detected: {total_vcpus} total vCPUs and {total_memory_gb:.1f}GB total memory across {len(ldoms)} domain(s). OS-reported values ({system_info.num_cpus} CPUs) reflect control domain only.'
        }

    def parse_zones(self) -> List[Zone]:
        """Parse Solaris zone configuration"""
        zones = []

        # Parse zoneadm list output for basic info
        zoneadm_file = self.bundle_path / "sysconfig" / "zoneadm-list-cv.out"
        zone_dict = {}

        if zoneadm_file.exists():
            with open(zoneadm_file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    # Skip header
                    if 'ID NAME' in line or 'STATUS' in line:
                        continue

                    parts = line.split()
                    if len(parts) >= 6:
                        zone = Zone(
                            zone_id=parts[0] if parts[0] != '-' else "",
                            name=parts[1],
                            status=parts[2],
                            path=parts[3],
                            brand=parts[4],
                            ip_type=parts[5]
                        )
                        zone_dict[zone.name] = zone

        # Parse zonecfg info files for detailed configuration
        zonecfg_files = list(self.bundle_path.glob("sysconfig/zonecfg-z-*-info.out"))
        for zonecfg_file in zonecfg_files:
            # Extract zone name from filename
            match = re.search(r'zonecfg-z-(.+?)-info\.out', zonecfg_file.name)
            if not match:
                continue

            zone_name = match.group(1)
            zone = zone_dict.get(zone_name)
            if not zone:
                zone = Zone(name=zone_name)
                zone_dict[zone_name] = zone

            with open(zonecfg_file, 'r', encoding='utf-8', errors='ignore') as f:
                current_section = None
                fs_data = {}
                net_data = {}

                for line in f:
                    line = line.strip()

                    if line.startswith('zonename:'):
                        zone.name = line.split(':', 1)[1].strip()
                    elif line.startswith('zonepath:'):
                        zone.path = line.split(':', 1)[1].strip()
                    elif line.startswith('autoboot:'):
                        zone.autoboot = line.split(':', 1)[1].strip()
                    elif line.startswith('pool:'):
                        zone.pool = line.split(':', 1)[1].strip()
                    elif line == 'fs:':
                        if fs_data:
                            zone.filesystems.append(ZoneFilesystem(**fs_data))
                        fs_data = {}
                        current_section = 'fs'
                    elif line == 'net:':
                        if net_data:
                            zone.networks.append(ZoneNetwork(**net_data))
                        net_data = {}
                        current_section = 'net'
                    elif current_section == 'fs' and ':' in line:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip()
                        if key == 'dir':
                            fs_data['dir'] = value
                        elif key == 'special':
                            fs_data['special'] = value
                        elif key == 'type':
                            fs_data['type'] = value
                    elif current_section == 'net' and ':' in line:
                        key, value = line.split(':', 1)
                        key = key.strip()
                        value = value.strip()
                        if key == 'address':
                            net_data['address'] = value
                            zone.ip_addresses.append(value.split('/')[0])
                        elif key == 'physical':
                            net_data['physical'] = value
                        elif key == 'defrouter':
                            net_data['defrouter'] = value

                # Add last items
                if fs_data and 'dir' in fs_data:
                    zone.filesystems.append(ZoneFilesystem(**fs_data))
                if net_data and net_data:
                    zone.networks.append(ZoneNetwork(**net_data))

        zones = list(zone_dict.values())
        # Sort: global first, then running, then configured, then installed, then others, then by name
        status_priority = {'running': 1, 'configured': 2, 'installed': 3}
        zones.sort(key=lambda z: (
            z.name != 'global',  # Global zone first
            status_priority.get(z.status, 99),  # Then by status priority
            z.name  # Then alphabetically by name
        ))
        return zones

    def parse_luns_from_luxadm(self) -> Dict[str, SANLun]:
        """Parse luxadm probe output to build physical LUN map with all paths"""
        # Key: (node_wwn, lun_hex) -> SANLun object
        physical_luns = {}

        probe_file = self.bundle_path / "disks" / "luxadm_probe_-p.out"
        if not probe_file.exists():
            return physical_luns

        with open(probe_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        current_node_wwn = None
        i = 0

        while i < len(lines):
            line = lines[i].strip()

            # Match: "Node WWN:50060160c8e00f85  Device Type:Disk device"
            node_match = re.match(r'Node WWN:([0-9a-fA-F]+)', line, re.IGNORECASE)
            if node_match:
                current_node_wwn = node_match.group(1).lower()
                i += 1
                continue

            # Match logical path: "Logical Path:/dev/rdsk/c1t5006016D48E00F85d0s2"
            path_match = re.match(r'Logical Path:(/dev/r?dsk/(c\d+t([0-9A-F]+)d(\d+))s\d+)', line, re.IGNORECASE)
            if path_match and current_node_wwn:
                logical_path = path_match.group(1)
                os_device = path_match.group(2)  # e.g., c1t5006016D48E00F85d0
                target_wwn = path_match.group(3).lower()  # Target port WWN
                lun_dec = int(path_match.group(4))  # LUN number in decimal

                # Read next line for physical path
                if i + 1 < len(lines) and lines[i + 1].strip().startswith('Physical Path:'):
                    i += 2  # Skip "Physical Path:" line
                    if i < len(lines):
                        physical_path = lines[i].strip()

                        # Extract HBA device path and LUN hex from physical path
                        # Example: /devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0/ssd@w5006016d48e00f85,0:c,raw
                        hba_match = re.match(r'(/devices/.+?/fp@\d+,\d+)/ssd@w[0-9a-fA-F]+,([0-9a-fA-F]+):', physical_path)
                        if hba_match:
                            hba_device_path = hba_match.group(1)
                            lun_hex = hba_match.group(2)  # LUN in hex (0, 1, a, b, etc.)

                            # Create or get physical LUN
                            lun_key = (current_node_wwn, lun_hex)
                            if lun_key not in physical_luns:
                                physical_luns[lun_key] = SANLun(
                                    node_wwn=current_node_wwn,
                                    lun_hex=lun_hex,
                                    lun_decimal=int(lun_hex, 16)
                                )

                            # Add this path to the LUN
                            path = FCPath(
                                os_device=os_device,
                                logical_path=logical_path,
                                physical_path=physical_path,
                                hba_device_path=hba_device_path,
                                target_port_wwn=target_wwn,
                                lun_hex=lun_hex
                            )
                            physical_luns[lun_key].paths.append(path)
                            if os_device not in physical_luns[lun_key].os_devices:
                                physical_luns[lun_key].os_devices.append(os_device)

            i += 1

        return physical_luns

    def enrich_luns_from_format(self, physical_luns: Dict[str, SANLun]) -> List[SANLun]:
        """Enrich physical LUNs with vendor/size info from format output"""
        format_file = self.bundle_path / "disks" / "format.out"
        if not format_file.exists():
            return list(physical_luns.values())

        # Build a reverse map: os_device -> (node_wwn, lun_hex)
        device_to_lun = {}
        for (node_wwn, lun_hex), lun in physical_luns.items():
            for os_dev in lun.os_devices:
                device_to_lun[os_dev] = (node_wwn, lun_hex)

        with open(format_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # Match LUN entry: "2. c1t5006016D48E00F85d0 <drive type unknown>"
            # or "3. c1t5006016D48E00F85d1 <EMC-SYMMETRIX-5874 cyl 65533 alt 2 hd 30 sec 266>"
            match = re.match(r'\s*\d+\.\s+(c\d+t[0-9A-F]+d\d+)\s+<(.+)>', line, re.IGNORECASE)
            if match:
                os_device = match.group(1)
                desc = match.group(2)

                # Find the corresponding physical LUN
                if os_device in device_to_lun:
                    lun_key = device_to_lun[os_device]
                    lun = physical_luns[lun_key]

                    # Only update if not already set (use first matching device's info)
                    if not lun.vendor:
                        # Parse description
                        if 'drive type unknown' in desc.lower():
                            # Could be gatekeeper or failed disk
                            lun.vendor = "Unknown"
                            lun.product = "UNKNOWN"
                            # Will determine if gatekeeper or failed after parsing geometry
                            lun.is_failed = True  # Assume failed until proven otherwise
                        else:
                            # Parse vendor, product, and geometry
                            # Format: "EMC-SYMMETRIX-5874 cyl 65533 alt 2 hd 30 sec 266"
                            parts = desc.split()
                            if len(parts) > 0:
                                # Vendor-Product-Model
                                vendor_parts = parts[0].split('-')
                                if len(vendor_parts) >= 2:
                                    lun.vendor = vendor_parts[0]
                                    lun.product = vendor_parts[1]
                                    if len(vendor_parts) >= 3:
                                        lun.model = vendor_parts[2]

                                # Extract geometry
                                try:
                                    if 'cyl' in desc:
                                        cyl_idx = desc.find('cyl')
                                        cyl_str = desc[cyl_idx:].split()[1]
                                        lun.cylinders = int(cyl_str)

                                    if 'hd' in desc:
                                        hd_idx = desc.find('hd')
                                        hd_str = desc[hd_idx:].split()[1]
                                        lun.heads = int(hd_str)

                                    if 'sec' in desc:
                                        sec_idx = desc.find('sec')
                                        sec_str = desc[sec_idx:].split()[1]
                                        lun.sectors = int(sec_str)

                                    # Calculate size in MB
                                    if lun.cylinders and lun.heads and lun.sectors:
                                        size_bytes = lun.cylinders * lun.heads * lun.sectors * 512
                                        lun.size_mb = size_bytes / (1024 * 1024)

                                        # Gatekeeper detection: EMC SYMMETRIX LUNs ~1MB (typically < 5MB)
                                        if lun.vendor == "EMC" and lun.product == "SYMMETRIX" and lun.size_mb < 5.0:
                                            lun.is_gatekeeper = True
                                            lun.is_failed = False
                                        else:
                                            lun.is_failed = False  # Has valid geometry, not failed
                                except (ValueError, IndexError):
                                    pass

                        # Special case: "drive type unknown" with valid luxadm paths is likely gatekeeper
                        if lun.is_failed and len(lun.paths) > 0:
                            lun.vendor = "EMC"
                            lun.product = "GATEKEEPER"
                            lun.is_gatekeeper = True
                            lun.is_failed = False

            i += 1

        return list(physical_luns.values())

    def parse_hba_ports(self) -> List[HBAPort]:
        """Parse HBA port information from luxadm output"""
        ports = []
        port_file = self.bundle_path / "disks" / "luxadm_-e_port.out"

        if not port_file.exists():
            return ports

        with open(port_file, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()

                # Match: /devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0:devctl             CONNECTED
                match = re.match(r'(/devices/.+?):devctl\s+(CONNECTED|NOT CONNECTED)', line)
                if match:
                    device_path = match.group(1)
                    status = match.group(2)

                    # Extract port number from device path
                    port_match = re.search(r'/fp@(\d+)', device_path)
                    port_number = int(port_match.group(1)) if port_match else 0

                    # Extract PCI slot info
                    pci_match = re.search(r'pci@([^/]+)', device_path)
                    pci_slot = pci_match.group(1) if pci_match else ""

                    port = HBAPort(
                        device_path=device_path,
                        port_wwn="",  # Will be filled from fcinfo or dump_map
                        node_wwn="",
                        status=status,
                        port_number=port_number,
                        pci_slot=pci_slot
                    )
                    ports.append(port)

        # Parse cfg device mapping and add to ports
        cfg_map = self.parse_cfg_device_map()
        for port in ports:
            # Try to match device path to cfg device
            # The device path might be like /devices/.../fp@0,0
            # and cfg device might be linked to /devices/.../fp@0,0:devctl
            for dev_path, cfg_dev in cfg_map.items():
                if port.device_path in dev_path:
                    port.cfg_device = cfg_dev
                    break

        return ports

    def parse_solaris_multipath(self) -> Dict[str, SANLun]:
        """Parse Solaris native multipathing (mpathadm) output"""
        physical_luns = {}
        mpathadm_dir = self.bundle_path / "disks" / "mpathadm"

        if not mpathadm_dir.exists():
            return physical_luns

        # Parse mpathadm list LU output
        list_lu_file = mpathadm_dir / "mpathadm_list_LU.out"
        if not list_lu_file.exists():
            return physical_luns

        try:
            with open(list_lu_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            # Parse each logical unit
            # Format is typically:
            #     /dev/rdsk/c4t600144F0B52C35000000528CC5F0001d0s2
            #         Total Path Count: 4
            #         Operational Path Count: 4
            i = 0
            while i < len(lines):
                line = lines[i].strip()
                lu_match = re.match(r'/dev/r?dsk/(c\d+t([0-9A-Fa-f]+)d\d+)s\d+', line)
                if lu_match:
                    os_device = lu_match.group(1)
                    target_id = lu_match.group(2).lower()

                    # Extract path counts from the next lines
                    total_paths = 0
                    operational_paths = 0

                    # Look ahead for path count lines
                    if i + 1 < len(lines):
                        total_match = re.search(r'Total Path Count:\s*(\d+)', lines[i+1])
                        if total_match:
                            total_paths = int(total_match.group(1))

                    if i + 2 < len(lines):
                        op_match = re.search(r'Operational Path Count:\s*(\d+)', lines[i+2])
                        if op_match:
                            operational_paths = int(op_match.group(1))

                    # Try to parse the target ID as a WWN
                    # In Solaris MPxIO, the target is often the full WWN (16 or 32 hex characters)
                    if len(target_id) >= 16:  # WWN length in hex (16 or 32 chars)
                        node_wwn = target_id
                        # Create LUN entry
                        # We'll use a default LUN of 0 since mpathadm doesn't always show it explicitly
                        lun_hex = "0"
                        lun_key = (node_wwn, lun_hex)

                        if lun_key not in physical_luns:
                            physical_luns[lun_key] = SANLun(
                                node_wwn=node_wwn,
                                lun_hex=lun_hex,
                                lun_decimal=0,
                                total_path_count=total_paths,
                                operational_path_count=operational_paths
                            )
                        else:
                            # Update path counts if not already set
                            if physical_luns[lun_key].total_path_count == 0:
                                physical_luns[lun_key].total_path_count = total_paths
                            if physical_luns[lun_key].operational_path_count == 0:
                                physical_luns[lun_key].operational_path_count = operational_paths

                        if os_device not in physical_luns[lun_key].os_devices:
                            physical_luns[lun_key].os_devices.append(os_device)

                i += 1

            # Parse individual LU detail files (mpathadm_show_lu_*.out)
            for lu_file in mpathadm_dir.glob("mpathadm_show_lu_*.out"):
                try:
                    with open(lu_file, 'r', encoding='utf-8', errors='ignore') as f:
                        lu_content = f.read()

                    # Extract logical unit name
                    lu_name_match = re.search(r'Logical Unit:\s*(/dev/r?dsk/(c\d+t([0-9A-Fa-f]+)d(\d+))s\d+)', lu_content)
                    if lu_name_match:
                        os_device = lu_name_match.group(2)
                        target_id = lu_name_match.group(3).lower()
                        lun_decimal = int(lu_name_match.group(4))

                        if len(target_id) >= 16:  # WWN length in hex (16 or 32 chars)
                            node_wwn = target_id
                            lun_hex = format(lun_decimal, 'x')
                            lun_key = (node_wwn, lun_hex)

                            if lun_key not in physical_luns:
                                physical_luns[lun_key] = SANLun(
                                    node_wwn=node_wwn,
                                    lun_hex=lun_hex,
                                    lun_decimal=lun_decimal
                                )

                            lun = physical_luns[lun_key]
                            if os_device not in lun.os_devices:
                                lun.os_devices.append(os_device)

                            # Extract vendor and product info
                            vendor_match = re.search(r'Vendor:\s*(.+)', lu_content)
                            if vendor_match and not lun.vendor:
                                lun.vendor = vendor_match.group(1).strip()

                            product_match = re.search(r'Product:\s*(.+)', lu_content)
                            if product_match and not lun.product:
                                lun.product = product_match.group(1).strip()

                            # Parse paths - match each path block
                            # Pattern matches: Initiator Port Name through Path State
                            path_pattern = r'Initiator Port Name:\s*([0-9a-fA-F]+)\s+Target Port Name:\s*([0-9a-fA-F]+)\s+Logical Unit Number:\s*(\d+)'
                            for path_match in re.finditer(path_pattern, lu_content):
                                initiator_wwn = path_match.group(1).lower()
                                target_wwn = path_match.group(2).lower()
                                path_lun_decimal = int(path_match.group(3))

                                # Update the LUN decimal if we found it from the path info
                                if path_lun_decimal > 0 and lun.lun_decimal == 0:
                                    lun.lun_decimal = path_lun_decimal
                                    lun.lun_hex = format(path_lun_decimal, 'x')

                                # Create FC path entry
                                path = FCPath(
                                    os_device=os_device,
                                    logical_path=os_device,
                                    physical_path="",
                                    hba_device_path="",
                                    target_port_wwn=target_wwn,
                                    lun_hex=format(path_lun_decimal, 'x')
                                )
                                lun.paths.append(path)

                except Exception:
                    continue

        except Exception:
            pass

        return physical_luns

    def parse_cfg_device_map(self) -> Dict[str, str]:
        """Parse ls-l_dev_cfg.out to map device paths to /dev/cfg/c# devices"""
        cfg_map = {}
        cfg_file = self.bundle_path / "disks" / "ls-l_dev_cfg.out"

        if not cfg_file.exists():
            return cfg_map

        try:
            with open(cfg_file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    # Match lines like: lrwxrwxrwx   1 root  root  57 Jan 15 10:30 c1 -> ../../devices/pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0:devctl
                    match = re.match(r'.*\s+(c\d+)\s+->\s+(\.\./\.\./devices/.+)', line)
                    if match:
                        cfg_name = match.group(1)
                        device_link = match.group(2)
                        # Normalize the device path by removing ../../
                        device_path = device_link.replace('../../', '/')
                        cfg_dev = f"/dev/cfg/{cfg_name}"
                        cfg_map[device_path] = cfg_dev
        except Exception as e:
            pass  # Silently handle parsing errors

        return cfg_map

    def parse_ssd_instance_map(self) -> Dict[str, str]:
        """Parse message files to map WWN+LUN to ssd instance numbers
        Returns dict with key 'wwn_lun' (e.g., '5006016d48e00f85_0') -> ssd instance (e.g., 'ssd1613')
        """
        ssd_map = {}
        messages_dir = self.bundle_path / "messages"

        if not messages_dir.exists():
            return ssd_map

        try:
            for msg_file in messages_dir.glob("*"):
                with open(msg_file, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        # Match pattern: WARNING: .../ssd@w5006016d48e00f85,0 (ssd1613):
                        match = re.search(r'/ssd@w([0-9a-fA-F]+),([0-9a-fA-F]+)\s+\((ssd\d+)\)', line)
                        if match:
                            wwn = match.group(1).lower()
                            lun_hex = match.group(2)
                            ssd_instance = match.group(3)
                            # Create key as wwn_lunhex
                            key = f"{wwn}_{lun_hex}"
                            ssd_map[key] = ssd_instance
        except Exception as e:
            pass  # Silently handle parsing errors

        return ssd_map

    def parse_vxvm_os_device_map(self) -> Dict[str, str]:
        """Parse vxdisk-list to map VxVM da_name to OS device name"""
        device_map = {}
        vxdisk_file = self.bundle_path / "disks" / "vxvm" / "vxdisk-list.out"

        if not vxdisk_file.exists():
            return device_map

        with open(vxdisk_file, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                # Skip header line
                if 'DEVICE' in line and 'TYPE' in line:
                    continue

                parts = line.split()
                # Format: DEVICE TYPE DISK GROUP STATUS OS_NATIVE_NAME ATTR
                # Example: emc_clariion0_437 auto:cdsdisk hsd2005_dg01 hsd2005_dg online thinrclm c2t5006016448E00F85d4s2 tprclm ssd, ssd
                if len(parts) >= 7:
                    da_name = parts[0]  # e.g., emc_clariion0_437
                    os_native_name = parts[6]  # e.g., c2t5006016448E00F85d4s2

                    # Remove slice suffix (s2, s0, etc.) to get base os_device
                    if 's' in os_native_name and os_native_name[-1].isdigit():
                        base_device = os_native_name.rsplit('s', 1)[0]  # e.g., c2t5006016448E00F85d4
                        device_map[da_name] = base_device

        return device_map

    def parse_local_disks(self) -> List[LocalDisk]:
        """Parse format.out to identify all disks (local and SAN)"""
        local_disks = []
        format_file = self.bundle_path / "disks" / "format.out"

        if not format_file.exists():
            return local_disks

        with open(format_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        # Find the AVAILABLE DISK SELECTIONS section
        if 'AVAILABLE DISK SELECTIONS:' not in content:
            return local_disks

        # Split by disk entries
        disk_section = content.split('AVAILABLE DISK SELECTIONS:')[1]
        disk_entries = disk_section.split('\n')

        current_disk = None
        for line in disk_entries:
            line = line.strip()

            # Look for disk entry line
            # Old format: "0. c1t0d0 <LSILOGIC-LogicalVolume-3000 cyl 65533 alt 2 hd 32 sec 279>"
            # New format: "14. c0t624A9370373D9D61D86A482100022C67d0 <PURE-FlashArray-8888-300.00GB>"
            # Match both short (c1t0d0) and WWN-based (c0t624A93...d0) device names
            if re.match(r'^\d+\.\s+c\d+t[0-9A-Fa-f]+d\d+', line):
                # Extract device name and disk info
                match = re.match(r'^\d+\.\s+(c\d+t[0-9A-Fa-f]+d\d+)\s+<(.+?)>', line)
                if match:
                    device_name = match.group(1)
                    disk_info = match.group(2)

                    # Try to parse size directly from format like "PURE-FlashArray-8888-200.00GB"
                    size_match = re.search(r'(\d+\.?\d*)(GB|TB|MB)>', disk_info + '>')
                    size_gb = 0

                    if size_match:
                        # New format with size directly specified
                        size_value = float(size_match.group(1))
                        size_unit = size_match.group(2)

                        if size_unit == 'TB':
                            size_gb = size_value * 1024
                        elif size_unit == 'GB':
                            size_gb = size_value
                        elif size_unit == 'MB':
                            size_gb = size_value / 1024

                        # Parse vendor-product-model from the beginning
                        info_parts = disk_info.split('-')
                        vendor = info_parts[0] if len(info_parts) > 0 else ""
                        product = info_parts[1] if len(info_parts) > 1 else ""
                        # Model is everything between product and size
                        model_parts = info_parts[2:-1] if len(info_parts) > 2 else []
                        model = '-'.join(model_parts) if model_parts else ""

                        cyl = heads = sec = 0
                    else:
                        # Old format with geometry - parse it
                        parts = disk_info.split()
                        vendor_product = parts[0] if parts else ""

                        # Split vendor-product-model by dashes
                        vp_parts = vendor_product.split('-')
                        vendor = vp_parts[0] if len(vp_parts) > 0 else ""
                        product = vp_parts[1] if len(vp_parts) > 1 else ""
                        model = vp_parts[2] if len(vp_parts) > 2 else ""

                        # Extract geometry
                        cyl = heads = sec = 0
                        for i, part in enumerate(parts):
                            if part == 'cyl' and i + 1 < len(parts):
                                try:
                                    cyl = int(parts[i + 1])
                                except ValueError:
                                    cyl = 0
                            elif part == 'hd' and i + 1 < len(parts):
                                try:
                                    heads = int(parts[i + 1])
                                except ValueError:
                                    heads = 0
                            elif part == 'sec' and i + 1 < len(parts):
                                try:
                                    sec = int(parts[i + 1])
                                except ValueError:
                                    sec = 0

                        # Calculate size in GB (cyl * heads * sec * 512 bytes / 1024^3)
                        size_gb = (cyl * heads * sec * 512) / (1024 ** 3) if cyl and heads and sec else 0

                    # Determine if it's hardware RAID or SAN
                    is_hardware_raid = False
                    raid_type = "Unknown"
                    if 'LogicalVolume' in product or 'RAID' in product.upper():
                        is_hardware_raid = True
                        raid_type = f"Hardware RAID ({vendor})"
                    elif vendor.upper() in ['PURE', 'EMC', 'NETAPP', 'HITACHI', '3PAR', 'HP', 'DELL']:
                        raid_type = f"SAN ({vendor})"
                    elif 'FlashArray' in product or 'SAN' in product.upper():
                        raid_type = f"SAN ({vendor})"

                    current_disk = LocalDisk(
                        device_name=device_name,
                        vendor=vendor,
                        product=product,
                        model=model,
                        size_gb=size_gb,
                        cylinders=cyl,
                        heads=heads,
                        sectors=sec,
                        is_hardware_raid=is_hardware_raid,
                        raid_type=raid_type
                    )
                    local_disks.append(current_disk)

            # Next line is the device path
            elif current_disk and line.startswith('/'):
                current_disk.device_path = line
                current_disk.paths.append(line)
                current_disk = None

        return local_disks

    def parse_zpools(self) -> List[ZPool]:
        """Parse ZFS pool information from zpool commands"""
        zpools = []

        # Parse zpool status for detailed pool information
        zpool_status_file = self.bundle_path / "disks" / "zfs" / "zpool_status_-v.out"
        if not zpool_status_file.exists():
            return zpools

        try:
            with open(zpool_status_file, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()

            current_pool = None
            in_config = False

            for line in lines:
                line_stripped = line.strip()

                # Check for start of a pool section
                if line.strip().startswith('pool:'):
                    if current_pool:
                        zpools.append(current_pool)
                    pool_name = line.split(':', 1)[1].strip()
                    current_pool = ZPool(name=pool_name)
                    in_config = False
                    continue

                if not current_pool:
                    continue

                if line_stripped.startswith('id:'):
                    current_pool.pool_id = line_stripped.split(':', 1)[1].strip()
                elif line_stripped.startswith('state:'):
                    state = line_stripped.split(':', 1)[1].strip()
                    current_pool.state = state
                    current_pool.health = state
                elif line_stripped.startswith('scan:'):
                    current_pool.scan_status = line_stripped.split(':', 1)[1].strip()
                elif line_stripped.startswith('errors:'):
                    current_pool.errors = line_stripped.split(':', 1)[1].strip()
                elif line_stripped.startswith('config:'):
                    in_config = True
                elif in_config and '\t' in line:
                    # Parse device lines in config section with proper hierarchy handling
                    # Format: "	rpool                      ONLINE        0     0     0"
                    #         "	  mirror-0                 ONLINE        0     0     0"
                    #         "	    c0t0d0                 ONLINE        0     0     0"
                    #         "	    c0t1d0                 ONLINE        0     0     0"

                    # Count indentation to determine hierarchy level
                    indent_count = len(line) - len(line.lstrip())
                    parts = line.split()

                    if len(parts) >= 2:
                        device_name = parts[0]
                        device_state = parts[1] if len(parts) > 1 else ""

                        # Skip header row and pool name row
                        if device_name == "NAME" or device_state == "STATE":
                            continue

                        # Skip the pool name line (first device line with lowest indent)
                        if device_name == current_pool.name:
                            continue

                        read_err = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
                        write_err = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 0
                        cksum_err = int(parts[4]) if len(parts) > 4 and parts[4].isdigit() else 0

                        # Determine device type
                        device_type = "disk"
                        if "mirror" in device_name:
                            device_type = "mirror"
                        elif "raidz" in device_name:
                            device_type = "raidz"
                        elif "spare" in device_name:
                            device_type = "spare"
                        elif "log" in device_name:
                            device_type = "log"
                        elif "cache" in device_name:
                            device_type = "cache"

                        # Create device object
                        device = ZPoolDevice(
                            name=device_name,
                            type=device_type,
                            state=device_state,
                            read_errors=read_err,
                            write_errors=write_err,
                            cksum_errors=cksum_err
                        )

                        # Determine if this is a TLD or a child device based on indentation
                        # TLDs typically have fewer leading spaces than their children
                        # If we see a TLD (mirror/raidz), track it as current TLD
                        # If we see a disk after a TLD, add it to that TLD's devices list
                        if device_type in ["mirror", "raidz", "spare", "log", "cache"]:
                            # This is a top-level device
                            current_pool.devices.append(device)
                        elif len(current_pool.devices) > 0:
                            # Check if last device is a mirror/raidz that could be parent
                            last_device = current_pool.devices[-1]
                            if last_device.type in ["mirror", "raidz"] and indent_count > 0:
                                # This is a leaf vdev under the last TLD
                                last_device.devices.append(device_name)
                            else:
                                # This is a standalone disk (no mirror/raidz parent)
                                current_pool.devices.append(device)
                        else:
                            # First device and it's not a TLD - standalone disk
                            current_pool.devices.append(device)

            # Add the last pool
            if current_pool:
                zpools.append(current_pool)

            # Parse zpool list for capacity information
            zpool_list_file = self.bundle_path / "disks" / "zfs" / "zpool_list.out"
            if zpool_list_file.exists():
                with open(zpool_list_file, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        if line.strip().startswith('NAME'):
                            continue  # Skip header
                        parts = line.split()
                        if len(parts) >= 4:
                            pool_name = parts[0]
                            size_str = parts[1]
                            alloc_str = parts[2]
                            free_str = parts[3]
                            cap_str = parts[4] if len(parts) > 4 else "0%"

                            # Find matching pool
                            for pool in zpools:
                                if pool.name == pool_name:
                                    pool.size_gb = self._parse_size_to_gb(size_str)
                                    pool.allocated_gb = self._parse_size_to_gb(alloc_str)
                                    pool.free_gb = self._parse_size_to_gb(free_str)
                                    pool.capacity_pct = float(cap_str.rstrip('%'))
                                    break

        except Exception as e:
            pass  # Return empty list on error

        return zpools

    def parse_zfs_datasets(self) -> List[ZFSDataset]:
        """Parse ZFS datasets from zfs list command"""
        datasets = []

        zfs_list_file = self.bundle_path / "disks" / "zfs" / "zfs_list.out"
        if not zfs_list_file.exists():
            return datasets

        try:
            with open(zfs_list_file, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    if line.strip().startswith('NAME'):
                        continue  # Skip header

                    parts = line.split()
                    if len(parts) >= 4:
                        name = parts[0]
                        used_str = parts[1]
                        avail_str = parts[2]
                        refer_str = parts[3]
                        mountpoint = parts[4] if len(parts) > 4 else "-"

                        # Extract pool name (first component)
                        pool_name = name.split('/')[0] if '/' in name else name

                        # Determine if this is a filesystem or volume
                        is_filesystem = mountpoint != "-"

                        dataset = ZFSDataset(
                            name=name,
                            pool_name=pool_name,
                            used_gb=self._parse_size_to_gb(used_str),
                            available_gb=self._parse_size_to_gb(avail_str),
                            referenced_gb=self._parse_size_to_gb(refer_str),
                            mountpoint=mountpoint,
                            is_filesystem=is_filesystem
                        )
                        datasets.append(dataset)

        except Exception as e:
            pass  # Return empty list on error

        return datasets

    def _parse_size_to_gb(self, size_str: str) -> float:
        """Convert size string (e.g., '52.5G', '681G', '144K') to GB"""
        size_str = size_str.upper().strip()

        try:
            if size_str.endswith('T'):
                return float(size_str[:-1]) * 1024
            elif size_str.endswith('G'):
                return float(size_str[:-1])
            elif size_str.endswith('M'):
                return float(size_str[:-1]) / 1024
            elif size_str.endswith('K'):
                return float(size_str[:-1]) / (1024 * 1024)
            else:
                # Assume it's in bytes if no suffix
                return float(size_str) / (1024 ** 3)
        except (ValueError, IndexError):
            return 0.0


class HealthAnalyzer:
    """Analyzes Explorer data and identifies health issues"""

    def __init__(self, parser: ExplorerParser):
        self.parser = parser
        self.issues = []
        self.disk_events = []  # All disk events
        self.vxvm_disk_groups = []
        self.hba_errors = []

    def parse_all_message_files(self) -> List[DiskEvent]:
        """Parse all message files including rotated logs with context"""
        all_events = []

        # Find all message files (including rotated ones)
        msg_files = self.parser.find_files("EXPLORER_XPLR_msg*.txt")

        print(f"Found {len(msg_files)} message file(s) to analyze...")

        for msg_file in msg_files:
            content = self.parser.read_file(msg_file)
            if not content:
                continue

            sections = self.parser.parse_sections(content)
            for section_name, section_content in sections.items():
                verbatim, _ = self.parser.parse_verbatim_block(section_content)
                if not verbatim:
                    continue

                # Parse log lines with context (3 lines before and after)
                lines = verbatim.split('\n')
                context_window = 3  # Number of lines before/after to capture

                for idx, line in enumerate(lines):
                    if not line.strip():
                        continue

                    event = self.parse_disk_event_line(line, msg_file)
                    if event:
                        # Capture context lines before
                        start_idx = max(0, idx - context_window)
                        event.context_before = [
                            lines[i].strip() for i in range(start_idx, idx)
                            if lines[i].strip()
                        ]

                        # Capture context lines after
                        end_idx = min(len(lines), idx + context_window + 1)
                        event.context_after = [
                            lines[i].strip() for i in range(idx + 1, end_idx)
                            if lines[i].strip()
                        ]

                        all_events.append(event)

        return all_events

    def parse_disk_event_line(self, line: str, source_file: str) -> Optional[DiskEvent]:
        """Parse a single log line for disk-related events with explanations"""
        # Match various disk error patterns

        # Pattern: "drive offline" messages
        # Oct 20 22:19:17 hsd0003 	drive offline
        # scsi: [ID 107833 kern.warning] WARNING: /pci@0,600000/pci@0/pci@9/lpfc@0/fp@0,0/ssd@w5006016d48e00f85,0 (ssd1613):

        event = None

        # Extract timestamp (first part of line)
        timestamp_match = re.match(r'^(\w+\s+\d+\s+\d+:\d+:\d+)', line)
        timestamp = timestamp_match.group(1) if timestamp_match else ""

        # Check for "drive offline" message
        if 'drive offline' in line.lower():
            # Try to find the device from previous line context or same line
            device_match = re.search(r'\((\w+)\):', line)
            if device_match:
                device_name = device_match.group(1)
            else:
                device_name = "unknown"

            # Extract WWN if present
            wwn_match = re.search(r'@w([0-9a-fA-F]+)', line)
            wwn = wwn_match.group(1) if wwn_match else ""

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                wwn=wwn,
                event_type='offline',
                message=line.strip(),
                source_file=source_file,
                explanation="Disk went offline - indicates complete loss of connectivity to the disk. This is a CRITICAL issue that can cause data unavailability or corruption. Common causes include: FC cable failure, SAN switch port issues, disk controller failure, or storage array problems. Immediate investigation required."
            )

        # Check for SCSI warnings
        elif 'scsi:' in line and 'WARNING:' in line:
            # Extract device name
            device_match = re.search(r'\((\w+)\):', line)
            device_name = device_match.group(1) if device_match else "unknown"

            # Extract WWN
            wwn_match = re.search(r'@w([0-9a-fA-F]+)', line)
            wwn = wwn_match.group(1) if wwn_match else ""

            # Determine event type and explanation
            if 'offline' in line.lower():
                event_type = 'offline'
                explanation = "SCSI subsystem reported device offline - the kernel detected the disk is no longer accessible. This triggers I/O failures and can impact running applications. Check physical connections, HBA status, and SAN fabric."
            elif 'error' in line.lower():
                event_type = 'error'
                explanation = "SCSI error detected - indicates communication problems between the host and storage device. May be transient or symptomatic of hardware failure. Review error counts and investigate if errors persist."
            else:
                event_type = 'warning'
                explanation = "SCSI warning logged - potential issue detected with disk communication. While not immediately critical, warnings can indicate degrading hardware or intermittent connectivity issues that may escalate."

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                wwn=wwn,
                event_type=event_type,
                message=line.strip(),
                source_file=source_file,
                explanation=explanation
            )

        # Check for I/O errors
        elif ('i/o error' in line.lower() or 'read error' in line.lower() or
              'write error' in line.lower()):
            device_match = re.search(r'(sd\d+|c\d+t\S+d\d+)', line)
            device_name = device_match.group(1) if device_match else "unknown"

            # Determine specific I/O error type
            if 'read error' in line.lower():
                explanation = "Disk READ error - failed to read data from the disk. This can indicate bad sectors, failing disk media, or controller issues. Data integrity may be at risk. Run diagnostics and consider disk replacement if errors persist."
            elif 'write error' in line.lower():
                explanation = "Disk WRITE error - failed to write data to the disk. This is CRITICAL as it can cause data loss or corruption. Common causes: bad sectors, full disk, write-protected media, or hardware failure. Immediate action required."
            else:
                explanation = "Generic I/O error - the system failed to complete a read or write operation. This indicates problems with data transfer between the system and storage. Investigate disk health, connections, and storage array status."

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                event_type='io_error',
                message=line.strip(),
                source_file=source_file,
                explanation=explanation
            )

        # Check for transport errors
        elif 'transport' in line.lower() and 'error' in line.lower():
            device_match = re.search(r'(sd\d+|c\d+t\S+d\d+)', line)
            device_name = device_match.group(1) if device_match else "unknown"

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                event_type='transport_error',
                message=line.strip(),
                source_file=source_file,
                explanation="Storage transport error - problem with the communication layer between host and storage (FC, iSCSI, SAS). This indicates issues with cables, HBAs, switches, or storage ports. Check physical connections and SAN infrastructure."
            )

        # Check for timeout errors
        elif 'timeout' in line.lower() and ('disk' in line.lower() or 'scsi' in line.lower() or 'sd' in line):
            device_match = re.search(r'(sd\d+|c\d+t\S+d\d+)', line)
            device_name = device_match.group(1) if device_match else "unknown"

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                event_type='timeout',
                message=line.strip(),
                source_file=source_file,
                explanation="I/O timeout - the system gave up waiting for a response from the storage device. This can indicate severely degraded storage performance, overloaded storage arrays, or connectivity issues. May cause application hangs and poor performance."
            )

        return event

    def aggregate_disk_events(self, events: List[DiskEvent]) -> List[DiskAnalysis]:
        """Aggregate events by disk and perform analysis"""
        disk_map = defaultdict(lambda: DiskAnalysis(device_name="", wwn=""))

        for event in events:
            key = event.device_name if event.device_name != "unknown" else event.wwn
            if not key:
                continue

            analysis = disk_map[key]
            if not analysis.device_name:
                analysis.device_name = event.device_name
            if not analysis.wwn and event.wwn:
                analysis.wwn = event.wwn

            analysis.events.append(event)
            analysis.total_events += 1
            analysis.event_types[event.event_type] = analysis.event_types.get(event.event_type, 0) + 1

            # Track first and last seen
            if not analysis.first_seen or event.timestamp < analysis.first_seen:
                analysis.first_seen = event.timestamp
            if not analysis.last_seen or event.timestamp > analysis.last_seen:
                analysis.last_seen = event.timestamp

        # Convert to list
        analyses = list(disk_map.values())

        # Assign severity based on event counts and types
        for analysis in analyses:
            # ANY offline event is critical - indicates complete loss of connectivity
            if analysis.event_types.get('offline', 0) > 0:
                analysis.severity = 'critical'
            elif analysis.event_types.get('error', 0) > 5:
                analysis.severity = 'critical'
            elif analysis.event_types.get('error', 0) > 0:
                analysis.severity = 'warning'
            else:
                analysis.severity = 'info'

        return analyses

    def cross_reference_vxvm(self, disk_analyses: List[DiskAnalysis],
                             disk_groups: List[VxVMDiskGroup]) -> None:
        """Cross-reference disk events with VxVM configuration"""
        # Build WWN to VxVM disk mapping
        wwn_to_disks = {}
        for dg in disk_groups:
            for disk in dg.disks:
                # Extract WWN from da_name if present
                wwn_match = re.search(r'([0-9a-fA-F]{16})', disk.da_name)
                if wwn_match:
                    wwn = wwn_match.group(1).lower()
                    if wwn not in wwn_to_disks:
                        wwn_to_disks[wwn] = []
                    wwn_to_disks[wwn].append(disk)

        # Cross-reference
        for analysis in disk_analyses:
            if analysis.wwn:
                wwn_lower = analysis.wwn.lower()
                if wwn_lower in wwn_to_disks:
                    analysis.vxvm_disks.extend(wwn_to_disks[wwn_lower])
                    for disk in wwn_to_disks[wwn_lower]:
                        analysis.disk_groups.add(disk.disk_group)

        # Find volumes using these disks
        for analysis in disk_analyses:
            for dg in disk_groups:
                if dg.name in analysis.disk_groups:
                    analysis.volumes_using_disk.extend(dg.volumes)

    def cross_reference_hba_errors(self, disk_analyses: List[DiskAnalysis],
                                   hba_errors: List[HBALinkError]) -> None:
        """Cross-reference disk events with HBA link errors"""
        # Build WWN to HBA error mapping
        wwn_to_hba = {}
        for hba_error in hba_errors:
            wwn_to_hba[hba_error.wwn.lower()] = hba_error

        # Cross-reference
        for analysis in disk_analyses:
            if analysis.wwn:
                wwn_lower = analysis.wwn.lower()
                # Check if WWN matches or is contained in HBA error WWN
                for hba_wwn, hba_error in wwn_to_hba.items():
                    if wwn_lower in hba_wwn or hba_wwn in wwn_lower:
                        analysis.hba_errors = hba_error
                        break

    def generate_disk_issue(self, analysis: DiskAnalysis) -> HealthIssue:
        """Generate a health issue from disk analysis"""
        # Build title
        title = f"Disk {analysis.device_name}: {analysis.total_events} Events"
        if analysis.wwn:
            title += f" (WWN: {analysis.wwn})"

        # Build description
        event_summary = ", ".join([f"{count} {etype}" for etype, count in sorted(analysis.event_types.items())])
        description = f"Detected {analysis.total_events} events for this disk: {event_summary}"

        if analysis.first_seen and analysis.last_seen:
            description += f". Events span from {analysis.first_seen} to {analysis.last_seen}"

        # Build recommendation
        recommendation = self.build_recommendation(analysis)

        # Build details
        details = []

        # Add VxVM information
        if analysis.vxvm_disks:
            details.append("=== VxVM Configuration ===")
            for vxdisk in analysis.vxvm_disks:
                details.append(f"  Disk Group: {vxdisk.disk_group}")
                details.append(f"  DM Name: {vxdisk.dm_name}")
                details.append(f"  DA Name: {vxdisk.da_name}")
                if vxdisk.device_path:
                    details.append(f"  Device Path: {vxdisk.device_path}")

        if analysis.volumes_using_disk:
            details.append("=== Affected Volumes ===")
            for vol in analysis.volumes_using_disk:
                details.append(f"  Volume: {vol.name} (DG: {vol.disk_group}, State: {vol.state})")

        # Add HBA error information
        if analysis.hba_errors:
            hba = analysis.hba_errors
            details.append("=== FC HBA Link Errors ===")
            if hba.link_failures > 0:
                details.append(f"  Link Failures: {hba.link_failures}")
            if hba.sync_loss > 0:
                details.append(f"  Sync Loss: {hba.sync_loss}")
            if hba.signal_loss > 0:
                details.append(f"  Signal Loss: {hba.signal_loss}")
            if hba.crc_errors > 0:
                details.append(f"  CRC Errors: {hba.crc_errors}")
            if hba.invalid_words > 0:
                details.append(f"  Invalid Words: {hba.invalid_words}")

        # Add ALL events
        details.append(f"=== All Events ({len(analysis.events)} total) ===")
        for event in analysis.events:
            details.append(f"  [{event.timestamp}] {event.event_type}: {event.message}")

        # Build affected components list
        affected = []
        if analysis.disk_groups:
            affected.extend([f"DG:{dg}" for dg in analysis.disk_groups])
        if analysis.volumes_using_disk:
            affected.extend([f"Vol:{vol.name}" for vol in analysis.volumes_using_disk])

        return HealthIssue(
            severity=analysis.severity,
            category='disk',
            title=title,
            description=description,
            recommendation=recommendation,
            details=details,
            affected_components=affected
        )

    def build_recommendation(self, analysis: DiskAnalysis) -> str:
        """Build intelligent recommendation based on analysis"""
        recommendations = []

        # Check for offline events
        offline_count = analysis.event_types.get('offline', 0)
        if offline_count > 0:
            recommendations.append(f"CRITICAL: Disk going offline {offline_count} times indicates severe connectivity issues.")

            if analysis.hba_errors:
                hba = analysis.hba_errors
                if hba.link_failures > 0 or hba.sync_loss > 0 or hba.signal_loss > 0:
                    recommendations.append("HBA link errors detected - investigate FC cable connections and SAN switch ports.")
                if hba.crc_errors > 0:
                    recommendations.append("CRC errors indicate potential cable or transceiver issues - replace FC cables.")

            if analysis.vxvm_disks:
                recommendations.append(f"This disk is part of VxVM disk group(s): {', '.join(analysis.disk_groups)}")
                recommendations.append("Check VxVM volume redundancy - if RAID-1/5, data may be protected but performance is degraded.")
                recommendations.append("Run 'vxdisk list' and 'vxdg -g <dgname> list' to check current disk/DG status.")

            recommendations.append("Immediate Actions:")
            recommendations.append("1. Check FC HBA status: luxadm -e port")
            recommendations.append("2. Check SAN switch zoning and port status")
            recommendations.append("3. Review /var/adm/messages for additional errors")
            recommendations.append("4. Contact storage team to verify LUN presentation")

        # Check for I/O errors
        io_error_count = analysis.event_types.get('io_error', 0)
        if io_error_count > 5:
            recommendations.append(f"Multiple I/O errors ({io_error_count}) detected - indicates read/write failures.")
            recommendations.append("This could indicate: failing disk media, controller issues, or SAN problems.")
            if analysis.vxvm_disks:
                recommendations.append("Recommend evacuating data from this disk using 'vxdiskadm' or 'vxevac'.")

        # Generic recommendations
        if not recommendations:
            recommendations.append("Monitor this disk for recurring issues.")
            recommendations.append("Review storage array logs for additional information.")

        return " ".join(recommendations)

    def analyze_uptime(self, system_info: SystemInfo) -> List[HealthIssue]:
        """Analyze system uptime"""
        issues = []

        if system_info.uptime:
            match = re.search(r'up\s+(\d+)\s+day', system_info.uptime)
            if match:
                days = int(match.group(1))
                if days > 365:
                    issue = HealthIssue(
                        severity='warning',
                        category='system',
                        title='Extended Uptime',
                        description=f'System has been up for {days} days without a reboot',
                        recommendation='Consider scheduling a maintenance window to apply patches and reboot the system.',
                        details=[system_info.uptime]
                    )
                    issues.append(issue)

        return issues

    def analyze_all(self) -> HealthReport:
        """Run all health checks and return a complete report"""
        print("Parsing system information...")
        system_info = self.parser.parse_system_info()

        print("Parsing VxVM disk group configurations...")
        self.vxvm_disk_groups = self.parser.parse_vxvm_detailed_hierarchy()
        print(f"  Found {len(self.vxvm_disk_groups)} disk group(s)")

        print("Parsing FC HBA link errors...")
        self.hba_errors = self.parser.parse_hba_link_errors()
        print(f"  Found {len(self.hba_errors)} HBA error entry/entries")

        print("Parsing all message files for disk events...")
        self.disk_events = self.parse_all_message_files()
        print(f"  Found {len(self.disk_events)} disk-related event(s)")

        print("Aggregating events by disk...")
        disk_analyses = self.aggregate_disk_events(self.disk_events)
        print(f"  Identified {len(disk_analyses)} unique disk(s) with events")

        print("Cross-referencing with VxVM configuration...")
        self.cross_reference_vxvm(disk_analyses, self.vxvm_disk_groups)

        print("Cross-referencing with HBA errors...")
        self.cross_reference_hba_errors(disk_analyses, self.hba_errors)

        print("Parsing SVM configuration...")
        svm_devices = self.parser.parse_svm_configuration()
        print(f"  Found {len(svm_devices)} SVM device(s)")

        print("Parsing SVM state database replicas...")
        svm_replicas = self.parser.parse_metadb()
        print(f"  Found {len(svm_replicas)} SVM replica(s)")

        print("Parsing filesystem mount points...")
        filesystems = self.parser.parse_vfstab()
        print(f"  Found {len(filesystems)} filesystem(s)")

        print("Parsing filesystem disk usage...")
        filesystem_usage = self.parser.parse_df()
        print(f"  Found usage data for {len(filesystem_usage)} filesystem(s)")

        print("Parsing SAN LUN mapping from luxadm...")
        physical_luns_dict = self.parser.parse_luns_from_luxadm()
        print(f"  Found {len(physical_luns_dict)} physical LUN(s) from luxadm")

        print("Parsing Solaris native multipathing (mpathadm)...")
        solaris_mp_luns = self.parser.parse_solaris_multipath()
        print(f"  Found {len(solaris_mp_luns)} physical LUN(s) from mpathadm")

        # Merge Solaris multipathing LUNs with luxadm LUNs
        for lun_key, mp_lun in solaris_mp_luns.items():
            if lun_key in physical_luns_dict:
                # Merge paths from both sources
                existing_lun = physical_luns_dict[lun_key]
                for path in mp_lun.paths:
                    if path not in existing_lun.paths:
                        existing_lun.paths.append(path)
                for os_dev in mp_lun.os_devices:
                    if os_dev not in existing_lun.os_devices:
                        existing_lun.os_devices.append(os_dev)
                # Use vendor/product from mpathadm if not already set
                if not existing_lun.vendor and mp_lun.vendor:
                    existing_lun.vendor = mp_lun.vendor
                if not existing_lun.product and mp_lun.product:
                    existing_lun.product = mp_lun.product
            else:
                # Add new LUN from mpathadm
                physical_luns_dict[lun_key] = mp_lun

        print("Enriching LUN information from format output...")
        san_luns = self.parser.enrich_luns_from_format(physical_luns_dict)
        total_paths = sum(len(lun.paths) for lun in san_luns)
        print(f"  Total {total_paths} path(s) mapped to {len(san_luns)} LUN(s)")

        # Map ssd instances to LUNs
        print("Mapping ssd# instances to LUNs...")
        ssd_instance_map = self.parser.parse_ssd_instance_map()
        for lun in san_luns:
            key = f"{lun.node_wwn}_{lun.lun_hex}"
            if key in ssd_instance_map:
                lun.ssd_instance = ssd_instance_map[key]

        gatekeeper_count = sum(1 for lun in san_luns if lun.is_gatekeeper)
        failed_count = sum(1 for lun in san_luns if lun.is_failed)
        if gatekeeper_count > 0:
            print(f"  Detected {gatekeeper_count} gatekeeper LUN(s)")
        if failed_count > 0:
            print(f"  WARNING: {failed_count} failed/offline LUN(s) detected")

        print("Parsing HBA ports...")
        hba_ports = self.parser.parse_hba_ports()
        print(f"  Found {len(hba_ports)} HBA port(s)")

        print("Parsing local disks...")
        local_disks = self.parser.parse_local_disks()
        print(f"  Found {len(local_disks)} local disk(s)")
        if local_disks:
            for disk in local_disks:
                raid_status = f" ({disk.raid_type})" if disk.is_hardware_raid else ""
                print(f"    {disk.device_name}: {disk.vendor} {disk.product} - {disk.size_gb:.1f} GB{raid_status}")

        print("Building storage topology...")
        storage_topology = self.parser.build_storage_topology(
            filesystems, svm_devices, svm_replicas, self.vxvm_disk_groups, filesystem_usage
        )
        storage_topology.san_luns = san_luns
        storage_topology.local_disks = local_disks
        storage_topology.hba_ports = hba_ports
        print(f"  Mapped {len(storage_topology.filesystems)} filesystem(s) to storage")

        print("Parsing network configuration...")
        network_interfaces = self.parser.parse_network_config()
        print(f"  Found {len(network_interfaces)} network interface(s)")

        print("Parsing performance metrics...")
        performance_metrics = self.parser.parse_performance_metrics()
        print(f"  Load average: {performance_metrics.load_avg_1min}, {performance_metrics.load_avg_5min}, {performance_metrics.load_avg_15min}")

        print("Parsing security events...")
        security_events = self.parser.parse_security_events()
        print(f"  Found {len(security_events)} security event(s)")

        print("Parsing package information...")
        packages = self.parser.parse_packages()
        print(f"  Found {len(packages)} installed package(s)")

        print("Parsing LDOM configuration...")
        ldoms = self.parser.parse_ldoms()
        print(f"  Found {len(ldoms)} LDOM(s)")

        print("Parsing zone configuration...")
        zones = self.parser.parse_zones()
        print(f"  Found {len(zones)} zone(s)")

        # Link zones to their parent LDOMs
        # For SPARC systems with LDOMs, zones typically run inside LDOMs
        # The global zone in the primary LDOM can see all zones across all LDOMs
        # We'll assume zones belong to the primary LDOM if we can't determine otherwise
        if ldoms and zones:
            primary_ldom = next((ldom for ldom in ldoms if ldom.is_primary), None)
            if primary_ldom:
                for zone in zones:
                    if not zone.parent_ldom:
                        zone.parent_ldom = primary_ldom.name

        print("Generating health issues...")
        all_issues = []

        # Generate issues for each disk with events
        for analysis in disk_analyses:
            issue = self.generate_disk_issue(analysis)
            all_issues.append(issue)

        # Add other health checks
        all_issues.extend(self.analyze_uptime(system_info))

        # Sort by severity
        severity_order = {'critical': 0, 'warning': 1, 'info': 2}
        all_issues.sort(key=lambda x: (severity_order.get(x.severity, 99), x.title))

        return HealthReport(
            system_info=system_info,
            issues=all_issues,
            disk_analyses=disk_analyses,
            storage_topology=storage_topology,
            network_interfaces=network_interfaces,
            ldoms=ldoms,
            zones=zones,
            performance_metrics=performance_metrics,
            security_events=security_events,
            packages=packages,
            bundle_path=str(self.parser.bundle_path)
        )


def is_archive(path: str) -> bool:
    """Check if the path is a compressed archive"""
    path_lower = path.lower()
    return (
        path_lower.endswith('.tar.gz') or
        path_lower.endswith('.tgz') or
        path_lower.endswith('.tar.bz2') or
        path_lower.endswith('.tbz2') or
        path_lower.endswith('.tar.xz') or
        path_lower.endswith('.tar') or
        path_lower.endswith('.zip')
    )


def extract_archive(archive_path: str, extract_to: str) -> str:
    """
    Extract archive to specified directory and return the path to the extracted bundle.

    Args:
        archive_path: Path to the archive file
        extract_to: Directory to extract to

    Returns:
        Path to the extracted explorer bundle directory
    """
    print(f"Extracting archive: {archive_path}")

    archive_path_obj = Path(archive_path)
    if not archive_path_obj.exists():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    # Extract based on file type
    if archive_path.lower().endswith('.zip'):
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            zip_ref.extractall(extract_to)
            print(f"  Extracted ZIP archive to: {extract_to}")
    elif tarfile.is_tarfile(archive_path):
        with tarfile.open(archive_path, 'r:*') as tar_ref:
            tar_ref.extractall(extract_to)
            print(f"  Extracted TAR archive to: {extract_to}")
    else:
        raise ValueError(f"Unsupported archive format: {archive_path}")

    # Find the explorer bundle directory in the extracted content
    # Explorer bundles typically have a directory structure like: explorer.*.hostname-date
    extract_path = Path(extract_to)

    # Look for explorer bundle directory
    explorer_dirs = list(extract_path.glob("explorer.*"))
    if explorer_dirs:
        bundle_dir = explorer_dirs[0]
        print(f"  Found explorer bundle: {bundle_dir.name}")
        return str(bundle_dir)

    # If no explorer directory found, check if we extracted directly into a bundle structure
    # (some archives might not have a top-level explorer directory)
    if (extract_path / "disks").exists() or (extract_path / "etc").exists():
        print(f"  Using extracted directory as bundle: {extract_path}")
        return str(extract_path)

    # If still nothing found, return the extract path and let the parser handle it
    print(f"  WARNING: Could not identify explorer bundle structure, using: {extract_path}")
    return str(extract_path)


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: explorer_analyzer.py <path_to_explorer_bundle_or_archive>")
        print("\nSupported formats:")
        print("  - Uncompressed directory")
        print("  - .tar.gz, .tgz")
        print("  - .tar.bz2, .tbz2")
        print("  - .tar.xz, .tar")
        print("  - .zip")
        print("\nExample:")
        print("  explorer_analyzer.py test_data/explorer.8501c638.hsd0003-2025.10.21.08.00")
        print("  explorer_analyzer.py archives/explorer.tar.gz")
        sys.exit(1)

    input_path = sys.argv[1]
    temp_dir = None
    bundle_path = input_path

    try:
        # Check if input is an archive and extract if needed
        if is_archive(input_path):
            temp_dir = tempfile.mkdtemp(prefix="explorer_extract_")
            print(f"Created temporary directory: {temp_dir}")
            bundle_path = extract_archive(input_path, temp_dir)
            print(f"Using extracted bundle: {bundle_path}\n")

        # Parse the bundle
        parser = ExplorerParser(bundle_path)
        analyzer = HealthAnalyzer(parser)

        # Run analysis
        print("="*70)
        print("Oracle Explorer Bundle Health Check Analyzer - Enhanced Edition")
        print("="*70)
        report = analyzer.analyze_all()

        # Generate and save topology visualization
        if report.storage_topology:
            print("\nGenerating storage topology visualization...")
            topology_viz = parser.generate_topology_visualization(report.storage_topology)
            topology_file = Path(bundle_path).parent / "storage_topology.txt"
            with open(topology_file, 'w', encoding='utf-8') as f:
                f.write(topology_viz)
            print(f"  Saved to: {topology_file}")

        # Display results
        print("\n" + "="*70)
        print("SYSTEM INFORMATION")
        print("="*70)
        print(f"  Hostname: {report.system_info.hostname}")
        print(f"  OS: {report.system_info.os_version}")
        print(f"  Kernel: {report.system_info.kernel_version}")
        print(f"  Platform: {report.system_info.platform}")
        print(f"  CPUs: {report.system_info.num_cpus}")
        print(f"  Uptime: {report.system_info.uptime}")

        # Display storage topology
        if report.storage_topology and report.storage_topology.filesystems:
            print("\n" + "="*70)
            print("STORAGE TOPOLOGY")
            print("="*70)

            for fs in report.storage_topology.filesystems:  # Show ALL filesystems
                print(f"\nFilesystem: {fs.mount_point}")
                print(f"  Device: {fs.device}")
                print(f"  Type: {fs.fs_type}")
                if fs.mount_options:
                    print(f"  Options: {fs.mount_options}")

                # Show SVM topology
                if fs.svm_device:
                    svm = fs.svm_device
                    print(f"\n  Storage Stack (SVM):")
                    print(f"    Device: {svm.name} ({svm.type})")
                    if svm.size:
                        print(f"    Size: {svm.size}")
                    if svm.state:
                        print(f"    State: {svm.state}")

                    if svm.submirrors:
                        print(f"    Submirrors:")
                        for sm in svm.submirrors:
                            print(f"      - {sm.name} (State: {sm.state})")
                            for slice_dev in sm.slices:
                                print(f"        └─ {slice_dev.device}")
                                if slice_dev.physical_disk:
                                    print(f"           Physical: {slice_dev.physical_disk}")

                # Show VxVM topology
                elif fs.vxvm_volume:
                    vol = fs.vxvm_volume
                    print(f"\n  Storage Stack (VxVM):")
                    print(f"    Volume: {vol.name}")
                    print(f"    Type: {vol.type}")
                    print(f"    State: {vol.state}")
                    if fs.vxvm_disk_group:
                        dg = fs.vxvm_disk_group
                        print(f"    Disk Group: {dg.name}")
                        if dg.disks:
                            print(f"    Physical Disks:")
                            for disk in dg.disks:  # Show ALL disks
                                print(f"      - {disk.dm_name} ({disk.da_name})")
                                if disk.device_path:
                                    print(f"        Path: {disk.device_path}")

                if fs.physical_disks:
                    print(f"  Physical Disks: {', '.join(fs.physical_disks)}")

        print("\n" + "="*70)
        print(f"HEALTH ISSUES SUMMARY: {len(report.issues)} issue(s) found")
        print("="*70)

        critical = sum(1 for i in report.issues if i.severity == 'critical')
        warning = sum(1 for i in report.issues if i.severity == 'warning')
        info = sum(1 for i in report.issues if i.severity == 'info')

        print(f"  Critical: {critical}")
        print(f"  Warning:  {warning}")
        print(f"  Info:     {info}")

        print("\n" + "="*70)
        print("DETAILED ISSUES")
        print("="*70)

        for i, issue in enumerate(report.issues, 1):
            print(f"\n[{i}] [{issue.severity.upper()}] {issue.title}")
            print(f"    Category: {issue.category}")
            print(f"    {issue.description}")
            if issue.affected_components:
                print(f"    Affected: {', '.join(issue.affected_components)}")
            if issue.recommendation:
                print(f"\n    RECOMMENDATION:")
                print(f"    {issue.recommendation}")
            if issue.details and len(issue.details) > 0:
                print(f"\n    DETAILS:")
                for detail in issue.details:  # Show ALL details
                    print(f"    {detail}")

        print("\n" + "="*70)
        print("Analysis complete! Run html_report_generator.py to create HTML report.")
        print("="*70)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        # Clean up temporary directory if it was created
        if temp_dir and os.path.exists(temp_dir):
            print(f"\nCleaning up temporary directory: {temp_dir}")
            shutil.rmtree(temp_dir)
            print("Cleanup complete.")


if __name__ == "__main__":
    main()
