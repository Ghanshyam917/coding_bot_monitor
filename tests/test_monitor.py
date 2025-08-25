import os, json
from config import Config
from monitor import LogMonitor

def test_detects_errors(tmp_path, monkeypatch):
    # Use a fake DB by pointing to an invalid host so init may fail gracefully in CI?
    cfg = Config()
    cfg.DB_CONFIG['host'] = os.getenv('DB_HOST', 'localhost')
    cfg.GITHUB_ENABLED = False
    cfg.EMAIL_ENABLED = False
    m = LogMonitor(cfg)
    results = m.process_log_file('sample_logs/test_django.log')
    assert results['total_errors'] >= 5
