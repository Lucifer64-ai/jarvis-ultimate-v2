# JARVIS Ultimate — Инсталятор для Windows

Полное руководство по установке JARVIS Ultimate v2.0.0 на Windows.

## 📦 Способы установки

| Способ | Описание | Требуется |
|--------|----------|-----------|
| **Готовый установщик (.exe)** | Полноценный установщик через Inno Setup | В Nothing (всё встроено) |
| **Установка из исходников (install.bat)** | Быстрая установка из репозитория | Python 3.10+, pip |
| **Установка через pip (setup.py)** | Стандартная установка Python-пакета | Python 3.10+, pip |

---

## Способ 1: Готовый установщик (рекомендуется)

### Сборка установщика (для разработчиков)

На машине разработчика (Windows):

```cmd
# 1. Клонируйте репозиторий
git clone https://github.com/Lucifer64-ai/jarvis-ultimate.git
cd jarvis-ultimate

# 2. Создайте виртуальное окружение
python -m venv venv
venv\Scripts\activate

# 3. Установите зависимости
pip install -r requirements.txt

# 4. Соберите всё (exe + установщик)
python build.py
```

**Результат:**
- Исполняемый файл: `dist\JARVIS\JARVIS.exe`
- Установщик: `installer\output\JARVIS_Ultimate_Setup_2.0.0.exe`
- Внутренний архив: `installer\output\JARVIS_internal.zip`

### Установка на целевой машине

1. Запустите `JARVIS_Ultimate_Setup_2.0.0.exe` от имени администратора
2. Следуйте шагам мастера установки
3. Выберите директорию установки (по умолчанию: `C:\Program Files\JARVIS Ultimate\`)
4. Настройте опциональные компоненты:
   - Ярлык на рабочем столе
   - Автозапуск с Windows
   - Режим чистого рабочего стола
5. После установки отредактируйте файл `.env` в папке установки:
   ```
   OPENAI_API_KEY=ваш_ключ_openai
   OLLAMA_BASE_URL=http://localhost:11434
   ```
6. Запустите JARVIS через ярлык на рабочем столе или в меню Пуск

---

## Способ 2: Установка из исходников (install.bat)

Для установки напрямую из кода репозитория:

```cmd
# 1. Клонируйте репозиторий
git clone https://github.com/Lucifer64-ai/jarvis-ultimate.git
cd jarvis-ultimate

# 2. Запустите инсталятор
install.bat
```

Скрипт `install.bat` выполнит:
- Копирование файлов в `C:\Program Files\JARVIS Ultimate\`
- Установку Python зависимостей через `pip install -r requirements.txt`
- Создание `.env` из `.env.example`
- Создание ярлыков (Рабочий стол, Меню Пуск)
- Настройку автозапуска
- Создание папок данных (`data`, `logs`, `plugins`, `models`, `backups`)

---

## Способ 3: Установка через pip (setup.py)

Для разработчиков и пользователей, предпочитающих pip:

```cmd
pip install .
```

После установки команда `jarvis` будет доступна в командной строке.

Для запуска с графическим интерфейсом:
```cmd
jarvis-gui
```

Для консольного режима:
```cmd
jarvis-console
```

---

## 📁 Структура после установки

```
C:\Program Files\JARVIS Ultimate\
├── JARVIS.exe              # Исполняемый файл (PyInstaller сборка)
├── main.py                 # Точка входа (для установки из исходников)
├── config.json             # Конфигурация приложения
├── .env.example            # Пример файла окружения
├── .env                    # Ваш файл с API ключами (создается при установке)
├── README.md               # Документация
├── requirements.txt        # Python зависимости
├── agents/                 # Агентная система (OpenJarvis стиль)
│   ├── base_agent.py
│   ├── agent_manager.py
│   ├── web_developer.py
│   ├── programmer.py
│   ├── data_analyst.py
│   ├── designer.py
│   ├── devops.py
│   ├── data_connectors.py  # Google Drive + локальные документы
│   ├── document_processor.py  # PDF, DOCX, TXT, CSV, JSON
│   ├── rag_system.py       # Семантический поиск (chromadb)
│   ├── agent_tools.py      # Инструменты агентов
│   ├── agent_memory.py     # Память агентов
│   └── subtask_decomposer.py  # Разбиение задач
├── core/                   # Ядро JARVIS
│   ├── brain.py
│   ├── config.py
│   ├── plugin_manager.py
│   └── ...
├── ai/                     # AI модули
├── voice/                  # Голосовые модули (TTS, распознавание)
├── ui/                     # Интерфейс (Qt, HUD)
├── modules/                # Системные модули
├── automation/             # Автоматизация
├── smart_home/             # Умный дом
├── data/                   # Пользовательские данные
├── logs/                   # Логи
├── plugins/                # Плагины
├── models/                 # ML модели
├── backups/                # Резервные копии
├── assets/                 # Ресурсы (иконки)
├── scripts/                # Вспомогательные скрипты
│   ├── setup_auto.py
│   ├── setup_models.py
│   ├── install_context_menu.py
│   └── uninstall_context_menu.py
└── _internal/              # Внутренние библиотеки PyInstaller
```

---

## 🔧 Настройка после установки

### 1. Настройка API ключей

Отредактируйте файл `.env` в папке установки:

```env
# Обязательно для работы с ChatGPT
OPENAI_API_KEY=sk-your-key-here

# Для локальных моделей (Ollama)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_DEFAULT_MODEL=llama3.2

# Для погоды
OPENWEATHER_API_KEY=your_key_here

# Для новостей
NEWS_API_KEY=your_key_here

# Для умного дома (Home Assistant)
HOME_ASSISTANT_URL=http://localhost:8123
HOME_ASSISTANT_TOKEN=your_token_here
```

### 2. Настройка Google Drive (опционально)

Для подключения Google Drive через агент `GoogleDriveConnector`:

1. Создайте проект в [Google Cloud Console](https://console.cloud.google.com/)
2. Включите Google Drive API
3. Создайте учетные данные OAuth 2.0 (Desktop App)
4. Сохраните как `config/google_credentials.json`
5. Установите в `.env`:
   ```
   GOOGLE_DRIVE_CREDENTIALS_PATH=config/google_credentials.json
   ```

### 3. Настройка Ollama (локальный LLM)

```cmd
# Установите Ollama с https://ollama.com
ollama pull llama3.2
```

JARVIS автоматически обнаружит Ollama на `localhost:11434`.

---

## 🗑️ Деинсталляция

### Через Панель управления

1. Откройте **Панель управления** → **Программы и компоненты**
2. Найдите **JARVIS Ultimate**
3. Нажмите **Удалить**

### Удаление вручную

Удаление также очистит:
- Реестр (автозапуск, настройки)
- Ассоциации файлов `.jarvis`
- Папки `data/`, `logs/`, `_internal/`

---

## 🔍 Устранение неполадок

| Проблема | Решение |
|----------|---------|
| Установщик не запускается | Запустите от имени администратора |
| Python не найден | Установите Python 3.10+ с https://python.org |
| Ошибка pip | Обновите: `python -m pip install --upgrade pip` |
| Не удается скачать _internal.zip | Проверьте интернет-соединение или положите `JARVIS_internal.zip` рядом с установщиком |
| JARVIS не запускается | Проверьте файл `.env` и наличие API ключей |
| Ошибка PyQt5 | Установите: `pip install PyQt5==5.15.10` |
| Ошибка chromadb | Установите: `pip install chromadb sentence-transformers` |
| Ошибка win32con | Установите: `pip install pywin32` |

---

## 📋 Системные требования

- **ОС:** Windows 10 / Windows 11 (64-bit)
- **Python:** 3.10+ (встроено в установщик PyInstaller)
- **ОЗУ:** минимум 4 ГБ, рекомендуется 8 ГБ+
- **Диск:** минимум 2 ГБ свободного места
- **Интернет:** требуется для загрузки компонентов и API запросов

---

## 🆘 Поддержка

- **GitHub Issues:** https://github.com/Lucifer64-ai/jarvis-ultimate/issues
- **Репозиторий:** https://github.com/Lucifer64-ai/jarvis-ultimate
- **Релизы:** https://github.com/Lucifer64-ai/jarvis-ultimate/releases

---

*JARVIS Ultimate v2.0.0 — AI-ассистент с агентной системой в стиле OpenJarvis*
