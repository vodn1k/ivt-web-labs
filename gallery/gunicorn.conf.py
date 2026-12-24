"""© 2026 Каменский Ярослав Владиславович. Persistent runtime paths."""
import os
from pathlib import Path

bind = f"{os.environ.get('BIND_HOST', '0.0.0.0')}:{os.environ.get('PORT', '8080')}"
workers = 1
threads = 4
timeout = 30
control_socket_disable = True
worker_tmp_dir = str(Path(os.environ.get("RUNTIME_DIR", Path(__file__).parent / ".runtime")).resolve())
Path(worker_tmp_dir).mkdir(parents=True, exist_ok=True)
