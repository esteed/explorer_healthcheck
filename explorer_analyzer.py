#!/usr/bin/env python3
"""
Oracle Explorer Support Bundle Analyzer - Enhanced Version
Analyzes Oracle Solaris Explorer support bundles with comprehensive disk event tracking,
VxVM cross-referencing, and trend analysis.
"""

import os
import re
import sys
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
    num_cpus: int = 0
    uptime: str = ""
    last_reboot: str = ""


@dataclass
class DiskEvent:
    """Individual disk error event"""
    timestamp: str
    device_name: str  # e.g., ssd1613, c1t5006016D48E00F85d0
    wwn: str = ""  # WWN if available
    event_type: str = ""  # offline, error, warning, etc.
    message: str = ""
    source_file: str = ""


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
class VxVMVolume:
    """Veritas Volume Manager volume"""
    name: str
    disk_group: str
    type: str = ""  # fsgen, etc.
    state: str = ""  # ENABLED, DISABLED
    plexes: List[str] = field(default_factory=list)
    subdisks: List[str] = field(default_factory=list)
    size: int = 0


@dataclass
class VxVMDiskGroup:
    """Veritas Volume Manager disk group"""
    name: str
    dgid: str = ""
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


@dataclass
class StorageTopology:
    """Complete storage topology mapping"""
    filesystems: List[Filesystem] = field(default_factory=list)
    svm_devices: List[SVMDevice] = field(default_factory=list)
    vxvm_disk_groups: List[VxVMDiskGroup] = field(default_factory=list)


@dataclass
class HealthReport:
    """Complete health check report"""
    system_info: SystemInfo
    issues: List[HealthIssue] = field(default_factory=list)
    disk_analyses: List[DiskAnalysis] = field(default_factory=list)
    storage_topology: Optional[StorageTopology] = None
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
        """Read a file from the collect directory"""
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

        # Parse cfg_z_global.txt for system info
        content = self.read_file("EXPLORER_XPLR_cfg_z_global.txt")
        if not content:
            return info

        sections = self.parse_sections(content)

        # Extract hostname and OS version from uname output
        for section_name, section_content in sections.items():
            if 'System Name' in section_name or 'uname -a' in section_content:
                verbatim, _ = self.parse_verbatim_block(section_content)
                if verbatim:
                    # Parse: SunOS hsd0003 5.10 Generic_144488-17 sun4u sparc SUNW,SPARC-Enterprise
                    parts = verbatim.strip().split()
                    if len(parts) >= 7:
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
        current_device = None
        current_submirror = None

        for line in verbatim.split('\n'):
            line = line.strip()
            if not line:
                continue

            # Match device line: d1: Mirror
            if ':' in line and not line.startswith(' '):
                parts = line.split(':')
                if len(parts) >= 2:
                    device_name = parts[0].strip()
                    device_type = parts[1].strip().lower()
                    current_device = SVMDevice(name=device_name, type=device_type)
                    devices.append(current_device)
                    current_submirror = None

            # Match submirror line: Submirror 0: d11
            elif 'Submirror' in line and current_device:
                match = re.search(r'Submirror\s+\d+:\s+(\S+)', line)
                if match:
                    submirror_name = match.group(1)
                    current_submirror = SVMSubmirror(name=submirror_name, parent=current_device.name)
                    current_device.submirrors.append(current_submirror)

            # Match state line: State: Okay         Mon May 16 21:40:22 2011
            elif 'State:' in line and current_submirror:
                match = re.search(r'State:\s+(\S+)\s+(.*)', line)
                if match:
                    current_submirror.state = match.group(1)
                    current_submirror.state_timestamp = match.group(2).strip()

            # Match size line: Size: 41945472 blocks (20 GB)
            elif 'Size:' in line:
                match = re.search(r'Size:.*\(([^)]+)\)', line)
                if match:
                    size = match.group(1)
                    if current_submirror:
                        current_submirror.size = size
                    elif current_device:
                        current_device.size = size

            # Match read/write options
            elif 'Read option:' in line and current_device:
                match = re.search(r'Read option:\s+(.+)', line)
                if match:
                    current_device.read_option = match.group(1).strip()

            elif 'Write option:' in line and current_device:
                match = re.search(r'Write option:\s+(.+)', line)
                if match:
                    current_device.write_option = match.group(1).strip()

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
            line = line.strip()
            if not line:
                continue

            # Match device line: d1               m   20GB d11 d12
            parts = line.split()
            if len(parts) >= 2 and parts[0].startswith('d') and not parts[0].startswith('d1'):
                # This is a main device
                device_name = parts[0]
                device_type = parts[1] if len(parts) > 1 else ""
                size = parts[2] if len(parts) > 2 else ""

                # Map type codes
                type_map = {'m': 'mirror', 's': 'stripe', 'r': 'raid5'}
                device_type_name = type_map.get(device_type, device_type)

                current_device = SVMDevice(name=device_name, type=device_type_name, size=size)
                devices.append(current_device)

                # Submirrors are the remaining parts
                if len(parts) > 3:
                    for submirror_name in parts[3:]:
                        if submirror_name.startswith('d'):
                            submirror = SVMSubmirror(name=submirror_name, parent=device_name)
                            current_device.submirrors.append(submirror)

            # Match submirror line:     d11          s   20GB c0t0d0s0
            elif len(parts) >= 3 and parts[0].startswith('d') and current_device:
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

    def parse_vfstab(self) -> List[Filesystem]:
        """Parse /etc/vfstab for filesystem definitions"""
        filesystems = []
        content = self.read_file("EXPLORER_XPLR_R01499_etc_vfstab.lin")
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

    def build_storage_topology(self, filesystems: List[Filesystem],
                               svm_devices: List[SVMDevice],
                               vxvm_disk_groups: List[VxVMDiskGroup]) -> StorageTopology:
        """Build complete storage topology by mapping filesystems to storage"""

        # Build device name maps
        svm_map = {f"/dev/md/dsk/{dev.name}": dev for dev in svm_devices}
        svm_map.update({f"/dev/md/rdsk/{dev.name}": dev for dev in svm_devices})

        vxvm_volume_map = {}
        vxvm_dg_map = {}
        for dg in vxvm_disk_groups:
            for vol in dg.volumes:
                vxvm_volume_map[f"/dev/vx/dsk/{dg.name}/{vol.name}"] = (vol, dg)
                vxvm_volume_map[f"/dev/vx/rdsk/{dg.name}/{vol.name}"] = (vol, dg)
            vxvm_dg_map[dg.name] = dg

        # Map filesystems to their storage backends
        for fs in filesystems:
            # Check if it's an SVM device
            if fs.device in svm_map:
                fs.svm_device = svm_map[fs.device]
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

        topology = StorageTopology(
            filesystems=filesystems,
            svm_devices=svm_devices,
            vxvm_disk_groups=vxvm_disk_groups
        )

        return topology


class HealthAnalyzer:
    """Analyzes Explorer data and identifies health issues"""

    def __init__(self, parser: ExplorerParser):
        self.parser = parser
        self.issues = []
        self.disk_events = []  # All disk events
        self.vxvm_disk_groups = []
        self.hba_errors = []

    def parse_all_message_files(self) -> List[DiskEvent]:
        """Parse all message files including rotated logs"""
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

                # Parse each log line
                for line in verbatim.split('\n'):
                    if not line.strip():
                        continue

                    event = self.parse_disk_event_line(line, msg_file)
                    if event:
                        all_events.append(event)

        return all_events

    def parse_disk_event_line(self, line: str, source_file: str) -> Optional[DiskEvent]:
        """Parse a single log line for disk-related events"""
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
                source_file=source_file
            )

        # Check for SCSI warnings
        elif 'scsi:' in line and 'WARNING:' in line:
            # Extract device name
            device_match = re.search(r'\((\w+)\):', line)
            device_name = device_match.group(1) if device_match else "unknown"

            # Extract WWN
            wwn_match = re.search(r'@w([0-9a-fA-F]+)', line)
            wwn = wwn_match.group(1) if wwn_match else ""

            # Determine event type
            if 'offline' in line.lower():
                event_type = 'offline'
            elif 'error' in line.lower():
                event_type = 'error'
            else:
                event_type = 'warning'

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                wwn=wwn,
                event_type=event_type,
                message=line.strip(),
                source_file=source_file
            )

        # Check for I/O errors
        elif ('i/o error' in line.lower() or 'read error' in line.lower() or
              'write error' in line.lower()):
            device_match = re.search(r'(sd\d+|c\d+t\S+d\d+)', line)
            device_name = device_match.group(1) if device_match else "unknown"

            event = DiskEvent(
                timestamp=timestamp,
                device_name=device_name,
                event_type='io_error',
                message=line.strip(),
                source_file=source_file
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
            if analysis.event_types.get('offline', 0) > 10:
                analysis.severity = 'critical'
            elif analysis.event_types.get('offline', 0) > 0:
                analysis.severity = 'warning'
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
            title += f" (WWN: {analysis.wwn[:16]}...)"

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

        # Add sample events
        details.append("=== Sample Events (latest 10) ===")
        for event in analysis.events[-10:]:
            details.append(f"  [{event.timestamp}] {event.event_type}: {event.message[:120]}")

        # Build affected components list
        affected = []
        if analysis.disk_groups:
            affected.extend([f"DG:{dg}" for dg in analysis.disk_groups])
        if analysis.volumes_using_disk:
            affected.extend([f"Vol:{vol.name}" for vol in analysis.volumes_using_disk[:5]])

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
        self.vxvm_disk_groups = self.parser.parse_vxvm_disk_groups()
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

        print("Parsing filesystem mount points...")
        filesystems = self.parser.parse_vfstab()
        print(f"  Found {len(filesystems)} filesystem(s)")

        print("Building storage topology...")
        storage_topology = self.parser.build_storage_topology(
            filesystems, svm_devices, self.vxvm_disk_groups
        )
        print(f"  Mapped {len(storage_topology.filesystems)} filesystem(s) to storage")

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
            bundle_path=str(self.parser.bundle_path)
        )


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: explorer_analyzer.py <path_to_explorer_bundle>")
        print("\nExample:")
        print("  explorer_analyzer.py test_data/explorer.8501c638.hsd0003-2025.10.21.08.00")
        sys.exit(1)

    bundle_path = sys.argv[1]

    try:
        # Parse the bundle
        parser = ExplorerParser(bundle_path)
        analyzer = HealthAnalyzer(parser)

        # Run analysis
        print("="*70)
        print("Oracle Explorer Bundle Health Check Analyzer - Enhanced Edition")
        print("="*70)
        report = analyzer.analyze_all()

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

            for fs in report.storage_topology.filesystems[:10]:  # Show first 10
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
                    print(f"    Type: {vol.vol_type}")
                    print(f"    State: {vol.state}")
                    if fs.vxvm_disk_group:
                        dg = fs.vxvm_disk_group
                        print(f"    Disk Group: {dg.name}")
                        if dg.disks:
                            print(f"    Physical Disks:")
                            for disk in dg.disks[:5]:  # Show first 5
                                print(f"      - {disk.dm_name} ({disk.da_name})")
                                if disk.device_path:
                                    print(f"        Path: {disk.device_path}")

                if fs.physical_disks:
                    print(f"  Physical Disks: {', '.join(fs.physical_disks[:5])}")

            if len(report.storage_topology.filesystems) > 10:
                print(f"\n  ... and {len(report.storage_topology.filesystems) - 10} more filesystems")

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
                print(f"    Affected: {', '.join(issue.affected_components[:5])}")
            if issue.recommendation:
                print(f"\n    RECOMMENDATION:")
                print(f"    {issue.recommendation}")
            if issue.details and len(issue.details) > 0:
                print(f"\n    DETAILS:")
                for detail in issue.details[:30]:  # Limit details in console output
                    print(f"    {detail}")
                if len(issue.details) > 30:
                    print(f"    ... and {len(issue.details) - 30} more lines (see HTML report)")

        print("\n" + "="*70)
        print("Analysis complete! Run html_report_generator.py to create HTML report.")
        print("="*70)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
