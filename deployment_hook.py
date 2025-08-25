import os
from textwrap import dedent

class DeploymentIntegration:
    def __init__(self, config):
        self.config = config

    def register_systemd_service(self, workdir: str, user: str = "butterfly") -> str:
        service = dedent(f"""
[Unit]
Description=Butterfly Log Monitor
After=network.target postgresql.service

[Service]
Type=simple
User={user}
WorkingDirectory={workdir}
Environment="PYTHONPATH={os.path.dirname(workdir)}"
ExecStart=/usr/bin/python3 {workdir}/monitor.py --watch --config {workdir}/config.json
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
""")
        return service

    def dockerfile(self) -> str:
        return dedent('''        FROM python:3.11-slim
        WORKDIR /app
        COPY requirements.txt .
        RUN pip install -r requirements.txt
        COPY . .
        CMD ["python", "monitor.py", "--watch", "--config", "/config/config.json"]
        ''')

    def docker_compose(self) -> str:
        return dedent('''        version: '3.8'
        services:
          log-monitor:
            build: .
            volumes:
              - /var/log/butterfly:/logs:ro
              - ./config:/config:ro
            environment:
              - DB_HOST=postgres
              - DB_NAME=butterfly
            depends_on:
              - postgres
            restart: always
        ''')
