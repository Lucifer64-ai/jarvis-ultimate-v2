"""Правила брандмауэра Windows для JARVIS (порты 8765/8080 и exe)."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def check_firewall_rules() -> bool:
    """Быстрая проверка наличия правил брандмауэра (только Windows)."""
    if os.name != "nt":
        return True
    try:
        for name in ("JARVIS Ultimate WS 8765", "JARVIS Ultimate API 8080"):
            r = subprocess.run(
                ["netsh", "advfirewall", "firewall", "show", "rule", f"name={name}"],
                capture_output=True, text=True, timeout=8,
            )
            if r.returncode != 0:
                return False
        return True
    except Exception:
        return True


def add_firewall_rules(timeout: int = 90) -> dict:
    """Добавить правила брандмауэра (запускает PowerShell от администратора через UAC)."""
    if os.name != "nt":
        return {"status": "error", "message": "Только для Windows"}
    try:
        exe = sys.executable
        exe_ps = str(exe).replace("'", "''")
        ps = (
            "$ErrorActionPreference='Stop'; "
            "foreach ($n in @('JARVIS Ultimate','JARVIS Ultimate WS 8765','JARVIS Ultimate API 8080')) "
            "{ Remove-NetFirewallRule -DisplayName $n -ErrorAction SilentlyContinue }; "
            "New-NetFirewallRule -DisplayName 'JARVIS Ultimate' -Direction Inbound "
            "-Action Allow -Profile Private,Domain -Program '" + exe_ps + "' | Out-Null; "
            "New-NetFirewallRule -DisplayName 'JARVIS Ultimate WS 8765' -Direction Inbound "
            "-Action Allow -Profile Private,Domain -Protocol TCP -LocalPort 8765 | Out-Null; "
            "New-NetFirewallRule -DisplayName 'JARVIS Ultimate API 8080' -Direction Inbound "
            "-Action Allow -Profile Private,Domain -Protocol TCP -LocalPort 8080 | Out-Null; "
            "Write-Output 'OK'"
        )
        script_path = Path(tempfile.gettempdir()) / "jarvis_firewall_rules.ps1"
        script_path.write_text(ps, encoding="utf-8-sig")
        sp = str(script_path).replace("'", "''")
        cmd = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
            f"Start-Process powershell -Verb RunAs -Wait -ArgumentList "
            f"'-NoProfile','-ExecutionPolicy','Bypass','-File','{sp}'",
        ]
        subprocess.run(cmd, timeout=timeout)
        return {"status": "ok", "message": "Правила брандмауэра добавлены (если UAC подтверждён)."}
    except Exception as e:
        return {"status": "error", "message": f"Не удалось добавить правило: {e}"}
