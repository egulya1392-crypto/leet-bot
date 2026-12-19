import urllib.request
import urllib.parse
import json
import time
import ssl
import os
import threading
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer

ssl._create_default_https_context = ssl._create_unverified_context

TOKEN = os.environ.get("TOKEN", "ВСТАВЬ_ТОКЕН_ЗДЕСЬ")
API_URL = f"https://api.telegram.org/bot{TOKEN}/"

# ==========================================
# БАЗА ДАННЫХ (история шифровок)
# ==========================================
conn = sqlite3.connect("leet_history.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS history (
    chat_id TEXT,
    coded TEXT,
    original TEXT,
    created TEXT,
    PRIMARY KEY (chat_id, coded)
)
""")
conn.commit()

def save_history(chat_id, coded, original):
    created = time.strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO history (chat_id, coded, original, created)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(chat_id, coded) DO UPDATE SET original=?, created=?
    """, (chat_id, coded, original, created, original, created))
    conn.commit()

def find_history(chat_id, coded):
    cursor.execute("SELECT original FROM history WHERE chat_id=? AND coded=?", (chat_id, coded))
    row = cursor.fetchone()
    return row[0] if row else None

# ==========================================
# ТАБЛИЦА ЗАМЕН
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

def build_reverse_map():
    rev = {}
    for original, coded in MAP.items():
        if coded not in rev:
            rev[coded] = original
    return rev

REV_MAP = build_reverse_map()

def leet_all(text):
    result = []
    for ch in text:
        result.append(MAP.get(ch, '•'))
    return ''.join(result)

def unleet_greedy(text):
    result = []
    i = 0
    n = len(text)
    sorted_codes = sorted(REV_MAP.keys(), key=len, reverse=True)
    matched_all = True
    while i < n:
        found = False
        for code in sorted_codes:
            if text.startswith(code, i):
                result.append(REV_MAP[code])
                i += len(code)
                found = True
                break
        if not found:
            result.append(text[i])
            i += 1
            matched_all = False
    return ''.join(result), matched_all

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
            "/unleet текст — расшифровать (точно, если слово уже шифровалось)\n"
            "/help — эта подсказка"
        )
        return

    if text.startswith("/leet"):
        arg = text.replace("/leet", "", 1).strip()
        if not arg:
            send_message(chat_id, "Напиши так: /leet password")
            return
        coded = leet_all(arg)
        save_history(chat_id, coded, arg)
        send_message(chat_id, "🔐 " + coded)
        return

    if text.startswith("/unleet"):
        arg = text.replace("/unleet", "", 1).strip()
        if not arg:
            send_message(chat_id, "Напиши так: /unleet <зашифрованный текст>")
            return

        exact = find_history(chat_id, arg)
        if exact:
            send_message(chat_id, "🔓 Точная расшифровка:\n" + exact)
            return

        decoded, ok = unleet_greedy(arg)
        if ok:
            send_message(chat_id, "🔓 Расшифровка (приблизительно, точной записи нет):\n" + decoded)
        else:
            send_message(chat_id, "🔓 Расшифровка (приблизительно, есть нераспознанные символы):\n" + decoded)
        return

    if text.startswith("/"):
        send_message(chat_id, "Неизвестная команда. Напиши /help.")
        return

    coded = leet_all(text)
    save_history(chat_id, coded, text)
    send_message(chat_id, "🔐 " + coded)

# ==========================================
# HTTP-СЕРВЕР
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
print("🚀 Leet-бот (точная история) запущен...")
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
