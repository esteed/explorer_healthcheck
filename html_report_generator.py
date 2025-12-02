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
