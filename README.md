# 🤖 JARVIS Ultimate v2.0

**Полнофункциональный AI-ассистент с возможностями обучения**

JARVIS Ultimate — это продвинутый AI-ассистент, вдохновлённый Джарвисом из "Железного человека". Он сочетает голосовое управление, компьютерное зрение, автоматизацию браузера и интеграцию с популярными сервисами.

## 🚀 Новые возможности v2.0

### 🧠 AI и машинное обучение
- **Vision Module** — анализ скриншотов через GPT-4V, распознавание объектов и текста на экране
- **Pixel Eyes** — GUI автоматизация для игр и приложений без API (OCR + template matching)
- **Hybrid Intent System** — быстрые локальные правила + AI fallback для сложных запросов
- **Sub-Agent Orchestration** — управление подзадачами через других агентов
- **AI Game / Desktop Agent** — ИИ-агент следит за экраном и управляет мышью/клавиатурой
  (цикл «скриншот → решение LLM vision → действие pyautogui»). Команды: «играй в <задачу>»,
  «статус игры», «останови игру»; по умолчанию требует подтверждения («подтвердить»/«отмена»).
  Работает **полностью офлайн**: локальная GGUF-модель (llama.cpp) + OCR-элементы экрана;
  облачный vision — опционально, только если задан `OPENAI_API_KEY`.
- **Обучение команд** — «научись команде <фраза> = <категория>», «создай алиас <алиас> = <команда>»,
  «статус обучения», «анализ паттернов» (AdaptiveMLEngine, PatternRecognizer, UserProfile)
- **Характер J.A.R.V.I.S.** (`ai/jarvis_persona.py`): единый few-shot промпт для всех LLM,
  фирменные реплики («Слушаю, Сэр», «Готово, Сэр», «Всегда к вашим услугам, Сэр»),
  приветствие при старте, доклад «доложи обстановку», утренний и вечерний доклады,
  алерты в стиле Джарвиса (нагрузка/батарея/диск) с антиспам-кулдауном.

### 🎤 Голосовое управление
- **Wake Word Detection** — активация по голосовой команде "Привет, Джарвис"
- **Streaming TTS** — потоковый синтез речи с началом воспроизведения до завершения генерации
- **Голос J.A.R.V.I.S. (оффлайн)** — Piper TTS с британским мужским голосом (`en_GB-alan-medium`)
  и русским мужским (`ru_RU-dmitri-medium`); голос выбирается по `voice.language`.
  Модели скачиваются командой `python scripts/setup_models.py` (или `python -m piper.download_voices en_GB-alan-medium --download-dir models/tts`).
  Сообщения озвучиваются асинхронно в фоне, не блокируя окно и команды.
- **Поддержка OpenAI Whisper** — точное распознавание речи

### 🌐 Автоматизация
- **Browser Automation** — управление браузером через Playwright (поиск, заполнение форм, клики)
- **Confirmation Shell** — безопасное выполнение опасных команд с голосовым подтверждением
- **System Control** — управление громкостью, приложениями, окнами, файлами

### 📊 Мониторинг
- **Live Dashboard** — веб-панель мониторинга в реальном времени (CPU, RAM, Disk, Network)
- **WebSocket Server** — подключение мобильного приложения через QR-код; постоянное
  соединение (долгоживущий токен устройства, автопереподключение, heartbeat)
- **Mobile API (порт 8080)** — задачи, push-доклады на телефон («Сэр, браузер запущено»)
- **Сохранение запросов/задач** — `core/task_store.py` → `data/tasks.json`; команды
  «мои задачи», «список задач», «последние запросы»
- **System Metrics** — отслеживание производительности системы

### 🔌 Интеграции
- **Gmail** — отправка и чтение email
- **Google Calendar** — создание и управление событиями
- **Slack** — отправка сообщений и управление каналами
- **Notion** — создание и поиск страниц
- **Smart Home** — интеграция с Home Assistant

## 📦 Установка

### Требования
- Python 3.10+
- Windows 10/11 (основная платформа)
- API-ключи **не требуются**: ИИ (llama.cpp GGUF), голос (Piper) и агент работают офлайн.
  `OPENAI_API_KEY` нужен только если вы сознательно хотите облачный fallback.

### Быстрая установка

```bash
# Клонирование репозитория
git clone https://github.com/Lucifer64-ai/jarvis-ultimate-v2.git
cd jarvis-ultimate-v2

# Создание виртуального окружения
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Установка зависимостей
pip install -r requirements.txt

# Установка Playwright для автоматизации браузера
playwright install chromium

# Скачивание офлайн-моделей: голос Piper, локальная LLM (GGUF), OCR/wake-word
python scripts/setup_models.py

# Настройка переменных окружения (опционально, только для облачных функций)
cp .env.example .env
```

### Запуск

```bash
python main.py
```

## 🎯 Использование

### Голосовые команды

**Базовые:**
- "Привет, Джарвис" — активация
- "Который час?" — время
- "Какая сегодня дата?" — дата
- "Как погода?" — прогноз погоды
- "Покажи новости" — последние новости

**Управление системой:**
- "Громче" / "Тише" — громкость
- "Выключи звук" / "Включи звук" — мут
- "Ярче" / "Темнее" — яркость экрана
- "Выключи монитор" — выключить экран
- "Сверни все окна" — показать рабочий стол
- "Список процессов" — запущенные процессы
- "Убей процесс Chrome" — завершить процесс
- "Мой IP" — внешний IP адрес
- "Очисти DNS" — сброс DNS кэша
- "Пропингуй google.com" — пинг хоста
- "Батарея" — статус батареи
- "Системная информация" — полные спеки ПК
- "Скриншот" — снимок экрана
- "Автозапуск включи" — добавить в автозагрузку
- "Перезагрузи компьютер" — рестарт
- "Выключи компьютер" — выключение

**Управление приложениями:**
- "Открой [приложение]" — запуск приложения
- "Закрой [приложение]" — закрытие приложения

**Файлы и папки:**
- "Создай папку [имя]" — создание папки
- "Удали файл [путь]" — удаление файла
- "Найди файл [имя]" — поиск файлов

### Текстовый режим
Введите команды напрямую в консоли JARVIS.

## ⚙️ Конфигурация

Основные настройки в `config.json`:
- `ai.provider` — `local` (по умолчанию, офлайн через llama.cpp), `ollama`, `openai`
- `ai.llama_cpp.model_path` — путь к GGUF-модели; при `n_gpu_layers: "auto"` и
  `n_threads: "auto"` слои GPU/потоки подбираются под железо (`ai/hardware_profile.py`)
- В собранном установщике/приложении модель **уже включена** (в `_internal/models/llm`);
  модель для сборки выбирается при ручном запуске workflow `Build JARVIS Installer`
  (параметр `llm_model`, по умолчанию `qwen2.5-7b`, ~4.7 ГБ). Отдельно скачивать не нужно.
- `ai.llama_cpp.max_ram_gb` — бюджет RAM под модель; `python scripts/setup_models.py --llm qwen2.5-14b` (для ручной установки)
- `ai.llama_cpp.cpu_only: true` — не использовать VRAM вообще (0 слоёв на GPU, видеокарта остаётся
  свободной; модель считает CPU i7-14700). Уберите/поставьте `false` для ускорения на GPU.
- `ai.llama_cpp.lazy_load: true` — модель не висит в RAM постоянно, грузится при первом запросе.
- `gaming_mode.*` — **игровой (экономичный) режим**: команды «игровой режим» / «режим игры» /
  «тихий режим» / «не мешай». JARVIS **остаётся на связи** (голос, HUD, чат работают), но
  переходит в лёгкий профиль: меньше потоков (`n_threads`), короче контекст (`n_ctx`),
  короче история; опционально — модель поменьше (`small_model_path`). Тяжёлый фон
  (мониторинг, проактивные уведомления, ИИ-агент) приостанавливается. «Обычный режим» возвращает всё.
  Для полного отключения (как раньше) — `unload_llm: true`, `pause_voice: true`, `pause_hud: true`.
- `game_agent.enabled/require_confirmation/max_steps` — настройки ИИ-агента
- `ai.model` — модель (gpt-4, llama3.2, etc.)
- `voice.enabled` — включить голос
- `voice.language` — язык (ru-RU, en-US)
- `ui.theme` — тема (dark, light)
- `smart_home.enabled` — умный дом

Переменные окружения в `.env`:
```
OPENAI_API_KEY=your_key_here
OPENWEATHER_API_KEY=your_key_here
NEWS_API_KEY=your_key_here
```

## 🏗️ Сборка установщика Windows

Иконки для Windows и Android уже включены в репозиторий в стиле голограммы
J.A.R.V.I.S.: `assets/jarvis.ico`, `assets/jarvis.png` и PNG/adaptive icon XML
в `mobile-app/android/app/src/main/res`.

### Требования для сборки
- Python 3.10+
- PyInstaller (`pip install pyinstaller`)
- Inno Setup 6+ (https://jrsoftware.org/isdl.php)
- UPX (опционально, для сжатия)

### Автоматическая сборка

```bash
# Полная сборка (exe + installer)
python build.py

# Только исполняемый файл
python build.py --only-exe

# Только установщик (требует готовый exe)
python build.py --only-installer

# Отладочная сборка
python build.py --debug

# Без создания установщика
python build.py --skip-installer
```

Результат:
- `dist/JARVIS/JARVIS.exe` — исполняемый файл
- `installer/output/JARVIS_Ultimate_Setup_2.0.0.exe` — установщик Windows

## 📁 Структура проекта

```
jarvis-ultimate/
├── main.py                 # Точка входа
├── config.json             # Конфигурация
├── requirements.txt        # Зависимости
├── build.py                # Скрипт сборки
├── .env.example           # Пример переменных окружения
├── core/                  # Ядро (brain, websocket, config)
├── modules/               # Модули системы
├── ai/                    # AI модули (vision, wake word, etc.)
├── ui/                    # Интерфейс (HUD, main window)
├── voice/                 # Голосовые модули
├── automation/            # Автоматизация (macros, scheduler)
├── smart_home/            # Умный дом
├── mobile/                # Мобильное приложение
├── hardware/              # Железо (Arduino, сервы)
├── installer/             # Inno Setup скрипты
└── build/                 # PyInstaller spec и version info
```

## 🔧 Разработка

### Запуск тестов
```bash
pytest tests/
```

### Линтинг
```bash
flake8 .
black .
```

## 📄 Лицензия

MIT License — см. файл [LICENSE](other/no_extension/LICENSE)

## 🤝 Поддержка

- Issues: https://github.com/Lucifer64-ai/jarvis-ultimate/issues
- Discussions: https://github.com/Lucifer64-ai/jarvis-ultimate/discussions

---

Сделано с ❤️ для сообщества AI-энтузиастов