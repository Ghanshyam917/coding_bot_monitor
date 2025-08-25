import psycopg 
from psycopg.rows import dict_row

from datetime import datetime
from typing import Dict, List
import os

class DatabaseTracker:
    def __init__(self, db_config: Dict = None):
        if db_config is None:
            self.db_config = {
                'host': os.getenv('DB_HOST', 'localhost'),
                'port': int(os.getenv('DB_PORT', '5432')),
                'dbname': os.getenv('DB_NAME', 'butterfly'),
                'user': os.getenv('DB_USER', 'postgres'),
                'password': os.getenv('DB_PASSWORD', '1234')
            }
        else:
            # Normalize provided config to psycopg3 expected keys
            self.db_config = dict(db_config)
            if 'database' in self.db_config and 'dbname' not in self.db_config:
                self.db_config['dbname'] = self.db_config.pop('database')
        self.init_database()

    def get_connection(self):
        return psycopg.connect(**self.db_config)

    def init_database(self):
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute("CREATE SCHEMA IF NOT EXISTS bot_monitor")
        cur.execute('''
            CREATE TABLE IF NOT EXISTS bot_monitor.error_patterns (
                id SERIAL PRIMARY KEY,
                pattern_name VARCHAR(100) UNIQUE,
                pattern_regex TEXT NOT NULL,
                severity VARCHAR(20),
                category VARCHAR(50),
                auto_create_issue BOOLEAN DEFAULT FALSE,
                confidence_score DOUBLE PRECISION,
                first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP,
                occurrence_count INTEGER DEFAULT 1,
                approved BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cur.execute('''
            CREATE TABLE IF NOT EXISTS bot_monitor.bot_issues (
                id SERIAL PRIMARY KEY,
                issue_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                category TEXT NOT NULL,
                error_message TEXT,
                line_number INTEGER,
                detected_at TIMESTAMP,
                github_issue_number INTEGER,
                github_issue_url TEXT,
                email_sent BOOLEAN DEFAULT FALSE,
                fixed BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cur.execute('''
            CREATE TABLE IF NOT EXISTS bot_monitor.bot_metrics (
                id SERIAL PRIMARY KEY,
                metric_date DATE UNIQUE,
                issues_detected INTEGER DEFAULT 0,
                issues_created INTEGER DEFAULT 0,
                emails_sent INTEGER DEFAULT 0,
                critical_count INTEGER DEFAULT 0,
                high_count INTEGER DEFAULT 0,
                medium_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()

    def record_error(self, error: Dict, github_result: Dict = None):
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO bot_monitor.bot_issues (
                issue_type, severity, category, error_message,
                line_number, detected_at, github_issue_number,
                github_issue_url
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ''', (
            error['type'],
            error['severity'],
            error['category'],
            error['line_content'][:2000],
            int(error['line_number']),
            error['timestamp'],
            (github_result or {}).get('issue_number'),
            (github_result or {}).get('issue_url')
        ))
        conn.commit()
        conn.close()

    def update_metrics(self, errors: List[Dict]):
        if not errors:
            return
        conn = self.get_connection()
        cur = conn.cursor()
        today = datetime.now().date()
        critical = sum(1 for e in errors if e['severity'] == 'CRITICAL')
        high = sum(1 for e in errors if e['severity'] == 'HIGH')
        medium = sum(1 for e in errors if e['severity'] == 'MEDIUM')
        cur.execute('''
            INSERT INTO bot_monitor.bot_metrics (metric_date, issues_detected, critical_count, high_count, medium_count)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (metric_date) DO UPDATE
            SET issues_detected = bot_monitor.bot_metrics.issues_detected + EXCLUDED.issues_detected,
                critical_count = bot_monitor.bot_metrics.critical_count + EXCLUDED.critical_count,
                high_count = bot_monitor.bot_metrics.high_count + EXCLUDED.high_count,
                medium_count = bot_monitor.bot_metrics.medium_count + EXCLUDED.medium_count
        ''', (today, len(errors), critical, high, medium))
        conn.commit()
        conn.close()

    def get_statistics(self) -> Dict:
        conn = self.get_connection()
        cur = conn.cursor(row_factory=dict_row)
        cur.execute('''
            SELECT COUNT(*) as total,
                   SUM(CASE WHEN severity = 'CRITICAL' THEN 1 ELSE 0 END) as critical,
                   SUM(CASE WHEN severity = 'HIGH' THEN 1 ELSE 0 END) as high,
                   SUM(CASE WHEN github_issue_number IS NOT NULL THEN 1 ELSE 0 END) as issues_created
            FROM bot_monitor.bot_issues
            WHERE DATE(created_at) = CURRENT_DATE
        ''')
        today_stats = cur.fetchone() or {'total':0,'critical':0,'high':0,'issues_created':0}
        conn.close()
        return {
            'today': {
                'total_errors': today_stats['total'] or 0,
                'critical': today_stats['critical'] or 0,
                'high': today_stats['high'] or 0,
                'github_issues': today_stats['issues_created'] or 0
            }
        }

    def save_discovered_patterns(self, patterns: List[Dict]):
        if not patterns:
            return
        conn = self.get_connection()
        cur = conn.cursor()
        for p in patterns:
            if p.get('confidence_score', 0) < 0.6:
                continue
            cur.execute('''
                INSERT INTO bot_monitor.error_patterns
                (pattern_name, pattern_regex, severity, category, auto_create_issue, confidence_score, first_seen, last_seen, occurrence_count, approved)
                VALUES (%s,%s,%s,%s,%s,%s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, %s, FALSE)
                ON CONFLICT (pattern_name) DO UPDATE
                SET last_seen = CURRENT_TIMESTAMP,
                    occurrence_count = bot_monitor.error_patterns.occurrence_count + 1,
                    confidence_score = GREATEST(bot_monitor.error_patterns.confidence_score, EXCLUDED.confidence_score)
            ''', (p['pattern_name'], p['pattern_regex'], p.get('severity','MEDIUM'), p.get('category','AUTO_DISCOVERED'),
                  bool(p.get('auto_create_issue', False)), float(p.get('confidence_score', 0.6)), int(p.get('occurrence_count', 1))))
        conn.commit()
        conn.close()

    def get_pending_patterns(self) -> List[Dict]:
        conn = self.get_connection()
        cur = conn.cursor(row_factory=dict_row)
        cur.execute('''
            SELECT id, pattern_name, pattern_regex, severity, category, confidence_score, occurrence_count
            FROM bot_monitor.error_patterns
            WHERE approved = FALSE
            ORDER BY confidence_score DESC, occurrence_count DESC
            LIMIT 50
        ''')
        rows = cur.fetchall() or []
        conn.close()
        return rows

    def get_approved_patterns(self) -> List[Dict]:
        conn = self.get_connection()
        cur = conn.cursor(row_factory=dict_row)
        cur.execute('''
            SELECT pattern_name, pattern_regex, severity, category, auto_create_issue
            FROM bot_monitor.error_patterns
            WHERE approved = TRUE
        ''')
        rows = cur.fetchall() or []
        conn.close()
        return rows

    def approve_pattern(self, pattern_id: int):
        conn = self.get_connection()
        cur = conn.cursor()
        cur.execute('UPDATE bot_monitor.error_patterns SET approved = TRUE WHERE id = %s', (pattern_id,))
        conn.commit()
        conn.close()
