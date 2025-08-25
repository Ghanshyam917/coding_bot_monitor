import requests
from typing import Dict

class GitHubClient:
    def __init__(self, token: str, repo: str):
        self.token = token
        self.repo = repo
        self.api_base = "https://api.github.com"
        self.headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json"
        }

    def create_issue(self, error: Dict) -> Dict:
        if self._issue_exists(error['type']):
            return {'status': 'duplicate', 'message': 'Issue already exists'}

        title = f"[Bot] {error['category']}: {error['type'].replace('_', ' ').title()}"
        body = f"""
## Automated Error Detection

**Error Type**: {error['type']}
**Severity**: {error['severity']}
**Category**: {error['category']}
**First Detected**: {error['timestamp']}

### Error Details


{error['line_content']}


### Location
- **Log Line**: {error['line_number']}
- **Pattern Matched**: `{error['type']}`

### Suggested Actions
{self._get_suggested_fix(error)}

---
*This issue was automatically detected by the Butterfly Coding Bot Monitor*
        """

        labels = [error['severity'].lower(), error['category'].lower(), 'auto-detected']
        issue_data = {"title": title, "body": body, "labels": labels}
        url = f"{self.api_base}/repos/{self.repo}/issues"
        try:
            response = requests.post(url, json=issue_data, headers=self.headers, timeout=15)
        except Exception as e:
            return {'status': 'failed', 'error': str(e)}

        if response.status_code == 201:
            r = response.json()
            return {'status': 'created', 'issue_url': r['html_url'], 'issue_number': r['number']}
        return {'status': 'failed', 'error': response.text}

    def _issue_exists(self, error_type: str) -> bool:
        url = f"{self.api_base}/repos/{self.repo}/issues"
        params = {'state': 'open', 'labels': 'auto-detected', 'per_page': 100}
        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=15)
            if response.status_code == 200:
                issues = response.json()
                for issue in issues:
                    if error_type.replace('_', ' ').title() in issue.get('title', ''):
                        return True
        except Exception:
            return False
        return False

    def _get_suggested_fix(self, error: Dict) -> str:
        fixes = {
            'database_deadlock': "1. Add retry logic with exponential backoff\n2. Review transaction isolation levels\n3. Consider query optimization",
            'tenant_schema_error': "1. Run migrations: `python manage.py migrate_schemas`\n2. Check schema_context usage\n3. Verify tenant configuration",
            'permission_denied': "1. Review permission configuration\n2. Check HasFeaturePermission implementation\n3. Verify user roles",
            'attribute_error': f"1. Check if attribute exists on {error['match_groups'][0] if error.get('match_groups') else 'object'}\n2. Review recent code changes\n3. Add proper error handling",
            'import_error': "1. Install missing dependencies\n2. Check PYTHONPATH\n3. Verify module installation"
        }
        return fixes.get(error['type'], "Manual investigation required")
