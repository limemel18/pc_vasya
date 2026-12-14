import os
import sys

os.environ["PYTHONUTF8"] = "1"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if os.name == "nt":
    for path in sys.path:
        nvidia_base = os.path.join(path, "nvidia")
        if os.path.exists(nvidia_base):
            for subdir in ["cublas", "cudnn"]:
                bin_path = os.path.join(nvidia_base, subdir, "bin")
                if os.path.exists(bin_path):
                    os.add_dll_directory(bin_path)
                    os.environ["PATH"] = bin_path + os.pathsep + os.environ["PATH"]

import io
import glob
import time
import asyncio
import urllib.parse
import webbrowser
import subprocess
import numpy as np
import sounddevice as sd
import edge_tts
import pygame
import pyautogui
import pyperclip
import psutil
from PIL import ImageGrab
from faster_whisper import WhisperModel
from google import genai
from google.genai import types
from dotenv import load_dotenv

# SET FALSE TO TEST AND JUST TYPE COMMANDS
USE_VOICE = True

# API KEY INPUT
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("Не знайдено GEMINI_API_KEY! Потрібен .env файл.")

client = genai.Client(api_key=GEMINI_API_KEY)

SAMPLE_RATE = 16000
pygame.mixer.init()

# MODEL 
print("ЗАВАНТАЖЕННЯ МОДЕЛІ")
# CHANGE DEVIVE IF NEEDED
stt_model = WhisperModel("medium", device="cuda", compute_type="float16")

# HINTS TO PROGS
HALLUCINATIONS = {
    "дякую за перегляд", "субтитри зробив", "підписуйтесь на канал",
    "до побачення", "дякую", "продовження слідує", "редактор субтитрів"
}

def build_app_index() -> dict:
    search_paths = [
        os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\**\*.lnk"),
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\**\*.lnk"),
        os.path.join(os.path.expanduser("~"), r"Desktop\*.lnk"),
        os.path.join(os.path.expanduser("~"), r"Desktop\*.url"),
    ]
    index = {}
    for pattern in search_paths:
        for filepath in glob.glob(pattern, recursive=True):
            app_name = os.path.splitext(os.path.basename(filepath))[0].lower()
            index[app_name] = filepath
    return index

INSTALLED_APPS = build_app_index()


def open_website(url: str) -> str:
    """Відкриває вказаний веб-сайт у браузері."""
    if not url.startswith("http"):
        url = "https://" + url
    webbrowser.open(url)
    return f"Відкриваю сайт {url}."

def search_web(query: str, platform: str = "google") -> str:
    """Шукає інформацію в інтернеті.'google' або 'youtube'."""
    encoded_query = urllib.parse.quote(query)
    if platform.lower() == "youtube":
        url = f"https://www.youtube.com/results?search_query={encoded_query}"
    else:
        url = f"https://www.google.com/search?q={encoded_query}"
    webbrowser.open(url)
    return f"Шукаю '{query}' на {platform}."

def open_program(program_name: str) -> str:
    """Запуск програми та ігри на Windows."""
    gd_url = "steam://rungameid/322170"
    aliases = {
        "notepad": "notepad.exe", "блокнот": "notepad.exe",
        "calc": "calc.exe", "калькулятор": "calc.exe",
        "cmd": "cmd.exe", "термінал": "cmd.exe",
        "geometry dash": gd_url, "геометрі деш": gd_url,
        "геометрі даш": gd_url, "gd": gd_url,
        "стім": "steam://open/main", "телеграм": "telegram", "діскорд": "discord",
    }

    clean_name = program_name.lower().strip()
    print(f"[DEBUG] Gemini викликав open_program('{clean_name}')")
    target = aliases.get(clean_name)

    if not target:
        if clean_name in INSTALLED_APPS:
            target = INSTALLED_APPS[clean_name]
        else:
            for app_title, path in INSTALLED_APPS.items():
                if clean_name in app_title:
                    target = path
                    break

    if not target:
        print(f"[DEBUG] Не знайдено у списку: {clean_name}")
        return f"Не знайшла програму '{program_name}'."

    target = target.strip('"').strip("'")
    print(f"[DEBUG] Запускаю: {target}")

    try:
        if target.startswith("steam://") or os.path.exists(target):
            os.startfile(target)
        elif target.endswith(".exe") and os.path.isabs(target):
            subprocess.Popen([target], cwd=os.path.dirname(target))
        else:
            subprocess.Popen(target)
        return f"Запускаю {program_name}."
    except Exception as e:
        print(f"[DEBUG] Помилка Windows: {e}")
        return f"Помилка при запуску {program_name}: {e}"

def control_media(action: str) -> str:
    """Керує звуком та відтворенням: 'play_pause', 'next', 'prev', 'vol_up', 'vol_down', 'mute'."""
    keys = {"play_pause": "playpause", "next": "nexttrack", "prev": "prevtrack", "mute": "volumemute"}
    if action in keys:
        pyautogui.press(keys[action])
        return "Виконано."
    elif action == "vol_up":
        for _ in range(5):
            pyautogui.press("volumeup")
        return "Зробив голосніше."
    elif action == "vol_down":
        for _ in range(5):
            pyautogui.press("volumedown")
        return "Зробив тихіше."
    return "Невідома медіа-команда."

def get_system_status() -> str:
    """Повертає рівень заряду батареї ноутбука та завантаження процесора/пам'яті."""
    cpu = psutil.cpu_percent(interval=0.2)
    ram = psutil.virtual_memory().percent
    battery = psutil.sensors_battery()
    bat_info = f"Заряд батареї {battery.percent}%" if battery else "Живлення від мережі"
    if battery and battery.power_plugged:
        bat_info += " (заряджається)"
    return f"{bat_info}. Завантаження процесора {cpu}%, оперативної пам'яті {ram}%."

def get_clipboard_text() -> str:
    """Зчитує текст із буфера обміну."""
    text = pyperclip.paste()
    return f"Вміст буфера обміну: {text[:1500]}" if text else "Буфер обміну порожній."

def create_note(text: str) -> str:
    """Зберігає текстову нотатку у файл note.txt у папці з кодом."""
    with open("note.txt", "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%Y-%m-%d %H:%M')}] {text}\n")
    return "Нотатку збережено."

def take_screenshot() -> str:
    """Робить скріншот екрана."""
    os.makedirs("screenshots", exist_ok=True)
    filename = os.path.join("screenshots", f"screen_{time.strftime('%Y%m%d_%H%M%S')}.png")
    ImageGrab.grab().save(filename)
    return f"Скріншот збережено як {filename}."

vasya_tools = [
    open_website, search_web, open_program, control_media,
    get_system_status, get_clipboard_text, create_note, take_screenshot,
]

# MICROPHONE CALIBRATION
def calibrate_mic(stream: sd.InputStream, duration=0.6) -> float:
    """Заміряє фоновий шум мікрофона і підбирає оптимальний поріг чутливості."""
    samples = int(SAMPLE_RATE * duration)
    data, _ = stream.read(samples)
    noise_level = float(np.linalg.norm(data) / np.sqrt(len(data)))
    threshold = max(noise_level * 2.2, 0.004)
    return threshold

def listen_phrase(stream: sd.InputStream, threshold: float, silence_duration=0.85, max_duration=12.0) -> np.ndarray:
    """Чекає початку мовлення в уже відкритому потоці та записує до паузи."""
    chunk_duration = 0.1
    chunk_samples = int(SAMPLE_RATE * chunk_duration)
    max_silent_chunks = int(silence_duration / chunk_duration)
    max_chunks = int(max_duration / chunk_duration)

    pre_buffer = []
    audio_chunks = []
    silent_chunks = 0
    has_spoken = False

    while True:
        chunk, _ = stream.read(chunk_samples)
        volume = float(np.linalg.norm(chunk) / np.sqrt(len(chunk)))

        if not has_spoken:
            pre_buffer.append(chunk)
            if len(pre_buffer) > 4:
                pre_buffer.pop(0)

            if volume > threshold:
                has_spoken = True
                audio_chunks.extend(pre_buffer)
                print("[Слухаю...]", end="\r")
        else:
            audio_chunks.append(chunk)
            if volume > threshold:
                silent_chunks = 0
            else:
                silent_chunks += 1
                if silent_chunks >= max_silent_chunks or len(audio_chunks) >= max_chunks:
                    print(" " * 25, end="\r")
                    break

    return np.concatenate(audio_chunks).flatten()

def transcribe_memory(audio_data: np.ndarray) -> str:
    """Швидке й точне розпізнавання на GPU з підказкою лексики та фільтром шуму."""
    if len(audio_data) < SAMPLE_RATE * 0.4:  # IGNORE < 0.4 s
        return ""

    # VOLUME NORMALIZATION
    max_val = np.max(np.abs(audio_data))
    if max_val > 0:
        audio_data = audio_data / max_val * 0.9

    segments, _ = stt_model.transcribe(
        audio_data,
        language="uk",
        beam_size=2,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=400, speech_pad_ms=200),
        condition_on_previous_text=False,
    )
    text = "".join([s.text for s in segments]).strip()
    
    # CLEANER
    clean_check = text.lower().strip(".,!? ")
    if clean_check in HALLUCINATIONS or len(clean_check) < 2:
        return ""
    return text

async def speak_back(text: str):
    if not text:
        return
    print(f"Вася: {text}")
    # MODEL MALE/FEMALE + LANGUAGE
    tts = edge_tts.Communicate(text, voice="uk-UA-OstapNeural", rate="+12%")
    
    mp3_fp = io.BytesIO()
    async for chunk in tts.stream():
        if chunk["type"] == "audio":
            mp3_fp.write(chunk["data"])
    
    mp3_fp.seek(0)
    pygame.mixer.music.load(mp3_fp, "mp3")
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        await asyncio.sleep(0.05)

# MAIN
async def main():
    chat = client.chats.create(
        model="gemini-3.5-flash-lite",
        config=types.GenerateContentConfig(
            system_instruction=(
                "Ти голосовий асистент на ім'я Вася для керування комп'ютером на Windows. "
                "Відповідай максимально коротко (1-2 речення), дружньо, українською мовою, "
                "без markdown-форматування, зірочок, списків чи емодзі, оскільки твій текст озвучується голосом. "
                "Якщо користувач просить виконати дію на ПК, обов'язково викликай відповідний інструмент."
            ),
            tools=vasya_tools,
            temperature=0.3
        )
    )

    await speak_back("Привіт! Я Вася.")

    mic_stream = None
    threshold = 0.01
    if USE_VOICE:
        mic_stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32")
        mic_stream.start()
        threshold = calibrate_mic(mic_stream)

    try:
        while True:
            if USE_VOICE:
                print("[Слухаю...]", end="\r")
                audio = await asyncio.to_thread(listen_phrase, mic_stream, threshold)
                
                t_stt = time.perf_counter()
                user_text = await asyncio.to_thread(transcribe_memory, audio)
                if not user_text:
                    continue

                print(f"\nТи ({time.perf_counter() - t_stt:.2f} с): {user_text}")
            else:
                user_text = input("\nТи: ").strip()

            if not user_text:
                continue

            # CLEAN TEXT
            clean_command = user_text.lower().strip(".,!? ")
            exit_words = ["бувай", "вихід", "вимкнись", "вимкнися", "вимкни", "стоп"]
            
            if any(word in clean_command for word in exit_words):
                if mic_stream:
                    mic_stream.stop()
                await speak_back("До зустрічі! Вимикаюсь.")
                break

            t0 = time.perf_counter()
            try:
                response = await asyncio.to_thread(chat.send_message, user_text)
                print(f"[API: {time.perf_counter() - t0:.2f} с]")
                
                if mic_stream:
                    mic_stream.stop()
                await speak_back(response.text)
                if mic_stream:
                    mic_stream.start()
                    
            except Exception as e:
                print(f"[Помилка API]: {e}")
                await speak_back("Виникла помилка під час зв'язку з сервером.")
    finally:
        if mic_stream:
            mic_stream.stop()
            mic_stream.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    finally:
        pygame.mixer.quit()