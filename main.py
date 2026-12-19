import urllib.request
import urllib.parse
import json
import time
import ssl
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

ssl._create_default_https_context = ssl._create_unverified_context

TOKEN = os.environ.get("TOKEN", "ВСТАВЬ_ТОКЕН_ЗДЕСЬ")
API_URL = f"https://api.telegram.org/bot{TOKEN}/"

# ==========================================
# ТАБЛИЦА ЗАМЕН (ВСЕ СИМВОЛЫ)
# ==========================================
MAP = {
    'a': '@', 'b': '8', 'c': '(', 'd': '|)', 'e': '3', 'f': '|=',
    'g': '9', 'h': '#', 'i': '1', 'j': '_|', 'k': '|<', 'l': '|_',
    'm': '/\\/\\', 'n': '|\\|', 'o': '0', 'p': '₽', 'q': '9',
    'r': '|2', 's': '$', 't': '7', 'u': '|_|', 'v': '\\/',
    'w': '\\/\\/', 'x': '><', 'y': '`/', 'z': '2',

    'A': '@', 'B': '8', 'C': '(', 'D': '|)', 'E': '3', 'F': '|=',
    'G': '9', 'H': '#', 'I': '1', 'J': '_|', 'K': '|<', 'L': '|_',
    'M': '/\\/\\', 'N': '|\\|', 'O': '0', 'P': '₽', 'Q': '9',
    'R': '|2', 'S': '$', 'T': '7', 'U': '|_|', 'V': '\\/',
    'W': '\\/\\/', 'X': '><', 'Y': '`/', 'Z': '2',

    'а': '@', 'б': '6', 'в': 'B', 'г': 'r', 'д': 'd', 'е': '3',
    'ё': '3~', 'ж': '>|<', 'з': '3', 'и': 'u', 'й': 'u~', 'к': '|<',
    'л': '/\\', 'м': '/\\/\\', 'н': '|\\|', 'о': '0', 'п': '|7',
    'р': '|2', 'с': '$', 'т': '7', 'у': 'y', 'ф': '|=', 'х': '><',
    'ц': 'u,', 'ч': '4', 'ш': 'W', 'щ': 'W_', 'ъ': 'b', 'ы': 'bl',
    'ь': 'b', 'э': '3', 'ю': '|0', 'я': 'R',

    'А': '@', 'Б': '6', 'В': 'B', 'Г': 'r', 'Д': 'D', 'Е': '3',
    'Ё': '3~', 'Ж': '>|<', 'З': '3', 'И': 'U', 'Й': 'U~', 'К': '|<',
    'Л': '/\\', 'М': '/\\/\\', 'Н': '|\\|', 'О': '0', 'П': '|7',
    'Р': '|2', 'С': '$', 'Т': '7', 'У': 'Y', 'Ф': '|=', 'Х': '><',
    'Ц': 'U,', 'Ч': '4', 'Ш': 'W', 'Щ': 'W_', 'Ъ': 'b', 'Ы': 'bl',
    'Ь': 'b', 'Э': '3', 'Ю': '|0', 'Я': 'R',

    '0': 'O', '1': 'I', '2': 'Z', '3': 'E', '4': 'A',
    '5': 'S', '6': 'G', '7': 'T', '8': 'B', '9': 'P',

    ' ': '_',
    '.': '•', ',': ';', '!': '|', '?': '7', ':': ';', ';': ':',
    '-': '~', '_': '-', '(': '[', ')': ']', '[': '(', ']': ')',
    '{': '(', '}': ')', '"': "''", "'": '`', '/': '\\', '\\': '/',
    '@': 'a', '#': 'h', '$': 's', '%': '‰', '&': '+', '*': '×',
    '+': 't', '=': '≡', '<': '‹', '>': '›', '|': '!', '~': '-',
    '`': "'",
}

# ==========================================
# ОБРАТНАЯ ТАБЛИЦА (для /unleet)
# ==========================================
def build_reverse_map():
    rev = {}
    for original, coded in MAP.items():
        # Для декодирования предпочитаем варианты с минимальной длиной
        # (например, '3' -> 'e', а не 'ё')
        if coded not in rev:
            rev[coded] = original
        else:
            # Если символ уже занят, оставляем первый (обычно более вероятный)
            pass
    return rev

REV_MAP = build_reverse_map()

def leet_all(text):
    result = []
    for ch in text:
        if ch in MAP:
            result.append(MAP[ch])
        else:
            result.append('•')
    return ''.join(result)

def unleet_all(text):
    """
    Жадный декодер: идём по строке слева направо,
    пытаемся найти самый длинный ключ в REV_MAP.
    Это не идеально, но для простых слов работает.
    """
    result = []
    i = 0
    n = len(text)

    # Сортируем коды по длине (длинные сначала)
    sorted_codes = sorted(REV_MAP.keys(), key=len, reverse=True)

    while i < n:
        matched = False
        for code in sorted_codes:
            if text.startswith(code, i):
                result.append(REV_MAP[code])
                i += len(code)
                matched = True
                break
        if not matched:
            # Неизвестный символ — оставляем как есть
            result.append(text[i])
            i += 1

    decoded = ''.join(result)
    return decoded, matched

# ==========================================
# TELEGRAM API
# ==========================================
def api_call(method, data=None):
    url = API_URL + method
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    else:
        req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=35) as resp:
        return json.loads(resp.read().decode("utf-8"))

def send_message(chat_id, text):
    return api_call("sendMessage", {"chat_id": chat_id, "text": text})

# ==========================================
# ОБРАБОТКА СООБЩЕНИЙ
# ==========================================
def handle_message(msg):
    chat_id = str(msg["chat"]["id"])
    text = msg.get("text", "").strip()
    if not text:
        return

    if text in ("/start", "/help"):
        send_message(chat_id,
            "🔐 Leet-шифровальщик (все символы)\n\n"
            "Напиши слово или фразу — я заменю каждый символ.\n"
            "Пробелы станут `_`, цифры — буквами, знаки — символами.\n\n"
            "Команды:\n"
            "/leet текст — зашифровать\n"
            "/unleet текст — попытаться расшифровать\n"
            "/help — эта подсказка"
        )
        return

    if text.startswith("/leet"):
        arg = text.replace("/leet", "", 1).strip()
        if not arg:
            send_message(chat_id, "Напиши так: /leet password")
            return
        send_message(chat_id, "🔐 " + leet_all(arg))
        return

    if text.startswith("/unleet"):
        arg = text.replace("/unleet", "", 1).strip()
        if not arg:
            send_message(chat_id, "Напиши так: /unleet <зашифрованный текст>")
            return
        decoded, ok = unleet_all(arg)
        if ok:
            send_message(chat_id, "🔓 Расшифровка (возможна неточность):\n" + decoded)
        else:
            send_message(chat_id, "🔓 Расшифровка:\n" + decoded + "\n\n⚠️ Не все символы распознаны — leet-замены неоднозначны.")
        return

    if text.startswith("/"):
        send_message(chat_id, "Неизвестная команда. Напиши /help.")
        return

    # Любой текст тоже шифруем
    send_message(chat_id, "🔐 " + leet_all(text))

# ==========================================
# HTTP-СЕРВЕР ДЛЯ RENDER
# ==========================================
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Leet bot is running!")

    def log_message(self, format, *args):
        pass

def run_health_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()

threading.Thread(target=run_health_server, daemon=True).start()

# ==========================================
# САМОПИНГ
# ==========================================
def self_ping():
    app_url = os.environ.get("RENDER_EXTERNAL_URL")
    if not app_url:
        return
    while True:
        try:
            with urllib.request.urlopen(app_url, timeout=10) as resp:
                print(f"🔄 Самопинг: {resp.status}")
        except Exception as e:
            print(f"⚠️ Самопинг не удался: {e}")
        time.sleep(600)

threading.Thread(target=self_ping, daemon=True).start()

# ==========================================
# ЗАПУСК
# ==========================================
print("🚀 Leet-бот (ALL SYMBOLS + UNLEET) запущен...")
last_update_id = 0

while True:
    try:
        res = api_call("getUpdates", {
            "offset": last_update_id + 1,
            "timeout": 25,
            "allowed_updates": ["message"]
        })
        for update in res.get("result", []):
            last_update_id = update["update_id"]
            try:
                if "message" in update:
                    handle_message(update["message"])
            except Exception as e:
                print("Ошибка обработки update:", e)
    except Exception as e:
        print("Ошибка getUpdates:", e)
        time.sleep(3)
