from typing import Dict, List

def summarize_session(results: Dict) -> str:
    lines = []
    lines.append(f"Total Errors: {results.get('total_errors', 0)}")
    lines.append(f"GitHub Issues Created: {results.get('github_issues_created', 0)}")
    lines.append(f"Emails Sent: {results.get('emails_sent', 0)}")
    sev = results.get('errors_by_severity', {})
    for k,v in sev.items():
        lines.append(f"{k}: {v}")
    return "\n".join(lines)
