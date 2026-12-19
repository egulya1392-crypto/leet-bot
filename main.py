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
# ТАБЛИЦА ЗАМЕН
# ==========================================
MAP = {
    # Латиница
    'a': '@', 'b': '8', 'c': '(', 'd': '|)', 'e': '3', 'f': '|=',
    'g': '9', 'h': '#', 'i': '1', 'j': '_|', 'k': '|<', 'l': '|_',
    'm': '/\\/\\', 'n': '|\\|', 'o': '0', 'p': '₽', 'q': '9',
    'r': '|2', 's': '$', 't': '7', 'u': '|_|', 'v': '\\/',
    'w': '\\/\\/', 'x': '><', 'y': '`/', 'z': '2',

    # Кириллица
    'а': '@', 'б': '6', 'в': 'B', 'г': 'r', 'д': 'd', 'е': '3',
    'ё': '3~', 'ж': '>|<', 'з': '3', 'и': 'u', 'й': 'u~', 'к': '|<',
    'л': '/\\', 'м': '/\\/\\', 'н': '|\\|', 'о': '0', 'п': '|7',
    'р': '|2', 'с': '$', 'т': '7', 'у': 'y', 'ф': '|=', 'х': '><',
    'ц': 'u,', 'ч': '4', 'ш': 'W', 'щ': 'W_', 'ъ': 'b', 'ы': 'bl',
    'ь': 'b', 'э': '3', 'ю': '|0', 'я': 'R'
}

def leet(text):
    result = []
    for ch in text:
        low = ch.lower()
        if low in MAP:
            result.append(MAP[low])
        else:
            result.append(ch)
    return "".join(result)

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
            "🔐 Leet-шифровальщик\n\n"
            "Напиши слово или фразу — я заменю буквы на похожие символы.\n\n"
            "Примеры:\n"
            "/leet password\n"
            "Привет\n\n"
            "Команды:\n"
            "/leet текст — зашифровать\n"
            "/help — эта подсказка"
        )
        return

    if text.startswith("/leet"):
        arg = text.replace("/leet", "", 1).strip()
        if not arg:
            send_message(chat_id, "Напиши так: /leet password")
            return
        send_message(chat_id, "🔐 " + leet(arg))
        return

    if text.startswith("/"):
        send_message(chat_id, "Неизвестная команда. Напиши /help.")
        return

    # Любой обычный текст тоже шифруем
    send_message(chat_id, "🔐 " + leet(text))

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
# САМОПИНГ ДЛЯ RENDER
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
print("🚀 Leet-бот запущен...")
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
