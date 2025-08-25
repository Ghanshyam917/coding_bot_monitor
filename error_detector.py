import re
from datetime import datetime
from typing import List, Dict, Optional

class ErrorDetector:
    def __init__(self, db_tracker=None):
        self.db_tracker = db_tracker
        self.static_patterns = {
            'database_deadlock': {
                'pattern': r'deadlock detected.*Process \d+ waits',
                'severity': 'CRITICAL',
                'category': 'DATABASE',
                'auto_create_issue': True
            },
            'tenant_schema_error': {
                'pattern': r'relation.*does not exist.*schema|migrate_schemas',
                'severity': 'HIGH',
                'category': 'MULTI_TENANT',
                'auto_create_issue': True
            },
            'permission_denied': {
                'pattern': r'PermissionDenied.*HasFeaturePermission',
                'severity': 'HIGH',
                'category': 'SECURITY',
                'auto_create_issue': True
            },
            'attribute_error': {
                'pattern': r"AttributeError:.*'(\w+)' object has no attribute '(\w+)'",
                'severity': 'MEDIUM',
                'category': 'CODE_ERROR',
                'auto_create_issue': False
            },
            'import_error': {
                'pattern': r'ImportError|ModuleNotFoundError',
                'severity': 'HIGH',
                'category': 'CONFIGURATION',
                'auto_create_issue': True
            }
        }
        self.dynamic_patterns = self.load_dynamic_patterns() if db_tracker else {}
        self.error_patterns = {**self.static_patterns, **self.dynamic_patterns}

    def load_dynamic_patterns(self) -> Dict:
        patterns = {}
        try:
            for p in self.db_tracker.get_approved_patterns():
                patterns[p['pattern_name']] = {
                    'pattern': p['pattern_regex'],
                    'severity': p.get('severity', 'MEDIUM'),
                    'category': p.get('category', 'UNKNOWN'),
                    'auto_create_issue': bool(p.get('auto_create_issue', False))
                }
        except Exception:
            pass
        return patterns

    def discover_new_patterns(self, log_content: str) -> List[Dict]:
        indicators = ('ERROR', 'FATAL', 'Exception', 'Traceback', 'CRITICAL')
        lines = log_content.splitlines()
        unmatched = []
        for i, line in enumerate(lines, 1):
            if not any(k in line for k in indicators):
                continue
            if not any(re.search(cfg['pattern'], line) for cfg in self.error_patterns.values()):
                unmatched.append((i, line))

        # Heuristic: extract a regex by masking numbers/ids/uuids/quotes
        suggestions = {}
        for ln, text in unmatched:
            signature = re.sub(r'\d+', '<NUM>', text)
            signature = re.sub(r'[0-9a-fA-F-]{8,}', '<HEX>', signature)
            signature = re.sub(r'".*?"|\'.*?\'', '"<STR>"', signature)
            key = signature
            suggestions.setdefault(key, {'count': 0, 'sample_line': text, 'line_number': ln})
            suggestions[key]['count'] += 1

        new_patterns = []
        total_errs = max(1, len(unmatched))
        for sig, meta in suggestions.items():
            # Build a permissive regex from the signature
            regex = re.escape(sig).replace('<NUM>', r'\d+').replace('<HEX>', r'[0-9a-fA-F-]{8,}').replace('\"<STR>\"', r'".+?"')
            confidence = min(0.95, 0.4 + 0.6 * (meta['count'] / total_errs))
            new_patterns.append({
                'pattern_name': f"auto_{abs(hash(sig)) % 10**8}",
                'pattern_regex': regex,
                'severity': 'MEDIUM',
                'category': 'AUTO_DISCOVERED',
                'auto_create_issue': False,
                'confidence_score': round(confidence, 3),
                'first_seen_line': meta['line_number'],
                'sample': meta['sample_line']
            })
        return new_patterns

    def detect_errors(self, log_content: str) -> List[Dict]:
        errors = []
        for line_num, line in enumerate(log_content.split('\n'), 1):
            for error_type, config in self.error_patterns.items():
                match = re.search(config['pattern'], line)
                if match:
                    errors.append({
                        'type': error_type,
                        'line_number': line_num,
                        'line_content': line,
                        'severity': config['severity'],
                        'category': config['category'],
                        'timestamp': self._extract_timestamp(line),
                        'auto_create_issue': config['auto_create_issue'],
                        'match_groups': match.groups() if match.groups() else None
                    })
        # Discover new
        new_patterns = self.discover_new_patterns(log_content)
        if new_patterns and self.db_tracker:
            self.db_tracker.save_discovered_patterns(new_patterns)
        return errors

    def _extract_timestamp(self, line: str) -> str:
        pattern = r'\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]'
        match = re.search(pattern, line)
        return match.group(1) if match else datetime.now().isoformat()
