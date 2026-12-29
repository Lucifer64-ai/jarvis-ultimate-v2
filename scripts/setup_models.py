"""
Скрипт загрузки моделей для JARVIS
Whisper и Vosk модели для распознавания речи
"""

import os
import sys
import urllib.request
import zipfile
import shutil
from pathlib import Path

# Запуск как `python scripts/setup_models.py`: корень проекта должен быть в sys.path,
# иначе `from ai import hardware_profile` не найдётся (sys.path[0] = scripts/).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Windows-консоль (cp1252) не умеет печатать эмодзи — переключаем вывод в UTF-8
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def download_file(url: str, dest: str, desc: str = ""):
    """Скачивание файла с прогрессом."""
    print(f"📥 Загрузка {desc or url}...")

    def progress_hook(block_num, block_size, total_size):
        downloaded = block_num * block_size
        if total_size > 0:
            percent = min(100, downloaded * 100 / total_size)
            mb_downloaded = downloaded / (1024 * 1024)
            mb_total = total_size / (1024 * 1024)
            print(f"\r   Прогресс: {percent:.1f}% ({mb_downloaded:.1f}/{mb_total:.1f} MB)", end="")

    try:
        urllib.request.urlretrieve(url, dest, progress_hook)
        print(f"\n✅ Загружено: {dest}")
        return True
    except Exception as e:
        print(f"\n❌ Ошибка загрузки: {e}")
        return False


def setup_whisper():
    """Загрузка моделей Whisper."""
    print("\n" + "=" * 60)
    print("🎤 НАСТРОЙКА WHISPER")
    print("=" * 60)

    try:
        import whisper
        print("✅ Whisper уже установлен")

        # Загрузка моделей
        models = ["base", "small", "medium"]

        for model_name in models:
            print(f"\n📦 Загрузка модели Whisper '{model_name}'...")
            try:
                model = whisper.load_model(model_name)
                print(f"✅ Модель '{model_name}' загружена")
            except Exception as e:
                print(f"⚠️  Ошибка загрузки модели '{model_name}': {e}")

        return True
    except ImportError:
        print("❌ Whisper не установлен")
        print("   Установите: pip install openai-whisper")
        return False


def setup_vosk():
    """Загрузка моделей Vosk."""
    print("\n" + "=" * 60)
    print("🎤 НАСТРОЙКА VOSK")
    print("=" * 60)

    try:
        from vosk import Model
        print("✅ Vosk уже установлен")
    except ImportError:
        print("❌ Vosk не установлен")
        print("   Установите: pip install vosk")
        return False

    # Создаём папку для моделей
    models_dir = Path("models/vosk")
    models_dir.mkdir(parents=True, exist_ok=True)

    # Модели для загрузки
    vosk_models = {
        "ru": {
            "name": "vosk-model-small-ru-0.22",
            "url": "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip",
            "size": "45 MB"
        },
        "ru_large": {
            "name": "vosk-model-ru-0.42",
            "url": "https://alphacephei.com/vosk/models/vosk-model-ru-0.42.zip",
            "size": "1.8 GB"
        },
        "en": {
            "name": "vosk-model-small-en-us-0.15",
            "url": "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
            "size": "40 MB"
        }
    }

    print("\n📦 Доступные модели Vosk:")
    for key, model in vosk_models.items():
        print(f"   • {key}: {model['name']} ({model['size']})")

    # Загружаем русскую маленькую модель по умолчанию
    model_key = "ru"
    model_info = vosk_models[model_key]
    model_path = models_dir / model_info["name"]

    if model_path.exists():
        print(f"\n✅ Модель {model_info['name']} уже загружена")
        return True

    # Скачивание
    zip_path = models_dir / f"{model_info['name']}.zip"

    if download_file(model_info["url"], str(zip_path), model_info["name"]):
        # Распаковка
        print(f"\n📦 Распаковка {model_info['name']}...")
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(models_dir)

            # Удаляем zip
            zip_path.unlink()
            print(f"✅ Модель {model_info['name']} распакована")

            # Проверяем загрузку
            try:
                model = Model(str(model_path))
                print(f"✅ Модель успешно загружается")
                return True
            except Exception as e:
                print(f"⚠️  Ошибка загрузки модели: {e}")
                return False
        except Exception as e:
            print(f"❌ Ошибка распаковки: {e}")
            return False

    return False


def setup_wake_word():
    """Настройка wake word."""
    print("\n" + "=" * 60)
    print("🔊 НАСТРОЙКА WAKE WORD")
    print("=" * 60)

    # Создаём конфигурацию wake word
    config = {
        "enabled": True,
        "wake_word": "джарвис",
        "alternative_words": ["jarvis", "джар"],
        "sensitivity": 0.5,
        "timeout": 2.0,
        "model": "pocketsphinx",
        "language": "ru-RU"
    }

    # Сохраняем конфигурацию
    config_dir = Path("config")
    config_dir.mkdir(exist_ok=True)

    import json
    config_path = config_dir / "wake_word.json"

    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    print(f"✅ Конфигурация wake word сохранена: {config_path}")
    print(f"   Wake word: {config['wake_word']}")
    print(f"   Альтернативы: {', '.join(config['alternative_words'])}")
    print(f"   Чувствительность: {config['sensitivity']}")

    return True


def download_piper_voice(voice_name: str, models_dir: Path) -> bool:
    """Скачать голос Piper с HuggingFace (onnx + onnx.json)."""
    parts = voice_name.split("-")
    if len(parts) < 3:
        print(f"⚠️ Неверное имя голоса: {voice_name}")
        return False
    lang_code, voice, quality = parts[0], parts[1], "-".join(parts[2:])
    lang_family = lang_code.split("_")[0].lower()
    base = (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
        f"{lang_family}/{lang_code}/{voice}/{quality}/"
    )
    models_dir.mkdir(parents=True, exist_ok=True)
    ok = True
    for ext in (".onnx", ".onnx.json"):
        url = f"{base}{voice_name}{ext}?download=true"
        dest = models_dir / f"{voice_name}{ext}"
        if dest.exists() and dest.stat().st_size > 0:
            print(f"✅ Уже есть: {dest.name}")
            continue
        if not download_file(url, str(dest), f"{voice_name}{ext}"):
            ok = False
    return ok


def setup_tts():
    """Загрузка голосов Piper TTS (британский мужской + русский мужской)."""
    print("\n" + "=" * 60)
    print("🔊 НАСТРОЙКА PIPER TTS (ГОЛОС J.A.R.V.I.S.)")
    print("=" * 60)

    try:
        import piper  # noqa: F401
        print("✅ piper-tts уже установлен")
    except ImportError:
        print("⚠️  piper-tts не установлен (pip install piper-tts)")
        print("   Голос можно будет воспроизвести через CLI, если он установлен отдельно")

    models_dir = Path("models/tts")
    # en_GB-alan-medium — британский мужской голос, ближе всего к манере Джарвиса
    # ru_RU-dmitri-medium — русский мужской голос для ответов на русском
    voices = [
        "en_GB-alan-medium",
        "ru_RU-dmitri-medium",
        "ru_RU-ruslan-medium",
        "ru_RU-denis-medium",
        "ru_RU-irina-medium",
    ]
    results = []
    for v in voices:
        results.append(download_piper_voice(v, models_dir))
    results.append(setup_silero())

    if any(results):
        print(f"\n✅ Голоса Piper сохранены в {models_dir}")
        return True
    print("\n⚠️  Не удалось скачать голоса Piper (нет сети?)")
    return False


def setup_silero():
    """Загрузка нейроголоса Silero TTS v5 (русский, ~147 МБ)."""
    print("\n" + "=" * 60)
    print("🗣️  НАСТРОЙКА SILERO TTS (нейроголос)")
    print("=" * 60)
    dest_dir = Path("models/tts/silero")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "v5_6_ru.pt"
    if dest.exists() and dest.stat().st_size > 100 * 1024 * 1024:
        print(f"✅ Модель уже загружена: {dest}")
        return True
    url = "https://models.silero.ai/models/tts/ru/v5_6_ru.pt"
    ok = download_file(url, str(dest), "Silero TTS v5_6_ru (~147 МБ)")
    if ok:
        print(f"✅ Silero TTS сохранена: {dest}")
    return ok


def setup_llm(model_key: str = None):
    """Загрузка локальной GGUF-модели (офлайн-ИИ для чата и агента).

    Модель подбирается по железу (ai/hardware_profile.py) или указывается
    вручную: python scripts/setup_models.py --llm qwen2.5-14b
    """
    print("\n" + "=" * 60)
    print("🧠 НАСТРОЙКА ЛОКАЛЬНОЙ LLM (llama.cpp, офлайн)")
    print("=" * 60)

    try:
        import llama_cpp  # noqa: F401
        print("✅ llama-cpp-python уже установлен")
    except ImportError:
        print("⚠️  llama-cpp-python не установлен")
        print("   RTX 4060 и др. NVIDIA: pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121")
        print("   Только CPU: pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu")

    try:
        from ai import hardware_profile as hp
    except Exception:
        hp = None

    models_dir = Path("models/llm")
    models_dir.mkdir(parents=True, exist_ok=True)

    # модель можно передать аргументом --llm или переменной окружения JARVIS_LLM_MODEL
    chosen = model_key or os.getenv("JARVIS_LLM_MODEL") or None
    if chosen:
        chosen = chosen.strip()
    print(f"🎯 Выбор модели: {chosen or 'авто (по железу)'}")
    if not chosen and hp is not None:
        try:
            import json
            cfg = json.load(open("config.json", encoding="utf-8")) if Path("config.json").exists() else {}
            llama_cfg = (cfg.get("ai", {}).get("llama_cpp", {}) or {})
            budget = llama_cfg.get("max_ram_gb")
            cpu_only = bool(llama_cfg.get("cpu_only", False))
            rec = hp.recommend(ram_budget_gb=budget, cpu_only=cpu_only)
            chosen = rec["recommended_model"]
            print(f"🖥️  Профиль: {rec['profile']}")
            print(f"💡 Рекомендация: {rec['note']} | {rec['settings']}")
        except Exception as e:
            print(f"⚠️  Не удалось подобрать модель по железу: {e}")

    if hp is None:
        # fallback-каталог, если ai.hardware_profile недоступен
        hp_catalog = {
            "qwen2.5-0.5b": {"file": "qwen2.5-0.5b-instruct-q4_k_m.gguf", "url": "https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf", "size_gb": 0.49},
            "qwen2.5-1.5b": {"file": "qwen2.5-1.5b-instruct-q4_k_m.gguf", "url": "https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf", "size_gb": 1.0},
            "qwen2.5-7b": {"file": "qwen2.5-7b-instruct-q4_k_m.gguf", "url": "https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF/resolve/main/Qwen2.5-7B-Instruct-Q4_K_M.gguf", "size_gb": 4.7},
            "qwen2.5-14b": {"file": "qwen2.5-14b-instruct-q4_k_m.gguf", "url": "https://huggingface.co/bartowski/Qwen2.5-14B-Instruct-GGUF/resolve/main/Qwen2.5-14B-Instruct-Q4_K_M.gguf", "size_gb": 9.0},
            "qwen2.5-32b": {"file": "qwen2.5-32b-instruct-q4_k_m.gguf", "url": "https://huggingface.co/bartowski/Qwen2.5-32B-Instruct-GGUF/resolve/main/Qwen2.5-32B-Instruct-Q4_K_M.gguf", "size_gb": 19.8},
        }
    else:
        hp_catalog = hp.MODEL_CATALOG

    if chosen and chosen in hp_catalog:
        info = hp_catalog[chosen]
    elif chosen:
        # ручное имя файла/ключ
        matched = None
        for key, meta in hp_catalog.items():
            if key == chosen or meta["file"] == chosen:
                matched = key
                break
        if matched:
            chosen = matched
            info = hp_catalog[chosen]
        else:
            print(f"⚠️  Модель '{chosen}' не найдена в каталоге, беру qwen2.5-7b")
            chosen = "qwen2.5-7b"
            info = hp_catalog[chosen]
    else:
        chosen = "qwen2.5-7b"
        info = hp_catalog[chosen]

    target = models_dir / info["file"]
    if target.exists() and target.stat().st_size > 100_000_000:
        print(f"✅ Локальная LLM уже есть: {target}")
        return True

    print(f"📦 Модель: {chosen} ({info['size_gb']} ГБ) -> {target}")
    ok = download_file(info["url"], str(target), f"{info['file']} (~{info['size_gb']} ГБ)")
    if ok:
        print(f"\n✅ Локальная LLM сохранена: {target}")
        # Обновляем config.json, если путь другой
        try:
            import json
            cfg_path = Path("config.json")
            if cfg_path.exists():
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                cfg.setdefault("ai", {}).setdefault("llama_cpp", {})["model_path"] = str(target).replace("\\", "/")
                cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
                print("   config.json → ai.llama_cpp.model_path обновлён")
        except Exception:
            pass
    return ok


def setup_microphone():
    """Проверка микрофона."""
    print("\n" + "=" * 60)
    print("🎙️  ПРОВЕРКА МИКРОФОНА")
    print("=" * 60)

    try:
        import speech_recognition as sr

        print("🔍 Поиск микрофонов...")
        microphone_list = sr.Microphone.list_microphone_names()

        if not microphone_list:
            print("❌ Микрофоны не найдены")
            return False

        print(f"\n✅ Найдено микрофонов: {len(microphone_list)}")
        for i, name in enumerate(microphone_list):
            print(f"   {i}: {name}")

        # Тест записи
        print("\n🎙️  Тест записи (3 секунды)...")
        print("   Говорите что-нибудь...")

        with sr.Microphone() as source:
            recognizer = sr.Recognizer()
            recognizer.adjust_for_ambient_noise(source, duration=1)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=3)

        print("✅ Запись успешна")

        # Попытка распознавания
        print("\n🔍 Попытка распознавания...")
        try:
            text = recognizer.recognize_google(audio, language="ru-RU")
            print(f"✅ Распознано: {text}")
        except Exception as e:
            print(f"⚠️  Распознавание не удалось: {e}")
            print("   (Это нормально если нет интернета или API недоступен)")

        return True
    except Exception as e:
        print(f"❌ Ошибка проверки микрофона: {e}")
        return False


def main():
    """Основная функция настройки."""
    import argparse

    parser = argparse.ArgumentParser(description="JARVIS setup models")
    parser.add_argument("--llm", default=None,
                        help="Модель LLM: qwen2.5-0.5b | 1.5b | 7b | 14b | 32b")
    parser.add_argument("--llm-only", action="store_true",
                        help="Скачать только локальную LLM (для сборки/CI)")
    parser.add_argument("--tts-only", action="store_true",
                        help="Скачать только голоса Piper (для сборки/CI)")
    parser.add_argument("--vosk-only", action="store_true",
                        help="Скачать только модель Vosk (для сборки/CI)")
    parser.add_argument("--silero-only", action="store_true",
                        help="Скачать только модель Silero TTS (для сборки/CI)")
    args = parser.parse_args()

    if args.llm_only or args.tts_only or args.vosk_only or args.silero_only:
        ok = True
        if args.llm_only:
            ok = setup_llm(args.llm) and ok
        if args.tts_only:
            ok = setup_tts() and ok
        if args.vosk_only:
            ok = setup_vosk() and ok
        if args.silero_only:
            ok = setup_silero() and ok
        return ok

    print("\n" + "=" * 60)
    print("🤖 JARVIS - НАСТРОЙКА МОДЕЛЕЙ И МИКРОФОНА")
    print("=" * 60)

    results = {}

    # 1. Whisper
    results["whisper"] = setup_whisper()

    # 2. Vosk
    results["vosk"] = setup_vosk()

    # 3. Wake Word
    results["wake_word"] = setup_wake_word()

    # 4. Piper TTS голоса (J.A.R.V.I.S.)
    results["tts"] = setup_tts()

    # 5. Локальная LLM (офлайн-ИИ)
    results["llm"] = setup_llm(args.llm)

    # 6. Микрофон
    results["microphone"] = setup_microphone()

    # Итоги
    print("\n" + "=" * 60)
    print("📊 РЕЗУЛЬТАТЫ НАСТРОЙКИ")
    print("=" * 60)

    for component, success in results.items():
        status = "✅" if success else "❌"
        print(f"{status} {component}")

    success_count = sum(1 for s in results.values() if s)
    total_count = len(results)

    print(f"\nУспешно настроено: {success_count}/{total_count}")

    if success_count == total_count:
        print("\n🎉 Все компоненты настроены! JARVIS готов к работе.")
        print("\nЗапуск: python main.py")
    else:
        print("\n⚠️  Некоторые компоненты не настроены.")
        print("   JARVIS будет работать в текстовом режиме.")

    return success_count == total_count


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
