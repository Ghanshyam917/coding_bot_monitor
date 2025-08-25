from flask import Flask, render_template, jsonify, request
from db_tracker import DatabaseTracker

app = Flask(__name__)

def get_db():
    return DatabaseTracker(app.config.get('DB_CONFIG'))

@app.route('/')
def dashboard():
    db = get_db()
    stats = db.get_statistics()
    return render_template('dashboard.html', stats=stats)

@app.route('/patterns')
def pattern_management():
    db = get_db()
    pending = db.get_pending_patterns()
    approved = db.get_approved_patterns()
    return render_template('patterns.html', pending=pending, approved=approved)

@app.route('/api/approve_pattern/<int:pattern_id>', methods=['POST'])
def approve_pattern(pattern_id):
    db = get_db()
    db.approve_pattern(pattern_id)
    return jsonify({'ok': True, 'pattern_id': pattern_id})

@app.route('/api/test_pattern', methods=['POST'])
def test_pattern():
    data = request.get_json() or {}
    regex = data.get('pattern', '')
    sample = data.get('sample', '')
    import re
    try:
        matches = [m.group(0) for m in re.finditer(regex, sample, flags=re.MULTILINE)]
        return jsonify({'ok': True, 'count': len(matches), 'matches': matches})
    except re.error as e:
        return jsonify({'ok': False, 'error': str(e)}), 400
