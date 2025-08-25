from typing import List, Dict
import re
from collections import Counter

class PatternManager:
    def __init__(self, db_tracker):
        self.db_tracker = db_tracker
        self.error_indicators = ['ERROR', 'FATAL', 'Exception', 'Failed', 'Traceback']

    def analyze_unmatched_lines(self, log_lines: List[str]) -> List[Dict]:
        candidates = [ln for ln in log_lines if any(k in ln for k in self.error_indicators)]
        # naive signature extraction
        signatures = []
        for line in candidates:
            sig = re.sub(r'\d+', '<NUM>', line)
            sig = re.sub(r'[0-9a-fA-F-]{8,}', '<HEX>', sig)
            signatures.append(sig)
        counter = Counter(signatures)
        results = []
        for sig, count in counter.most_common(50):
            regex = re.escape(sig).replace('<NUM>', r'\d+').replace('<HEX>', r'[0-9a-fA-F-]{8,}')
            conf = min(0.95, 0.4 + 0.6 * (count / max(1, len(candidates))))
            results.append({
                'pattern_name': f'auto_{abs(hash(sig)) % 10**8}',
                'pattern_regex': regex,
                'severity': 'MEDIUM',
                'category': 'AUTO_DISCOVERED',
                'auto_create_issue': False,
                'confidence_score': round(conf, 3),
            })
        return results

    def approve_pattern(self, pattern_id: int):
        self.db_tracker.approve_pattern(pattern_id)

    def export_patterns(self) -> Dict:
        approved = self.db_tracker.get_approved_patterns()
        return {'patterns': approved, 'count': len(approved)}
