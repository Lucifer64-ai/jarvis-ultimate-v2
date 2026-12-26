#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JARVIS Ultimate - Setup.py для установки через pip
Альтернативный способ установки вместо PyInstaller + Inno Setup

Использование:
    pip install .
    или
    python setup.py install
"""

from setuptools import setup, find_packages
from pathlib import Path

# Читаем README для длинного описания
readme_path = Path(__file__).parent / "README.md"
long_description = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""

# Читаем requirements
requirements_path = Path(__file__).parent / "requirements.txt"
install_requires = []
if requirements_path.exists():
    for line in requirements_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("-"):
            # Пропускаем комментарии и опциональные зависимости
            if not line.startswith("#"):
                install_requires.append(line)

data_files = [
    ("", ["config.json", ".env.example", "requirements.txt", "README.md"]),
]
asset_files = [
    f"assets/{name}"
    for name in ("jarvis.svg", "jarvis.png", "jarvis.ico")
    if (Path(__file__).parent / "assets" / name).is_file()
]
if asset_files:
    data_files.append(("assets", asset_files))

# Убираем build-зависимости из install_requires (они не нужны для runtime)
build_packages = {"pyinstaller", "setuptools", "wheel"}
install_requires = [r for r in install_requires if not any(
    bp in r.lower() for bp in build_packages
)]

setup(
    name="jarvis-ultimate",
    version="2.0.0",
    description="JARVIS Ultimate - Полнофункциональный AI-ассистент с агентами, памятью и контролем системы",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="JARVIS Team",
    author_email="team@jarvis-ultimate.ai",
    url="https://github.com/Lucifer64-ai/jarvis-ultimate",
    project_urls={
        "Bug Tracker": "https://github.com/Lucifer64-ai/jarvis-ultimate/issues",
        "Documentation": "https://github.com/Lucifer64-ai/jarvis-ultimate/wiki",
        "Source Code": "https://github.com/Lucifer64-ai/jarvis-ultimate",
    },
    license="MIT",
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Operating System :: Microsoft :: Windows :: Windows 10",
        "Operating System :: Microsoft :: Windows :: Windows 11",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: Communications :: Chat",
        "Topic :: Scientific/Engineering :: Artificial Intelligence",
        "Topic :: System :: Systems Administration",
    ],
    python_requires=">=3.10",
    install_requires=install_requires,
    py_modules=["main"],
    
    # Все пакеты проекта
    packages=find_packages(
        where=".",
        include=[
            "agents*",
            "ai*",
            "core*",
            "voice*",
            "ui*",
            "modules*",
            "automation*",
            "smart_home*",
            "mobile*",
            "hardware*",
            "scripts*",
            "hud*",
        ],
        exclude=[
            "tests*",
            "build*",
            "installer*",
            "dist*",
            "venv*",
            ".git*",
            "__pycache__*",
        ],
    ),
    
    # package_dir для корневой структуры
    package_dir={
        "agents": "agents",
        "ai": "ai",
        "core": "core",
        "voice": "voice",
        "ui": "ui",
        "modules": "modules",
        "automation": "automation",
        "smart_home": "smart_home",
        "mobile": "mobile",
        "hardware": "hardware",
        "scripts": "scripts",
        "hud": "hud",
    },
    
    # Включить не-Python файлы в пакеты
    package_data={
        "agents": ["*.json", "*.md"],
        "ai": ["*.json", "*.md"],
        "core": ["*.json", "*.md"],
        "voice": ["*.json", "*.md"],
        "ui": ["*.json", "*.md", "*.ui", "*.qss"],
        "modules": ["*.json", "*.md"],
        "": ["*.json", "*.md", "*.txt", "*.env", "*.ico", "*.png", "*.jpg"],
    },
    include_package_data=True,
    
    # Точки входа (командные строки)
    entry_points={
        "console_scripts": [
            "jarvis=main:main",
            "jarvis-console=main:main",
        ],
        "gui_scripts": [
            "jarvis-gui=main:main",
        ],
    },
    
    # Данные для установки (вне пакетов)
    data_files=data_files,
    
    # ZIP-safe (False, так как есть данные и ресурсы)
    zip_safe=False,
    
    # Ключевые слова для PyPI
    keywords=[
        "jarvis", "ai", "assistant", "voice", "automation",
        "openai", "ollama", "tts", "speech-recognition", "agents",
        "rag", "smart-home", "system-control", "windows"
    ],
)
