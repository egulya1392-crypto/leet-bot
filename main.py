import urllib.request
import urllib.parse
import json
import time
import ssl
import os
import threading
import base64
import hashlib
import secrets
import string
from http.server import BaseHTTPRequestHandler, HTTPServer
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ssl._create_default_https_context = ssl._create_unverified_context

TOKEN = os.environ.get("TOKEN", "ВСТАВЬ_ТОКЕН_ЗДЕСЬ")
API_URL = f"https://api.telegram.org/bot{TOKEN}/"

KEY_LEN_SINGLE = 20
KEY_LEN_TRIPLE = 100
LAYERS = 3

# ==========================================
# КРИПТО
# ==========================================
def derive_key(password: str) -> bytes:
    return hashlib.sha256(password.encode("utf-8")).digest()

def encrypt_once(plain: str, password: str) -> str:
    key = derive_key(password)
    aes = AESGCM(key)
    nonce = os.urandom(12)
    ct = aes.encrypt(nonce, plain.encode("utf-8"), None)
    blob = nonce + ct
    return base64.urlsafe_b64encode(blob).decode("ascii")

def decrypt_once(token: str, password: str):
    try:
        blob = base64.urlsafe_b64decode(token.encode("ascii"))
        nonce = blob[:12]
        ct = blob[12:]
        key = derive_key(password)
        aes = AESGCM(key)
        pt = aes.decrypt(nonce, ct, None)
        return pt.decode("utf-8")
    except Exception:
        return None

def gen_key(length):
    alphabet = string.ascii_letters + string.digits
    return ''.join(secrets.choice(alphabet) for _ in range(length))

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

def send_message(chat_id, text, parse_mode=None):
    payload = {"chat_id": chat_id, "text": text}
    if parse_mode:
        payload["parse_mode"] = parse_mode
    return api_call("sendMessage", payload)

def send_key_html(chat_id, label, key):
    text = f"🔑 {label}: <tg-spoiler>{key}</tg-spoiler>"
    return send_message(chat_id, text, parse_mode="HTML")

def set_commands():
    # Неразрывный пробел в конце описания — Telegram не отправляет команду сразу,
    # а вставляет её в поле ввода, чтобы можно было дописать аргумент.
    NBSP = "\u00A0"
    commands = [
        {"command": "start", "description": "Запустить бота"},
        {"command": "help", "description": "Список команд"},
        {"command": "enc", "description": "Зашифровать 1 слой (ключ 20)" + NBSP},
        {"command": "enc3", "description": "Зашифровать 3 слоя (ключ 100)" + NBSP},
        {"command": "dec", "description": "Расшифровать 1 слой" + NBSP},
        {"command": "dec3", "description": "Расшифровать 3 слоя" + NBSP},
        {"command": "key", "description": "Сгенерировать ключ 100 знаков" + NBSP},
    ]
    api_call("setMyCommands", {"commands": commands})

# ==========================================
# ОБРАБОТКА
# ==========================================
def handle_message(msg):
    chat_id = str(msg["chat"]["id"])
    text = msg.get("text", "").strip()
    if not text:
        return

    if text in ("/start", "/help"):
        send_message(chat_id,
            "🔐 Шифровальщик (AES-256-GCM)\n\n"
            "Команды:\n"
            "/enc <текст> — 1 слой, ключ 20 знаков\n"
            "/enc3 <текст> — 3 слоя, ключ 100 знаков\n"
            "/dec <шифр> <ключ> — расшифровать 1 слой\n"
            "/dec3 <шифр> <ключ> — расшифровать 3 слоя\n"
            "/key — сгенерировать 100-значный ключ\n\n"
            "После /enc бот пришлёт шифр и ключ (спойлер).\n"
            "После /enc3 — шифр и один ключ 100 знаков (спойлер).\n"
            "Ключ скрыт под спойлером — нажми, чтобы увидеть."
        )
        return

    if text == "/key":
        key = gen_key(KEY_LEN_TRIPLE)
        send_key_html(chat_id, "Новый ключ (100 знаков)", key)
        return

    if text.startswith("/enc3"):
        plain = text.replace("/enc3", "", 1).strip()
        if not plain:
            send_message(chat_id, "Напиши так: /enc3 Привет, мир!")
            return
        key = gen_key(KEY_LEN_TRIPLE)
        layer = plain
        for _ in range(LAYERS):
            layer = encrypt_once(layer, key)
        send_message(chat_id, f"🔒 Зашифровано (3 слоя):\n{layer}")
        send_key_html(chat_id, "Ключ (100 знаков)", key)
        return

    if text.startswith("/enc"):
        plain = text.replace("/enc", "", 1).strip()
        if not plain:
            send_message(chat_id, "Напиши так: /enc Привет, мир!")
            return
        key = gen_key(KEY_LEN_SINGLE)
        encrypted = encrypt_once(plain, key)
        send_message(chat_id, f"🔒 Зашифровано (1 слой):\n{encrypted}")
        send_key_html(chat_id, "Ключ (20 знаков)", key)
        return

    if text.startswith("/dec3"):
        arg = text.replace("/dec3", "", 1).strip()
        parts = arg.split(" ", 1)
        if len(parts) < 2:
            send_message(chat_id, "Напиши так: /dec3 <шифр> <ключ>")
            return
        token, key = parts[0], parts[1]

        layer = token
        for _ in range(LAYERS):
            layer = decrypt_once(layer, key)
            if layer is None:
                send_message(chat_id, "❌ Не удалось расшифровать один из слоёв. Проверь ключ.")
                return
        send_message(chat_id, f"🔓 Расшифровано (3 слоя):\n{layer}")
        return

    if text.startswith("/dec"):
        arg = text.replace("/dec", "", 1).strip()
        parts = arg.split(" ", 1)
        if len(parts) < 2:
            send_message(chat_id, "Напиши так: /dec <шифр> <ключ>")
            return
        token, key = parts[0], parts[1]
        plain = decrypt_once(token, key)
        if plain is None:
            send_message(chat_id, "❌ Не удалось расшифровать: неверный ключ или повреждённый шифр.")
        else:
            send_message(chat_id, f"🔓 Расшифровано (1 слой):\n{plain}")
        return

    send_message(chat_id, "Не понял команду. Напиши /help.")

# ==========================================
# HTTP-СЕРВЕР
# ==========================================
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Crypto bot is running!")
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
set_commands()
print("🚀 Шифровальщик (все команды в меню, HTML-спойлер) запущен...")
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
