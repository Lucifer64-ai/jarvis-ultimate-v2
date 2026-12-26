"""
JARVIS Hardware Profile — автоподбор настроек локальной LLM под железо.

Определяет CPU (ядра), RAM, GPU/VRAM (NVIDIA через nvidia-smi, иначе эвристики)
и рекомендует: модель какого размера потянет, сколько слоёв вынести на GPU
(n_gpu_layers), число потоков и контекст.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Dict, Optional

try:
    import psutil
except ImportError:
    psutil = None


# Каталог локальных моделей: имя -> (файл, примерный размер ГБ, качество/назначение)
MODEL_CATALOG: Dict[str, Dict] = {
    "qwen2.5-0.5b": {
        "file": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf",
        "size_gb": 0.49,
        "label": "Qwen2.5-0.5B (очень лёгкая, для слабых ПК)",
    },
    "qwen2.5-1.5b": {
        "file": "qwen2.5-1.5b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf",
        "size_gb": 1.0,
        "label": "Qwen2.5-1.5B (быстрая, лёгкая)",
    },
    "qwen2.5-7b": {
        "file": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "size_gb": 4.7,
        "label": "Qwen2.5-7B (целиком в 8 ГБ VRAM)",
    },
    "qwen2.5-14b": {
        "file": "qwen2.5-14b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/main/Qwen2.5-14B-Instruct-Q4_K_M.gguf",
        "size_gb": 9.0,
        "label": "Qwen2.5-14B (лучший баланс для RTX 4060 8GB + 20GB RAM)",
    },
    "qwen2.5-32b": {
        "file": "qwen2.5-32b-instruct-q4_k_m.gguf",
        "url": "https://huggingface.co/bartowski/Qwen2.5-32B-Instruct-GGUF/resolve/main/Qwen2.5-32B-Instruct-Q4_K_M.gguf",
        "size_gb": 19.8,
        "label": "Qwen2.5-32B (умная, в основном CPU, ~6-12 ток/с)",
    },
}


def _run(cmd, timeout=6) -> Optional[str]:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None


def detect_vram_gb() -> Dict:
    """Определить GPU и VRAM (ГБ). NVIDIA — через nvidia-smi."""
    info = {"gpu_name": None, "vram_gb": None, "vendor": None}
    smi = shutil.which("nvidia-smi")
    if smi:
        out = _run([smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
        if out:
            for line in out.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 2:
                    try:
                        vram_mb = float(parts[1])
                        info["gpu_name"] = parts[0]
                        info["vram_gb"] = round(vram_mb / 1024.0, 1)
                        info["vendor"] = "nvidia"
                        break
                    except ValueError:
                        pass
    return info


def detect_ram_gb() -> float:
    if psutil is not None:
        try:
            return round(psutil.virtual_memory().total / (1024 ** 3), 1)
        except Exception:
            pass
    return 0.0


def detect_cpu_cores() -> Dict:
    logical = os.cpu_count() or 4
    # P-ядра Intel: примерно половина потоков; для llama.cpp берём ~логические/2
    return {
        "logical": logical,
        "recommended_threads": max(2, min(logical, logical // 2 if logical >= 8 else logical)),
    }


def get_profile() -> Dict:
    """Собрать профиль железа."""
    gpu = detect_vram_gb()
    ram = detect_ram_gb()
    cpu = detect_cpu_cores()
    return {
        "status": "ok",
        "cpu_logical": cpu["logical"],
        "recommended_threads": cpu["recommended_threads"],
        "ram_gb": ram,
        "gpu": gpu,
    }


# Примерное число слоёв (transformer blocks) для моделей каталога
MODEL_LAYERS = {
    "qwen2.5-0.5b": 24,
    "qwen2.5-1.5b": 28,
    "qwen2.5-7b": 28,
    "qwen2.5-14b": 48,
    "qwen2.5-32b": 64,
}


def recommend(model_key: Optional[str] = None, ram_budget_gb: Optional[float] = None,
              cpu_only: bool = False) -> Dict:
    """Рекомендация конфигурации под железо (модель, n_gpu_layers, n_ctx, потоки).

    ram_budget_gb — сколько оперативной памяти готово отдать под модель
    (по умолчанию — вся доступная). Модель выбирается так, чтобы её файл
    занимал не более ~70% бюджета (остальное на КВ-кэш/систему).
    cpu_only=True — не использовать VRAM вообще (0 слоёв на GPU, GPU свободен).
    """
    p = get_profile()
    vram = p["gpu"].get("vram_gb") or 0.0
    ram = p["ram_gb"]
    budget = ram_budget_gb if (ram_budget_gb and ram_budget_gb > 0) else ram
    threads = p["recommended_threads"]
    if cpu_only:
        # На CPU даём больше потоков (P-ядра + часть E-ядер)
        threads = max(2, min(p["cpu_logical"], max(4, p["cpu_logical"] - 2)))

    if model_key and model_key in MODEL_CATALOG:
        best = model_key
    else:
        usable = budget * 0.7
        # от самой крупной к самой маленькой
        candidates = sorted(MODEL_CATALOG.items(), key=lambda kv: kv[1]["size_gb"], reverse=True)
        best = "qwen2.5-0.5b"
        for key, info in candidates:
            if info["size_gb"] <= usable:
                best = key
                break

    model_gb = MODEL_CATALOG[best]["size_gb"]
    layers = MODEL_LAYERS.get(best, 40)
    # Резерв VRAM на KV-кэш/оверхед
    avail = 0.0 if cpu_only else max(0.0, vram - 1.5)
    if cpu_only:
        n_gpu_layers = 0
    elif avail >= model_gb:
        n_gpu_layers = -1  # все слои на GPU
    elif avail > 0 and vram > 0:
        ratio = avail / model_gb
        if ratio < 0.15:
            n_gpu_layers = 0
        else:
            n_gpu_layers = max(1, min(layers, int(layers * ratio)))
    else:
        n_gpu_layers = 0

    n_ctx = 8192 if (ram >= 32 and vram >= 6) else 4096

    return {
        "status": "ok",
        "profile": p,
        "recommended_model": best,
        "model_info": MODEL_CATALOG.get(best),
        "settings": {
            "n_gpu_layers": n_gpu_layers,
            "n_threads": threads,
            "n_ctx": n_ctx,
        },
        "note": (
            f"Модель {best} ({model_gb:.1f} ГБ): "
            + ("все слои на GPU" if n_gpu_layers == -1 else
               f"{n_gpu_layers} слоёв на GPU, остальное на CPU")
        ),
    }


def estimate_layers_for_model(model_path: str, vram_gb: float) -> int:
    """Оценить число слоёв на GPU исходя из размера модели и VRAM.

    Упрощённая эвристика: на GPU отдаём столько слоёв, чтобы модель+контекст
    помещались в ~85% VRAM. При малом VRAM/большой модели — 0 (CPU).
    """
    from pathlib import Path

    if vram_gb <= 0:
        return 0
    p = Path(model_path)
    if not p.exists():
        return 0
    size_gb = p.stat().st_size / (1024 ** 3)
    # 1.5 ГБ резерв на KV-кэш/оверхед
    avail = max(0.0, vram_gb - 1.5)
    if size_gb <= avail:
        return -1  # все слои
    # Часть слоёв: пропорционально доступной VRAM
    ratio = avail / size_gb
    if ratio < 0.15:
        return 0
    return max(1, int(40 * ratio))


def print_profile():
    import json
    print(json.dumps(recommend(), ensure_ascii=False, indent=2))


__all__ = [
    "MODEL_CATALOG", "get_profile", "recommend",
    "estimate_layers_for_model", "detect_vram_gb", "print_profile",
]
