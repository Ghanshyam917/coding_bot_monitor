#!/usr/bin/env python3
import sys
import argparse
from datetime import datetime
from typing import Dict, List

from error_detector import ErrorDetector
from github_client import GitHubClient
from email_notifier import EmailNotifier
from db_tracker import DatabaseTracker
from config import Config

SEVERITY_ORDER = {'LOW':1,'MEDIUM':2,'HIGH':3,'CRITICAL':4}

class LogMonitor:
    def __init__(self, config: Config):
        self.config = config
        self.db = DatabaseTracker(config.DB_CONFIG)
        self.detector = ErrorDetector(db_tracker=self.db)
        self.github = GitHubClient(config.GITHUB_TOKEN, config.GITHUB_REPO) if config.GITHUB_ENABLED else None
        self.email = EmailNotifier(config.SMTP_HOST, config.SMTP_PORT, config.EMAIL_USERNAME, config.EMAIL_PASSWORD) if config.EMAIL_ENABLED else None

    def _meets_threshold(self, severity: str) -> bool:
        return SEVERITY_ORDER.get(severity, 0) >= SEVERITY_ORDER.get(self.config.SEVERITY_THRESHOLD, 0)

    def process_log_file(self, log_path: str) -> Dict:
        print(f"\n🔍 Processing log file: {log_path}")
        try:
            with open(log_path, 'r', encoding='utf-8') as f:
                log_content = f.read()
        except FileNotFoundError:
            print(f"❌ Error: Log file not found: {log_path}")
            return {'status': 'error', 'message': 'File not found'}

        errors = [e for e in self.detector.detect_errors(log_content) if self._meets_threshold(e['severity'])]
        print(f"📊 Found {len(errors)} errors (>= {self.config.SEVERITY_THRESHOLD})")

        results = {'total_errors': len(errors), 'github_issues_created': 0, 'emails_sent': 0, 'errors_by_severity': {}}

        for error in errors:
            print(f"\n  Processing {error['type']} ({error['severity']})")
            github_result = None
            if self.github and error.get('auto_create_issue', False) and self.config.AUTO_CREATE_ISSUES:
                github_result = self.github.create_issue(error)
                if github_result.get('status') == 'created':
                    results['github_issues_created'] += 1
                    print(f"    ✅ GitHub issue created: {github_result.get('issue_url')}")
                elif github_result.get('status') == 'duplicate':
                    print(f"    ℹ️ GitHub issue already exists")

            if self.email and error['severity'] == 'CRITICAL':
                if self.email.send_error_notification(error, self.config.EMAIL_RECIPIENTS):
                    results['emails_sent'] += 1
                    print("    📧 Email notification sent") 

            self.db.record_error(error, github_result)

            sev = error['severity']
            results['errors_by_severity'][sev] = results['errors_by_severity'].get(sev, 0) + 1

        self.db.update_metrics(errors)
        stats = self.db.get_statistics()

        new_patterns = self.db.get_pending_patterns()
        if new_patterns:
            print(f"\n🔍 Discovered {len(new_patterns)} potential new error patterns (pending approval)")
            for pattern in new_patterns[:3]:
                print(f"  • {pattern['pattern_name']} (confidence: {pattern['confidence_score']})") 

        self._print_report(results, stats)
        return results

    def _print_report(self, results: Dict, stats: Dict):
        print("\n" + "="*50)
        print("📋 LOG MONITOR REPORT")
        print("="*50)
        print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"\n📊 Current Session:")
        print(f"  • Total Errors Found: {results['total_errors']}")
        print(f"  • GitHub Issues Created: {results['github_issues_created']}")
        print(f"  • Email Notifications Sent: {results['emails_sent']}")
        if results['errors_by_severity']:
            print(f"\n🎯 Errors by Severity:")
            for severity, count in results['errors_by_severity'].items():
                print(f"  • {severity}: {count}")
        print(f"\n📈 Today's Statistics:")
        print(f"  • Total Errors: {stats['today']['total_errors']}")
        print(f"  • Critical: {stats['today']['critical']}")
        print(f"  • High: {stats['today']['high']}")
        print(f"  • GitHub Issues: {stats['today']['github_issues']}")
        print("="*50)

def main():
    parser = argparse.ArgumentParser(description='Butterfly CRM Log Monitor')
    parser.add_argument('log_file', nargs='*', help='Path(s) to log file(s) to analyze')
    parser.add_argument('--config', default='config.json', help='Config file path')
    parser.add_argument('--dry-run', action='store_true', help='Run without creating issues')
    parser.add_argument('--watch', action='store_true', help='Continuously monitor logs')
    parser.add_argument('--interval', type=int, default=60, help='Watch interval in seconds')
    parser.add_argument('--web', action='store_true', help='Start web dashboard')
    parser.add_argument('--port', type=int, default=5000, help='Web dashboard port')

    args = parser.parse_args()
    config = Config.from_file(args.config)

    if args.dry_run:
        config.GITHUB_ENABLED = False
        config.EMAIL_ENABLED = False
        print("🔧 Running in DRY-RUN mode (no issues or emails will be sent)")

    if args.web:
        from web_dashboard.app import app
        app.config['DB_CONFIG'] = config.DB_CONFIG
        app.run(port=args.port, debug=True)
        return

    monitor = LogMonitor(config)

    if args.watch:
        import time
        for log in args.log_file:
            monitor.process_log_file(log)
        while True:
            time.sleep(args.interval)
            for log in args.log_file:
                monitor.process_log_file(log)
    else:
        for log in args.log_file:
            monitor.process_log_file(log)

if __name__ == "__main__":
    main()
