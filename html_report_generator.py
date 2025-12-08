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
from pathlib import Path
from datetime import datetime
from explorer_analyzer import ExplorerParser, HealthAnalyzer, HealthReport, HealthIssue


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
            :root {
                /* Light mode colors (for reference when switched) */
                --bg-primary: #f5f5f5;
                --bg-secondary: white;
                --bg-tertiary: #f8f9fa;
                --text-primary: #333;
                --text-secondary: #666;
                --border-color: #ddd;
                --shadow: rgba(0,0,0,0.1);
                --table-border: #e0e0e0;
            }

            /* Dark mode colors (default) */
            body {
                --bg-primary: #1a1a1a;
                --bg-secondary: #2d2d2d;
                --bg-tertiary: #383838;
                --text-primary: #e0e0e0;
                --text-secondary: #b0b0b0;
                --border-color: #444;
                --shadow: rgba(0,0,0,0.4);
                --table-border: #404040;
            }

            /* Light mode override */
            body.light-mode {
                --bg-primary: #f5f5f5;
                --bg-secondary: white;
                --bg-tertiary: #f8f9fa;
                --text-primary: #333;
                --text-secondary: #666;
                --border-color: #ddd;
                --shadow: rgba(0,0,0,0.1);
                --table-border: #e0e0e0;
            }

            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }

            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                line-height: 1.6;
                color: var(--text-primary);
                background-color: var(--bg-primary);
                padding: 20px;
                transition: background-color 0.3s ease, color 0.3s ease;
            }

            .container {
                max-width: 1200px;
                margin: 0 auto;
                background-color: var(--bg-secondary);
                box-shadow: 0 0 20px var(--shadow);
                border-radius: 8px;
                overflow: hidden;
            }

            header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 30px;
                text-align: center;
                position: relative;
            }

            .theme-toggle {
                position: absolute;
                top: 30px;
                right: 30px;
                background: rgba(255,255,255,0.2);
                border: 2px solid rgba(255,255,255,0.3);
                color: white;
                padding: 8px 16px;
                border-radius: 20px;
                cursor: pointer;
                font-size: 0.9em;
                transition: all 0.3s ease;
                display: flex;
                align-items: center;
                gap: 8px;
            }

            .theme-toggle:hover {
                background: rgba(255,255,255,0.3);
                border-color: rgba(255,255,255,0.5);
            }

            .theme-toggle::before {
                content: '🌙';
                font-size: 1.2em;
            }

            body.light-mode .theme-toggle::before {
                content: '☀️';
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
                background: var(--bg-tertiary);
                padding: 20px;
                border-radius: 8px;
                border-left: 4px solid #667eea;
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
                border-left-color: #00f2fe;
                background: var(--bg-tertiary);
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
                color: var(--text-primary);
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

            /* Collapsible Section Styles */
            .collapsible-section {
                margin-bottom: 20px;
                border: 1px solid var(--border-color);
                border-radius: 8px;
                overflow: hidden;
                background: var(--bg-secondary);
            }

            .collapsible-header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 15px 20px;
                cursor: pointer;
                user-select: none;
                display: flex;
                justify-content: space-between;
                align-items: center;
                transition: background 0.3s;
            }

            .collapsible-header:hover {
                background: linear-gradient(135deg, #7688f0 0%, #8656b0 100%);
            }

            .collapsible-header h3 {
                font-size: 1.3em;
                margin: 0;
            }

            .collapsible-toggle {
                font-size: 1.5em;
                transition: transform 0.3s;
            }

            .collapsible-content {
                padding: 20px;
                display: none;
            }

            .collapsible-content.active {
                display: block;
            }

            .sub-collapsible {
                margin: 10px 0;
                border: 1px solid var(--border-color);
                border-radius: 4px;
                background: var(--bg-tertiary);
            }

            .sub-collapsible-header {
                background: var(--bg-tertiary);
                padding: 10px 15px;
                cursor: pointer;
                user-select: none;
                display: flex;
                justify-content: space-between;
                align-items: center;
                border-radius: 4px;
                color: var(--text-primary);
            }

            .sub-collapsible-header:hover {
                opacity: 0.9;
            }

            .sub-collapsible-content {
                padding: 15px;
                display: none;
            }

            .sub-collapsible-content.active {
                display: block;
            }

            .health-score {
                font-size: 3em;
                font-weight: bold;
                text-align: center;
                padding: 30px;
                background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
                color: white;
                border-radius: 8px;
                margin-bottom: 20px;
            }

            .health-score.poor {
                background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
            }

            .health-score.fair {
                background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
            }

            .recommendation-item {
                padding: 15px;
                margin: 10px 0;
                border-left: 4px solid #f5576c;
                background: #fff5f7;
                border-radius: 4px;
            }

            .recommendation-item.medium {
                border-left-color: #fee140;
                background: #fffef5;
            }

            .recommendation-item.low {
                border-left-color: #00f2fe;
                background: #f5fdff;
            }

            .data-table {
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
            }

            .data-table th {
                background: var(--bg-tertiary);
                padding: 10px;
                text-align: left;
                border-bottom: 2px solid #667eea;
                color: var(--text-primary);
            }

            .data-table td {
                padding: 8px 10px;
                border-bottom: 1px solid var(--table-border);
                color: var(--text-primary);
            }

            .data-table tr:hover {
                background: var(--bg-tertiary);
            }

            .tree-view {
                font-family: 'Courier New', monospace;
                font-size: 0.9em;
                line-height: 1.8;
                padding: 15px;
                background: #fafafa;
                border-radius: 4px;
                overflow-x: auto;
            }

            .error-log {
                background: #fff5f7;
                border-left: 4px solid #f5576c;
                padding: 10px;
                margin: 8px 0;
                font-family: 'Courier New', monospace;
                font-size: 0.85em;
                border-radius: 4px;
                white-space: pre-wrap;
                word-wrap: break-word;
            }

            .log-entry {
                background: #fafafa;
                border-left: 4px solid #f5576c;
                padding: 12px;
                margin: 12px 0;
                border-radius: 4px;
            }

            .log-explanation {
                background: #e8f4fd;
                border-left: 3px solid #4facfe;
                padding: 10px;
                margin: 8px 0 12px 0;
                border-radius: 4px;
                font-size: 0.9em;
                line-height: 1.6;
            }

            .log-explanation strong {
                color: #2980b9;
                display: block;
                margin-bottom: 5px;
            }

            .log-content {
                font-family: 'Courier New', monospace;
                font-size: 0.85em;
                line-height: 1.6;
            }

            .log-context {
                color: #666;
            }

            .log-flagged {
                font-weight: bold;
                color: #000;
                background: #fff3cd;
                padding: 2px 0;
                display: block;
            }

            .log-timestamp {
                color: #2c3e50;
                font-weight: 600;
                margin-bottom: 8px;
            }

            /* Storage Mapping Styles */
            .lun-diagram {
                margin: 20px 0;
                padding: 20px;
                background: #f8f9fa;
                border-radius: 8px;
                overflow-x: auto;
            }

            .lun-row {
                display: flex;
                align-items: center;
                margin: 15px 0;
                min-height: 60px;
            }

            .lun-box,
            .hba-box,
            .san-port-box,
            .san-lun-box {
                padding: 10px 15px;
                border-radius: 6px;
                text-align: center;
                font-size: 0.85em;
                min-width: 120px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }

            .lun-box {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                font-weight: 600;
            }

            .lun-box.gatekeeper {
                background: #FFD700 !important;
                color: #000 !important;
                font-weight: bold;
                border: 3px solid #FFA500;
                animation: gatekeeper-pulse 2s ease-in-out infinite;
            }

            @keyframes gatekeeper-pulse {
                0%, 100% {
                    box-shadow: 0 0 10px rgba(255, 215, 0, 0.8);
                }
                50% {
                    box-shadow: 0 0 20px rgba(255, 215, 0, 1);
                }
            }

            .hba-box {
                background: #4facfe;
                color: white;
                font-weight: 600;
            }

            .san-port-box {
                background: #43e97b;
                color: white;
                font-weight: 600;
            }

            .san-lun-box {
                background: #fa709a;
                color: white;
                font-weight: 600;
            }

            .connection-line {
                flex-grow: 1;
                height: 0;
                border-top: 2px solid #667eea;
                margin: 0 10px;
                position: relative;
            }

            .connection-line::after {
                content: '';
                position: absolute;
                right: -1px;
                top: -6px;
                width: 0;
                height: 0;
                border-left: 12px solid #667eea;
                border-top: 6px solid transparent;
                border-bottom: 6px solid transparent;
            }

            .path-group {
                border: 1px solid #e0e0e0;
                border-radius: 8px;
                padding: 15px;
                margin: 10px 0;
                background: white;
            }

            .path-label {
                font-size: 0.8em;
                color: #666;
                margin-bottom: 5px;
                font-weight: 600;
            }

            .lun-info-badge {
                display: inline-block;
                padding: 3px 8px;
                margin: 2px;
                border-radius: 4px;
                font-size: 0.75em;
                background: rgba(255,255,255,0.2);
            }

            .gatekeeper-notice {
                background: #fff3cd;
                border-left: 4px solid #ffa500;
                padding: 12px;
                margin: 10px 0;
                border-radius: 4px;
                font-weight: 600;
                color: #856404;
            }

            /* Filesystem utilization color coding - dark mode (default) */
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

            /* Light mode color overrides - more saturated, darker backgrounds */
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

            @keyframes blink-critical {
                0%, 49% {
                    opacity: 1;
                }
                50%, 100% {
                    opacity: 0.6;
                }
            }

            /* Recommendation color coding */
            .recommendation-critical {
                background: #dc143c !important;
                color: white !important;
                border-left-color: #8b0000 !important;
                animation: blink-critical 1.5s infinite;
                padding: 15px;
                margin: 10px 0;
                border-left: 4px solid #8b0000;
                border-radius: 4px;
            }

            .recommendation-warning {
                background: #ff8c00 !important;
                color: white !important;
                border-left-color: #cc6600 !important;
                padding: 15px;
                margin: 10px 0;
                border-left: 4px solid #cc6600;
                border-radius: 4px;
            }

            .recommendation-alert {
                background: #ffd700 !important;
                color: #333 !important;
                border-left-color: #cc9900 !important;
                padding: 15px;
                margin: 10px 0;
                border-left: 4px solid #cc9900;
                border-radius: 4px;
            }

            /* Tooltip styles */
            .tooltip-container {
                position: relative;
                display: inline-block;
                cursor: help;
            }

            .tooltip-container .tooltip-text {
                visibility: hidden;
                opacity: 0;
                background-color: #2d2d2d;
                color: #fff;
                text-align: left;
                padding: 10px 14px;
                border-radius: 6px;
                position: absolute;
                z-index: 9999;
                bottom: 150%;
                left: 50%;
                transform: translateX(-50%);
                white-space: nowrap;
                font-size: 0.85em;
                box-shadow: 0 4px 12px rgba(0,0,0,0.4);
                transition: opacity 0.3s, visibility 0.3s;
                pointer-events: none;
                min-width: 150px;
            }

            .tooltip-container .tooltip-text::after {
                content: "";
                position: absolute;
                top: 100%;
                left: 50%;
                margin-left: -6px;
                border-width: 6px;
                border-style: solid;
                border-color: #2d2d2d transparent transparent transparent;
            }

            .tooltip-container:hover .tooltip-text {
                visibility: visible;
                opacity: 1;
            }

            .truncated {
                display: inline-block;
                max-width: 100%;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
                vertical-align: bottom;
            }

            /* Storage table styles */
            .storage-table {
                width: 100%;
                border-collapse: collapse;
                margin: 15px 0;
                font-size: 0.9em;
                background: white;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                overflow: hidden;
            }

            .storage-table th {
                background: #667eea;
                color: white;
                padding: 10px 8px;
                text-align: left;
                font-weight: 600;
                white-space: nowrap;
            }

            .storage-table td {
                padding: 8px;
                border-bottom: 1px solid #e0e0e0;
                text-align: left;
                vertical-align: top;
            }

            .storage-table tr:last-child td {
                border-bottom: none;
            }

            .storage-table .spacer-row {
                height: 10px;
                background: #f8f9fa;
            }

            .storage-table .arch-header {
                background: #f0f0f0;
                font-weight: 600;
                padding: 8px;
            }

            @media print {
                body {
                    background: white;
                    padding: 0;
                }

                .container {
                    box-shadow: none;
                }

                .collapsible-content {
                    display: block !important;
                }

                .sub-collapsible-content {
                    display: block !important;
                }
            }
        </style>
        """

    def generate_header(self) -> str:
        """Generate HTML header section"""
        return f"""
        <header>
            <button class="theme-toggle" onclick="toggleTheme()">Dark Mode</button>
            <h1>Oracle Solaris Health Check Report</h1>
            <div class="subtitle">
                System: {self.report.system_info.hostname} |
                Generated: {self.report.analysis_date.strftime('%Y-%m-%d %H:%M:%S')}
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
        if critical_count == 0 and warning_count == 0:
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
                fs_list = ", ".join([f"{mp} ({pct}%)" for mp, pct in critical_util_fs])
                recommendations.append({
                    'severity': 'critical',
                    'rank': 1,
                    'text': f"CRITICAL: The following filesystems are at or above 95% capacity and require immediate attention: {fs_list}. Free up disk space immediately by removing old logs, temporary files, or archiving data. Consider expanding storage capacity."
                })

            if high_util_fs:
                fs_list = ", ".join([f"{mp} ({pct}%)" for mp, pct in high_util_fs])
                recommendations.append({
                    'severity': 'warning',
                    'rank': 2,
                    'text': f"WARNING: The following filesystems are between 80-94% capacity: {fs_list}. Plan to free up space or expand these filesystems before they reach critical levels. Review disk usage patterns and implement cleanup procedures."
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

        # Calculate storage totals
        total_storage_gb = 0
        used_storage_gb = 0
        if topology and topology.filesystem_usage:
            for usage in topology.filesystem_usage:
                total_storage_gb += usage.size_kb / 1024 / 1024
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
                        <td>{info.platform or 'N/A'}</td>
                    </tr>
                    <tr>
                        <td>Total Storage Presented</td>
                        <td>{total_storage_gb:.2f} GB</td>
                    </tr>
                    <tr>
                        <td>Total Storage Used</td>
                        <td>{used_storage_gb:.2f} GB</td>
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
        """Format size in KB to appropriate unit (GB or MB)"""
        gb = kb / 1024 / 1024
        if gb >= 1.0:
            return f"{gb:.2f} GB"
        else:
            mb = kb / 1024
            return f"{mb:.2f} MB"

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
        if not topology or not topology.san_luns:
            return """
            <div class="collapsible-section">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h3>Storage Mapping</h3>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No SAN LUN mapping data available.</p>
                </div>
            </div>
            """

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

            size_str = f"{lun.size_mb:.1f} MB" if lun.size_mb > 0 else "Unknown"
            vendor_product = f"{lun.vendor} {lun.product}" if lun.vendor else "Unknown"
            lun_id = f"LUN {lun.lun_decimal} (0x{lun.lun_hex})"

            # OS devices list
            os_devices_str = ", ".join(lun.os_devices) if lun.os_devices else "None"

            # Find filesystems using this LUN (check all os_devices)
            filesystems_for_lun = set()
            for os_dev in lun.os_devices:
                if os_dev in lun_to_filesystems:
                    filesystems_for_lun.update(lun_to_filesystems[os_dev])

            # Format filesystem info for display
            fs_info = ""
            if filesystems_for_lun:
                fs_list = ", ".join(sorted(filesystems_for_lun))
                fs_info = f" - FS: {fs_list}"

            html += f"""
            <div class="sub-collapsible {lun_class}">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>{lun_id}</strong> {ssd_instance} - {vendor_product} {lun.model} - {size_str} - {len(lun.paths)} path(s){fs_info}{status_label}</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <p style="margin-bottom: 15px; font-size: 0.9em;">
                        <strong>Node WWN:</strong> {lun.node_wwn.upper()}<br>
                        <strong>OS Devices:</strong> {os_devices_str}
                    </p>
                    <div class="lun-diagram">
            """

            if lun.paths:
                path_num = 1
                for path in lun.paths:
                    # Extract HBA identifier from device path - show full path
                    hba_label = path.hba_device_path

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

        html += """
            </div>
        </div>
        """
        return html

    def generate_filesystem_status(self) -> str:
        """Generate Filesystem Status module with hierarchical table format"""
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
        """

        # Generate hierarchical table for each filesystem
        if topology.filesystems:
            filesystems_sorted = sorted(topology.filesystems,
                                      key=lambda fs: fs.mount_point)

            for fs in filesystems_sorted:
                # Determine utilization class for color coding
                utilization_class = ""
                percent_used = 0
                if fs.usage:
                    percent_used = fs.usage.capacity_pct
                    utilization_class = self._get_utilization_class(percent_used)

                # Create a valid HTML ID from the mount point
                fs_id = "fs-" + fs.mount_point.replace('/', '-').replace('_', '-').strip('-')
                if not fs_id or fs_id == "fs-":
                    fs_id = "fs-root"

                html += f"""
                <div class="sub-collapsible {utilization_class}" id="{fs_id}">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>{fs.mount_point}</strong> - {percent_used}% used</span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <table class="storage-table">
                            <tr>
                                <th>Mount Point</th>
                                <th>Device File</th>
                                <th>FS Type</th>
                                <th>Total Size</th>
                                <th>Used</th>
                                <th>Free</th>
                                <th>% Used</th>
                            </tr>
                            <tr>
                """

                # Filesystem data row
                mount_point = self._truncate_with_tooltip(fs.mount_point, 20)
                device = self._truncate_with_tooltip(fs.device, 25)
                fs_type = fs.fs_type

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
                                <td>{mount_point}</td>
                                <td>{device}</td>
                                <td>{fs_type}</td>
                                <td>{total_size}</td>
                                <td>{used_size}</td>
                                <td>{free_size}</td>
                                <td>{percent}</td>
                            </tr>
                            <tr class="spacer-row"><td colspan="7"></td></tr>
                """

                # Storage architecture rows
                if fs.svm_device:
                    # SVM architecture - hierarchical format
                    svm = fs.svm_device
                    html += f"""
                            <tr>
                                <td colspan="7" class="arch-header">Storage Architecture: SVM ({svm.type.upper()})</td>
                            </tr>
                            <tr>
                                <th>Top Level Device</th>
                                <th>Sub Mirror</th>
                                <th colspan="2">Size</th>
                                <th colspan="3">Underlying Disk</th>
                            </tr>
                            <tr>
                                <td>{svm.name}</td>
                                <td></td>
                                <td colspan="2"></td>
                                <td colspan="3"></td>
                            </tr>
                    """
                    # Add separate row for each submirror
                    for sm in svm.submirrors:
                        for sl in sm.slices:
                            html += f"""
                            <tr>
                                <td></td>
                                <td>{sm.name}</td>
                                <td colspan="2">{sm.size or 'N/A'}</td>
                                <td colspan="3">{sl.physical_disk}</td>
                            </tr>
                    """
                    html += """
                    """

                elif fs.vxvm_volume:
                    # VxVM architecture - hierarchical format
                    vol = fs.vxvm_volume
                    dg = fs.vxvm_disk_group
                    vol_type = vol.type.upper() if vol.type else "UNKNOWN"

                    html += f"""
                            <tr>
                                <td colspan="7" class="arch-header">Storage Architecture: VxVM ({vol_type})</td>
                            </tr>
                            <tr>
                                <th>Volume</th>
                                <th>Plex</th>
                                <th>Subdisk</th>
                                <th>Size</th>
                                <th colspan="2">VxVM Physical Disk</th>
                                <th>Solaris Disk</th>
                            </tr>
                            <tr>
                                <td>{vol.name}</td>
                                <td></td>
                                <td></td>
                                <td></td>
                                <td colspan="2"></td>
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
                                <td colspan="2"></td>
                                <td></td>
                            </tr>
                    """
                            # Show subdisks for this plex
                            # Map disks from disk group
                            for disk in dg.disks:
                                solaris_disk = self._extract_solaris_disk(disk.dm_name, dg)
                                html += f"""
                            <tr>
                                <td></td>
                                <td></td>
                                <td>{disk.dm_name}</td>
                                <td>{disk.size if disk.size else 'N/A'}</td>
                                <td colspan="2">{disk.da_name}</td>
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
                                <td colspan="2">{disk.da_name}</td>
                                <td>{solaris_disk}</td>
                            </tr>
                    """

                else:
                    # Direct/UFS architecture
                    html += """
                            <tr>
                                <td colspan="7" class="arch-header">Storage Architecture: Direct/UFS</td>
                            </tr>
                            <tr>
                                <th>Device</th>
                                <th colspan="6">Physical Disks</th>
                            </tr>
                            <tr>
                                <td>
                    """
                    html += self._truncate_with_tooltip(fs.device, 25)
                    html += """
                                </td>
                                <td colspan="6">
                    """
                    if fs.physical_disks:
                        html += self._truncate_with_tooltip(", ".join(fs.physical_disks), 80)
                    else:
                        html += "Direct device"
                    html += """
                                </td>
                            </tr>
                    """

                html += """
                        </table>
                    </div>
                </div>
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
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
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
                                    <th>IP Address</th>
                                    <th>MAC Address</th>
                                    <th>MTU</th>
                                    <th>Zone</th>
                                </tr>
                                <tr>
                                    <td><strong>{iface.name}</strong></td>
                                    <td>{iface.type}</td>
                                    <td style="color: {status_color}; font-weight: 600;">{iface.status or 'unknown'}</td>
                                    <td>{iface.ip_address or 'N/A'}</td>
                                    <td>{iface.mac_address or 'N/A'}</td>
                                    <td>{iface.mtu or 'N/A'}</td>
                                    <td>{iface.zone or 'Global Zone'}</td>
                                </tr>
                    """

                    # Add slave interfaces row if this is an aggregation with slaves
                    if iface.type == "aggregation" and iface.slave_interfaces:
                        slaves_html = ", ".join([f"<strong>{slave}</strong>" for slave in iface.slave_interfaces])
                        html += f"""
                                <tr style="background: #e8f4f8;">
                                    <td colspan="7" style="padding-left: 20px;">
                                        <strong>Slave Interfaces:</strong> {slaves_html}
                                        {f' (Aggregation Key: {iface.aggregation_key})' if iface.aggregation_key else ''}
                                    </td>
                                </tr>
                        """

                    # Add virtual interfaces under this physical interface
                    if iface.name in physical_interfaces and physical_interfaces[iface.name]:
                        for virtual_iface in physical_interfaces[iface.name]:
                            v_status_color = "#28a745" if virtual_iface.status == "up" else "#dc3545"
                            v_zone_info = virtual_iface.zone if virtual_iface.zone else "N/A"
                            html += f"""
                                <tr style="background: #f8f9fa;">
                                    <td style="padding-left: 30px;">↳ {virtual_iface.name}</td>
                                    <td>{virtual_iface.type}</td>
                                    <td style="color: {v_status_color}; font-weight: 600;">{virtual_iface.status or 'unknown'}</td>
                                    <td>{virtual_iface.ip_address or 'N/A'}</td>
                                    <td>{virtual_iface.mac_address or 'N/A'}</td>
                                    <td>{virtual_iface.mtu or 'N/A'}</td>
                                    <td><strong>{v_zone_info}</strong></td>
                                </tr>
                            """

                    html += """
                            </table>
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
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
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
            status_color = "#28a745" if zone.status == "running" else "#6c757d" if zone.status == "configured" else "#ffc107"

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
                zone_path_display = f'<a href="#{zone_path_fs_id}" style="color: #667eea; text-decoration: none;">{zone.path}</a> (Used: {used_gb:.2f} GB, Free: {avail_gb:.2f} GB, {pct_free}% free)'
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
                        html += f'<tr><td>{mount_point_link}</td><td>{fs.special}</td><td>{fs.type}</td><td>{used_gb:.2f} GB</td><td>{avail_gb:.2f} GB</td><td>{pct_free}%</td></tr>'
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
        """Generate Veritas parent module with VxVM and VCS sub-modules"""
        # Check if we have any Veritas data
        has_vxvm = self.report.storage_topology and self.report.storage_topology.vxvm_disk_groups
        has_vcs = self.report.vcs_resource_groups

        if not has_vxvm and not has_vcs:
            return ""

        html = """
        <div class="collapsible-section">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h3>Veritas</h3>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    Comprehensive view of Veritas Volume Manager (VxVM) and Veritas Cluster Server (VCS) configuration,
                    including disk groups, volumes, plexes, subdisks, and cluster resources with their dependencies.
                </p>
        """

        # Add VxVM sub-module
        html += self.generate_vxvm()

        # Add VCS sub-module
        html += self.generate_vcs()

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

                    html += f"""
                    <div class="sub-collapsible {vol_health_class}" style="margin-left: 20px; margin-bottom: 10px;">
                        <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                            <span><strong>Volume: {vol.name}</strong> - {vol_size_gb:.2f} GB - {vol.kstate}/{vol.state}</span>
                            <span class="collapsible-toggle">+</span>
                        </div>
                        <div class="sub-collapsible-content">
                            <table class="data-table" style="margin-bottom: 15px;">
                                <tr><th>Attribute</th><th>Value</th></tr>
                                <tr><td>Volume Name</td><td>{vol.name}</td></tr>
                                <tr><td>Kernel State</td><td>{vol.kstate}</td></tr>
                                <tr><td>State</td><td>{vol.state}</td></tr>
                                <tr><td>Length (blocks)</td><td>{vol.length:,}</td></tr>
                                <tr><td>Size</td><td>{vol_size_gb:.2f} GB</td></tr>
                                <tr><td>Read Policy</td><td>{vol.readpol or 'N/A'}</td></tr>
                                <tr><td>Use Type</td><td>{vol.utype or 'N/A'}</td></tr>
                                <tr><td>Plexes</td><td>{len(vol.plexes)}</td></tr>
                            </table>

                            <div style="margin-top: 20px; padding: 15px; background: var(--card-bg); border-left: 3px solid var(--primary-color); border-radius: 4px;">
                                <h6 style="margin: 0 0 15px 0; color: var(--primary-color);">Volume → Plex → Subdisk Hierarchy</h6>
                    """

                    # Plexes
                    for plex in sorted(vol.plexes, key=lambda x: x.name):
                        plex_size_gb = plex.length / (1024 * 1024 * 2) if plex.length > 0 else 0
                        plex_state_color = "#28a745" if plex.kstate == "ENABLED" and plex.state == "ACTIVE" else "#ffc107" if plex.kstate == "ENABLED" else "#dc3545"

                        html += f"""
                        <div style="margin-left: 20px; margin-bottom: 15px; padding: 10px; background: var(--bg-color); border-radius: 4px;">
                            <div style="font-weight: 600; margin-bottom: 8px;">
                                <span style="color: var(--primary-color);">└─</span> Plex: {plex.name}
                                <span style="color: {plex_state_color}; font-size: 0.9em;">({plex.kstate}/{plex.state})</span>
                                <span style="color: var(--text-secondary); font-size: 0.9em;"> - {plex_size_gb:.2f} GB, {plex.layout}, {plex.mode}</span>
                            </div>
                        """

                        # Subdisks
                        if plex.subdisks:
                            for sd in sorted(plex.subdisks, key=lambda x: x.name):
                                sd_size_gb = sd.length / (1024 * 1024 * 2) if sd.length > 0 else 0
                                sd_state_color = "#28a745" if sd.state == "ENA" else "#dc3545"

                                html += f"""
                                <div style="margin-left: 40px; margin-bottom: 5px; padding: 8px; background: var(--card-bg); border-left: 2px solid var(--border-color); font-size: 0.95em;">
                                    <span style="color: var(--primary-color);">└─</span> Subdisk: {sd.name}
                                    <span style="color: {sd_state_color}; font-weight: 600;">({sd.state})</span><br>
                                    <span style="margin-left: 20px; color: var(--text-secondary);">
                                        Disk: {sd.disk} ({sd.device or 'N/A'}), Offset: {sd.disk_offset:,}, Length: {sd_size_gb:.2f} GB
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

    def generate_vcs(self) -> str:
        """Generate VCS sub-module with resource groups and dependencies"""
        if not self.report.vcs_resource_groups:
            return """
            <div class="collapsible-section" style="margin-left: 20px;">
                <div class="collapsible-header" onclick="toggleCollapsible(this)">
                    <h4>Veritas Cluster Server (VCS)</h4>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="collapsible-content">
                    <p>No VCS configuration found. VCS may not be installed or configured on this system.</p>
                </div>
            </div>
            """

        resource_groups = self.report.vcs_resource_groups

        html = """
        <div class="collapsible-section" style="margin-left: 20px;">
            <div class="collapsible-header" onclick="toggleCollapsible(this)">
                <h4>Veritas Cluster Server (VCS)</h4>
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
                <p style="margin-bottom: 20px; line-height: 1.6;">
                    VCS provides high-availability clustering capabilities. Resource groups contain individual resources
                    (applications, filesystems, network addresses, etc.) that fail over together. Dependencies between
                    resources ensure proper startup and shutdown order.
                </p>
        """

        for rg in sorted(resource_groups, key=lambda x: x.name):
            # Determine resource group health
            rg_health = "good"
            if rg.state not in ["ONLINE", "RUNNING"]:
                rg_health = "warning"
            for res in rg.resources:
                if res.state not in ["ONLINE", "RUNNING"]:
                    rg_health = "critical"

            health_class = ""
            if rg_health == "critical":
                health_class = "fs-utilization-critical"
            elif rg_health == "warning":
                health_class = "fs-utilization-warning"

            html += f"""
            <div class="sub-collapsible {health_class}">
                <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                    <span><strong>Resource Group: {rg.name}</strong> - {rg.state} on {rg.system or 'N/A'}</span>
                    <span class="collapsible-toggle">+</span>
                </div>
                <div class="sub-collapsible-content">
                    <table class="data-table" style="margin-bottom: 15px;">
                        <tr><th>Attribute</th><th>Value</th></tr>
                        <tr><td>Group Name</td><td>{rg.name}</td></tr>
                        <tr><td>State</td><td>{rg.state}</td></tr>
                        <tr><td>System</td><td>{rg.system or 'N/A'}</td></tr>
                        <tr><td>Autostart</td><td>{rg.autostart or 'N/A'}</td></tr>
                        <tr><td>Resources</td><td>{len(rg.resources)}</td></tr>
                        <tr><td>Dependencies</td><td>{', '.join(rg.dependencies) if rg.dependencies else 'None'}</td></tr>
                    </table>

                    <div style="margin-top: 20px; padding: 15px; background: var(--card-bg); border-left: 3px solid var(--primary-color); border-radius: 4px;">
                        <h6 style="margin: 0 0 15px 0; color: var(--primary-color);">Resource Group → Resources Hierarchy</h6>
            """

            # Resources
            for res in sorted(rg.resources, key=lambda x: x.name):
                res_state_color = "#28a745" if res.state in ["ONLINE", "RUNNING"] else "#ffc107" if res.state == "OFFLINE" else "#dc3545"

                html += f"""
                <div style="margin-left: 20px; margin-bottom: 15px; padding: 10px; background: var(--bg-color); border-radius: 4px;">
                    <div style="font-weight: 600; margin-bottom: 8px;">
                        <span style="color: var(--primary-color);">└─</span> Resource: {res.name}
                        <span style="color: {res_state_color}; font-size: 0.9em;">({res.state})</span>
                        <span style="color: var(--text-secondary); font-size: 0.9em;"> - Type: {res.type}</span>
                    </div>
                """

                # Resource details
                if res.dependencies or res.attributes:
                    html += '<div style="margin-left: 40px; padding: 8px; background: var(--card-bg); border-left: 2px solid var(--border-color); font-size: 0.95em;">'

                    if res.dependencies:
                        html += f'<div style="margin-bottom: 5px;"><strong>Dependencies:</strong> {", ".join(res.dependencies)}</div>'

                    if res.attributes:
                        html += '<div><strong>Attributes:</strong><ul style="margin: 5px 0; padding-left: 20px;">'
                        for key, value in sorted(res.attributes.items()):
                            html += f'<li>{key}: {value}</li>'
                        html += '</ul></div>'

                    html += '</div>'

                html += "</div>"  # Close resource div

            html += """
                    </div>
                </div>
            </div>
            """  # Close resource group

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
                        <pre style="background: #f5f5f5; padding: 10px; border-radius: 4px; overflow-x: auto;">{perf.vmstat_summary}</pre>
                    </div>
                </div>

                <div class="sub-collapsible">
                    <div class="sub-collapsible-header" onclick="toggleSubCollapsible(this)">
                        <span><strong>IOStat Summary</strong></span>
                        <span class="collapsible-toggle">+</span>
                    </div>
                    <div class="sub-collapsible-content">
                        <pre style="background: #f5f5f5; padding: 10px; border-radius: 4px; overflow-x: auto;">{perf.iostat_summary[:500] if perf.iostat_summary else 'N/A'}</pre>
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
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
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
                for event in failed_logins[:20]:  # Show up to 20
                    html += f'<div class="error-log">[{event.timestamp}] {event.message}</div>'
                if len(failed_logins) > 20:
                    html += f"<p><em>...and {len(failed_logins) - 20} more events</em></p>"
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
                for event in security_violations[:20]:
                    html += f'<div class="error-log">{event.message}</div>'
                if len(security_violations) > 20:
                    html += f"<p><em>...and {len(security_violations) - 20} more events</em></p>"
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
                for event in audit_events[:20]:
                    html += f'<div class="error-log">{event.message}</div>'
                if len(audit_events) > 20:
                    html += f"<p><em>...and {len(audit_events) - 20} more events</em></p>"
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
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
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
                <span class="collapsible-toggle">+</span>
            </div>
            <div class="collapsible-content">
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
                button.textContent = 'Light Mode';
                localStorage.setItem('theme', 'light');
            }} else {{
                button.textContent = 'Dark Mode';
                localStorage.setItem('theme', 'dark');
            }}
        }}

        // Handle hash navigation to filesystems
        function expandFilesystemFromHash() {{
            const hash = window.location.hash;
            if (hash && hash.startsWith('#fs-')) {{
                // Find the filesystem element
                const targetElement = document.querySelector(hash);
                if (targetElement) {{
                    // Expand the Filesystem Status module
                    const fsModule = document.getElementById('filesystem-status');
                    if (fsModule) {{
                        const fsModuleContent = fsModule.querySelector('.collapsible-content');
                        const fsModuleToggle = fsModule.querySelector('.collapsible-toggle');
                        if (fsModuleContent && !fsModuleContent.classList.contains('active')) {{
                            fsModuleContent.classList.add('active');
                            if (fsModuleToggle) {{
                                fsModuleToggle.textContent = '−';
                            }}
                        }}
                    }}

                    // Expand the specific filesystem entry
                    const fsContent = targetElement.querySelector('.sub-collapsible-content');
                    const fsToggle = targetElement.querySelector('.collapsible-toggle');
                    if (fsContent && !fsContent.classList.contains('active')) {{
                        fsContent.classList.add('active');
                        if (fsToggle) {{
                            fsToggle.textContent = '−';
                        }}
                    }}

                    // Scroll to the element after a short delay to allow expansion
                    setTimeout(() => {{
                        targetElement.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
                    }}, 100);
                }}
            }}
        }}

        // Initialize theme from localStorage or default to dark mode
        document.addEventListener('DOMContentLoaded', function() {{
            const savedTheme = localStorage.getItem('theme');
            const body = document.body;
            const button = document.querySelector('.theme-toggle');

            // Default to dark mode (do nothing since dark is default)
            // Only switch to light if explicitly saved
            if (savedTheme === 'light') {{
                body.classList.add('light-mode');
                button.textContent = 'Light Mode';
            }}

            // Expand filesystem from hash on page load
            expandFilesystemFromHash();
        }});

        // Listen for hash changes (when clicking links)
        window.addEventListener('hashchange', expandFilesystemFromHash);
    </script>
</head>
<body>
    <div class="container">
        {self.generate_header()}
        <div class="content">
            {self.generate_executive_summary()}
            {self.generate_recommendations()}
            {self.generate_system_information()}
            {self.generate_storage_mapping()}
            {self.generate_filesystem_status()}
            {self.generate_network_configuration()}
            {self.generate_zones()}
            {self.generate_veritas()}
            {self.generate_performance_metrics()}
            {self.generate_security_analysis()}
            {self.generate_log_analysis()}
            {self.generate_software_configuration()}
        </div>
        {self.generate_footer()}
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
            shutil.rmtree(temp_dir)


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
