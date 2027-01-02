"""Корректный перезапуск JARVIS (для применения обновлений с GitHub)."""

import os
import subprocess
import sys
from pathlib import Path


def restart_self(delay: float = 2.0) -> bool:
    """Запустить новый экземпляр JARVIS с задержкой, чтобы старый успел освободить mutex."""
    try:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable] + list(sys.argv[1:])
        else:
            script = Path(sys.argv[0]).resolve()
            cmd = [sys.executable, str(script)] + list(sys.argv[1:])
        env = dict(os.environ)
        env["JARVIS_RESTART_DELAY"] = str(max(0.5, float(delay)))
        kwargs = {"env": env, "cwd": os.getcwd(), "close_fds": True}
        if os.name == "nt":
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
            )
        subprocess.Popen(cmd, **kwargs)
        return True
    except Exception:
        return False
