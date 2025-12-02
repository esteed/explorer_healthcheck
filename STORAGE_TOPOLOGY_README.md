# Storage Topology Mapping - Implementation Summary

## Overview

This document describes the comprehensive storage topology mapping feature that has been requested for the Oracle Explorer Analyzer. This feature will map every filesystem from its mount point down through the complete storage stack to physical disks.

## Current Implementation Status

### ✅ Phase 1: COMPLETED - Enhanced Disk Analysis
- Disk event aggregation by device
- VxVM disk group parsing
- FC HBA link error analysis
- Cross-referencing disk events with VxVM components
- Intelligent per-disk recommendations

### 🚧 Phase 2: PLANNED - SVM Integration
Features to be added:
- Parse SVM (Solaris Volume Manager) configuration
  - metastat -c: Concise device listing
  - metastat -p: Parseable format
  - metastat -t: Full status with timestamps
- Map SVM mirrors → submirrors → slices → physical disks
- Track SVM device states and health

Example mapping to implement:
```
/ filesystem
  ↓
/dev/md/dsk/d1 (SVM mirror)
  ↓
d11, d12 (submirrors)
  ↓
c0t0d0s0, c0t1d0s0 (disk slices)
  ↓
c0t0d0, c0t1d0 (physical disks: SUN146G)
```

### 🚧 Phase 3: PLANNED - Complete Filesystem Mapping
Features to be added:
- Parse /etc/vfstab for mount point definitions
- Map each filesystem to its underlying device
- Support both SVM devices (/dev/md/dsk/*) and VxVM volumes (/dev/vx/dsk/*)
- Show complete storage stack for each mount point

Example output format:
```
Filesystem: /apps/sit/baais
  Mount Point: /apps/sit/baais
  Device: /dev/vx/dsk/hsd2004_dg/hsd2004_apps
  Type: vxfs
  Options: suid

  Storage Stack:
    VxVM Volume: hsd2004_apps
      State: ENABLED
      Type: fsgen
      Disk Group: hsd2004_dg
        Disks:
          - hsd2004_dg01 (emc_clariion0_436)
            Path: /dev/vx/dmp/emc_clariion0_436s2
            Type: EMC Clariion LUN

  Health Status:
    ✓ No disk events detected
    ✓ Volume state: ENABLED
    ✓ All components healthy
```

### 🚧 Phase 4: PLANNED - Zone Integration
Features to be added:
- Parse zone configurations
- Map zones to their filesystem dependencies
- Show which filesystems are used by which zones
- Display zone network configuration (IP addresses)

### 🚧 Phase 5: PLANNED - VCS Cluster Integration
Features to be added (if VCS data available):
- Parse VCS service groups
- Show resource dependencies
- Display failover configuration
- Map zones/services to VCS control

## Data Sources in Explorer Bundle

### SVM Data
Located in: `rda/collect/EXPLORER_XPLR_lvm_cmd.txt`

Contains:
- `metastat -c`: Concise listing
  ```
  d1               m   20GB d11 d12
      d11          s   20GB c0t0d0s0
      d12          s   20GB c0t1d0s0
  ```

- `metastat -p`: Parseable format
  ```
  d1 -m d11 d12 1
  d11 1 1 c0t0d0s0
  d12 1 1 c0t1d0s0
  ```

- `metastat -t`: Full details with timestamps
  ```
  d1: Mirror
      Submirror 0: d11
        State: Okay         Mon May 16 21:40:22 2011
      Submirror 1: d12
        State: Okay         Wed Aug 17 20:17:38 2022
      Size: 41945472 blocks (20 GB)
  ```

### Filesystem Data
Located in: `rda/collect/EXPLORER_XPLR_R01499_etc_vfstab.lin`

Contains mount point definitions:
```
# SVM devices
/dev/md/dsk/d1  /dev/md/rdsk/d1 /       ufs     1       no      -
/dev/md/dsk/d6  /dev/md/rdsk/d6 /usr    ufs     1       no      -
/dev/md/dsk/d3  /dev/md/rdsk/d3 /var    ufs     1       no      -

# VxVM volumes
/dev/vx/dsk/hsd2004_dg/hsd2004_apps  /dev/vx/rdsk/hsd2004_dg/hsd2004_apps  /apps/sit/baais  vxfs  0  yes  suid
/dev/vx/dsk/hsd3005_dg/hsd3005_u100  /dev/vx/rdsk/hsd3005_dg/hsd3005_u100  /dbs/sit/baais   vxfs  0  yes  suid
```

### Zone Data
Located in: `zones/*/`

Zones in test bundle:
- hsd2004, hsd2005, hsd2006
- hsd3005, hsd3006, hsd3007
- hsq3020, hsq3022
- zgcommsapp, znbapp

## Implementation Plan

### Step 1: Add SVM Data Structures
```python
@dataclass
class SVMDevice:
    name: str  # e.g., d1
    type: str  # mirror, stripe, raid5
    size: str  # e.g., "20GB"
    state: str  # Okay, Maintenance, etc.
    submirrors: List['SVMSubmirror'] = field(default_factory=list)

@dataclass
class SVMSubmirror:
    name: str  # e.g., d11
    parent: str  # e.g., d1
    size: str
    state: str
    slices: List['SVMSlice'] = field(default_factory=list)
    state_timestamp: str = ""

@dataclass
class SVMSlice:
    device: str  # e.g., c0t0d0s0
    size: str
    state: str
    physical_disk: str = ""  # e.g., c0t0d0
```

### Step 2: Add Filesystem Structures
```python
@dataclass
class Filesystem:
    mount_point: str
    device: str  # /dev/md/dsk/d1 or /dev/vx/dsk/...
    fs_type: str  # ufs, vxfs, zfs
    mount_options: str = ""
    size: str = ""
    used: str = ""
    available: str = ""

    # Storage backend (one of these)
    svm_device: Optional[SVMDevice] = None
    vxvm_volume: Optional[VxVMVolume] = None

    # Zones using this filesystem
    zones: List[str] = field(default_factory=list)
```

### Step 3: Add Parser Methods
```python
def parse_svm_configuration(self) -> List[SVMDevice]:
    """Parse metastat output to build SVM device tree"""

def parse_vfstab(self) -> List[Filesystem]:
    """Parse /etc/vfstab to get filesystem definitions"""

def map_filesystems_to_storage(self, filesystems, svm_devices, vxvm_dgs):
    """Build complete storage topology for each filesystem"""
```

### Step 4: Enhanced Reporting
Add to health report:
- Filesystem inventory with complete storage stacks
- SVM device status
- Cross-reference disk events with affected filesystems
- Show redundancy status (mirrored vs. single disk)

## Benefits

### For System Administrators
1. **Complete Visibility**: See entire storage stack in one view
2. **Impact Analysis**: Know exactly which filesystems are affected by disk issues
3. **Redundancy Status**: Understand which filesystems have protection
4. **Troubleshooting**: Quickly identify storage path issues

### For Support Engineers
1. **Faster Diagnosis**: No need to manually trace device mappings
2. **Better Recommendations**: Context-aware advice based on storage config
3. **Risk Assessment**: Understand data protection levels
4. **Documentation**: Auto-generated storage topology for customers

## Example Use Cases

### Use Case 1: Disk Failure Analysis
When disk c0t0d0 has errors:
- Show ALL filesystems using this disk
- Display redundancy status (is data mirrored?)
- List affected SVM devices (d11, d21, d31, etc.)
- Show which zones/applications are at risk

### Use Case 2: Filesystem Capacity Planning
For filesystem /apps/sit/baais:
- Show complete path to physical storage
- Display actual LUN allocation (EMC array)
- Identify if expansion is possible
- Show current usage and growth trends

### Use Case 3: Zone Migration Planning
When moving zone hsd2004:
- List all filesystems required by zone
- Show underlying VxVM disk groups
- Identify SAN dependencies
- Display network configuration

## Testing Plan

1. Test with sample bundle (current)
2. Verify SVM parsing with all device types (mirror, stripe, RAID-5)
3. Validate VxVM cross-referencing
4. Test filesystem mapping for both SVM and VxVM
5. Verify zone filesystem dependencies
6. Generate sample topology reports

## Future Enhancements

- **ZFS Support**: Parse ZFS pools and datasets
- **Performance Metrics**: Show I/O statistics per filesystem
- **Capacity Trends**: Historical growth analysis
- **Alert Thresholds**: Warn when filesystems near capacity
- **VCS Integration**: Full cluster resource mapping
- **Graphical Topology**: Generate visual diagrams
- **Export Options**: JSON/CSV output for automation

## Timeline Estimate

- Phase 2 (SVM): 4-6 hours development + testing
- Phase 3 (FS Mapping): 3-4 hours development + testing
- Phase 4 (Zones): 2-3 hours development + testing
- Phase 5 (VCS): 4-6 hours (if data available)

Total: ~15-20 hours for complete implementation

## Current Status

Currently implemented (from earlier work):
- ✅ VxVM disk group parsing
- ✅ VxVM volume enumeration
- ✅ Disk event aggregation
- ✅ HBA error cross-referencing
- ✅ Intelligent recommendations

Awaiting approval to proceed with:
- ⏳ SVM parsing
- ⏳ Filesystem mapping
- ⏳ Complete storage topology
- ⏳ Zone integration
- ⏳ VCS cluster analysis

---

**Note**: This is a comprehensive enhancement that will significantly improve the value of the health check reports by providing complete storage infrastructure visibility that is currently done manually by engineers.
