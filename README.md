# Oracle Explorer Health Check Analyzer

A Python-based tool for analyzing Oracle Solaris Explorer support bundles and generating professional HTML health check reports for customer consumption.

## Overview

This tool parses Oracle Explorer support bundles, analyzes system health indicators, and produces comprehensive HTML reports highlighting:

- System configuration and specifications
- Critical issues and warnings
- Disk health and storage problems
- System uptime and stability
- Recommended actions for identified issues

## Features

- **Automated Analysis**: Parses RDA (Remote Diagnostic Agent) data automatically
- **Health Checks**: Identifies critical issues, warnings, and informational items
- **Professional Reports**: Generates clean, customer-ready HTML reports
- **Extensible**: Easy to add new health checks and analyzers
- **No Dependencies**: Uses only Python standard library

## Project Structure

```
explorer/
├── explorer_analyzer.py      # Core parsing and analysis engine
├── html_report_generator.py  # HTML report generation
├── README.md                  # This file
├── test_data/                 # Sample Explorer bundle data
└── sample_health_report.html  # Example output report
```

## Installation

No installation required! Just Python 3.6 or higher.

```bash
python3 --version  # Ensure Python 3.6+
```

## Usage

### Quick Start

Generate a health check report from an Explorer bundle:

```bash
python3 html_report_generator.py <path_to_explorer_bundle> [output.html]
```

Example:

```bash
python3 html_report_generator.py test_data/explorer.8501c638.hsd0003-2025.10.21.08.00 report.html
```

### Command-Line Analysis Only

To analyze without generating HTML:

```bash
python3 explorer_analyzer.py <path_to_explorer_bundle>
```

This displays a text summary of findings in the terminal.

## Explorer Bundle Structure

The tool expects a standard Oracle Explorer bundle structure:

```
explorer.XXXXXXXX.hostname-YYYY.MM.DD.HH.MM/
└── rda/
    ├── RDA.log
    └── collect/
        ├── EXPLORER_XPLR_cfg_z_global.txt
        ├── EXPLORER_XPLR_msg_z_global.txt
        ├── EXPLORER_XPLR_net_z_global.txt
        ├── EXPLORER_XPLR_disks_z_global.txt
        ├── EXPLORER_XPLR_pkg_*.txt
        ├── EXPLORER_XPLR_ptch_*.txt
        └── EXPLORER_XPLR_R*_*.lin
```

## Health Checks

Currently implemented health checks:

### System Health
- **Uptime Analysis**: Warns if system has been up >365 days without reboot
- **System Configuration**: Validates basic system information

### Disk Health
- **Offline Drive Detection**: Identifies drives going offline (CRITICAL)
- **Storage Connectivity**: Detects FC HBA and SAN issues

### Network Health
- **Network Configuration**: Validates network setup (basic)

## Output Report

The HTML report includes:

1. **System Information**
   - Hostname, OS version, kernel version
   - Platform, CPU count
   - Uptime and last reboot time

2. **Health Summary**
   - Count of critical, warning, and info issues
   - Overall health score

3. **Detailed Issues**
   - Severity level (Critical, Warning, Info)
   - Category (System, Disk, Network, etc.)
   - Description and impact
   - Recommended actions
   - Supporting details and log excerpts

## Example Output

```
Parsing Explorer bundle: test_data/explorer.8501c638.hsd0003-2025.10.21.08.00
Running health checks...
Generating HTML report...

Health check report generated successfully!
Output: /path/to/health_report.html

Summary:
  System: hsd0003
  Total Issues: 1
  Critical: 1
  Warnings: 0
  Info: 0
```

## Extending the Analyzer

### Adding New Health Checks

To add a new health check, edit `explorer_analyzer.py`:

1. Create a new analyzer method in the `HealthAnalyzer` class:

```python
def analyze_custom_check(self) -> List[HealthIssue]:
    """Analyze something specific"""
    issues = []

    # Your analysis logic here
    content = self.parser.read_file("EXPLORER_XPLR_some_file.txt")
    if content:
        # Parse and analyze
        if some_problem_detected:
            issue = HealthIssue(
                severity='warning',
                category='custom',
                title='Problem Detected',
                description='Describe the problem',
                recommendation='What to do about it',
                details=['Supporting evidence']
            )
            issues.append(issue)

    return issues
```

2. Add the method call to `analyze_all()`:

```python
def analyze_all(self) -> HealthReport:
    # ... existing code ...
    all_issues.extend(self.analyze_custom_check())
    # ... existing code ...
```

### Parsing Different File Types

The parser handles the standard Explorer format:

```
---+ Section Title
---## Command: /some/command
<verbatim>
Output data here
</verbatim>
```

Use the helper methods:
- `parse_sections()` - Extract all sections from a file
- `parse_verbatim_block()` - Extract data from `<verbatim>` tags
- `read_file()` - Read files from the collect directory

## Data Files

### Configuration Files (.txt)
- `EXPLORER_XPLR_cfg_z_*.txt` - System configuration
- `EXPLORER_XPLR_net_z_*.txt` - Network configuration
- `EXPLORER_XPLR_disks_z_*.txt` - Disk configuration

### Log Files
- `EXPLORER_XPLR_msg_z_*.txt` - System messages and logs

### Package/Patch Files
- `EXPLORER_XPLR_pkg_z_*.txt` - Installed packages
- `EXPLORER_XPLR_ptch_z_*.txt` - Installed patches

### Config Line Files (.lin)
- `EXPLORER_XPLR_R*_*.lin` - Raw configuration files

## Severity Levels

- **CRITICAL**: Immediate attention required, system is impaired
- **WARNING**: Should be addressed soon, potential issues
- **INFO**: Informational, best practice recommendations

## Troubleshooting

### Bundle Not Found
```
Error: Invalid bundle path: /path/to/bundle
```
Ensure the path points to the top-level Explorer directory containing `rda/collect/`.

### No Data Found
If the analyzer finds no issues, verify:
- The bundle structure matches the expected format
- Files exist in `rda/collect/` directory
- Files are readable (check permissions)

### Python Version
```
python3 --version
```
Requires Python 3.6 or higher.

## Future Enhancements

Potential additions:
- [ ] Patch compliance checking
- [ ] Performance metrics analysis
- [ ] ZFS pool health checks
- [ ] Network redundancy validation
- [ ] Service status monitoring
- [ ] Package version verification
- [ ] Security vulnerability scanning
- [ ] Trend analysis across multiple bundles

## Contributing

To contribute new health checks or improvements:

1. Test with sample data in `test_data/`
2. Ensure the check adds value for customers
3. Include clear descriptions and recommendations
4. Document the new check in this README

## License

Internal tool for Oracle support bundle analysis.

## Support

For questions or issues with the analyzer:
1. Review the troubleshooting section above
2. Check the sample data in `test_data/` for format examples
3. Review the code documentation in the Python files

## Sample Report

A sample report is available at `sample_health_report.html` generated from the test data.

Open it in any web browser to see the output format.
