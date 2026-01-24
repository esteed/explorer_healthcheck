#!/usr/bin/env python3
"""
HTML Report Generator for Oracle Explorer Health Checks
Generates a professional HTML report from health check analysis
"""

import sys
import re
import os
import tarfile
import zipfile
import tempfile
import shutil
import atexit
from pathlib import Path
from datetime import datetime
from explorer_analyzer import ExplorerParser, HealthAnalyzer, HealthReport, HealthIssue

# Global list to track temp directories for cleanup
_temp_dirs_to_cleanup = []

def cleanup_temp_dirs():
    """Clean up any remaining temporary directories"""
    for temp_dir in _temp_dirs_to_cleanup:
        try:
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
        except Exception:
            pass  # Ignore cleanup errors

# Register cleanup function to run on exit
atexit.register(cleanup_temp_dirs)


class HTMLReportGenerator:
    """Generates HTML health check reports"""

    def __init__(self, report: HealthReport):
        self.report = report
        self.parser = None  # Will be set if needed

    def set_parser(self, parser: ExplorerParser):
        """Set the parser for extracting additional data"""
        self.parser = parser

    def generate_css(self) -> str:
        """Generate CSS styles for the report"""
        return """
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }

            :root {
                --bg-primary: #1e1e1e;
                --bg-secondary: #2d2d2d;
                --bg-tertiary: #3e3e3e;
                --text-primary: #e0e0e0;
                --text-secondary: #b0b0b0;
                --border-color: #4a4a4a;
                --accent-color: #0078d4;
                --accent-hover: #1084d8;
                --button-text: #e0e0e0;
                --shadow: rgba(0,0,0,0.4);
                --table-border: #404040;
            }

            body.light-mode {
                --bg-primary: #ffffff;
                --bg-secondary: #f5f5f5;
                --bg-tertiary: #e8e8e8;
                --text-primary: #1e1e1e;
                --text-secondary: #4a4a4a;
                --border-color: #d0d0d0;
                --accent-color: #0078d4;
                --accent-hover: #1084d8;
                --button-text: #1e1e1e;
                --shadow: rgba(0,0,0,0.1);
                --table-border: #e0e0e0;
            }

            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background-color: var(--bg-primary);
                color: var(--text-primary);
                overflow: hidden;
            }

            /* Main Report Container */
            #main-report {
                display: flex;
                height: 100vh;
                flex-direction: column;
            }

            /* Top Bar - System Info */
            .system-info-bar {
                background-color: var(--bg-secondary);
                border-bottom: 2px solid var(--border-color);
                padding: 15px 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                flex-wrap: wrap;
                gap: 10px;
            }

            .system-info {
                display: flex;
                gap: 25px;
                flex-wrap: wrap;
            }

            .info-item {
                display: flex;
                flex-direction: column;
            }

            .info-label {
                font-size: 10px;
                color: var(--text-secondary);
                text-transform: uppercase;
                letter-spacing: 0.5px;
                margin-bottom: 2px;
            }

            .info-value {
                font-size: 13px;
                font-weight: 600;
                color: var(--text-primary);
            }

            .control-buttons {
                display: flex;
                gap: 10px;
            }

            .theme-toggle {
                background-color: var(--bg-tertiary);
                border: 1px solid var(--border-color);
                color: var(--text-primary);
                padding: 8px 16px;
                border-radius: 4px;
                cursor: pointer;
                transition: background-color 0.3s;
                font-size: 14px;
            }

            .theme-toggle:hover {
                background-color: var(--accent-color);
                color: white;
            }

            /* Main Content Area */
            .content-wrapper {
                display: flex;
                flex: 1;
                overflow: hidden;
            }

            /* Navigation Pane */
            .nav-pane {
                width: 180px;
                background-color: var(--bg-secondary);
                border-right: 2px solid var(--border-color);
                overflow-y: auto;
                padding: 8px;
            }

            .nav-button {
                width: 100%;
                background-color: var(--bg-tertiary);
                color: var(--button-text);
                border: 1px solid var(--border-color);
                padding: 10px 8px;
                margin-bottom: 6px;
                text-align: left;
                cursor: pointer;
                border-radius: 4px;
                transition: all 0.3s;
                font-size: 12px;
                line-height: 1.4;
            }

            .nav-button:hover {
                background-color: var(--accent-color);
                color: white;
                transform: translateX(4px);
            }

            .nav-button.active {
                background-color: var(--accent-color);
                color: white;
            }

            /* Middle Content Pane */
            .content-pane {
                flex: 1;
                background-color: var(--bg-primary);
                overflow-y: auto;
                overflow-x: auto;
                padding: 20px;
                max-width: 100%;
            }

            .content-placeholder {
                color: var(--text-secondary);
                font-size: 18px;
                text-align: center;
                margin-top: 100px;
            }

            .module-content {
                color: var(--text-primary);
                max-width: 100%;
                overflow-x: auto;
            }

            /* Collapsible sections (within modules) */
            .collapsible-section {
                margin-bottom: 20px;
                border: 1px solid var(--border-color);
                border-radius: 8px;
                overflow: hidden;
            }

            .collapsible-header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 15px 20px;
                cursor: pointer;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background 0.3s;
            }

            .collapsible-header:hover {
                background: linear-gradient(135deg, #764ba2 0%, #667eea 100%);
            }

            .collapsible-header h3 {
                margin: 0;
                font-size: 1.3em;
                color: white;
            }

            .collapsible-toggle {
                font-size: 1.5em;
                font-weight: bold;
                color: white;
            }

            .collapsible-content {
                max-height: 0;
                overflow: hidden;
                transition: max-height 0.3s ease-out;
                background: var(--bg-secondary);
                padding: 0 20px;
            }

            .collapsible-content.active {
                max-height: none;
                padding: 20px;
            }

            /* Sub-collapsible sections */
            .sub-collapsible {
                margin: 10px 0;
                border: 1px solid var(--border-color);
                border-radius: 6px;
                overflow: hidden;
            }

            .sub-collapsible-header {
                background: var(--bg-tertiary);
                color: var(--text-primary);
                padding: 12px 15px;
                cursor: pointer;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background 0.3s;
            }

            .sub-collapsible-header:hover {
                background: var(--accent-color);
                color: white;
            }

            .sub-collapsible-header h4 {
                margin: 0;
                font-size: 1.1em;
            }

            .sub-collapsible-content {
                max-height: 0;
                overflow: hidden;
                transition: max-height 0.3s ease-out;
                background: var(--bg-primary);
                padding: 0 15px;
            }

            .sub-collapsible-content.active {
                max-height: none;
                padding: 15px;
            }

            /* Section titles */
            .section-title {
                font-size: 1.8em;
                color: var(--accent-color);
                border-bottom: 3px solid var(--accent-color);
                padding-bottom: 10px;
                margin-bottom: 20px;
            }

            /* Info grid and cards */
            .info-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                margin-bottom: 30px;
            }

            .info-card {
                background: var(--bg-tertiary);
                padding: 20px;
                border-radius: 8px;
                border-left: 4px solid var(--accent-color);
            }

            .info-card .label {
                font-size: 0.9em;
                color: var(--text-secondary);
                text-transform: uppercase;
                letter-spacing: 1px;
                margin-bottom: 5px;
            }

            .info-card .value {
                font-size: 1.3em;
                font-weight: 600;
                color: var(--text-primary);
            }

            /* Health scores */
            .health-score {
                text-align: center;
                padding: 30px;
                border-radius: 12px;
                font-size: 2em;
                font-weight: bold;
                margin: 20px 0;
                box-shadow: 0 4px 6px var(--shadow);
            }

            .health-score.excellent {
                background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
                color: white;
            }

            .health-score.good {
                background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
                color: white;
            }

            .health-score.fair {
                background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
                color: #333;
            }

            .health-score.poor {
                background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                color: white;
            }

            .health-score.critical {
                background: linear-gradient(135deg, #f5576c 0%, #c62828 100%);
                color: white;
                animation: blink-critical 1.5s infinite;
            }

            @keyframes blink-critical {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.7; }
            }

            /* Tables */
            .data-table {
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
            }

            .data-table th {
                background: var(--accent-color);
                padding: 10px;
                text-align: left;
                border-bottom: 2px solid var(--accent-color);
                color: #ffffff;
                font-weight: 600;
            }

            .data-table td {
                padding: 8px 10px;
                border-bottom: 1px solid var(--table-border);
                color: var(--text-primary);
            }

            .data-table tr:hover {
                background: var(--bg-tertiary);
            }

            /* Light mode table overrides */
            body.light-mode .data-table th {
                background: #4a5fc1;
                color: #ffffff;
            }

            /* Issues and statuses */
            .issue {
                background: var(--bg-secondary);
                border: 1px solid var(--border-color);
                border-radius: 8px;
                padding: 20px;
                margin-bottom: 15px;
                border-left: 5px solid #ccc;
            }

            .issue.critical {
                border-left-color: #f5576c;
                background: var(--bg-tertiary);
            }

            .issue.warning {
                border-left-color: #fee140;
                background: var(--bg-tertiary);
            }

            .issue.info {
                border-left-color: #4facfe;
                background: var(--bg-tertiary);
            }

            .issue-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 10px;
            }

            .issue-title {
                font-size: 1.2em;
                font-weight: bold;
                color: var(--text-primary);
            }

            .issue-severity {
                padding: 5px 12px;
                border-radius: 4px;
                font-size: 0.9em;
                font-weight: bold;
                text-transform: uppercase;
            }

            .issue-severity.critical {
                background: #f5576c;
                color: white;
            }

            .issue-severity.warning {
                background: #fee140;
                color: #333;
            }

            .issue-severity.info {
                background: #4facfe;
                color: white;
            }

            /* Filesystem utilization color coding */
            .fs-utilization-good {
                background: #1e7e34 !important;
                border-left-color: #28a745 !important;
            }

            .fs-utilization-good .sub-collapsible-header {
                background: #28a745 !important;
                color: white !important;
            }

            .fs-utilization-alert {
                background: #d39e00 !important;
                border-left-color: #ffc107 !important;
            }

            .fs-utilization-alert .sub-collapsible-header {
                background: #ffc107 !important;
                color: #1a1a2e !important;
            }

            .fs-utilization-warning {
                background: #e65100 !important;
                border-left-color: #ff6f00 !important;
            }

            .fs-utilization-warning .sub-collapsible-header {
                background: #ff6f00 !important;
                color: white !important;
            }

            .fs-utilization-critical {
                background: #c62828 !important;
                border-left-color: #f44336 !important;
                animation: blink-critical 1.5s infinite;
            }

            .fs-utilization-critical .sub-collapsible-header {
                background: #f44336 !important;
                color: white !important;
            }

            /* Light mode filesystem utilization */
            body.light-mode .fs-utilization-good {
                background: #d4edda !important;
                border-left-color: #28a745 !important;
            }

            body.light-mode .fs-utilization-good .sub-collapsible-header {
                background: #28a745 !important;
                color: white !important;
            }

            body.light-mode .fs-utilization-alert {
                background: #fff3cd !important;
                border-left-color: #ffc107 !important;
            }

            body.light-mode .fs-utilization-alert .sub-collapsible-header {
                background: #ffc107 !important;
                color: #1a1a2e !important;
            }

            body.light-mode .fs-utilization-warning {
                background: #ffe0b2 !important;
                border-left-color: #ff6f00 !important;
            }

            body.light-mode .fs-utilization-warning .sub-collapsible-header {
                background: #ff6f00 !important;
                color: white !important;
            }

            body.light-mode .fs-utilization-critical {
                background: #f8d7da !important;
                border-left-color: #f44336 !important;
            }

            body.light-mode .fs-utilization-critical .sub-collapsible-header {
                background: #f44336 !important;
                color: white !important;
            }

            /* Scrollbar Styling */
            ::-webkit-scrollbar {
                width: 10px;
            }

            ::-webkit-scrollbar-track {
                background: var(--bg-secondary);
            }

            ::-webkit-scrollbar-thumb {
                background: var(--bg-tertiary);
                border-radius: 5px;
            }

            ::-webkit-scrollbar-thumb:hover {
                background: var(--accent-color);
            }

            /* Storage mapping styles */
            .storage-item {
                margin-bottom: 25px;
                padding: 15px;
                background: var(--bg-secondary);
                border-radius: 8px;
                border-left: 4px solid var(--accent-color);
            }

            /* Graphical storage mapping boxes */
            .storage-diagram {
                display: flex;
                align-items: center;
                margin: 15px 0;
                gap: 10px;
                flex-wrap: wrap;
            }

            .storage-box {
                background: var(--bg-tertiary);
                border: 2px solid var(--accent-color);
                border-radius: 6px;
                padding: 12px 16px;
                min-width: 120px;
                text-align: center;
                position: relative;
                box-shadow: 0 2px 4px var(--shadow);
            }

            .storage-box.lun-box {
                border-color: #4caf50;
                background: linear-gradient(135deg, #4caf50 0%, #45a049 100%);
                color: white;
            }

            .storage-box.hba-box {
                border-color: #2196f3;
                background: linear-gradient(135deg, #2196f3 0%, #1976d2 100%);
                color: white;
            }

            .storage-box.san-port-box {
                border-color: #ff9800;
                background: linear-gradient(135deg, #ff9800 0%, #f57c00 100%);
                color: white;
            }

            .storage-box.san-lun-box {
                border-color: #9c27b0;
                background: linear-gradient(135deg, #9c27b0 0%, #7b1fa2 100%);
                color: white;
            }

            .storage-arrow {
                font-size: 24px;
                color: var(--accent-color);
                font-weight: bold;
            }

            .storage-label {
                font-size: 11px;
                font-weight: 600;
                text-transform: uppercase;
                margin-bottom: 6px;
                opacity: 0.9;
            }

            .storage-info {
                font-size: 13px;
                font-weight: bold;
                margin: 4px 0;
            }

            .storage-detail {
                font-size: 10px;
                opacity: 0.8;
                margin-top: 4px;
                word-break: break-all;
            }

            /* Path diagram styles */
            .lun-diagram {
                margin: 20px 0;
            }

            .path-group {
                margin-bottom: 25px;
                padding: 15px;
                background: var(--bg-secondary);
                border-radius: 8px;
                border-left: 3px solid var(--accent-color);
            }

            .path-label {
                font-weight: 600;
                font-size: 14px;
                margin-bottom: 12px;
                color: var(--accent-color);
            }

            .lun-row {
                display: flex;
                align-items: center;
                gap: 15px;
                flex-wrap: wrap;
                padding: 15px 0;
            }

            .lun-box, .hba-box, .san-port-box, .san-lun-box {
                background: var(--bg-tertiary);
                border: 2px solid;
                border-radius: 8px;
                padding: 14px 18px;
                min-width: 140px;
                text-align: center;
                box-shadow: 0 3px 6px var(--shadow);
                transition: transform 0.2s;
            }

            .lun-box:hover, .hba-box:hover, .san-port-box:hover, .san-lun-box:hover {
                transform: translateY(-2px);
                box-shadow: 0 4px 8px var(--shadow);
            }

            .lun-box {
                border-color: #4caf50;
                background: linear-gradient(135deg, rgba(76, 175, 80, 0.15) 0%, rgba(69, 160, 73, 0.15) 100%);
            }

            .lun-box strong {
                color: #4caf50;
                font-size: 15px;
            }

            .hba-box {
                border-color: #2196f3;
                background: linear-gradient(135deg, rgba(33, 150, 243, 0.15) 0%, rgba(25, 118, 210, 0.15) 100%);
            }

            .hba-box strong {
                color: #2196f3;
                font-size: 14px;
            }

            .san-port-box {
                border-color: #ff9800;
                background: linear-gradient(135deg, rgba(255, 152, 0, 0.15) 0%, rgba(245, 124, 0, 0.15) 100%);
            }

            .san-port-box strong {
                color: #ff9800;
                font-size: 14px;
            }

            .san-lun-box {
                border-color: #9c27b0;
                background: linear-gradient(135deg, rgba(156, 39, 176, 0.15) 0%, rgba(123, 31, 162, 0.15) 100%);
            }

            .san-lun-box strong {
                color: #9c27b0;
                font-size: 14px;
            }

            .lun-info-badge {
                font-size: 11px;
                color: var(--text-secondary);
                margin-top: 4px;
                word-break: break-all;
            }

            .connection-line {
                width: 40px;
                height: 2px;
                background: var(--accent-color);
                position: relative;
                flex-shrink: 0;
            }

            .connection-line::after {
                content: '▶';
                position: absolute;
                right: -8px;
                top: -8px;
                color: var(--accent-color);
                font-size: 16px;
            }

            /* Light mode overrides for storage boxes */
            body.light-mode .lun-box {
                background: linear-gradient(135deg, rgba(76, 175, 80, 0.25) 0%, rgba(69, 160, 73, 0.25) 100%);
            }

            body.light-mode .hba-box {
                background: linear-gradient(135deg, rgba(33, 150, 243, 0.25) 0%, rgba(25, 118, 210, 0.25) 100%);
            }

            body.light-mode .san-port-box {
                background: linear-gradient(135deg, rgba(255, 152, 0, 0.25) 0%, rgba(245, 124, 0, 0.25) 100%);
            }

            body.light-mode .san-lun-box {
                background: linear-gradient(135deg, rgba(156, 39, 176, 0.25) 0%, rgba(123, 31, 162, 0.25) 100%);
            }

            /* Search highlighting */
            .search-highlight {
                background-color: #ffeb3b;
                color: #000000;
                padding: 2px 4px;
                border-radius: 2px;
                font-weight: 700;
            }

            body.light-mode .search-highlight {
                background-color: #ffd600;
                color: #000000;
            }

            .nav-button.search-match {
                background-color: #ffc107;
                color: #1a1a2e;
                animation: pulse-search 1.5s infinite;
            }

            @keyframes pulse-search {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.7; }
            }

            .storage-header {
                font-weight: bold;
                font-size: 1.1em;
                margin-bottom: 10px;
                color: var(--accent-color);
            }

            .storage-path {
                font-family: 'Courier New', monospace;
                color: var(--text-secondary);
                margin: 5px 0;
            }

            /* Responsive design */
            @media (max-width: 1200px) {
                .system-info {
                    gap: 15px;
                }

                .info-item {
                    min-width: 120px;
                }
            }

            @media (max-width: 768px) {
                .nav-pane {
                    width: 140px;
                }

                .system-info-bar {
                    flex-direction: column;
                    align-items: flex-start;
                }
            }

            @media print {
                .nav-pane {
                    display: none;
                }

                .content-pane {
                    padding: 0;
                }

                .collapsible-content {
                    display: block !important;
                    max-height: none !important;
                }

                .sub-collapsible-content {
                    display: block !important;
                    max-height: none !important;
                }
            }
        </style>
        """

    def generate_header(self) -> str:
        """Generate HTML header section"""
        si = self.report.system_info

        # Build explorer version string
        explorer_info = ""
        if si.explorer_version:
            explorer_info = f"ORACLE EXPLORER DATA COLLECTOR (Version {si.explorer_version})"
            if si.explorer_patch:
                explorer_info += f" - Patch level: {si.explorer_patch}"

        # Build system info sections
        system_details = []
        if si.hostname:
            system_details.append(f"<strong>Hostname:</strong> {si.hostname}")
        if si.hostid:
            system_details.append(f"<strong>Hostid:</strong> {si.hostid}")
        if si.serial_number:
            system_details.append(f"<strong>Serial Number:</strong> {si.serial_number}")
        if si.customer_name:
            system_details.append(f"<strong>Customer:</strong> {si.customer_name}")

        os_details = []
        if si.os_version:
            os_details.append(f"<strong>OS Version:</strong> {si.os_version}")
        if si.platform:
            os_details.append(f"<strong>Platform:</strong> {si.platform}")
        if si.architecture:
            os_details.append(f"<strong>Application Architecture:</strong> {si.architecture}")
        if si.kernel_arch:
            os_details.append(f"<strong>Kernel Architecture:</strong> {si.kernel_arch}")

        runtime_details = []
        if si.collection_date:
            runtime_details.append(f"<strong>Collection Date:</strong> {si.collection_date}")
        if si.domain:
            runtime_details.append(f"<strong>Domain:</strong> {si.domain}")
        if si.uptime:
            runtime_details.append(f"<strong>Uptime:</strong> {si.uptime}")
        if si.num_cpus > 0:
            runtime_details.append(f"<strong>CPUs:</strong> {si.num_cpus}")

        return f"""
        <header>
            <button class="theme-toggle" onclick="toggleTheme()">Dark Mode</button>
            <div class="explorer-banner">
                {f'<div class="explorer-title">{explorer_info}</div>' if explorer_info else ''}
                <h1>Oracle Solaris Health Check Report</h1>
                <div class="system-info-banner">
                    {f'<div class="info-row">{" | ".join(system_details)}</div>' if system_details else ''}
                    {f'<div class="info-row">{" | ".join(os_details)}</div>' if os_details else ''}
                    {f'<div class="info-row">{" | ".join(runtime_details)}</div>' if runtime_details else ''}
                    <div class="info-row"><strong>Report Generated:</strong> {self.report.analysis_date.strftime('%Y-%m-%d %H:%M:%S')}</div>
                </div>
            </div>
        </header>
        """

    def calculate_health_score(self) -> int:
        """
        Calculate overall health score (0-100) using weighted algorithm.

        Scoring methodology:
        - Base score: 100 points
        - Critical issues: Exponentially decreasing impact (first=-25, second=-15, rest=-10 each)
        - Warning issues: Logarithmic decrease (first 5=-3 each, next 5=-2 each, rest=-1 each)
        - Info issues: Minimal impact (-0.5 each, capped at -10 total)
        - Category multipliers applied to critical issues:
          * Security: 1.3x (highest priority)
          * Disk/Storage: 1.2x (data integrity critical)
          * System: 1.0x (baseline)
          * Performance: 0.8x (less critical)
        - Filesystem utilization: 95%+=-15, 90-94%=-8, 80-89%=-3
        - Performance metrics: High load=-20, Low memory=-20, etc.
        """
        base_score = 100
        deductions = 0

        # Group issues by severity and category
        critical_issues = [i for i in self.report.issues if i.severity == 'critical']
        warning_issues = [i for i in self.report.issues if i.severity == 'warning']
        info_issues = [i for i in self.report.issues if i.severity == 'info']

        # Calculate critical issue deductions with exponential decay and category multipliers
        critical_deductions = 0
        for idx, issue in enumerate(critical_issues):
            # Base deduction with exponential decay
            if idx == 0:
                base_deduction = 25  # First critical issue hurts most
            elif idx == 1:
                base_deduction = 15  # Second critical
            else:
                base_deduction = 10  # Additional criticals

            # Apply category multiplier
            multiplier = 1.0
            if issue.category == 'security':
                multiplier = 1.3
            elif issue.category in ['disk', 'storage']:
                multiplier = 1.2
            elif issue.category == 'performance':
                multiplier = 0.8

            critical_deductions += base_deduction * multiplier

        deductions += critical_deductions

        # Calculate warning issue deductions with logarithmic decay
        warning_deductions = 0
        for idx, issue in enumerate(warning_issues):
            if idx < 5:
                warning_deductions += 3  # First 5 warnings
            elif idx < 10:
                warning_deductions += 2  # Next 5 warnings
            else:
                warning_deductions += 1  # Remaining warnings

        deductions += warning_deductions

        # Calculate info issue deductions (minimal impact, capped)
        info_deductions = min(len(info_issues) * 0.5, 10)
        deductions += info_deductions

        # Filesystem utilization penalties
        if self.report.storage_topology and self.report.storage_topology.filesystems:
            for fs in self.report.storage_topology.filesystems:
                if fs.usage:
                    if fs.usage.capacity_pct >= 95:
                        deductions += 15  # Critical filesystem space
                    elif fs.usage.capacity_pct >= 90:
                        deductions += 8   # High filesystem space
                    elif fs.usage.capacity_pct >= 80:
                        deductions += 3   # Elevated filesystem space

        # Performance metrics penalties
        if self.report.performance_metrics:
            perf = self.report.performance_metrics
            cpu_count = self.report.system_info.num_cpus or 1

            # Load average penalties
            if perf.load_avg_1min > cpu_count * 2:
                deductions += 20  # Severe CPU contention
            elif perf.load_avg_1min > cpu_count:
                deductions += 10  # Moderate CPU contention

            # Memory penalties
            if perf.memory_free_gb < 1.0:
                deductions += 20  # Critical memory shortage
            elif perf.memory_free_gb < 5.0:
                deductions += 10  # Low memory

            # CPU idle penalties
            if perf.cpu_idle < 10:
                deductions += 10  # Very high CPU utilization
            elif perf.cpu_idle < 20:
                deductions += 5   # High CPU utilization

            # Boot-time performance issues (chronic problems)
            if perf.boot_cpu_idle < 20:
                deductions += 8   # Chronically overloaded system

            if perf.boot_swap_in > 10000 or perf.boot_swap_out > 10000:
                deductions += 12  # Chronic memory pressure (swapping)

        # Security event penalties
        if self.report.security_events:
            critical_security = sum(1 for e in self.report.security_events if e.severity == 'critical')
            failed_logins = sum(1 for e in self.report.security_events if e.event_type == 'failed_login')

            # Critical security events
            deductions += critical_security * 15  # Security is very important

            # Failed login attempts (potential brute force)
            if failed_logins > 50:
                deductions += 15  # Many failed logins
            elif failed_logins > 20:
                deductions += 10
            elif failed_logins > 10:
                deductions += 5

        # Calculate final score
        final_score = base_score - deductions
        return max(0, min(100, int(final_score)))

    def generate_executive_summary(self) -> str:
        """Generate Executive Summary module"""
        health_score = self.calculate_health_score()

        # Count issues from the main issues list
        critical_count = sum(1 for i in self.report.issues if i.severity == 'critical')
        warning_count = sum(1 for i in self.report.issues if i.severity == 'warning')

        # Also count filesystem utilization issues (from storage configuration)
        if self.report.storage_topology and self.report.storage_topology.filesystems:
            for fs in self.report.storage_topology.filesystems:
                if fs.usage:
                    if fs.usage.capacity_pct >= 95:
                        critical_count += 1
                    elif fs.usage.capacity_pct >= 80:
                        warning_count += 1

        # Count performance metric issues
        if self.report.performance_metrics:
            perf = self.report.performance_metrics
            cpu_count = self.report.system_info.num_cpus or 1

            if perf.load_avg_1min > cpu_count * 2:
                critical_count += 1
            elif perf.load_avg_1min > cpu_count:
                warning_count += 1

            if perf.memory_free_gb < 1.0:
                critical_count += 1
            elif perf.memory_free_gb < 5.0:
                warning_count += 1

            if perf.cpu_idle < 10:
                warning_count += 1

        # Count security issues
        if self.report.security_events:
            critical_security = sum(1 for e in self.report.security_events if e.severity == 'critical')
            critical_count += critical_security

            failed_logins = sum(1 for e in self.report.security_events if e.event_type == 'failed_login')
            if failed_logins > 10:
                warning_count += 1

        score_class = ''
        if health_score < 60:
            score_class = 'poor'
        elif health_score < 80:
            score_class = 'fair'

        # Generate summary text with detailed error breakdown
        summary = f"System {self.report.system_info.hostname} "
        if critical_count > 0:
            summary += f"has <strong>{critical_count} critical issue(s)</strong> requiring immediate attention. "
            if warning_count > 0:
                summary += f"Additionally, <strong>{warning_count} warning(s)</strong> should be reviewed. "
        elif warning_count > 0:
            summary += f"has <strong>{warning_count} warning(s)</strong> that should be reviewed. "
        else:
            summary += "is operating within normal parameters with no critical issues detected. "

        summary += f"The system is running {self.report.system_info.os_version} on {self.report.system_info.platform} hardware. "

        # Detailed breakdown of storage issues
        if self.report.storage_topology and self.report.storage_topology.filesystems:
            fs_count = len(self.report.storage_topology.filesystems)
            critical_fs = sum(1 for fs in self.report.storage_topology.filesystems
                            if fs.usage and fs.usage.capacity_pct >= 95)
            warning_fs = sum(1 for fs in self.report.storage_topology.filesystems
                           if fs.usage and fs.usage.capacity_pct >= 80 and fs.usage.capacity_pct < 95)

            if critical_fs > 0:
                summary += f"<strong>CRITICAL:</strong> {critical_fs} filesystem(s) are at or above 95% capacity. "
            if warning_fs > 0:
                summary += f"<strong>WARNING:</strong> {warning_fs} filesystem(s) are between 80-94% capacity. "

        # Performance issues
        if self.report.performance_metrics:
            perf = self.report.performance_metrics
            cpu_count = self.report.system_info.num_cpus or 1

            if perf.load_avg_1min > cpu_count * 2:
                summary += f"<strong>CRITICAL:</strong> System load ({perf.load_avg_1min:.2f}) is more than twice the CPU count ({cpu_count}). "
            elif perf.load_avg_1min > cpu_count:
                summary += f"<strong>WARNING:</strong> System load ({perf.load_avg_1min:.2f}) exceeds CPU count ({cpu_count}). "

            if perf.memory_free_gb < 1.0:
                summary += f"<strong>CRITICAL:</strong> Free memory is critically low ({perf.memory_free_gb:.2f} GB). "
            elif perf.memory_free_gb < 5.0:
                summary += f"<strong>WARNING:</strong> Free memory is low ({perf.memory_free_gb:.2f} GB). "

            # Boot-time performance analysis
            if perf.boot_analysis:
                summary += f"<br><br><strong>System Performance Since Boot:</strong> {perf.boot_analysis} "

            # Disk errors from iostat
            if perf.iostat_disk_errors:
                critical_disks = [d for d, e in perf.iostat_disk_errors.items() if e['hard'] > 0 or e['transport'] > 100]
                if critical_disks:
                    disk_list = ", ".join(critical_disks[:5])  # Show first 5
                    if len(critical_disks) > 5:
                        disk_list += f" and {len(critical_disks) - 5} more"
                    summary += f"<br><strong>CRITICAL:</strong> {len(critical_disks)} disk(s) with hard or transport errors: {disk_list}. Hard errors indicate physical disk failures. Transport errors indicate SAN fabric or HBA issues. Immediate investigation required. "

        # Storage LUN multipath issues
        if self.report.storage_topology and self.report.storage_topology.san_luns:
            valid_luns = [lun for lun in self.report.storage_topology.san_luns if not lun.is_failed and len(lun.paths) > 0]
            if valid_luns:
                from collections import Counter
                path_counts = [len(lun.paths) for lun in valid_luns]
                optimal_path_count = Counter(path_counts).most_common(1)[0][0]
                suboptimal_luns = [lun for lun in valid_luns if len(lun.paths) < optimal_path_count]
                failed_luns = [lun for lun in self.report.storage_topology.san_luns if lun.is_failed]

                if failed_luns:
                    summary += f"<br><strong>CRITICAL:</strong> {len(failed_luns)} LUN(s) show as FAILED (DISK TYPE UNKNOWN with no geometry). These disks may have been removed from the storage array or have failed completely. Data unavailability risk! "

                if suboptimal_luns:
                    lun_ids = ", ".join([f"LUN {lun.lun_decimal}" for lun in suboptimal_luns[:5]])
                    if len(suboptimal_luns) > 5:
                        lun_ids += f" and {len(suboptimal_luns) - 5} more"
                    summary += f"<br><strong>WARNING:</strong> {len(suboptimal_luns)} LUN(s) have fewer than optimal {optimal_path_count} paths: {lun_ids}. This indicates degraded multipath redundancy. Verify SAN zoning, HBA connectivity, and cable connections. "

        return f"""
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Executive Summary</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
                <div class="health-score {score_class}">
                    Health Score: {health_score}/100
                </div>
                <p style="line-height: 1.8; margin: 20px 0;">{summary}</p>
                <table class="data-table">
                    <tr>
                        <th>Critical Issues</th>
                        <th>Warnings</th>
                        <th>Info Items</th>
                        <th>Overall Status</th>
                    </tr>
                    <tr>
                        <td>{critical_count}</td>
                        <td>{warning_count}</td>
                        <td>{sum(1 for i in self.report.issues if i.severity == 'info')}</td>
                        <td>{"Needs Attention" if health_score < 80 else "Good"}</td>
                    </tr>
                </table>
            </div>
        </div>
        """

    def generate_recommendations(self) -> str:
        """Generate comprehensive verbal Recommendations module"""
        recommendations = []

        # Analyze filesystems over 80% utilization
        if self.report.storage_topology and self.report.storage_topology.filesystems:
            high_util_fs = []
            critical_util_fs = []
            for fs in self.report.storage_topology.filesystems:
                if fs.usage:
                    if fs.usage.capacity_pct >= 95:
                        critical_util_fs.append((fs.mount_point, fs.usage.capacity_pct))
                    elif fs.usage.capacity_pct >= 80:
                        high_util_fs.append((fs.mount_point, fs.usage.capacity_pct))

            if critical_util_fs:
                # Create hyperlinks for critical filesystems
                fs_links = []
                for mp, pct in critical_util_fs:
                    fs_id = "fs-" + mp.replace("/", "_").replace(" ", "_")
                    fs_link = f'<a href="#{fs_id}" onclick="document.querySelector(\'.nav-button[data-module=&quot;filesystem-status&quot;]\').click(); setTimeout(() => document.getElementById(\'{fs_id}\').scrollIntoView({{behavior: \'smooth\'}}), 100);" style="color: #dc3545; text-decoration: none; font-weight: 600;">{mp} ({pct}%)</a>'
                    fs_links.append(f'<li>{fs_link}</li>')
                fs_list = "<ul style='margin: 10px 0; padding-left: 20px;'>" + "".join(fs_links) + "</ul>"
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: The following filesystems are at or above 95% capacity and require immediate attention:{fs_list}Free up disk space immediately by removing old logs, temporary files, or archiving data. Consider expanding storage capacity."
                })

            if high_util_fs:
                # Create hyperlinks for warning filesystems
                fs_links = []
                for mp, pct in high_util_fs:
                    fs_id = "fs-" + mp.replace("/", "_").replace(" ", "_")
                    fs_link = f'<a href="#{fs_id}" onclick="document.querySelector(\'.nav-button[data-module=&quot;filesystem-status&quot;]\').click(); setTimeout(() => document.getElementById(\'{fs_id}\').scrollIntoView({{behavior: \'smooth\'}}), 100);" style="color: #ff6f00; text-decoration: none; font-weight: 600;">{mp} ({pct}%)</a>'
                    fs_links.append(f'<li>{fs_link}</li>')
                fs_list = "<ul style='margin: 10px 0; padding-left: 20px;'>" + "".join(fs_links) + "</ul>"
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: The following filesystems are between 80-94% capacity:{fs_list}Plan to free up space or expand these filesystems before they reach critical levels. Review disk usage patterns and implement cleanup procedures."
                })

        # Analyze performance metrics
        if self.report.performance_metrics:
            perf = self.report.performance_metrics
            cpu_count = self.report.system_info.num_cpus or 1

            # High load average
            if perf.load_avg_1min > cpu_count * 2:
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: System load average ({perf.load_avg_1min:.2f}) is more than twice the CPU count ({cpu_count}), indicating severe CPU contention. Investigate runaway processes, consider reducing workload, or add CPU resources. Review process list and top CPU consumers."
                })
            elif perf.load_avg_1min > cpu_count:
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: System load average ({perf.load_avg_1min:.2f}) exceeds CPU count ({cpu_count}), indicating CPU pressure. Monitor system performance and consider workload optimization or CPU expansion."
                })

            # Low memory
            if perf.memory_free_gb < 1.0:
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: Free system memory is critically low ({perf.memory_free_gb:.2f} GB). System is likely experiencing memory pressure and may be swapping heavily. Add more RAM or reduce memory-intensive workloads immediately."
                })
            elif perf.memory_free_gb < 5.0:
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: Free system memory is low ({perf.memory_free_gb:.2f} GB). Monitor memory usage and consider adding RAM if memory pressure increases."
                })

            # CPU utilization
            if perf.cpu_idle < 10:
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: CPU idle time is very low ({perf.cpu_idle}%), indicating high CPU utilization. System may be CPU-bound. Review CPU-intensive processes and consider load balancing or CPU expansion."
                })

        # Security issues
        if self.report.security_events:
            critical_security = sum(1 for e in self.report.security_events if e.severity == 'critical')
            failed_logins = sum(1 for e in self.report.security_events if e.event_type == 'failed_login')

            if critical_security > 0:
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: {critical_security} critical security event(s) detected in system logs. Review the Security Analysis section immediately and investigate any security violations or unauthorized access attempts."
                })

            if failed_logins > 10:
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: {failed_logins} failed login attempts detected. This may indicate brute-force attack attempts. Review security logs, strengthen password policies, and consider implementing account lockout mechanisms or fail2ban."
                })

        # Disk health issues from existing issues list
        for issue in self.report.issues:
            if issue.severity == 'critical' and issue.recommendation:
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: {issue.title} - {issue.recommendation}"
                })
            elif issue.severity == 'warning' and issue.recommendation:
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: {issue.title} - {issue.recommendation}"
                })

        # Sort by severity rank
        recommendations.sort(key=lambda x: x['rank'])

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Recommendations</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        if not recommendations:
            html += """
            <p style="line-height: 1.8; color: #28a745; font-weight: 600;">
            ✓ No critical recommendations at this time. The system appears to be operating within normal parameters.
            </p>
            <p style="line-height: 1.8; margin-top: 15px;">
            Continue to monitor filesystem utilization, system performance metrics, and security logs regularly.
            Maintain current backup schedules and ensure disaster recovery procedures are tested and up-to-date.
            </p>
            """
        else:
            html += """
            <div style="line-height: 1.8;">
            <p style="margin-bottom: 20px; font-weight: 600;">
            The following recommendations are ordered by severity. Critical items require immediate attention,
            while warnings should be addressed in the near term to prevent future issues.
            </p>
            """

            for i, rec in enumerate(recommendations, 1):
                severity_class = {
                    'critical': 'recommendation-critical',
                    'warning': 'recommendation-warning',
                    'alert': 'recommendation-alert'
                }.get(rec['severity'], '')

                html += f"""
                <div class="{severity_class}">
                    <p style="margin: 0;"><strong>{i}.</strong> {rec['text']}</p>
                </div>
                """

            html += """
            </div>
            """

        html += """
            </div>
        </div>
        """
        return html

    def generate_system_information(self) -> str:
        """Generate System Information module"""
        info = self.report.system_info
        topology = self.report.storage_topology

        # Calculate storage totals from all disks (local + SAN)
        total_storage_gb = 0
        if topology and topology.local_disks:
            for disk in topology.local_disks:
                total_storage_gb += disk.size_gb

        # Calculate used storage from filesystem usage
        used_storage_gb = 0
        if topology and topology.filesystem_usage:
            for usage in topology.filesystem_usage:
                used_storage_gb += usage.used_kb / 1024 / 1024

        free_storage_gb = total_storage_gb - used_storage_gb
        percent_free = ((free_storage_gb / total_storage_gb) * 100) if total_storage_gb > 0 else 0

        # Parse OS version to get major.minor
        os_version = info.os_version or "N/A"
        kernel_version = info.kernel_version or "N/A"

        return f"""
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>System Information</h3>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <table class="data-table">
                    <tr>
                        <th>Attribute</th>
                        <th>Value</th>
                    </tr>
                    <tr>
                        <td>Hostname</td>
                        <td>{info.hostname or 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>OS Family and Version</td>
                        <td>{os_version}</td>
                    </tr>
                    <tr>
                        <td>Kernel Version and Patch Level</td>
                        <td>{kernel_version}</td>
                    </tr>
                    <tr>
                        <td>CPU Count</td>
                        <td>{info.num_cpus or 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>System Memory</td>
                        <td>N/A</td>
                    </tr>
                    <tr>
                        <td>Hardware Model</td>
                        <td>{info.hardware_model or info.platform or 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>Total Storage Presented</td>
                        <td>{self._format_storage_gb(total_storage_gb)}</td>
                    </tr>
                    <tr>
                        <td>Total Storage Used</td>
                        <td>{self._format_storage_gb(used_storage_gb)}</td>
                    </tr>
                    <tr>
                        <td>Percent Free Storage</td>
                        <td>{percent_free:.1f}%</td>
                    </tr>
                    <tr>
                        <td>System Uptime</td>
                        <td>{info.uptime or 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>Last Reboot</td>
                        <td>{info.last_reboot or 'N/A'}</td>
                    </tr>
                </table>
            </div>
        </div>
        """

    def _format_size(self, kb: float) -> str:
        """Format size in KB to appropriate unit (TB, GB or MB)"""
        gb = kb / 1024 / 1024
        if gb >= 1024:
            tb = gb / 1024
            return f"{tb:.2f} TB"
        elif gb >= 1.0:
            return f"{gb:.2f} GB"
        else:
            mb = kb / 1024
            return f"{mb:.2f} MB"

    def _format_storage_mb(self, mb: float) -> str:
        """Format size in MB to appropriate unit (TB, GB or MB)"""
        if mb >= 1024 * 1024:  # >= 1TB
            tb = mb / (1024 * 1024)
            return f"{tb:.2f} TB"
        elif mb >= 1024:  # >= 1GB
            gb = mb / 1024
            return f"{gb:.2f} GB"
        else:
            return f"{mb:.2f} MB"

    def _format_storage_gb(self, gb: float) -> str:
        """Format size in GB to appropriate unit (TB or GB)"""
        if gb >= 1024:  # >= 1TB
            tb = gb / 1024
            return f"{tb:.2f} TB"
        else:
            return f"{gb:.2f} GB"

    def _format_date_to_mmddyyyy(self, date_str: str) -> str:
        """Format date string to MM/DD/YYYY format"""
        if not date_str:
            return 'Unknown'

        try:
            # Try various date formats that might be in collection_date
            # Common formats: "Wed Jan 15 14:32:05 PST 2020", "2020-01-15", "01/15/2020", etc.
            from datetime import datetime

            # Try parsing common formats
            formats = [
                "%a %b %d %H:%M:%S %Z %Y",  # Wed Jan 15 14:32:05 PST 2020
                "%a %b %d %H:%M:%S %Y",      # Wed Jan 15 14:32:05 2020
                "%Y-%m-%d",                   # 2020-01-15
                "%m/%d/%Y",                   # 01/15/2020
                "%d-%b-%Y",                   # 15-Jan-2020
                "%b %d %Y",                   # Jan 15 2020
            ]

            for fmt in formats:
                try:
                    dt = datetime.strptime(date_str.strip(), fmt)
                    return dt.strftime("%m/%d/%Y")
                except ValueError:
                    continue

            # If no format matches, return original
            return date_str

        except Exception:
            return date_str

    def _truncate_with_tooltip(self, text: str, max_length: int) -> str:
        """Truncate text and add tooltip if needed"""
        if len(text) <= max_length:
            return text
        truncated = text[:max_length-3] + "..."
        return f'<span class="tooltip-container"><span class="truncated">{truncated}</span><span class="tooltip-text">{text}</span></span>'

    def _get_utilization_class(self, percent: int) -> str:
        """Get CSS class based on utilization percentage"""
        if percent >= 95:
            return "fs-utilization-critical"
        elif percent >= 90:
            return "fs-utilization-warning"
        elif percent >= 80:
            return "fs-utilization-alert"
        else:
            return "fs-utilization-good"

    def _extract_solaris_disk(self, vxvm_disk_name: str, disk_group) -> str:
        """Extract Solaris disk name (cXtXdXsX) from VxVM disk name"""
        # Try to find the disk in the disk group
        if disk_group:
            for disk in disk_group.disks:
                if disk.dm_name == vxvm_disk_name or disk.da_name == vxvm_disk_name:
                    # Extract cXtXdX from device path if available
                    if disk.device_path:
                        # Device path might be like /dev/rdsk/c0t5006016D48E00F85d0s2
                        match = re.search(r'(c\d+t[^/\s]+d\d+)s?\d*', disk.device_path)
                        if match:
                            return match.group(1) + "s0"
        return "N/A"

    def generate_storage_mapping(self) -> str:
        """Generate Storage Mapping module with multipath visualization"""
        topology = self.report.storage_topology
        if not topology or (not topology.san_luns and not topology.local_disks):
            return """
            <div class="collapsible-section">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h3>Storage Mapping</h3>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No storage mapping data available.</p>
                </div>
            </div>
            """

        # Build HBA device path to cfg device mapping
        hba_to_cfg = {}
        if topology.hba_ports:
            for hba_port in topology.hba_ports:
                if hba_port.cfg_device:
                    hba_to_cfg[hba_port.device_path] = hba_port.cfg_device

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Storage Mapping</h3>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    This diagram shows the complete multipath mapping from client-side LUNs through HBA ports to SAN target ports and storage LUN WWNs.
                    Each physical LUN may have multiple OS device paths for redundancy and load balancing.
                </p>
        """

        # Determine optimal path count (most common path count among non-failed LUNs)
        valid_luns = [lun for lun in topology.san_luns if not lun.is_failed and len(lun.paths) > 0]
        if valid_luns:
            from collections import Counter
            path_counts = [len(lun.paths) for lun in valid_luns]
            optimal_path_count = Counter(path_counts).most_common(1)[0][0]
        else:
            optimal_path_count = 4  # Default expectation

        # Categorize LUNs
        failed_luns = [lun for lun in topology.san_luns if lun.is_failed]
        suboptimal_luns = [lun for lun in valid_luns if len(lun.paths) < optimal_path_count]

        # Show warnings for failed LUNs only (suboptimal warning moved to executive summary)
        if failed_luns:
            html += f"""
                <div class="gatekeeper-notice" style="background: #f8d7da; border-left-color: #dc3545; color: #721c24;">
                    🔴 <strong>CRITICAL: FAILED DISKS DETECTED:</strong> {len(failed_luns)} LUN(s) show as "DISK TYPE UNKNOWN" with no geometry.
                    These disks may have failed or been removed from the storage array. Immediate investigation required!
                </div>
            """

        # Build a mapping from LUN os_devices to filesystems
        # Use vxvm_os_device_map to connect VxVM da_names to OS devices
        lun_to_filesystems = {}  # Map os_device -> list of filesystem mount points

        # Build reverse mapping: os_device -> list of filesystems
        for fs in topology.filesystems:
            if fs.vxvm_disk_group:
                for disk in fs.vxvm_disk_group.disks:
                    # Look up the OS device from the da_name using vxvm_os_device_map
                    if disk.da_name in topology.vxvm_os_device_map:
                        os_device = topology.vxvm_os_device_map[disk.da_name]
                        lun_to_filesystems[os_device] = lun_to_filesystems.get(os_device, [])
                        if fs.mount_point not in lun_to_filesystems[os_device]:
                            lun_to_filesystems[os_device].append(fs.mount_point)

        # Sort LUNs - failed first, then suboptimal, then by LUN decimal
        sorted_luns = sorted(topology.san_luns, key=lambda x: (
            not x.is_failed,
            not (len(x.paths) < optimal_path_count and not x.is_failed and len(x.paths) > 0),
            x.lun_decimal
        ))

        # Display each physical LUN with all its paths
        for lun in sorted_luns:
            # Determine highlighting class
            lun_class = ""
            status_label = ""
            is_suboptimal = len(lun.paths) < optimal_path_count and not lun.is_failed and len(lun.paths) > 0

            if lun.is_failed:
                lun_class = "fs-utilization-critical"  # Red highlighting like critical filesystems
                status_label = " [FAILED - CRITICAL]"
            elif is_suboptimal:
                lun_class = "fs-utilization-warning"  # Yellow highlighting for suboptimal paths
                status_label = f" [WARNING: {len(lun.paths)}/{optimal_path_count} PATHS]"
            elif lun.is_gatekeeper:
                lun_class = "fs-utilization-warning"  # Yellow for gatekeepers (no label)

            # Extract ssd device instance from first path if available
            ssd_instance = ""
            if lun.paths and lun.paths[0].physical_path:
                # Try to extract ssd instance from physical path
                # Example: /devices/pci@0,600000/.../ssd@w5006016d48e00f85,0:c,raw
                # The instance number would need to come from prtconf or device links
                # For now, we'll use the LUN hex as a placeholder
                ssd_instance = f"(ssd{lun.lun_decimal})"

            size_str = self._format_storage_mb(lun.size_mb) if lun.size_mb > 0 else "Unknown"
            vendor_product = f"{lun.vendor} {lun.product}" if lun.vendor else "Unknown"
            lun_id = f"LUN {lun.lun_decimal} (0x{lun.lun_hex})"

            # OS devices list
            os_devices_str = ", ".join(lun.os_devices) if lun.os_devices else "None"

            # Find filesystems using this LUN (check all os_devices)
            filesystems_for_lun = set()
            for os_dev in lun.os_devices:
                if os_dev in lun_to_filesystems:
                    filesystems_for_lun.update(lun_to_filesystems[os_dev])

            # Format filesystem info for display with hyperlinks
            fs_info = ""
            if filesystems_for_lun:
                # Create clickable links for each filesystem
                fs_links = []
                for fs_mount in sorted(filesystems_for_lun):
                    # Generate filesystem ID (same format used in generate_filesystem_status)
                    fs_id = "fs-" + fs_mount.replace("/", "_").replace(" ", "_")
                    # Create link that switches to filesystem module and scrolls to the item
                    fs_link = f'<a href="#{fs_id}" onclick="event.stopPropagation(); document.querySelector(\'.nav-button[data-module=&quot;filesystem-status&quot;]\').click(); setTimeout(() => document.getElementById(\'{fs_id}\').scrollIntoView({{behavior: \'smooth\'}}), 100);" style="color: #667eea; text-decoration: none; font-weight: 600;">{fs_mount}</a>'
                    fs_links.append(fs_link)
                fs_info = f" - FS: {', '.join(fs_links)}"

            # Build multipath info string
            multipath_info = ""
            if lun.total_path_count > 0:
                multipath_info = f" - Multipath: {lun.operational_path_count}/{lun.total_path_count} paths operational"
            elif len(lun.paths) > 0:
                multipath_info = f" - {len(lun.paths)} path(s)"

            html += f"""
            <div class="sub-collapsible {lun_class}">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>{lun_id}</strong> {ssd_instance} - {vendor_product} {lun.model} - {size_str}{multipath_info}{fs_info}{status_label}</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <p style="margin-bottom: 15px; font-size: 0.9em;">
                        <strong>Node WWN:</strong> {lun.node_wwn.upper()}<br>
                        <strong>OS Devices:</strong> {os_devices_str}"""

            if lun.total_path_count > 0:
                path_status_color = "#28a745" if lun.operational_path_count == lun.total_path_count else "#dc3545"
                html += f"""<br>
                        <strong>Multipath Configuration:</strong> <span style="color: {path_status_color}; font-weight: 600;">{lun.operational_path_count}/{lun.total_path_count} paths operational</span>"""

            html += """
                    </p>
                    <div class="lun-diagram">
            """

            if lun.paths:
                path_num = 1
                for path in lun.paths:
                    # Extract HBA identifier from device path - show full path
                    hba_label = path.hba_device_path

                    # Look up cfg device for this HBA path
                    cfg_device = hba_to_cfg.get(path.hba_device_path, "")

                    # Determine box class for gatekeepers only (not for suboptimal/failed)
                    box_class = "gatekeeper" if lun.is_gatekeeper else ""

                    html += f"""
                    <div class="path-group">
                        <div class="path-label">Path {path_num}: {path.os_device}</div>
                        <div class="lun-row">
                            <div class="lun-box {box_class}">
                                <div><strong>{path.os_device}</strong></div>
                                <div class="lun-info-badge">{size_str}</div>
                                <div class="lun-info-badge" style="font-size: 0.7em;">{path.logical_path}</div>
                            </div>
                            <div class="connection-line"></div>
                            <div class="hba-box">
                                <div><strong>HBA</strong></div>
                                {'<div class="lun-info-badge" style="font-size: 0.75em;">' + cfg_device + '</div>' if cfg_device else ''}
                                <div class="lun-info-badge" style="font-size: 0.65em;">{hba_label}</div>
                            </div>
                            <div class="connection-line"></div>
                            <div class="san-port-box">
                                <div><strong>SAN Target Port</strong></div>
                                <div class="lun-info-badge" style="font-size: 0.75em;">{path.target_port_wwn.upper()}</div>
                            </div>
                            <div class="connection-line"></div>
                            <div class="san-lun-box">
                                <div><strong>Storage LUN</strong></div>
                                {'<div class="lun-info-badge" style="font-size: 0.8em;">' + lun.ssd_instance + '</div>' if lun.ssd_instance else ''}
                                <div class="lun-info-badge" style="font-size: 0.75em;">{lun.node_wwn.upper()}</div>
                                <div class="lun-info-badge">LUN 0x{lun.lun_hex}</div>
                            </div>
                        </div>
                        <div style="font-size: 0.75em; color: #666; margin-top: 5px;">
                            <strong>Physical Path:</strong> {path.physical_path}
                        </div>
                    </div>
                    """
                    path_num += 1
            else:
                html += """
                <p style="color: #dc3545; font-weight: 600;">⚠️ No multipath information available for this LUN</p>
                """

            html += """
                    </div>
                </div>
            </div>
            """

        # Display local disks if any
        if topology.local_disks:
            html += """
                <h3 style="margin-top: 40px; margin-bottom: 20px; padding-top: 20px; border-top: 2px solid var(--border-color);">Local Disks</h3>
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Local disks are directly attached storage (non-SAN). These typically have 1-2 paths and may be protected by
                    hardware RAID controllers, Solaris Volume Manager (SVM), or ZFS.
                </p>
            """

            for disk in topology.local_disks:
                size_str = self._format_storage_gb(disk.size_gb)
                raid_badge = ""
                if disk.is_hardware_raid:
                    raid_badge = f'<span class="issue-badge info" style="margin-left: 10px;">{disk.raid_type}</span>'

                html += f"""
                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{disk.device_name}</strong> - {disk.vendor} {disk.product} {disk.model} - {size_str}{raid_badge}</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="data-table" style="margin-bottom: 15px;">
                            <tr><th>Attribute</th><th>Value</th></tr>
                            <tr><td>Device Name</td><td>{disk.device_name}</td></tr>
                            <tr><td>Vendor</td><td>{disk.vendor}</td></tr>
                            <tr><td>Product</td><td>{disk.product}</td></tr>
                            <tr><td>Model</td><td>{disk.model}</td></tr>
                            <tr><td>Size</td><td>{size_str}</td></tr>
                            <tr><td>Cylinders</td><td>{disk.cylinders:,}</td></tr>
                            <tr><td>Heads</td><td>{disk.heads}</td></tr>
                            <tr><td>Sectors</td><td>{disk.sectors}</td></tr>
                            <tr><td>RAID Protection</td><td>{disk.raid_type}</td></tr>
                            <tr><td>Number of Paths</td><td>{len(disk.paths)}</td></tr>
                        </table>

                        <div class="lun-diagram">
                            <div class="path-group">
                                <div class="path-label">Device Path</div>
                                <div class="lun-row">
                                    <div class="storage-box lun-box">
                                        <div class="storage-label">Local Disk</div>
                                        <div class="storage-info">{disk.device_name}</div>
                                        <div class="storage-detail">{size_str}</div>
                                    </div>
                                    <div class="storage-arrow">→</div>
                                    <div class="storage-box" style="border-color: #607d8b; background: linear-gradient(135deg, rgba(96, 125, 139, 0.15) 0%, rgba(84, 110, 122, 0.15) 100%);">
                                        <div class="storage-label">Controller</div>
                                        <div class="storage-info">{disk.vendor}</div>
                                        <div class="storage-detail">{disk.product}</div>
                                    </div>
                                </div>
                                <div style="font-size: 0.75em; color: var(--text-secondary); margin-top: 10px;">
                                    <strong>Physical Path:</strong> {disk.device_path}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                """

        # Orphaned Storage Section
        # Identify LUNs that are presented but not in use
        orphaned_luns = []
        if topology.san_luns:
            # Build set of all devices in use
            used_devices = set()

            # Add VxVM devices
            for os_device in topology.vxvm_os_device_map.values():
                # Remove slice number if present to get base device
                base_device = os_device.split('s')[0] if 's' in os_device.split('/')[-1] else os_device
                used_devices.add(base_device)
                used_devices.add(os_device)  # Also add with slice

            # Add SVM devices
            for svm_dev in topology.svm_devices:
                for submirror in svm_dev.submirrors:
                    for slice_obj in submirror.slices:
                        if slice_obj.physical_disk:
                            used_devices.add(slice_obj.physical_disk)
                        if slice_obj.device:
                            used_devices.add(slice_obj.device)

            # Add SVM replica devices
            for replica in topology.svm_replicas:
                if replica.device:
                    # Extract device name from /dev/dsk/c0t0d0s7 format
                    device_name = replica.device.split('/')[-1]
                    base_device = device_name.split('s')[0] if 's' in device_name else device_name
                    used_devices.add(base_device)
                    used_devices.add(device_name)

            # Add directly mounted filesystem devices
            for fs in topology.filesystems:
                if fs.device and not fs.device.startswith('/dev/md/') and not fs.device.startswith('/dev/vx/'):
                    # Extract device name
                    device_name = fs.device.split('/')[-1]
                    base_device = device_name.split('s')[0] if 's' in device_name else device_name
                    used_devices.add(base_device)
                    used_devices.add(device_name)

            # Check each LUN to see if it's orphaned
            for lun in topology.san_luns:
                # Skip gatekeepers and failed LUNs
                if lun.is_gatekeeper or lun.is_failed:
                    continue

                # Check if any of this LUN's os_devices are in use
                lun_in_use = False
                for os_dev in lun.os_devices:
                    # Remove slice number to get base device
                    base_dev = os_dev.split('s')[0] if 's' in os_dev.split('/')[-1] else os_dev
                    if base_dev in used_devices or os_dev in used_devices:
                        lun_in_use = True
                        break

                if not lun_in_use:
                    orphaned_luns.append(lun)

        # Display orphaned storage section if there are any
        if orphaned_luns:
            html += """
                <h3 style="margin-top: 40px; margin-bottom: 20px; padding-top: 20px; border-top: 2px solid var(--border-color);">Orphaned Storage</h3>
                <div class="gatekeeper-notice" style="background: #fff3cd; border-left-color: #ffc107; color: #856404; margin-bottom: 20px;">
                    ⚠️ <strong>ATTENTION:</strong> The following LUNs are presented to this server but are not currently in use by any volume manager (VxVM/SVM) or filesystem.
                    These may be spare capacity, decommissioned storage, or require investigation.
                </div>
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Orphaned LUNs are storage devices visible to the operating system but not configured for use. They consume HBA/SAN resources
                    and may represent unused capacity that could be reclaimed or storage that should be configured.
                </p>
            """

            for lun in sorted(orphaned_luns, key=lambda x: x.lun_decimal):
                size_str = self._format_storage_mb(lun.size_mb) if lun.size_mb > 0 else "Unknown"
                vendor_product = f"{lun.vendor} {lun.product}" if lun.vendor else "Unknown"
                lun_id = f"LUN {lun.lun_decimal} (0x{lun.lun_hex})"
                os_devices_str = ", ".join(lun.os_devices) if lun.os_devices else "None"

                html += f"""
                <div class="sub-collapsible fs-utilization-warning">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{lun_id}</strong> - {vendor_product} {lun.model} - {size_str} - {len(lun.paths)} path(s) - UNUSED</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <p style="margin-bottom: 15px; font-size: 0.9em;">
                            <strong>Node WWN:</strong> {lun.node_wwn.upper()}<br>
                            <strong>OS Devices:</strong> {os_devices_str}<br>
                            <strong>Status:</strong> <span style="color: #856404; font-weight: 600;">Not in use by VxVM, SVM, or any filesystem</span>
                        </p>
                        <div class="lun-diagram">
                """

                if lun.paths:
                    path_num = 1
                    for path in lun.paths:
                        hba_label = path.hba_device_path
                        cfg_device = hba_to_cfg.get(path.hba_device_path, "")

                        html += f"""
                        <div class="path-group">
                            <div class="path-label">Path {path_num}: {path.os_device}</div>
                            <div class="lun-row">
                                <div class="lun-box">
                                    <div><strong>{path.os_device}</strong></div>
                                    <div class="lun-info-badge">{size_str}</div>
                                    <div class="lun-info-badge" style="font-size: 0.7em;">{path.logical_path}</div>
                                </div>
                                <div class="connection-line"></div>
                                <div class="hba-box">
                                    <div><strong>HBA</strong></div>
                                    {'<div class="lun-info-badge" style="font-size: 0.75em;">' + cfg_device + '</div>' if cfg_device else ''}
                                    <div class="lun-info-badge" style="font-size: 0.65em;">{hba_label}</div>
                                </div>
                                <div class="connection-line"></div>
                                <div class="san-port-box">
                                    <div><strong>SAN Target Port</strong></div>
                                    <div class="lun-info-badge" style="font-size: 0.75em;">{path.target_port_wwn.upper()}</div>
                                </div>
                                <div class="connection-line"></div>
                                <div class="san-lun-box">
                                    <div><strong>Storage LUN</strong></div>
                                    {'<div class="lun-info-badge" style="font-size: 0.8em;">' + lun.ssd_instance + '</div>' if lun.ssd_instance else ''}
                                    <div class="lun-info-badge" style="font-size: 0.75em;">{lun.node_wwn.upper()}</div>
                                    <div class="lun-info-badge">LUN 0x{lun.lun_hex}</div>
                                </div>
                            </div>
                            <div style="font-size: 0.75em; color: #666; margin-top: 5px;">
                                <strong>Physical Path:</strong> {path.physical_path}
                            </div>
                        </div>
                        """
                        path_num += 1

                html += """
                        </div>
                    </div>
                </div>
                """

        html += """
            </div>
        </div>
        """
        return html

    def generate_filesystem_status(self) -> str:
        """Generate Filesystem Status module with clean tabular format"""
        topology = self.report.storage_topology
        if not topology:
            return """
            <div class="collapsible-section" id="filesystem-status">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h3>Filesystem Status</h3>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No storage topology data available.</p>
                </div>
            </div>
            """

        html = """
        <div class="collapsible-section" id="filesystem-status">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Filesystem Status</h3>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <h4 style="margin-top: 0; margin-bottom: 15px;">Filesystem Overview</h4>
                <table class="data-table" style="margin-bottom: 30px;">
                    <tr>
                        <th>Mount Point</th>
                        <th>Device File Path</th>
                        <th>Filesystem Type</th>
                        <th>Total Size</th>
                        <th>Used</th>
                        <th>Free</th>
                        <th>% Utilization</th>
                    </tr>
        """

        # Generate main filesystem table
        if topology.filesystems:
            filesystems_sorted = sorted(topology.filesystems,
                                      key=lambda fs: fs.mount_point)

            for fs in filesystems_sorted:
                # Create a valid HTML ID from the mount point
                fs_id = "fs-" + fs.mount_point.replace('/', '-').replace('_', '-').strip('-')
                if not fs_id or fs_id == "fs-":
                    fs_id = "fs-root"

                # Determine row class for color coding
                row_class = ""
                percent_used = 0
                if fs.usage:
                    percent_used = fs.usage.capacity_pct
                    if percent_used >= 95:
                        row_class = "class='fs-utilization-critical'"
                    elif percent_used >= 80:
                        row_class = "class='fs-utilization-warning'"

                # Format sizes
                if fs.usage:
                    total_size = self._format_size(fs.usage.size_kb)
                    used_size = self._format_size(fs.usage.used_kb)
                    free_size = self._format_size(fs.usage.avail_kb)
                    percent = f"{fs.usage.capacity_pct}%"
                else:
                    total_size = "N/A"
                    used_size = "N/A"
                    free_size = "N/A"
                    percent = "N/A"

                html += f"""
                    <tr {row_class} id="{fs_id}">
                        <td>{fs.mount_point}</td>
                        <td style="font-size: 0.85em;">{fs.device}</td>
                        <td>{fs.fs_type}</td>
                        <td>{total_size}</td>
                        <td>{used_size}</td>
                        <td>{free_size}</td>
                        <td>{percent}</td>
                    </tr>
                """

            html += """
                </table>
            """

            # Separate sections for different volume types
            svm_filesystems = [fs for fs in topology.filesystems if fs.svm_device]
            vxvm_filesystems = [fs for fs in topology.filesystems if fs.vxvm_volume]
            direct_filesystems = [fs for fs in topology.filesystems if not fs.svm_device and not fs.vxvm_volume]

            # SVM Volumes Section
            if svm_filesystems:
                html += """
                <h4 style="margin-top: 30px; margin-bottom: 15px; border-bottom: 2px solid var(--border-color); padding-bottom: 8px;">Solaris Volume Manager (SVM) Volumes</h4>
                """
                for fs in svm_filesystems:
                    svm = fs.svm_device
                    html += f"""
                <div class="sub-collapsible" style="margin-bottom: 15px;">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{fs.mount_point}</strong> - {svm.name} ({svm.type.upper()})</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="data-table">
                            <tr>
                                <th>Top Level Device</th>
                                <th>Sub Mirror</th>
                                <th>Size</th>
                                <th>Underlying Disk</th>
                            </tr>
                            <tr>
                                <td>{svm.name}</td>
                                <td></td>
                                <td></td>
                                <td></td>
                            </tr>
                    """
                    # Add rows for each submirror
                    for sm in svm.submirrors:
                        for sl in sm.slices:
                            html += f"""
                            <tr>
                                <td></td>
                                <td>{sm.name}</td>
                                <td>{sm.size or 'N/A'}</td>
                                <td>{sl.physical_disk}</td>
                            </tr>
                    """
                    html += """
                        </table>
                    </div>
                </div>
                    """

            # VxVM Volumes Section
            if vxvm_filesystems:
                html += """
                <h4 style="margin-top: 30px; margin-bottom: 15px; border-bottom: 2px solid var(--border-color); padding-bottom: 8px;">Veritas Volume Manager (VxVM) Volumes</h4>
                """
                for fs in vxvm_filesystems:
                    vol = fs.vxvm_volume
                    dg = fs.vxvm_disk_group
                    vol_type = vol.type.upper() if vol.type else "UNKNOWN"

                    html += f"""
                <div class="sub-collapsible" style="margin-bottom: 15px;">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{fs.mount_point}</strong> - {vol.name} ({vol_type})</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="data-table">
                            <tr>
                                <th>Volume</th>
                                <th>Plex</th>
                                <th>Subdisk</th>
                                <th>Size</th>
                                <th>VxVM Physical Disk</th>
                                <th>Solaris Disk</th>
                            </tr>
                            <tr>
                                <td>{vol.name}</td>
                                <td></td>
                                <td></td>
                                <td></td>
                                <td></td>
                                <td></td>
                            </tr>
                    """
                    # For each plex, show subdisks
                    if vol.plexes and dg:
                        for plex_name in vol.plexes:
                            html += f"""
                            <tr>
                                <td></td>
                                <td>{plex_name}</td>
                                <td></td>
                                <td></td>
                                <td></td>
                                <td></td>
                            </tr>
                    """
                            # Show subdisks for this plex
                            for disk in dg.disks:
                                solaris_disk = self._extract_solaris_disk(disk.dm_name, dg)
                                html += f"""
                            <tr>
                                <td></td>
                                <td></td>
                                <td>{disk.dm_name}</td>
                                <td>{disk.size if disk.size else 'N/A'}</td>
                                <td>{disk.da_name}</td>
                                <td>{solaris_disk}</td>
                            </tr>
                    """
                    else:
                        # No detailed plex info, just show disks
                        if dg:
                            for disk in dg.disks:
                                solaris_disk = self._extract_solaris_disk(disk.dm_name, dg)
                                html += f"""
                            <tr>
                                <td></td>
                                <td>N/A</td>
                                <td>{disk.dm_name}</td>
                                <td>{disk.size if disk.size else 'N/A'}</td>
                                <td>{disk.da_name}</td>
                                <td>{solaris_disk}</td>
                            </tr>
                    """
                    html += """
                        </table>
                    </div>
                </div>
                    """

            # Direct/UFS Filesystems Section
            if direct_filesystems:
                html += """
                <h4 style="margin-top: 30px; margin-bottom: 15px; border-bottom: 2px solid var(--border-color); padding-bottom: 8px;">Direct/UFS Filesystems</h4>
                """
                for fs in direct_filesystems:
                    html += f"""
                <div class="sub-collapsible" style="margin-bottom: 15px;">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{fs.mount_point}</strong> - Direct/UFS</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="data-table">
                            <tr>
                                <th>Device</th>
                                <th>Physical Disks</th>
                            </tr>
                            <tr>
                                <td>{fs.device}</td>
                                <td>{"".join(fs.physical_disks) if fs.physical_disks else "Direct device"}</td>
                            </tr>
                        </table>
                    </div>
                </div>
                    """

        # ZFS Pools and Datasets Section
        if topology and topology.zpools:
            html += """
            <h4 style="margin-top: 30px; margin-bottom: 15px; border-bottom: 2px solid var(--border-color); padding-bottom: 8px;">ZFS Storage Pools</h4>
            """
            for pool in topology.zpools:
                pool_health_color = "#28a745" if pool.health == "ONLINE" else "#ffc107" if pool.health == "DEGRADED" else "#dc3545"

                html += f"""
            <div class="sub-collapsible" style="margin-bottom: 15px;">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>{pool.name}</strong> - ZFS Pool - <span style="color: {pool_health_color}; font-weight: 600;">{pool.health}</span> - {self._format_storage_gb(pool.size_gb)} ({pool.capacity_pct:.1f}% used)</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <table class="data-table">
                        <tr>
                            <th>Pool Name</th>
                            <th>State</th>
                            <th>Total Size</th>
                            <th>Allocated</th>
                            <th>Free</th>
                            <th>Capacity</th>
                        </tr>
                        <tr>
                            <td><strong>{pool.name}</strong></td>
                            <td style="color: {pool_health_color};">{pool.health}</td>
                            <td>{self._format_storage_gb(pool.size_gb)}</td>
                            <td>{self._format_storage_gb(pool.allocated_gb)}</td>
                            <td>{self._format_storage_gb(pool.free_gb)}</td>
                            <td>{pool.capacity_pct:.1f}%</td>
                        </tr>
                    </table>

                    <h5 style="margin-top: 15px; margin-bottom: 10px;">Pool Configuration</h5>
                    <table class="data-table">
                        <tr>
                            <th>Device</th>
                            <th>Type</th>
                            <th>State</th>
                            <th>Read Errors</th>
                            <th>Write Errors</th>
                            <th>Checksum Errors</th>
                        </tr>
            """
                for device in pool.devices:
                    device_color = "#28a745" if device.state == "ONLINE" else "#dc3545"
                    # Top-level devices (mirrors, raidz, standalone disks)
                    html += f"""
                        <tr>
                            <td><strong>{device.name}</strong></td>
                            <td>{device.type}</td>
                            <td style="color: {device_color};">{device.state}</td>
                            <td>{device.read_errors}</td>
                            <td>{device.write_errors}</td>
                            <td>{device.cksum_errors}</td>
                        </tr>
                    """
                    # If this is a mirror/raidz with child devices, show them indented
                    if device.devices:
                        for child_device in device.devices:
                            html += f"""
                        <tr>
                            <td>&nbsp;&nbsp;&nbsp;&nbsp;⌞ {child_device}</td>
                            <td>leaf vdev</td>
                            <td colspan="4" style="color: #666; font-style: italic;">Member of {device.name}</td>
                        </tr>
                            """

                html += """
                    </table>
            """

                if pool.scan_status:
                    html += f"""
                    <p style="margin-top: 10px;"><strong>Last Scan:</strong> {pool.scan_status}</p>
                """

                if pool.errors and pool.errors != "No known data errors":
                    html += f"""
                    <p style="margin-top: 10px; color: #dc3545;"><strong>Errors:</strong> {pool.errors}</p>
                """

                html += """
                </div>
            </div>
                """

        # ZFS Datasets Section
        if topology.zfs_datasets:
            html += """
            <h4 style="margin-top: 30px; margin-bottom: 15px; border-bottom: 2px solid var(--border-color); padding-bottom: 8px;">ZFS Filesystems and Volumes</h4>
            <table class="data-table">
                <tr>
                    <th>Dataset Name</th>
                    <th>Type</th>
                    <th>Mountpoint</th>
                    <th>Used</th>
                    <th>Available</th>
                    <th>Referenced</th>
                    <th>% Used</th>
                </tr>
            """

            for dataset in sorted(topology.zfs_datasets, key=lambda d: d.name):
                ds_type = "Filesystem" if dataset.is_filesystem else "Volume"
                indent_level = dataset.name.count('/') * 2
                indent = "&nbsp;" * indent_level

                # Calculate percentage based on referenced space
                total_space = dataset.referenced_gb + dataset.available_gb
                pct_used = (dataset.referenced_gb / total_space * 100) if total_space > 0 else 0

                # Color code the percentage
                pct_color = "#28a745" if pct_used < 70 else "#ffc107" if pct_used < 90 else "#dc3545"

                html += f"""
                <tr>
                    <td>{indent}{dataset.name.split('/')[-1] if '/' in dataset.name else dataset.name}</td>
                    <td>{ds_type}</td>
                    <td>{dataset.mountpoint if dataset.mountpoint else '-'}</td>
                    <td>{self._format_storage_gb(dataset.used_gb)}</td>
                    <td>{self._format_storage_gb(dataset.available_gb)}</td>
                    <td>{self._format_storage_gb(dataset.referenced_gb)}</td>
                    <td style="color: {pct_color}; font-weight: 600;">{pct_used:.1f}%</td>
                </tr>
                """

            html += """
            </table>
            """

        html += """
            </div>
        </div>
        """
        return html

    def generate_network_configuration(self) -> str:
        """Generate Network Configuration module with hierarchical interface display"""
        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Network Configuration</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        if not self.report.network_interfaces:
            html += "<p>No network interface information available.</p>"
        else:
            # Group interfaces: physical/main interfaces and their virtual interfaces
            physical_interfaces = {}
            for iface in self.report.network_interfaces:
                if iface.parent_interface:
                    # This is a virtual interface
                    if iface.parent_interface not in physical_interfaces:
                        physical_interfaces[iface.parent_interface] = []
                    physical_interfaces[iface.parent_interface].append(iface)
                else:
                    # This is a physical/main interface
                    if iface.name not in physical_interfaces:
                        physical_interfaces[iface.name] = []

            # Now render each physical interface and its virtual interfaces
            for iface in self.report.network_interfaces:
                if not iface.parent_interface:  # Only process physical/main interfaces here
                    status_color = "#28a745" if iface.status == "up" else "#dc3545"
                    zone_info = f" (Zone: {iface.zone})" if iface.zone else ""

                    # Build aggregation info for header
                    aggr_info = ""
                    if iface.type == "aggregation" and iface.slave_interfaces:
                        slave_list = ", ".join(iface.slave_interfaces)
                        aggr_info = f" [Slaves: {slave_list}]"

                    html += f"""
                    <div class="sub-collapsible" style="margin-bottom: 15px;">
                        <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                            <span><strong>{iface.name}</strong> - {iface.type.upper()} - <span style="color: {status_color}; font-weight: 600;">{iface.status.upper()}</span>{zone_info}{aggr_info}</span>
                            <span class="collapsible-toggle">+</span>
                        </div>
                        <div class="sub-collapsible-content">
                            <table class="data-table">
                                <tr>
                                    <th>Interface</th>
                                    <th>Type</th>
                                    <th>Status</th>
                                    <th>IPv4 Address</th>
                                    <th>IPv6 Address</th>
                                    <th>MAC Address</th>
                                    <th>MTU</th>
                                    <th>Zone</th>
                                </tr>
                                <tr>
                                    <td><strong>{iface.name}</strong></td>
                                    <td>{iface.type}</td>
                                    <td style="color: {status_color}; font-weight: 600;">{iface.status or 'unknown'}</td>
                                    <td>{iface.ip_address or 'N/A'}</td>
                                    <td>{iface.ipv6_address or 'N/A'}</td>
                                    <td>{iface.mac_address or 'N/A'}</td>
                                    <td>{iface.mtu or 'N/A'}</td>
                                    <td>{iface.zone or 'Global Zone'}</td>
                                </tr>
                    """

                    # Add virtual interfaces under this physical interface
                    if iface.name in physical_interfaces and physical_interfaces[iface.name]:
                        for virtual_iface in physical_interfaces[iface.name]:
                            v_status_color = "#28a745" if virtual_iface.status == "up" else "#dc3545"
                            v_zone_info = virtual_iface.zone if virtual_iface.zone else "N/A"
                            html += f"""
                                <tr>
                                    <td style="padding-left: 30px;">↳ {virtual_iface.name}</td>
                                    <td>{virtual_iface.type}</td>
                                    <td style="color: {v_status_color}; font-weight: 600;">{virtual_iface.status or 'unknown'}</td>
                                    <td>{virtual_iface.ip_address or 'N/A'}</td>
                                    <td>{virtual_iface.ipv6_address or 'N/A'}</td>
                                    <td>{virtual_iface.mac_address or 'N/A'}</td>
                                    <td>{virtual_iface.mtu or 'N/A'}</td>
                                    <td><strong>{v_zone_info}</strong></td>
                                </tr>
                            """

                    html += """
                            </table>
                    """

                    # Add slave interfaces as a collapsed section if this is an aggregation with slaves
                    if iface.type == "aggregation" and iface.slave_interfaces:
                        slave_details = []
                        for slave in iface.slave_interfaces:
                            slave_details.append(f"<li><strong>{slave}</strong></li>")

                        html += f"""
                            <div class="sub-collapsible" style="margin-top: 10px;">
                                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                                    <span><strong>Slave Interfaces</strong> ({len(iface.slave_interfaces)} members{f', Aggregation Key: {iface.aggregation_key}' if iface.aggregation_key else ''})</span>
                                    <span class="collapsible-toggle">+</span>
                                </div>
                                <div class="sub-collapsible-content">
                                    <ul style="margin: 10px 0; padding-left: 20px;">
                                        {''.join(slave_details)}
                                    </ul>
                                </div>
                            </div>
                        """

                    html += """
                        </div>
                    </div>
                    """

        html += """
            </div>
        </div>
        """
        return html

    def generate_ldoms(self) -> str:
        """Generate LDOMs module showing all logical domains"""
        if not self.report.ldoms:
            return ""

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Logical Domains (LDOMs)</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Oracle VM Server for SPARC (formerly Logical Domains or LDOMs) provides virtualization for SPARC systems.
                    The primary domain (control domain) manages resources and provides I/O services to guest domains.
                </p>
        """

        # Separate primary from guest domains
        primary_ldoms = [ldom for ldom in self.report.ldoms if ldom.is_primary]
        guest_ldoms = [ldom for ldom in self.report.ldoms if not ldom.is_primary]

        # Show primary domain first
        for ldom in primary_ldoms + guest_ldoms:
            state_color = "#28a745" if ldom.state == "active" else "#ffc107" if ldom.state == "bound" else "#6c757d"

            html += f"""
            <div id="ldom-{ldom.name}" class="sub-collapsible" style="margin-bottom: 15px;">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>{ldom.name}</strong>{' (PRIMARY)' if ldom.is_primary else ''} - <span style="color: {state_color}; font-weight: 600;">{ldom.state.upper()}</span> - {ldom.vcpu_count} vCPUs, {ldom.memory_str} RAM</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <h5 style="margin-top: 0;">Basic Information</h5>
                    <table class="data-table">
                        <tr>
                            <th>Attribute</th>
                            <th>Value</th>
                        </tr>
                        <tr>
                            <td>Domain Name</td>
                            <td><strong>{ldom.name}</strong></td>
                        </tr>
                        <tr>
                            <td>State</td>
                            <td style="color: {state_color};"><strong>{ldom.state}</strong></td>
                        </tr>
                        <tr>
                            <td>Uptime</td>
                            <td>{ldom.uptime or 'N/A'}</td>
                        </tr>
                        <tr>
                            <td>Soft State</td>
                            <td>{ldom.softstate or 'N/A'}</td>
                        </tr>
                        <tr>
                            <td>UUID</td>
                            <td style="font-size: 0.9em;">{ldom.uuid or 'N/A'}</td>
                        </tr>
                        <tr>
                            <td>MAC Address</td>
                            <td>{ldom.mac_address or 'N/A'}</td>
                        </tr>
                        <tr>
                            <td>Host ID</td>
                            <td>{ldom.hostid or 'N/A'}</td>
                        </tr>
                    </table>

                    <h5 style="margin-top: 20px;">Resources</h5>
                    <table class="data-table">
                        <tr>
                            <th>Resource</th>
                            <th>Allocation</th>
                            <th>Utilization</th>
                        </tr>
                        <tr>
                            <td>Virtual CPUs</td>
                            <td>{ldom.vcpu_count} vCPUs</td>
                            <td>{ldom.util_pct:.1f}% utilized ({ldom.norm_pct:.1f}% normalized)</td>
                        </tr>
                        <tr>
                            <td>Memory</td>
                            <td>{ldom.memory_str} ({ldom.memory_gb:.1f} GB)</td>
                            <td>{len(ldom.memory_blocks)} memory block(s)</td>
                        </tr>
                        <tr>
                            <td>CPU Cores</td>
                            <td>{len(ldom.cores)} core(s) allocated</td>
                            <td>{'Primary domain has all cores' if ldom.is_primary else f'{sum(len(c.cpuset) for c in ldom.cores)} physical CPUs'}</td>
                        </tr>
                    </table>
            """

            # Show vCPU details if available
            if ldom.vcpus:
                html += """
                    <h5 style="margin-top: 20px;">Virtual CPU Details</h5>
                    <table class="data-table">
                        <tr>
                            <th>VCPU ID</th>
                            <th>Physical CPU</th>
                            <th>Core ID</th>
                            <th>Utilization</th>
                            <th>Normalized</th>
                            <th>Strand %</th>
                        </tr>
                """
                for vcpu in ldom.vcpus:
                    html += f"""
                        <tr>
                            <td>{vcpu.vid}</td>
                            <td>{vcpu.pid}</td>
                            <td>{vcpu.cid}</td>
                            <td>{vcpu.util_pct:.1f}%</td>
                            <td>{vcpu.norm_pct:.1f}%</td>
                            <td>{vcpu.strand_pct:.0f}%</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            # Show network devices
            if ldom.network_devices:
                html += """
                    <h5 style="margin-top: 20px;">Network Devices</h5>
                    <table class="data-table">
                        <tr>
                            <th>Device Name</th>
                            <th>Service Domain</th>
                            <th>MAC Address</th>
                            <th>VLAN (PVID|PVLAN|VIDs)</th>
                        </tr>
                """
                for net in ldom.network_devices:
                    vlan_info = f"{net.pvid}|{net.pvlan}|{net.vids}" if net.pvid else "N/A"
                    html += f"""
                        <tr>
                            <td>{net.name}</td>
                            <td>{net.service or 'N/A'}</td>
                            <td>{net.mac_address or 'N/A'}</td>
                            <td>{vlan_info}</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            # Show disk devices
            if ldom.disk_devices:
                html += """
                    <h5 style="margin-top: 20px;">Virtual Disks</h5>
                    <table class="data-table">
                        <tr>
                            <th>Device Name</th>
                            <th>Volume</th>
                            <th>Service Domain</th>
                            <th>Device Path</th>
                        </tr>
                """
                for disk in ldom.disk_devices:
                    html += f"""
                        <tr>
                            <td>{disk.name}</td>
                            <td>{disk.volume}</td>
                            <td>{disk.server or 'N/A'}</td>
                            <td style="font-size: 0.85em;">{disk.device or 'N/A'}</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            # Show virtual switches (primary domain only)
            if ldom.vswitches:
                html += """
                    <h5 style="margin-top: 20px;">Virtual Switches (Service Domain)</h5>
                    <table class="data-table">
                        <tr>
                            <th>Switch Name</th>
                            <th>MAC Address</th>
                            <th>Physical Device</th>
                            <th>VLAN Config</th>
                        </tr>
                """
                for vsw in ldom.vswitches:
                    vlan_info = f"{vsw.dvid}|{vsw.pvid}|{vsw.vids}" if vsw.dvid else "N/A"
                    html += f"""
                        <tr>
                            <td>{vsw.name}</td>
                            <td>{vsw.mac_address or 'N/A'}</td>
                            <td>{vsw.net_dev or 'N/A'}</td>
                            <td>{vlan_info}</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            # Show virtual disk services (primary domain only)
            if ldom.vdisk_services:
                html += """
                    <h5 style="margin-top: 20px;">Virtual Disk Services (Service Domain)</h5>
                    <table class="data-table">
                        <tr>
                            <th>Volume Name</th>
                            <th>Backend Device</th>
                            <th>Options</th>
                        </tr>
                """
                for vds in ldom.vdisk_services:
                    html += f"""
                        <tr>
                            <td>{vds.volume_name}</td>
                            <td style="font-size: 0.85em;">{vds.device or 'N/A'}</td>
                            <td>{vds.options or '-'}</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            # Show I/O devices (primary domain only)
            if ldom.io_devices:
                html += """
                    <h5 style="margin-top: 20px;">I/O Devices</h5>
                    <table class="data-table">
                        <tr>
                            <th>Device</th>
                            <th>Pseudonym</th>
                            <th>Options</th>
                        </tr>
                """
                for io in ldom.io_devices:
                    html += f"""
                        <tr>
                            <td>{io.device}</td>
                            <td>{io.pseudonym or 'N/A'}</td>
                            <td>{io.options or '-'}</td>
                        </tr>
                    """
                html += """
                    </table>
                """

            html += """
                </div>
            </div>
            """

        html += """
            </div>
        </div>
        """
        return html

    def generate_zones(self) -> str:
        """Generate Zones module"""
        if not self.report.zones:
            return ""

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Zones</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Solaris Zones provide OS-level virtualization. Each zone is an isolated application environment with its own network, filesystem, and resource configuration.
                </p>
        """

        # Build filesystem usage lookup map and filesystem mount points list
        fs_usage_map = {}
        fs_mount_points = []
        if self.report.storage_topology and self.report.storage_topology.filesystem_usage:
            for usage in self.report.storage_topology.filesystem_usage:
                fs_usage_map[usage.mount_point] = usage
                fs_mount_points.append(usage.mount_point)
            # Sort mount points by length (longest first) to find most specific match
            fs_mount_points.sort(key=len, reverse=True)

        def get_fs_id(mount_point):
            """Generate HTML ID from mount point - must match filesystem module IDs"""
            fs_id = "fs-" + mount_point.replace('/', '-').replace('_', '-').strip('-')
            if not fs_id or fs_id == "fs-":
                fs_id = "fs-root"
            return fs_id

        def find_fs_usage(path):
            """Find filesystem usage for a path - handles lofs mounts and subdirectories"""
            # First, try direct lookup
            if path in fs_usage_map:
                return fs_usage_map[path]

            # For lofs mounts, try to find the source filesystem usage
            if self.report.storage_topology and self.report.storage_topology.filesystems:
                for fs in self.report.storage_topology.filesystems:
                    if fs.mount_point == path and fs.usage:
                        return fs.usage

            # If path is a subdirectory, find the filesystem containing it
            for mount_point in fs_mount_points:
                if path.startswith(mount_point + '/') or path == mount_point:
                    return fs_usage_map[mount_point]

            return None

        def find_fs_mount_point(path):
            """Find the actual filesystem mount point for a path"""
            # Direct match
            if path in fs_usage_map:
                return path

            # For subdirectories, find parent filesystem
            for mount_point in fs_mount_points:
                if path.startswith(mount_point + '/') or path == mount_point:
                    return mount_point

            return path  # Return original if not found

        for zone in self.report.zones:
            status_color = "#000000"  # Black text for all zone statuses

            # Find zone path usage and create clickable link to specific filesystem
            zone_path_usage = find_fs_usage(zone.path)
            zone_path_mount_point = find_fs_mount_point(zone.path)
            zone_path_fs_id = get_fs_id(zone_path_mount_point)

            # Calculate maximum utilization across all zone filesystems for highlighting
            max_utilization = 0
            if zone_path_usage:
                max_utilization = max(max_utilization, zone_path_usage.capacity_pct)
                used_gb = zone_path_usage.used_kb / (1024 * 1024)
                avail_gb = zone_path_usage.avail_kb / (1024 * 1024)
                pct_free = 100 - zone_path_usage.capacity_pct
                used_str = self._format_storage_gb(used_gb)
                avail_str = self._format_storage_gb(avail_gb)
                zone_path_display = f'<a href="#{zone_path_fs_id}" style="color: #667eea; text-decoration: none;">{zone.path}</a> (Used: {used_str}, Free: {avail_str}, {pct_free}% free)'
            else:
                zone_path_display = f'<a href="#{zone_path_fs_id}" style="color: #667eea; text-decoration: none;">{zone.path}</a>'

            # Check all zone filesystems for maximum utilization
            for fs in zone.filesystems:
                usage = None
                if fs.type == 'lofs':
                    usage = find_fs_usage(fs.special)
                else:
                    usage = find_fs_usage(fs.dir)
                if usage:
                    max_utilization = max(max_utilization, usage.capacity_pct)

            # Get utilization class for color coding
            utilization_class = self._get_utilization_class(max_utilization) if max_utilization > 0 else ""

            html += f"""
            <div class="sub-collapsible {utilization_class}">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>{zone.name}</strong> - <span style="color: {status_color}; font-weight: 600;">{zone.status.upper()}</span> ({zone.brand}/{zone.ip_type}){(' - ' + str(max_utilization) + '% used') if max_utilization > 0 else ''}</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <table class="data-table" style="margin-bottom: 20px;">
                        <tr><th>Attribute</th><th>Value</th></tr>
                        <tr><td>Zone ID</td><td>{zone.zone_id or 'N/A'}</td></tr>
                        <tr><td>Parent LDOM</td><td>{f'<a href="#ldom-{zone.parent_ldom}" style="color: #667eea; text-decoration: none;">{zone.parent_ldom}</a>' if zone.parent_ldom else 'N/A (Physical Server)'}</td></tr>
                        <tr><td>Status</td><td>{zone.status}</td></tr>
                        <tr><td>Zone Path</td><td>{zone_path_display}</td></tr>
                        <tr><td>Brand</td><td>{zone.brand}</td></tr>
                        <tr><td>IP Type</td><td>{zone.ip_type}</td></tr>
                        <tr><td>Autoboot</td><td>{zone.autoboot}</td></tr>
                        <tr><td>Resource Pool</td><td>{zone.pool or 'default'}</td></tr>
                    </table>

                    {('<h4 style="margin-top: 20px;">Network Configuration</h4><table class="data-table"><tr><th>Physical</th><th>IP Address</th><th>Default Router</th></tr>' + ''.join([f'<tr><td>{net.physical}</td><td>{net.address}</td><td>{net.defrouter or "N/A"}</td></tr>' for net in zone.networks]) + '</table>') if zone.networks else ''}
            """

            # Add DNS/NTP/Search domains if available
            if zone.dns_servers or zone.search_domains or zone.ntp_servers:
                html += '<h4 style="margin-top: 20px;">DNS & NTP Configuration</h4><table class="data-table">'
                if zone.dns_servers:
                    html += f'<tr><th>DNS Servers</th><td>{", ".join(zone.dns_servers)}</td></tr>'
                if zone.search_domains:
                    html += f'<tr><th>Search Domains</th><td>{", ".join(zone.search_domains)}</td></tr>'
                if zone.ntp_servers:
                    html += f'<tr><th>NTP Servers</th><td>{", ".join(zone.ntp_servers)}</td></tr>'
                html += '</table>'

            html += """
            """

            # Filesystems with usage info
            if zone.filesystems:
                html += '<h4 style="margin-top: 20px;">Filesystems</h4><table class="data-table"><tr><th>Mount Point</th><th>Source</th><th>Type</th><th>Used</th><th>Free</th><th>% Free</th></tr>'
                for fs in zone.filesystems:
                    # For lofs mounts, try to find usage of source filesystem
                    usage = None
                    target_mount_point = None

                    if fs.type == 'lofs':
                        # The 'special' field is the source path, find its usage
                        usage = find_fs_usage(fs.special)
                        target_mount_point = find_fs_mount_point(fs.special)
                    else:
                        # Try direct lookup first
                        usage = find_fs_usage(fs.dir)
                        target_mount_point = find_fs_mount_point(fs.dir)

                    # Create clickable link for mount point pointing to the actual filesystem
                    fs_link_id = get_fs_id(target_mount_point) if target_mount_point else get_fs_id(fs.dir)
                    mount_point_link = f'<a href="#{fs_link_id}" style="color: #667eea; text-decoration: none;">{fs.dir}</a>'

                    if usage:
                        used_gb = usage.used_kb / (1024 * 1024)
                        avail_gb = usage.avail_kb / (1024 * 1024)
                        pct_free = 100 - usage.capacity_pct
                        used_str = self._format_storage_gb(used_gb)
                        avail_str = self._format_storage_gb(avail_gb)
                        html += f'<tr><td>{mount_point_link}</td><td>{fs.special}</td><td>{fs.type}</td><td>{used_str}</td><td>{avail_str}</td><td>{pct_free}%</td></tr>'
                    else:
                        html += f'<tr><td>{mount_point_link}</td><td>{fs.special}</td><td>{fs.type}</td><td>-</td><td>-</td><td>-</td></tr>'
                html += '</table>'

            html += """
                </div>
            </div>
            """

        html += """
            </div>
        </div>
        """
        return html

    def generate_veritas(self) -> str:
        """Generate Veritas parent module with VxVM sub-module"""
        # Check if we have any Veritas data
        has_vxvm = self.report.storage_topology and self.report.storage_topology.vxvm_disk_groups

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Veritas</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        if not has_vxvm:
            html += """
                <p style="margin-bottom: 20px; line-height: 1.6; color: var(--text-secondary);">
                    No Veritas Volume Manager (VxVM) configuration found on this system.
                    This product may not be installed or configured.
                </p>
            """
        else:
            html += """
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Comprehensive view of Veritas Volume Manager (VxVM) configuration,
                    including disk groups, volumes, plexes, and subdisks with their hierarchical relationships.
                </p>
            """
            # Add VxVM sub-module
            html += self.generate_vxvm()

        html += """
            </div>
        </div>
        """
        return html

    def generate_vxvm(self) -> str:
        """Generate VxVM sub-module with detailed hierarchical view"""
        if not self.report.storage_topology or not self.report.storage_topology.vxvm_disk_groups:
            return """
            <div class="collapsible-section" style="margin-left: 20px;">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h4>Veritas Volume Manager (VxVM)</h4>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No VxVM configuration found.</p>
                </div>
            </div>
            """

        disk_groups = self.report.storage_topology.vxvm_disk_groups

        html = """
        <div class="collapsible-section" style="margin-left: 20px;">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h4>Veritas Volume Manager (VxVM)</h4>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    VxVM provides volume management capabilities including mirroring, striping, and disk concatenation.
                    The hierarchy shows disk groups containing volumes, which are composed of plexes (mirrors/copies),
                    which in turn are composed of subdisks (disk slices). Each component's state indicates its operational status.
                </p>
        """

        for dg in sorted(disk_groups, key=lambda x: x.name):
            # Determine disk group health
            dg_health = "good"
            for vol in dg.volumes:
                if vol.kstate != "ENABLED" or vol.state != "ACTIVE":
                    dg_health = "warning"
                for plex in vol.plexes:
                    if plex.kstate != "ENABLED" or plex.state not in ["ACTIVE", "CLEAN"]:
                        dg_health = "critical"
                    for sd in plex.subdisks:
                        if sd.state != "ENA":
                            dg_health = "critical"

            health_class = ""
            if dg_health == "critical":
                health_class = "fs-utilization-critical"
            elif dg_health == "warning":
                health_class = "fs-utilization-warning"

            html += f"""
            <div class="sub-collapsible {health_class}">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>Disk Group: {dg.name}</strong> - {len(dg.volumes)} volume(s), {len(dg.disks)} disk(s)</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <table class="data-table" style="margin-bottom: 15px;">
                        <tr><th>Attribute</th><th>Value</th></tr>
                        <tr><td>Disk Group Name</td><td>{dg.name}</td></tr>
                        <tr><td>Group ID</td><td>{dg.group_id or 'N/A'}</td></tr>
                        <tr><td>Total Volumes</td><td>{len(dg.volumes)}</td></tr>
                        <tr><td>Total Disks</td><td>{len(dg.disks)}</td></tr>
                    </table>
            """

            # Disk Media section
            if dg.disks:
                html += """
                <h5 style="margin-top: 20px; margin-bottom: 10px; color: var(--primary-color);">Disk Media</h5>
                <table class="storage-table">
                    <tr>
                        <th>DM Name</th>
                        <th>DA Name (Device)</th>
                        <th>Status</th>
                    </tr>
                """
                for disk in sorted(dg.disks, key=lambda x: x.dm_name):
                    status_color = "#28a745" if disk.status not in ["NODEVICE", "FAILED"] else "#dc3545"
                    html += f"""
                    <tr>
                        <td>{disk.dm_name}</td>
                        <td>{disk.da_name or 'N/A'}</td>
                        <td style="color: {status_color}; font-weight: 600;">{disk.status or 'N/A'}</td>
                    </tr>
                    """
                html += "</table>"

            # Volumes section
            if dg.volumes:
                html += """
                <h5 style="margin-top: 20px; margin-bottom: 10px; color: var(--primary-color);">Volumes</h5>
                """

                for vol in sorted(dg.volumes, key=lambda x: x.name):
                    vol_health = "good"
                    if vol.kstate != "ENABLED" or vol.state != "ACTIVE":
                        vol_health = "warning"
                    for plex in vol.plexes:
                        if plex.kstate != "ENABLED":
                            vol_health = "critical"
                        for sd in plex.subdisks:
                            if sd.state != "ENA":
                                vol_health = "critical"

                    vol_health_class = ""
                    if vol_health == "critical":
                        vol_health_class = "fs-utilization-critical"
                    elif vol_health == "warning":
                        vol_health_class = "fs-utilization-warning"

                    # Volume size in GB
                    vol_size_gb = vol.length / (1024 * 1024 * 2) if vol.length > 0 else 0  # 512-byte blocks to GB
                    vol_size_str = self._format_storage_gb(vol_size_gb)

                    html += f"""
                    <div class="sub-collapsible {vol_health_class}" style="margin-left: 20px; margin-bottom: 10px;">
                        <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                            <span><strong>Volume: {vol.name}</strong> - {vol_size_str} - {vol.kstate}/{vol.state}</span>
                            <span class="collapsible-toggle">+</span>
                        </div>
                        <div class="sub-collapsible-content">
                            <table class="data-table" style="margin-bottom: 15px;">
                                <tr><th>Attribute</th><th>Value</th></tr>
                                <tr><td>Volume Name</td><td>{vol.name}</td></tr>
                                <tr><td>Kernel State</td><td>{vol.kstate}</td></tr>
                                <tr><td>State</td><td>{vol.state}</td></tr>
                                <tr><td>Length (blocks)</td><td>{vol.length:,}</td></tr>
                                <tr><td>Size</td><td>{vol_size_str}</td></tr>
                                <tr><td>Read Policy</td><td>{vol.readpol or 'N/A'}</td></tr>
                                <tr><td>Use Type</td><td>{vol.utype or 'N/A'}</td></tr>
                                <tr><td>Plexes</td><td>{len(vol.plexes)}</td></tr>
                            </table>

                            <div style="margin-top: 20px; padding: 15px; background: var(--card-bg); border-left: 3px solid var(--primary-color); border-radius: 4px;">
                                <h6 style="margin: 0 0 15px 0; color: var(--primary-color);">{vol.name} → Plex → Subdisk Hierarchy</h6>
                    """

                    # Plexes
                    for plex in sorted(vol.plexes, key=lambda x: x.name):
                        plex_size_gb = plex.length / (1024 * 1024 * 2) if plex.length > 0 else 0
                        plex_size_str = self._format_storage_gb(plex_size_gb)
                        plex_state_color = "#28a745" if plex.kstate == "ENABLED" and plex.state == "ACTIVE" else "#ffc107" if plex.kstate == "ENABLED" else "#dc3545"

                        html += f"""
                        <div style="margin-left: 20px; margin-bottom: 15px; padding: 10px; background: var(--bg-color); border-radius: 4px;">
                            <div style="font-weight: 600; margin-bottom: 8px;">
                                <span style="color: var(--primary-color);">└─</span> Plex: {plex.name}
                                <span style="color: {plex_state_color}; font-size: 0.9em;">({plex.kstate}/{plex.state})</span>
                                <span style="color: var(--text-secondary); font-size: 0.9em;"> - {plex_size_str}, {plex.layout}, {plex.mode}</span>
                            </div>
                        """

                        # Subdisks
                        if plex.subdisks:
                            for sd in sorted(plex.subdisks, key=lambda x: x.name):
                                sd_size_gb = sd.length / (1024 * 1024 * 2) if sd.length > 0 else 0
                                sd_size_str = self._format_storage_gb(sd_size_gb)
                                sd_state_color = "#28a745" if sd.state == "ENA" else "#dc3545"

                                html += f"""
                                <div style="margin-left: 40px; margin-bottom: 5px; padding: 8px; background: var(--card-bg); border-left: 2px solid var(--border-color); font-size: 0.95em;">
                                    <span style="color: var(--primary-color);">└─</span> Subdisk: {sd.name}
                                    <span style="color: {sd_state_color}; font-weight: 600;">({sd.state})</span><br>
                                    <span style="margin-left: 20px; color: var(--text-secondary);">
                                        Disk: {sd.disk} ({sd.device or 'N/A'}), Offset: {sd.disk_offset:,}, Length: {sd_size_str}
                                    </span>
                                </div>
                                """

                        html += "</div>"  # Close plex div

                    html += """
                            </div>
                        </div>
                    </div>
                    """  # Close volume

            html += """
                </div>
            </div>
            """  # Close disk group

        html += """
            </div>
        </div>
        """
        return html

    def generate_performance_metrics(self) -> str:
        """Generate Performance Metrics module with comprehensive data"""
        perf = self.report.performance_metrics

        if not perf:
            return """
            <div class="collapsible-section">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h3>Performance Metrics</h3>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No performance metrics available.</p>
                </div>
            </div>
            """

        return f"""
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Performance Metrics</h3>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <table class="data-table">
                    <tr>
                        <th colspan="2" style="background: #667eea; color: white;">Load Average</th>
                    </tr>
                    <tr>
                        <td>1 minute</td>
                        <td>{perf.load_avg_1min:.2f}</td>
                    </tr>
                    <tr>
                        <td>5 minutes</td>
                        <td>{perf.load_avg_5min:.2f}</td>
                    </tr>
                    <tr>
                        <td>15 minutes</td>
                        <td>{perf.load_avg_15min:.2f}</td>
                    </tr>
                    <tr>
                        <th colspan="2" style="background: #667eea; color: white;">CPU Utilization</th>
                    </tr>
                    <tr>
                        <td>User CPU %</td>
                        <td>{perf.cpu_user:.1f}%</td>
                    </tr>
                    <tr>
                        <td>System CPU %</td>
                        <td>{perf.cpu_system:.1f}%</td>
                    </tr>
                    <tr>
                        <td>Idle CPU %</td>
                        <td>{perf.cpu_idle:.1f}%</td>
                    </tr>
                    <tr>
                        <th colspan="2" style="background: #667eea; color: white;">Memory</th>
                    </tr>
                    <tr>
                        <td>Free Memory</td>
                        <td>{perf.memory_free_gb:.2f} GB</td>
                    </tr>
                    <tr>
                        <td>Free Swap</td>
                        <td>{perf.swap_free_gb:.2f} GB</td>
                    </tr>
                </table>

                <div class="sub-collapsible" style="margin-top: 20px;">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>VMStat Summary</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <pre style="background: #f5f5f5; color: #1a1a1a; padding: 10px; border-radius: 4px; overflow-x: auto;">{perf.vmstat_summary}</pre>
                    </div>
                </div>

                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>IOStat Summary</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <pre style="background: #f5f5f5; color: #1a1a1a; padding: 10px; border-radius: 4px; overflow-x: auto;">{perf.iostat_summary[:500] if perf.iostat_summary else 'N/A'}</pre>
                    </div>
                </div>
            </div>
        </div>
        """

    def generate_security_analysis(self) -> str:
        """Generate Security Analysis module with real event data"""
        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Security Analysis</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        if not self.report.security_events:
            html += """
            <p style="color: #28a745; font-weight: 600;">✓ No security events detected in system logs.</p>
            <p>No failed login attempts, security violations, or audit anomalies were found during the analysis period.</p>
            """
        else:
            # Group by event type
            failed_logins = [e for e in self.report.security_events if e.event_type == 'failed_login']
            security_violations = [e for e in self.report.security_events if e.event_type == 'security_violation']
            audit_events = [e for e in self.report.security_events if e.event_type == 'audit_event']

            html += f"""
            <table class="data-table" style="margin-bottom: 20px;">
                <tr>
                    <th>Event Type</th>
                    <th>Count</th>
                    <th>Severity</th>
                </tr>
                <tr>
                    <td>Failed Login Attempts</td>
                    <td>{len(failed_logins)}</td>
                    <td style="color: #ff8c00;">{"WARNING" if len(failed_logins) > 0 else "OK"}</td>
                </tr>
                <tr>
                    <td>Security Violations</td>
                    <td>{len(security_violations)}</td>
                    <td style="color: #dc143c;">{"CRITICAL" if len(security_violations) > 0 else "OK"}</td>
                </tr>
                <tr>
                    <td>Audit Events</td>
                    <td>{len(audit_events)}</td>
                    <td>INFO</td>
                </tr>
            </table>
            """

            if failed_logins:
                html += """
                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>Failed Login Attempts</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                """
                for event in failed_logins:
                    html += f'<div class="error-log">[{event.timestamp}] {event.message}</div>'
                html += """
                    </div>
                </div>
                """

            if security_violations:
                html += """
                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>Security Violations</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                """
                for event in security_violations:
                    html += f'<div class="error-log">{event.message}</div>'
                html += """
                    </div>
                </div>
                """

            if audit_events:
                html += """
                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>Audit Log Events</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                """
                for event in audit_events:
                    html += f'<div class="error-log">{event.message}</div>'
                html += """
                    </div>
                </div>
                """

        html += """
            </div>
        </div>
        """
        return html

    def generate_log_analysis(self) -> str:
        """Generate Log Analysis module with full error reporting, context, and explanations"""
        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Log Analysis</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        # Use the existing disk events from the report
        if self.report.disk_analyses:
            html += "<h4>Disk-Related Errors</h4>"
            html += "<p style='margin-bottom: 20px; line-height: 1.6;'>The following log entries were flagged as notable. Each entry shows context lines before and after the flagged event (highlighted in yellow) along with an explanation of why it was flagged.</p>"

            for disk_analysis in self.report.disk_analyses:
                if disk_analysis.events:
                    severity_badge = ""
                    if disk_analysis.severity == "critical":
                        severity_badge = '<span class="issue-badge critical">CRITICAL</span>'
                    elif disk_analysis.severity == "warning":
                        severity_badge = '<span class="issue-badge warning">WARNING</span>'
                    else:
                        severity_badge = '<span class="issue-badge info">INFO</span>'

                    html += f"""
                    <div class="sub-collapsible">
                        <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                            <span><strong>{disk_analysis.device_name}</strong> - {len(disk_analysis.events)} events {severity_badge}</span>
                            <span class="collapsible-toggle">+</span>
                        </div>
                        <div class="sub-collapsible-content">
                    """

                    for event in disk_analysis.events:
                        # Build the log entry with context
                        html += f"""
                        <div class="log-entry">
                            <div class="log-timestamp">[{event.timestamp}] {event.event_type.upper()}</div>
                        """

                        # Add explanation if available
                        if event.explanation:
                            html += f"""
                            <div class="log-explanation">
                                <strong>Why This Was Flagged:</strong>
                                {event.explanation}
                            </div>
                            """

                        # Display log content with context
                        html += '<div class="log-content">'

                        # Context lines before
                        if event.context_before:
                            for context_line in event.context_before:
                                escaped_line = context_line.replace('<', '&lt;').replace('>', '&gt;')
                                html += f'<div class="log-context">{escaped_line}</div>'

                        # The flagged line (highlighted)
                        escaped_message = event.message.replace('<', '&lt;').replace('>', '&gt;')
                        html += f'<div class="log-flagged">{escaped_message}</div>'

                        # Context lines after
                        if event.context_after:
                            for context_line in event.context_after:
                                escaped_line = context_line.replace('<', '&lt;').replace('>', '&gt;')
                                html += f'<div class="log-context">{escaped_line}</div>'

                        html += '</div></div>'  # Close log-content and log-entry

                    html += """
                        </div>
                    </div>
                    """
        else:
            html += "<p>No disk-related errors found in system logs.</p>"

        html += """
            </div>
        </div>
        """
        return html

    def generate_software_configuration(self) -> str:
        """Generate Software Configuration module with collapsed package details"""
        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Software Configuration</h3>
                <span class="collapsible-toggle">−</span>
            </div>
            <div class="collapsible-content active">
        """

        if not self.report.packages:
            html += "<p>No package information available.</p>"
        else:
            html += f"""
            <p style="margin-bottom: 15px;"><strong>Total Packages Installed:</strong> {len(self.report.packages)}</p>
            """

            # Display each package in a collapsed section
            for pkg in self.report.packages:
                html += f"""
                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{pkg.pkginst}</strong> - {pkg.name}</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="data-table">
                            <tr>
                                <th>Attribute</th>
                                <th>Value</th>
                            </tr>
                            <tr>
                                <td>Package ID</td>
                                <td>{pkg.pkginst}</td>
                            </tr>
                            <tr>
                                <td>Name</td>
                                <td>{pkg.name}</td>
                            </tr>
                            <tr>
                                <td>Category</td>
                                <td>{pkg.category or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Architecture</td>
                                <td>{pkg.arch or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Version</td>
                                <td>{pkg.version or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Vendor</td>
                                <td>{pkg.vendor or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Install Date</td>
                                <td>{pkg.install_date or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Status</td>
                                <td>{pkg.status or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Description</td>
                                <td>{pkg.description or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Files Installed</td>
                                <td>{pkg.files_count or 'N/A'}</td>
                            </tr>
                            <tr>
                                <td>Blocks Used</td>
                                <td>{pkg.blocks_used or 'N/A'}</td>
                            </tr>
                        </table>
                    </div>
                </div>
                """

        html += """
            </div>
        </div>
        """
        return html

    def generate_footer(self) -> str:
        """Generate HTML footer"""
        return f"""
        <footer>
            <p>Oracle Solaris Explorer Health Check Report</p>
            <p>Bundle Path: {self.report.bundle_path}</p>
            <p>Generated by Oracle Explorer Analyzer on {self.report.analysis_date.strftime('%Y-%m-%d %H:%M:%S')}</p>
        </footer>
        """

    def generate_system_info_bar(self) -> str:
        """Generate top system information bar"""
        si = self.report.system_info

        return f"""
        <div class="system-info-bar">
            <div class="system-info">
                <div class="info-item">
                    <span class="info-label">Hostname</span>
                    <span class="info-value">{si.hostname or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">OS Version</span>
                    <span class="info-value">{si.os_version or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Platform</span>
                    <span class="info-value">{si.platform or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Architecture</span>
                    <span class="info-value">{si.architecture or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Kernel Arch</span>
                    <span class="info-value">{si.kernel_arch or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Hardware Model</span>
                    <span class="info-value">{si.hardware_model or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Serial Number</span>
                    <span class="info-value">{si.serial_number or 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">CPUs</span>
                    <span class="info-value">{si.num_cpus if si.num_cpus > 0 else 'Unknown'}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Collection Date</span>
                    <span class="info-value">{self._format_date_to_mmddyyyy(si.collection_date)}</span>
                </div>
                <div class="info-item">
                    <span class="info-label">Explorer Version</span>
                    <span class="info-value">{si.explorer_version or 'Unknown'}</span>
                </div>
                <div class="info-item" style="flex-grow: 1; min-width: 400px;">
                    <span class="info-label">Search Report</span>
                    <div style="display: flex; gap: 5px;">
                        <input type="text" id="search-input" placeholder="Search entire report..." style="flex: 1; min-width: 320px; padding: 6px 10px; border: 1px solid var(--border-color); border-radius: 4px; background: var(--bg-tertiary); color: var(--text-primary); font-size: 13px;" />
                        <button onclick="performSearch()" style="padding: 6px 16px; background: var(--accent-color); color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 13px; font-weight: 600;">Search</button>
                    </div>
                </div>
            </div>
            <div class="control-buttons">
                <button class="theme-toggle" onclick="toggleTheme()">Toggle Theme</button>
            </div>
        </div>
        """

    def generate(self) -> str:
        """Generate complete HTML report"""
        # Define modules for navigation
        modules = [
            {"id": "executive-summary", "name": "Executive Summary", "method": self.generate_executive_summary},
            {"id": "recommendations", "name": "Recommendations", "method": self.generate_recommendations},
            {"id": "system-info", "name": "System Information", "method": self.generate_system_information},
            {"id": "storage-mapping", "name": "Storage Mapping", "method": self.generate_storage_mapping},
            {"id": "filesystem-status", "name": "Filesystem Status", "method": self.generate_filesystem_status},
            {"id": "network-config", "name": "Network Configuration", "method": self.generate_network_configuration},
            {"id": "ldoms", "name": "LDOMs", "method": self.generate_ldoms},
            {"id": "zones", "name": "Zones", "method": self.generate_zones},
            {"id": "veritas", "name": "Veritas (VxVM)", "method": self.generate_veritas},
            {"id": "performance", "name": "Performance Metrics", "method": self.generate_performance_metrics},
            {"id": "security", "name": "Security Analysis", "method": self.generate_security_analysis},
            {"id": "log-analysis", "name": "Log Analysis", "method": self.generate_log_analysis},
            {"id": "software", "name": "Software Configuration", "method": self.generate_software_configuration},
        ]

        # Generate navigation buttons
        nav_buttons = []
        for module in modules:
            nav_buttons.append(f'''
            <button class="nav-button" data-module="{module['id']}" title="{module['name']}">
                {module['name']}
            </button>''')
        nav_buttons_html = "\n".join(nav_buttons)

        # Generate module content sections
        module_content_sections = []
        for module in modules:
            content = module['method']()
            module_content_sections.append(f'''
            <div class="module-content" id="module-{module['id']}" style="display:none;">
                {content}
            </div>''')
        module_content_html = "\n".join(module_content_sections)

        html = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Oracle Solaris Health Check - {self.report.system_info.hostname}</title>
    {self.generate_css()}
    <script>
        function toggleCollapsible(header) {{
            const content = header.nextElementSibling;
            const toggle = header.querySelector('.collapsible-toggle');

            if (content.classList.contains('active')) {{
                content.classList.remove('active');
                toggle.textContent = '+';
            }} else {{
                content.classList.add('active');
                toggle.textContent = '−';
            }}
        }}

        function toggleSubCollapsible(header) {{
            const content = header.nextElementSibling;
            const toggle = header.querySelector('.collapsible-toggle');

            if (content.classList.contains('active')) {{
                content.classList.remove('active');
                toggle.textContent = '+';
            }} else {{
                content.classList.add('active');
                toggle.textContent = '−';
            }}
        }}

        function toggleTheme() {{
            const body = document.body;
            const button = document.querySelector('.theme-toggle');

            body.classList.toggle('light-mode');

            // Update button text
            if (body.classList.contains('light-mode')) {{
                button.textContent = 'Light Theme';
                localStorage.setItem('theme', 'light');
            }} else {{
                button.textContent = 'Dark Theme';
                localStorage.setItem('theme', 'dark');
            }}
        }}

        function performSearch() {{
            const searchInput = document.getElementById('search-input');
            const searchTerm = searchInput.value.trim().toLowerCase();

            // Clear previous search highlights
            document.querySelectorAll('.search-highlight').forEach(el => {{
                const parent = el.parentNode;
                parent.replaceChild(document.createTextNode(el.textContent), el);
                parent.normalize();
            }});

            document.querySelectorAll('.nav-button').forEach(btn => {{
                btn.classList.remove('search-match');
            }});

            if (!searchTerm) {{
                alert('Please enter a search term');
                return;
            }}

            // Search in all module content
            let foundModules = new Set();
            let totalMatches = 0;

            document.querySelectorAll('.module-content').forEach(moduleDiv => {{
                const moduleId = moduleDiv.id.replace('module-', '');
                const textContent = moduleDiv.innerText.toLowerCase();

                if (textContent.includes(searchTerm)) {{
                    foundModules.add(moduleId);

                    // Highlight matches in this module
                    const walker = document.createTreeWalker(
                        moduleDiv,
                        NodeFilter.SHOW_TEXT,
                        null,
                        false
                    );

                    const nodesToHighlight = [];
                    let node;

                    while (node = walker.nextNode()) {{
                        if (node.parentNode.tagName !== 'SCRIPT' &&
                            node.parentNode.tagName !== 'STYLE' &&
                            !node.parentNode.classList.contains('search-highlight')) {{
                            const text = node.textContent;
                            const lowerText = text.toLowerCase();
                            if (lowerText.includes(searchTerm)) {{
                                nodesToHighlight.push(node);
                            }}
                        }}
                    }}

                    // Highlight the nodes
                    nodesToHighlight.forEach(textNode => {{
                        const text = textNode.textContent;
                        const lowerText = text.toLowerCase();
                        let index = lowerText.indexOf(searchTerm);

                        if (index !== -1) {{
                            const span = document.createElement('span');
                            const beforeText = text.substring(0, index);
                            const matchText = text.substring(index, index + searchTerm.length);
                            const afterText = text.substring(index + searchTerm.length);

                            const parent = textNode.parentNode;
                            const fragment = document.createDocumentFragment();

                            if (beforeText) {{
                                fragment.appendChild(document.createTextNode(beforeText));
                            }}

                            const highlight = document.createElement('span');
                            highlight.className = 'search-highlight';
                            highlight.textContent = matchText;
                            fragment.appendChild(highlight);

                            if (afterText) {{
                                fragment.appendChild(document.createTextNode(afterText));
                            }}

                            parent.replaceChild(fragment, textNode);
                            totalMatches++;
                        }}
                    }});
                }}
            }});

            if (foundModules.size === 0) {{
                alert('No matches found for "' + searchTerm + '"');
                return;
            }}

            // Highlight nav buttons for modules with matches
            foundModules.forEach(moduleId => {{
                const navButton = document.querySelector(`.nav-button[data-module="${{moduleId}}"]`);
                if (navButton) {{
                    navButton.classList.add('search-match');
                }}
            }});

            // Auto-click the first matching module
            const firstModuleId = Array.from(foundModules)[0];
            const firstButton = document.querySelector(`.nav-button[data-module="${{firstModuleId}}"]`);
            if (firstButton) {{
                firstButton.click();

                // Scroll to first highlighted item after a delay
                setTimeout(() => {{
                    const firstHighlight = document.querySelector('.search-highlight');
                    if (firstHighlight) {{
                        firstHighlight.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                    }}
                }}, 300);
            }}

            alert(`Found ${{totalMatches}} match(es) in ${{foundModules.size}} section(s). Highlighted sections are marked in yellow.`);
        }}

        // Allow Enter key to trigger search
        document.addEventListener('DOMContentLoaded', function() {{
            const searchInput = document.getElementById('search-input');
            if (searchInput) {{
                searchInput.addEventListener('keypress', function(e) {{
                    if (e.key === 'Enter') {{
                        performSearch();
                    }}
                }});
            }}
        }});

        // Initialize theme from localStorage or default to dark mode
        document.addEventListener('DOMContentLoaded', function() {{
            const savedTheme = localStorage.getItem('theme');
            const body = document.body;
            const button = document.querySelector('.theme-toggle');

            // Default to dark mode (do nothing since dark is default)
            // Only switch to light if explicitly saved
            if (savedTheme === 'light') {{
                body.classList.add('light-mode');
                button.textContent = 'Light Theme';
            }} else {{
                button.textContent = 'Dark Theme';
            }}

            // Setup navigation button click handlers
            document.querySelectorAll('.nav-button').forEach(button => {{
                button.addEventListener('click', function() {{
                    // Remove active class from all buttons
                    document.querySelectorAll('.nav-button').forEach(btn => {{
                        btn.classList.remove('active');
                    }});
                    // Add active class to clicked button
                    this.classList.add('active');

                    const moduleName = this.getAttribute('data-module');

                    // Hide all content sections
                    document.getElementById('default-message').style.display = 'none';
                    document.querySelectorAll('.module-content').forEach(div => {{
                        div.style.display = 'none';
                    }});

                    // Show selected module content
                    const moduleContent = document.getElementById('module-' + moduleName);
                    if (moduleContent) {{
                        moduleContent.style.display = 'block';

                        // Scroll content pane to top when switching modules
                        const contentPane = document.querySelector('.content-pane');
                        if (contentPane) {{
                            contentPane.scrollTop = 0;
                        }}

                        // Auto-expand sections based on module type
                        const fullyExpandModules = ['executive-summary', 'recommendations', 'system-info', 'performance'];
                        const primaryExpandModules = ['storage-mapping', 'filesystem-status', 'network-config', 'zones', 'veritas', 'security', 'log-analysis', 'software'];

                        if (fullyExpandModules.includes(moduleName)) {{
                            // Fully expand all collapsible sections
                            moduleContent.querySelectorAll('.collapsible-section').forEach(section => {{
                                const header = section.querySelector('.collapsible-header');
                                const content = section.querySelector('.collapsible-content');
                                const toggle = header.querySelector('.collapsible-toggle');
                                if (content && !content.classList.contains('active')) {{
                                    content.classList.add('active');
                                    toggle.textContent = '−';
                                }}
                                // Also expand all sub-collapsibles
                                section.querySelectorAll('.sub-collapsible').forEach(sub => {{
                                    const subHeader = sub.querySelector('.sub-collapsible-header');
                                    const subContent = sub.querySelector('.sub-collapsible-content');
                                    const subToggle = subHeader.querySelector('.collapsible-toggle');
                                    if (subContent && !subContent.classList.contains('active')) {{
                                        subContent.classList.add('active');
                                        subToggle.textContent = '−';
                                    }}
                                }});
                            }});
                        }} else if (primaryExpandModules.includes(moduleName)) {{
                            // Expand only primary level sections, keep sub-sections collapsed
                            moduleContent.querySelectorAll('.collapsible-section').forEach(section => {{
                                const header = section.querySelector('.collapsible-header');
                                const content = section.querySelector('.collapsible-content');
                                const toggle = header.querySelector('.collapsible-toggle');
                                if (content && !content.classList.contains('active')) {{
                                    content.classList.add('active');
                                    toggle.textContent = '−';
                                }}
                                // Keep sub-collapsibles collapsed
                                section.querySelectorAll('.sub-collapsible').forEach(sub => {{
                                    const subContent = sub.querySelector('.sub-collapsible-content');
                                    const subToggle = sub.querySelector('.sub-collapsible-header .collapsible-toggle');
                                    if (subContent && subContent.classList.contains('active')) {{
                                        subContent.classList.remove('active');
                                        subToggle.textContent = '+';
                                    }}
                                }});
                            }});
                        }}
                    }}
                }});
            }});

            // Auto-click Executive Summary on load
            const execSummaryBtn = document.querySelector('.nav-button[data-module="executive-summary"]');
            if (execSummaryBtn) {{
                execSummaryBtn.click();
            }}
        }});
    </script>
</head>
<body>
    <div id="main-report">
        {self.generate_system_info_bar()}

        <div class="content-wrapper">
            <div class="nav-pane">
                {nav_buttons_html}
            </div>

            <div class="content-pane">
                <div class="content-placeholder" id="default-message">
                    Select a module from the navigation pane to view its analysis.
                </div>
                {module_content_html}
            </div>
        </div>
    </div>
</body>
</html>
        """
        return html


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


def process_single_bundle(input_path: str, output_dir: Path) -> bool:
    """
    Process a single explorer bundle and generate HTML report.

    Args:
        input_path: Path to the bundle (archive or directory)
        output_dir: Directory where report should be saved

    Returns:
        True if successful, False otherwise
    """
    temp_dir = None
    bundle_path = input_path

    try:
        # Check if input is an archive and extract if needed
        if is_archive(input_path):
            temp_dir = tempfile.mkdtemp(prefix="explorer_extract_")
            _temp_dirs_to_cleanup.append(temp_dir)  # Track for cleanup
            print(f"  Created temporary directory: {temp_dir}")
            bundle_path = extract_archive(input_path, temp_dir)
            print(f"  Using extracted bundle: {bundle_path}\n")

        # Parse and analyze the bundle
        print(f"  Parsing Explorer bundle: {Path(bundle_path).name}")
        parser = ExplorerParser(bundle_path)
        analyzer = HealthAnalyzer(parser)

        print("  Running health checks...")
        report = analyzer.analyze_all()

        # Extract date from explorer bundle path
        # Expected format: explorer.xxx.hostname-YYYY.MM.DD.HH.MM
        bundle_name = Path(bundle_path).name
        date_match = re.search(r'(\d{4})\.(\d{2})\.(\d{2})', bundle_name)
        if date_match:
            year, month, day = date_match.groups()
            # Convert to MM.DD.YY format
            date_str = f"{month}.{day}.{year[2:]}"
        else:
            # Fallback to current date
            date_str = datetime.now().strftime("%m.%d.%y")

        # Generate filename: {hostname}-explorer_{date}_{iteration}.html
        hostname = report.system_info.hostname or "unknown"
        iteration = 1

        # Find next available iteration number in output directory
        while True:
            output_file = output_dir / f"{hostname}-explorer_{date_str}_{iteration}.html"
            if not output_file.exists():
                break
            iteration += 1

        # Generate HTML report
        print(f"  Generating HTML report...")
        generator = HTMLReportGenerator(report)
        html_content = generator.generate()

        # Write to file
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)

        print(f"\n  ✓ Report generated successfully!")
        print(f"  Output: {output_file}")
        print(f"  Summary: {report.system_info.hostname} - {len(report.issues)} issue(s) "
              f"(Critical: {sum(1 for i in report.issues if i.severity == 'critical')}, "
              f"Warnings: {sum(1 for i in report.issues if i.severity == 'warning')}, "
              f"Info: {sum(1 for i in report.issues if i.severity == 'info')})\n")

        return True

    except Exception as e:
        print(f"\n  ✗ Error processing bundle: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Clean up temporary directory if it was created
        if temp_dir and os.path.exists(temp_dir):
            print(f"  Cleaning up temporary directory: {temp_dir}")
            try:
                shutil.rmtree(temp_dir)
                if temp_dir in _temp_dirs_to_cleanup:
                    _temp_dirs_to_cleanup.remove(temp_dir)
            except Exception as e:
                print(f"  Warning: Failed to cleanup {temp_dir}: {e}")


def find_explorer_bundles(search_dir: Path) -> list:
    """Find all explorer bundles (archives and directories) in a directory."""
    bundles = []

    if not search_dir.exists():
        return bundles

    # Find archives
    for pattern in ['*.tar.gz', '*.tgz', '*.tar.bz2', '*.tbz2', '*.tar.xz', '*.tar', '*.zip']:
        bundles.extend(search_dir.glob(pattern))

    # Find explorer directories
    for item in search_dir.iterdir():
        if item.is_dir() and item.name.startswith('explorer.'):
            bundles.append(item)

    return sorted(bundles)


def main():
    """Main entry point"""
    # Create output directory if it doesn't exist
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    # Determine what to process
    if len(sys.argv) < 2:
        # No arguments - process all bundles in input_data directory
        input_data_dir = Path("input_data")

        if not input_data_dir.exists():
            print("Error: No input provided and input_data directory not found.")
            print("\nUsage:")
            print("  1. Process specific bundle:")
            print("     html_report_generator.py <path_to_explorer_bundle_or_archive>")
            print("\n  2. Process all bundles in input_data directory:")
            print("     html_report_generator.py")
            print("\nSupported formats:")
            print("  - Uncompressed directory")
            print("  - .tar.gz, .tgz, .tar.bz2, .tbz2, .tar.xz, .tar, .zip")
            sys.exit(1)

        bundles = find_explorer_bundles(input_data_dir)

        if not bundles:
            print(f"No explorer bundles found in {input_data_dir}")
            sys.exit(1)

        print("="*70)
        print(f"Found {len(bundles)} explorer bundle(s) in input_data directory")
        print("="*70)

        success_count = 0
        fail_count = 0

        for i, bundle in enumerate(bundles, 1):
            print(f"\n[{i}/{len(bundles)}] Processing: {bundle.name}")
            print("-" * 70)

            if process_single_bundle(str(bundle), output_dir):
                success_count += 1
            else:
                fail_count += 1

        print("="*70)
        print(f"BATCH PROCESSING COMPLETE")
        print("="*70)
        print(f"  Successful: {success_count}")
        print(f"  Failed: {fail_count}")
        print(f"  Reports saved to: {output_dir.absolute()}")
        print("="*70)

    else:
        # Single bundle provided as argument
        input_path = sys.argv[1]

        print("="*70)
        print("Processing single explorer bundle")
        print("="*70)

        if process_single_bundle(input_path, output_dir):
            print("="*70)
            print("SUCCESS")
            print("="*70)
        else:
            print("="*70)
            print("FAILED")
            print("="*70)
            sys.exit(1)


if __name__ == "__main__":
    main()
