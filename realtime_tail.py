import os
import time
from typing import Callable

class RealtimeLogTail:
    def __init__(self, file_path: str, callback: Callable):
        self.file_path = file_path
        self.callback = callback
        self.file = None
        self.inode = None

    def _open(self):
        self.file = open(self.file_path, 'r')
        self.inode = os.fstat(self.file.fileno()).st_ino
        self.file.seek(0, os.SEEK_END)

    def follow(self, sleep_sec: float = 0.2):
        self._open()
        while True:
            line = self.file.readline()
            if line:
                self.callback(line)
            else:
                time.sleep(sleep_sec)
                # detect rotation
                try:
                    if os.stat(self.file_path).st_ino != self.inode:
                        # rotated
                        try:
                            self.file.close()
                        except Exception:
                            pass
                        self._open()
                except FileNotFoundError:
                    time.sleep(1.0)

    def watch_directory(self, log_dir: str, pattern: str = ".log"):
        seen = {}
        while True:
            for name in os.listdir(log_dir):
                if not name.endswith(pattern):
                    continue
                path = os.path.join(log_dir, name)
                if path not in seen:
                    seen[path] = os.path.getsize(path)
                    # start a simple tail in a child thread
                    import threading
                    threading.Thread(target=RealtimeLogTail(path, self.callback).follow, daemon=True).start()
            time.sleep(1.0)
