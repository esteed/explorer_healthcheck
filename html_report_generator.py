#!/usr/bin/env python3
"""
HTML Report Generator for Oracle Explorer Health Checks
Generates a professional HTML report from health check analysis
"""

import sys
from pathlib import Path
from datetime import datetime
from explorer_analyzer import ExplorerParser, HealthAnalyzer, HealthReport, HealthIssue


class HTMLReportGenerator:
    """Generates HTML health check reports"""

    def __init__(self, report: HealthReport):
        self.report = report

    def generate_css(self) -> str:
        """Generate CSS styles for the report"""
        return """
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }

            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                line-height: 1.6;
                color: #333;
                background-color: #f5f5f5;
                padding: 20px;
            }

            .container {
                max-width: 1200px;
                margin: 0 auto;
                background-color: white;
                box-shadow: 0 0 20px rgba(0,0,0,0.1);
                border-radius: 8px;
                overflow: hidden;
            }

            header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 30px;
                text-align: center;
            }

            header h1 {
                font-size: 2.5em;
                margin-bottom: 10px;
            }

            header .subtitle {
                font-size: 1.1em;
                opacity: 0.9;
            }

            .content {
                padding: 30px;
            }

            .section {
                margin-bottom: 40px;
            }

            .section-title {
                font-size: 1.8em;
                color: #667eea;
                border-bottom: 3px solid #667eea;
                padding-bottom: 10px;
                margin-bottom: 20px;
            }

            .info-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }

            .info-card {
                background: #f8f9fa;
                padding: 20px;
                border-radius: 8px;
                border-left: 4px solid #667eea;
            }

            .info-card .label {
                font-size: 0.9em;
                color: #666;
                text-transform: uppercase;
                letter-spacing: 1px;
                margin-bottom: 5px;
            }

            .info-card .value {
                font-size: 1.3em;
                font-weight: 600;
                color: #333;
            }

            .summary-stats {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 15px;
                margin-bottom: 30px;
            }

            .stat-card {
                text-align: center;
                padding: 20px;
                border-radius: 8px;
                color: white;
            }

            .stat-card.critical {
                background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            }

            .stat-card.warning {
                background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
            }

            .stat-card.info {
                background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
            }

            .stat-card.ok {
                background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
            }

            .stat-card .number {
                font-size: 2.5em;
                font-weight: bold;
                display: block;
            }

            .stat-card .label {
                font-size: 0.9em;
                opacity: 0.9;
                text-transform: uppercase;
                letter-spacing: 1px;
            }

            .issue-list {
                margin-top: 20px;
            }

            .issue {
                background: white;
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 15px;
                border-left: 5px solid #ccc;
            }

            .issue.critical {
                border-left-color: #f5576c;
                background: #fff5f7;
            }

            .issue.warning {
                border-left-color: #fee140;
                background: #fffef5;
            }

            .issue.info {
                border-left-color: #00f2fe;
                background: #f5fdff;
            }

            .issue-header {
                display: flex;
                justify-content: space-between;
                align-items: flex-start;
                margin-bottom: 15px;
            }

            .issue-title {
                font-size: 1.3em;
                font-weight: 600;
                color: #333;
            }

            .issue-badge {
                display: inline-block;
                padding: 5px 15px;
                border-radius: 20px;
                font-size: 0.8em;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 1px;
            }

            .issue-badge.critical {
                background: #f5576c;
                color: white;
            }

            .issue-badge.warning {
                background: #ffb900;
                color: white;
            }

            .issue-badge.info {
                background: #00b7c3;
                color: white;
            }

            .issue-category {
                display: inline-block;
                padding: 3px 10px;
                background: #e0e0e0;
                border-radius: 15px;
                font-size: 0.85em;
                color: #666;
                margin-bottom: 10px;
            }

            .issue-description {
                color: #555;
                margin-bottom: 15px;
                line-height: 1.8;
            }

            .issue-recommendation {
                background: #f0f7ff;
                border-left: 3px solid #4facfe;
                padding: 15px;
                margin-bottom: 15px;
                border-radius: 4px;
            }

            .issue-recommendation strong {
                color: #4facfe;
                display: block;
                margin-bottom: 5px;
            }

            .issue-details {
                background: #fafafa;
                padding: 15px;
                border-radius: 4px;
                font-family: 'Courier New', monospace;
                font-size: 0.9em;
                max-height: 300px;
                overflow-y: auto;
            }

            .issue-details summary {
                cursor: pointer;
                font-weight: 600;
                margin-bottom: 10px;
                color: #667eea;
            }

            .issue-details pre {
                white-space: pre-wrap;
                word-wrap: break-word;
                color: #333;
                line-height: 1.4;
            }

            footer {
                background: #f8f9fa;
                padding: 20px 30px;
                text-align: center;
                color: #666;
                font-size: 0.9em;
                border-top: 1px solid #e0e0e0;
            }

            .no-issues {
                text-align: center;
                padding: 60px 20px;
                color: #43e97b;
            }

            .no-issues .icon {
                font-size: 4em;
                margin-bottom: 20px;
            }

            .no-issues h3 {
                font-size: 2em;
                margin-bottom: 10px;
            }

            /* Storage Topology Styles */
            .topology-section {
                margin-bottom: 30px;
            }

            .topology-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
                gap: 20px;
                margin-top: 20px;
            }

            .topology-card {
                background: #f8f9fa;
                border-radius: 8px;
                padding: 20px;
                border-left: 4px solid #667eea;
            }

            .topology-card h4 {
                color: #667eea;
                margin-bottom: 15px;
                font-size: 1.2em;
            }

            .fs-item {
                background: white;
                padding: 15px;
                margin-bottom: 15px;
                border-radius: 6px;
                border-left: 3px solid #43e97b;
            }

            .fs-item.high-usage {
                border-left-color: #f093fb;
            }

            .fs-item.critical-usage {
                border-left-color: #fa709a;
            }

            .fs-header {
                font-weight: 600;
                color: #333;
                margin-bottom: 8px;
            }

            .fs-detail {
                font-size: 0.9em;
                color: #666;
                margin: 4px 0;
            }

            .fs-detail .label {
                font-weight: 600;
                color: #555;
            }

            .storage-tree {
                margin-left: 15px;
                font-family: 'Courier New', monospace;
                font-size: 0.85em;
                color: #555;
                line-height: 1.6;
            }

            .usage-bar {
                width: 100%;
                height: 20px;
                background: #e0e0e0;
                border-radius: 10px;
                overflow: hidden;
                margin-top: 8px;
            }

            .usage-fill {
                height: 100%;
                background: linear-gradient(90deg, #43e97b 0%, #38f9d7 100%);
                transition: width 0.3s;
            }

            .usage-fill.high {
                background: linear-gradient(90deg, #f093fb 0%, #f5576c 100%);
            }

            .usage-fill.critical {
                background: linear-gradient(90deg, #fa709a 0%, #fee140 100%);
            }

            /* SVM Status Indicators */
            .svm-device {
                background: white;
                padding: 15px;
                margin-bottom: 15px;
                border-radius: 6px;
                border-left: 4px solid #43e97b;
            }

            .svm-device.warning {
                border-left-color: #f093fb;
            }

            .svm-device.critical {
                border-left-color: #fa709a;
            }

            .status-badge {
                display: inline-block;
                padding: 3px 8px;
                border-radius: 4px;
                font-size: 0.85em;
                font-weight: 600;
                margin-left: 8px;
            }

            .status-ok {
                background: #d4edda;
                color: #155724;
            }

            .status-warning {
                background: #fff3cd;
                color: #856404;
            }

            .status-critical {
                background: #f8d7da;
                color: #721c24;
            }

            .status-unknown {
                background: #e2e3e5;
                color: #383d41;
            }

            .submirror-item {
                margin-left: 20px;
                padding: 10px;
                margin-top: 8px;
                background: #f8f9fa;
                border-radius: 4px;
                border-left: 3px solid #6c757d;
            }

            .submirror-item.ok {
                border-left-color: #28a745;
            }

            .submirror-item.warning {
                border-left-color: #ffc107;
            }

            .submirror-item.critical {
                border-left-color: #dc3545;
            }

            @media print {
                body {
                    background: white;
                    padding: 0;
                }

                .container {
                    box-shadow: none;
                }

                .issue-details {
                    max-height: none;
                }
            }
        </style>
        """

    def generate_header(self) -> str:
        """Generate HTML header section"""
        return f"""
        <header>
            <h1>Oracle Solaris Health Check Report</h1>
            <div class="subtitle">
                System: {self.report.system_info.hostname} |
                Generated: {self.report.analysis_date.strftime('%Y-%m-%d %H:%M:%S')}
            </div>
        </header>
        """

    def generate_system_info(self) -> str:
        """Generate system information section"""
        info = self.report.system_info
        return f"""
        <div class="section">
            <h2 class="section-title">System Information</h2>
            <div class="info-grid">
                <div class="info-card">
                    <div class="label">Hostname</div>
                    <div class="value">{info.hostname or 'N/A'}</div>
                </div>
                <div class="info-card">
                    <div class="label">Operating System</div>
                    <div class="value">{info.os_version or 'N/A'}</div>
                </div>
                <div class="info-card">
                    <div class="label">Kernel Version</div>
                    <div class="value">{info.kernel_version or 'N/A'}</div>
                </div>
                <div class="info-card">
                    <div class="label">Platform</div>
                    <div class="value">{info.platform or 'N/A'}</div>
                </div>
                <div class="info-card">
                    <div class="label">CPU Count</div>
                    <div class="value">{info.num_cpus or 'N/A'}</div>
                </div>
                <div class="info-card">
                    <div class="label">Last Reboot</div>
                    <div class="value">{info.last_reboot or 'N/A'}</div>
                </div>
            </div>
            <div class="info-card">
                <div class="label">System Uptime</div>
                <div class="value">{info.uptime or 'N/A'}</div>
            </div>
        </div>
        """

    def generate_summary_stats(self) -> str:
        """Generate summary statistics"""
        critical_count = sum(1 for i in self.report.issues if i.severity == 'critical')
        warning_count = sum(1 for i in self.report.issues if i.severity == 'warning')
        info_count = sum(1 for i in self.report.issues if i.severity == 'info')
        total_issues = len(self.report.issues)

        return f"""
        <div class="section">
            <h2 class="section-title">Health Summary</h2>
            <div class="summary-stats">
                <div class="stat-card critical">
                    <span class="number">{critical_count}</span>
                    <span class="label">Critical</span>
                </div>
                <div class="stat-card warning">
                    <span class="number">{warning_count}</span>
                    <span class="label">Warning</span>
                </div>
                <div class="stat-card info">
                    <span class="number">{info_count}</span>
                    <span class="label">Info</span>
                </div>
                <div class="stat-card ok">
                    <span class="number">{max(0, 10 - total_issues)}</span>
                    <span class="label">Health Score</span>
                </div>
            </div>
        </div>
        """

    def generate_issues(self) -> str:
        """Generate issues section"""
        if not self.report.issues:
            return """
            <div class="section">
                <h2 class="section-title">Health Issues</h2>
                <div class="no-issues">
                    <div class="icon">✓</div>
                    <h3>No Issues Found</h3>
                    <p>System appears to be healthy based on current analysis.</p>
                </div>
            </div>
            """

        # Sort issues by severity
        severity_order = {'critical': 0, 'warning': 1, 'info': 2}
        sorted_issues = sorted(self.report.issues,
                              key=lambda x: (severity_order.get(x.severity, 99), x.title))

        issues_html = """
        <div class="section">
            <h2 class="section-title">Health Issues</h2>
            <div class="issue-list">
        """

        for i, issue in enumerate(sorted_issues, 1):
            details_html = ""
            if issue.details:
                details_list = '\n'.join(issue.details)
                details_html = f"""
                <details class="issue-details">
                    <summary>View Details ({len(issue.details)} entries)</summary>
                    <pre>{details_list}</pre>
                </details>
                """

            recommendation_html = ""
            if issue.recommendation:
                recommendation_html = f"""
                <div class="issue-recommendation">
                    <strong>Recommendation:</strong>
                    {issue.recommendation}
                </div>
                """

            issues_html += f"""
            <div class="issue {issue.severity}">
                <div class="issue-header">
                    <div>
                        <div class="issue-title">{i}. {issue.title}</div>
                        <span class="issue-category">{issue.category}</span>
                    </div>
                    <span class="issue-badge {issue.severity}">{issue.severity}</span>
                </div>
                <div class="issue-description">{issue.description}</div>
                {recommendation_html}
                {details_html}
            </div>
            """

        issues_html += """
            </div>
        </div>
        """

        return issues_html

    def generate_footer(self) -> str:
        """Generate HTML footer"""
        return f"""
        <footer>
            <p>Oracle Solaris Explorer Health Check Report</p>
            <p>Bundle Path: {self.report.bundle_path}</p>
            <p>Generated by Oracle Explorer Analyzer on {self.report.analysis_date.strftime('%Y-%m-%d %H:%M:%S')}</p>
        </footer>
        """

    def generate_storage_topology(self) -> str:
        """Generate storage topology HTML section"""
        if not self.report.storage_topology:
            return ""

        topology = self.report.storage_topology
        html = '<div class="section topology-section">\n'
        html += '<h2 class="section-title">Storage Topology</h2>\n'

        # Filesystem mappings with usage
        if topology.filesystems:
            html += '<div class="topology-card">\n'
            html += '<h4>Filesystems & Storage Mappings</h4>\n'

            # Sort by capacity if usage data is available
            filesystems_sorted = sorted(
                topology.filesystems,
                key=lambda fs: fs.usage.capacity_pct if fs.usage else 0,
                reverse=True
            )

            for fs in filesystems_sorted:
                # Determine usage class
                usage_class = ""
                if fs.usage:
                    if fs.usage.capacity_pct >= 90:
                        usage_class = "critical-usage"
                    elif fs.usage.capacity_pct >= 75:
                        usage_class = "high-usage"

                html += f'<div class="fs-item {usage_class}">\n'
                html += '<details>\n'
                html += '<summary style="cursor: pointer; font-weight: 600;">\n'
                html += f'{fs.mount_point}'

                # Add usage summary info to title
                if fs.usage:
                    capacity = fs.usage.capacity_pct
                    size_gb = fs.usage.size_kb / 1024 / 1024
                    html += f' <span style="color: #666;">({capacity}% used, {size_gb:.1f} GB)</span>'

                html += '</summary>\n'

                html += f'<div class="fs-detail"><span class="label">Device:</span> {fs.device}</div>\n'
                html += f'<div class="fs-detail"><span class="label">Type:</span> {fs.fs_type}</div>\n'

                # Show usage if available
                if fs.usage:
                    size_gb = fs.usage.size_kb / 1024 / 1024
                    used_gb = fs.usage.used_kb / 1024 / 1024
                    avail_gb = fs.usage.avail_kb / 1024 / 1024
                    capacity = fs.usage.capacity_pct

                    html += f'<div class="fs-detail"><span class="label">Size:</span> {size_gb:.1f} GB</div>\n'
                    html += f'<div class="fs-detail"><span class="label">Used:</span> {used_gb:.1f} GB ({capacity}%)</div>\n'
                    html += f'<div class="fs-detail"><span class="label">Available:</span> {avail_gb:.1f} GB</div>\n'

                    # Usage bar
                    bar_class = ""
                    if capacity >= 90:
                        bar_class = "critical"
                    elif capacity >= 75:
                        bar_class = "high"

                    html += f'<div class="usage-bar"><div class="usage-fill {bar_class}" style="width: {capacity}%"></div></div>\n'

                # Show storage stack
                html += '<div class="storage-tree">\n'
                if fs.svm_device:
                    html += f'├─ SVM: {fs.svm_device.name} ({fs.svm_device.type})\n'
                    for sm in fs.svm_device.submirrors[:2]:  # Show first 2 submirrors
                        html += f'│  ├─ Submirror: {sm.name}\n'
                        for sl in sm.slices[:1]:  # Show first slice
                            html += f'│  │  └─ {sl.device} → {sl.physical_disk}\n'
                elif fs.vxvm_volume:
                    html += f'├─ VxVM Volume: {fs.vxvm_volume.name}\n'
                    if fs.vxvm_disk_group:
                        html += f'│  └─ Disk Group: {fs.vxvm_disk_group.name}\n'
                elif fs.physical_disks:
                    html += f'└─ Physical: {", ".join(fs.physical_disks[:3])}\n'
                html += '</div>\n'

                html += '</details>\n'
                html += '</div>\n'

            html += '</div>\n'

        # SVM Devices Detailed
        if topology.svm_devices:
            html += '<div class="topology-card">\n'
            html += f'<h4>SVM Devices - Detailed ({len(topology.svm_devices)})</h4>\n'

            def get_status_class(state):
                """Determine status class from state string"""
                if not state:
                    return 'unknown', 'status-unknown'
                state_lower = state.lower()
                if state_lower in ['okay', 'ok']:
                    return 'ok', 'status-ok'
                elif state_lower in ['resyncing', 'needs maintenance', 'last erred']:
                    return 'warning', 'status-warning'
                else:
                    return 'critical', 'status-critical'

            # Get SVM to filesystem mapping
            svm_to_fs_map = getattr(topology, 'svm_to_fs_map', {})

            for device in topology.svm_devices:
                # Determine device status from submirrors
                has_error = any(sm.state and sm.state.lower() not in ['okay', 'ok', ''] for sm in device.submirrors)
                device_class = 'critical' if has_error else ''

                html += f'<div class="svm-device {device_class}">\n'
                html += '<details>\n'
                html += '<summary style="cursor: pointer; font-weight: 600; margin-bottom: 10px;">\n'

                # Show usage/mount point in title if available
                if device.usage and device.usage_details:
                    usage_label = device.usage_details if device.usage == "filesystem" else f"{device.usage.upper()}: {device.usage_details}"
                    html += f'{usage_label} <span style="color: #666;">({device.name}: {device.type.upper()}'
                elif device.usage:
                    html += f'{device.usage.upper()} <span style="color: #666;">({device.name}: {device.type.upper()}'
                else:
                    html += f'{device.name}: {device.type.upper()}'

                if device.size:
                    html += f' - {device.size}'
                if device.usage:
                    html += ')</span>'
                html += '</summary>\n'

                if device.read_option:
                    html += f'<div class="fs-detail"><span class="label">Read:</span> {device.read_option}</div>\n'
                if device.write_option:
                    html += f'<div class="fs-detail"><span class="label">Write:</span> {device.write_option}</div>\n'

                # Show submirrors with status
                for sm in device.submirrors:
                    status_class, badge_class = get_status_class(sm.state)
                    html += f'<div class="submirror-item {status_class}">\n'
                    html += f'<strong>{sm.name}</strong> '
                    if sm.state:
                        html += f'<span class="{badge_class}">{sm.state}</span>'
                    html += '<br>\n'

                    if sm.size:
                        html += f'<small>Size: {sm.size}</small> '
                    if sm.state_timestamp:
                        html += f'<small>| Last: {sm.state_timestamp}</small>'
                    html += '<br>\n'

                    # Show slices
                    if sm.slices:
                        html += '<small style="font-family: monospace;">'
                        for sl in sm.slices:
                            sl_status_class, sl_badge_class = get_status_class(sl.state)
                            html += f'{sl.device} → {sl.physical_disk} '
                            if sl.state:
                                html += f'<span class="{sl_badge_class}">{sl.state}</span>'
                            html += '<br>'
                        html += '</small>'

                    html += '</div>\n'

                html += '</details>\n'
                html += '</div>\n'

            html += '</div>\n'
            html += '<div class="topology-grid">\n'

            # SVM Replicas
            if topology.svm_replicas:
                html += '<div class="topology-card">\n'
                html += f'<h4>SVM State DB Replicas ({len(topology.svm_replicas)})</h4>\n'
                active_count = sum(1 for r in topology.svm_replicas if r.is_active)
                master_count = sum(1 for r in topology.svm_replicas if r.is_master)
                html += f'<div class="fs-detail"><span class="label">Active:</span> {active_count}</div>\n'
                html += f'<div class="fs-detail"><span class="label">Master:</span> {master_count}</div>\n'
                for replica in topology.svm_replicas[:5]:
                    status = "ACTIVE" if replica.is_active else "INACTIVE"
                    html += f'<div class="fs-detail" style="font-size:0.8em">{replica.device} - {status}</div>\n'
                html += '</div>\n'

            html += '</div>\n'

        # VxVM Disk Groups
        if topology.vxvm_disk_groups:
            html += '<div class="topology-card">\n'
            html += f'<h4>VxVM Disk Groups ({len(topology.vxvm_disk_groups)})</h4>\n'
            html += '<details>\n<summary style="cursor: pointer;">Show all {0} disk groups</summary>\n'.format(len(topology.vxvm_disk_groups))
            for dg in topology.vxvm_disk_groups:
                html += f'<div class="fs-detail"><span class="label">{dg.name}:</span> '
                html += f'{len(dg.volumes)} volumes, {len(dg.disks)} disks</div>\n'
            html += '</details>\n'
            html += '</div>\n'

        html += '</div>\n'
        return html

    def generate(self) -> str:
        """Generate complete HTML report"""
        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Oracle Solaris Health Check - {self.report.system_info.hostname}</title>
    {self.generate_css()}
</head>
<body>
    <div class="container">
        {self.generate_header()}
        <div class="content">
            {self.generate_system_info()}
            {self.generate_summary_stats()}
            {self.generate_storage_topology()}
            {self.generate_issues()}
        </div>
        {self.generate_footer()}
    </div>
</body>
</html>
        """
        return html


def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: html_report_generator.py <path_to_explorer_bundle> [output_file.html]")
        print("\nExample:")
        print("  html_report_generator.py test_data/explorer.8501c638.hsd0003-2025.10.21.08.00 report.html")
        sys.exit(1)

    bundle_path = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else "health_report.html"

    try:
        # Parse and analyze the bundle
        print(f"Parsing Explorer bundle: {bundle_path}")
        parser = ExplorerParser(bundle_path)
        analyzer = HealthAnalyzer(parser)

        print("Running health checks...")
        report = analyzer.analyze_all()

        # Generate HTML report
        print(f"Generating HTML report...")
        generator = HTMLReportGenerator(report)
        html_content = generator.generate()

        # Write to file
        output_path = Path(output_file)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"\nHealth check report generated successfully!")
        print(f"Output: {output_path.absolute()}")
        print(f"\nSummary:")
        print(f"  System: {report.system_info.hostname}")
        print(f"  Total Issues: {len(report.issues)}")
        print(f"  Critical: {sum(1 for i in report.issues if i.severity == 'critical')}")
        print(f"  Warnings: {sum(1 for i in report.issues if i.severity == 'warning')}")
        print(f"  Info: {sum(1 for i in report.issues if i.severity == 'info')}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
