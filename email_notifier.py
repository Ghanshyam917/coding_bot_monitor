import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List

class EmailNotifier:
    def __init__(self, smtp_host: str, smtp_port: int, username: str, password: str):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password

    def send_error_notification(self, error: Dict, recipients: List[str]) -> bool:
        subject = f"[CRITICAL] {error['category']} - {error['type']}"
        html = self.format_error_email(error)
        return self._send_email(subject, html, recipients)

    def send_daily_digest(self, errors: List[Dict], stats: Dict, recipients: List[str]) -> bool:
        subject = "[Digest] Daily Error Summary"
        rows = "".join([
            f"<tr><td>{e['timestamp']}</td><td>{e['severity']}</td><td>{e['type']}</td><td>{e['category']}</td></tr>"
            for e in errors[:200]
        ])
        html = f"""
        <h2>Butterfly Log Monitor - Daily Digest</h2>
        <p>Total Errors Today: <b>{stats['today']['total_errors']}</b></p>
        <ul>
          <li>Critical: {stats['today']['critical']}</li>
          <li>High: {stats['today']['high']}</li>
          <li>GitHub Issues: {stats['today']['github_issues']}</li>
        </ul>
        <table border='1' cellpadding='6' cellspacing='0'>
          <thead><tr><th>Timestamp</th><th>Severity</th><th>Type</th><th>Category</th></tr></thead>
          <tbody>{rows}</tbody>
        </table>
        """
        return self._send_email(subject, html, recipients)

    def format_error_email(self, error: Dict) -> str:
        severity = error['severity']
        badge_color = {
            'CRITICAL': '#b71c1c',
            'HIGH': '#e65100',
            'MEDIUM': '#fbc02d',
            'LOW': '#2e7d32'
        }.get(severity, '#424242')
        html = f"""
        <div style='font-family:Arial, Helvetica, sans-serif'>
          <h2>🚨 Critical Error Detected</h2>
          <p><span style='background:{badge_color};color:#fff;padding:2px 6px;border-radius:4px'>{severity}</span>
          &nbsp; {error['category']} – {error['type']}</p>
          <pre style='background:#f6f8fa;padding:12px;border-radius:6px'>{error['line_content']}</pre>
          <p><b>Log Line:</b> {error['line_number']} &nbsp; • &nbsp; <b>Time:</b> {error['timestamp']}</p>
        </div>
        """
        return html

    def _send_email(self, subject: str, html: str, recipients: List[str]) -> bool:
        if not recipients:
            return False
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = self.username
        msg['To'] = ", ".join(recipients)
        part = MIMEText(html, 'html')
        msg.attach(part)
        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=20) as server:
                server.starttls()
                if self.username:
                    server.login(self.username, self.password)
                server.sendmail(self.username or 'monitor@local', recipients, msg.as_string())
            return True
        except Exception:
            return False
