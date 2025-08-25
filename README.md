# Butterfly Coding Bot - Log Monitor

A real-time log monitoring system that detects errors, opens GitHub issues, emails alerts, tracks everything in PostgreSQL, learns new patterns, and shows a web dashboard.

## Features
- Static + dynamic regex error detection
- GitHub auto-issues (duplicate-aware)
- Email notifications for CRITICAL
- PostgreSQL persistence and daily metrics
- Pattern discovery & approval workflow
- Flask web dashboard (stats + pattern management)
- Watch mode & multi-file processing
- Docker/systemd deployment samples

## Quick Start
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# copy and edit config
cp config.json.example config.json

# dry run against sample log
python monitor.py sample_logs/test_django.log --dry-run
```

## Web Dashboard
```bash
python monitor.py --web --port 5000
# open http://localhost:5000
```

## Config
See `config.json.example` for all options, or load from environment variables.
