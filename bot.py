import asyncio
import hmac
import hashlib
import threading
from aiogram import BaseMiddleware
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
import json
import logging
import os
import time
import uuid
import re
from collections import defaultdict
from io import BytesIO

import qrcode
import requests
import urllib3
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    BufferedInputFile,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    LabeledPrice,
    MenuButtonCommands,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
)



import os


def load_env_file(path: str = "/root/xui-bot/secrets.env") -> None:
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env_file()

BOT_TOKEN = os.environ["BOT_TOKEN"]
API_TOKEN = os.environ["API_TOKEN"]
XUI_API_URL = os.environ["XUI_API_URL"]
XUI_PUBLIC_URL=os.environ["XUI_PUBLIC_URL"]
MANUAL_FILE_PATH = os.environ["MANUAL_FILE_PATH"]
RESOLVERS_FILE_PATH = os.environ["RESOLVERS_FILE_PATH"]
PROCESSED_PAYMENTS_FILE = os.environ["PROCESSED_PAYMENTS_FILE"]
CONTACT_EMAIL = os.environ["CONTACT_EMAIL"]
CONTACT_SIMPLEX = os.environ["CONTACT_SIMPLEX"]
DNS_TUNNEL_SERVER = os.environ["DNS_TUNNEL_SERVER"]
DNS_TUNNEL_PASSWORD = os.environ["DNS_TUNNEL_PASSWORD"]

# Отключаем предупреждения о самоподписанном SSL
#urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==================== НАСТРОЙКИ ====================

# Локальный URL панели (через который бот стучится на сервере под капотом)

# Публичный URL для клиентов без лишних путей

# Твой API-токен из панели (Настройки -> Безопасность -> API Token)

# Список ID инбаундов для промо-подписок
INBOUND_IDS = [ 20, 27]

# Список ID инбаундов для премиум-подписок
PREMIUM_INBOUND_IDS = [4, 6, 7, 8, 12, 13, 15, 16]

# Лимиты по IP
PROMO_LIMIT_IP = 2
PREMIUM_LIMIT_IP = 5

# Группы клиентов в панели
GROUP_PROMO = "promo"
GROUP_PREMIUM = "premium"

# Пути к файлам

# Настройки DNS-туннеля

# 1 ТБ в представлении API панели (проверено на практике)
PREMIUM_TOTAL_GB = 1099511627776

# Начальный премиум-доступ при создании: бесплатно на 3 дня
PREMIUM_INITIAL_DAYS = 3
PREMIUM_INITIAL_MS = PREMIUM_INITIAL_DAYS * 24 * 3600 * 1000

# Продление премиума: +30 дней
PREMIUM_RENEW_DAYS = 30
PREMIUM_RENEW_MS = PREMIUM_RENEW_DAYS * 24 * 3600 * 1000

# False = продление бесплатно на время тестов (звёзды не тратятся)
# True  = продление через оплату Telegram Stars (XTR)
RENEW_REQUIRES_STARS = True
STARS_RENEW_PRICE = 1

# Контакты

# Единое уведомление об условиях
TERMS_NOTICE = "Пользуясь любыми услугами, вы соглашаетесь с условиями (см. Инфо).\n"
# ==================================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

dp.message.filter(F.chat.type == "private")
dp.callback_query.filter(
    F.message.chat.type == "private"
)

# Блокировки на уровне конкретного tg_id для предотвращения гонок при быстрых кликах
class UserLocks:
    def __init__(self):
        self.locks = [asyncio.Lock() for _ in range(1024)]
    def __getitem__(self, uid):
        return self.locks[uid % len(self.locks)]
user_locks = UserLocks()


class PaymentStore:
    # Старый JSON-массив автоматически читается; новый формат хранит статусы.
    def __init__(self, filepath):
        self.lock = threading.RLock()
        self.filepath = filepath
        self.records = {}
        if os.path.exists(filepath):
            with open(filepath, encoding="utf-8") as f:
                data = json.load(f)
            self.records = ({str(x): {"status": "completed"} for x in data}
                            if isinstance(data, list) else data)
            if not isinstance(self.records, dict):
                raise ValueError("Invalid payment journal")

    def put(self, key, record):
        with self.lock:
            self._put(key, record)

    def _put(self, key, record):
        updated = dict(self.records)
        updated[key] = record
        self.replace(updated)

    def replace(self, updated):
        os.makedirs(os.path.dirname(os.path.abspath(self.filepath)), exist_ok=True)
        tmp = self.filepath + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(updated, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.filepath)
        self.records = updated
        fd = os.open(os.path.dirname(os.path.abspath(self.filepath)), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

payment_store = PaymentStore(PROCESSED_PAYMENTS_FILE)
identity_store = PaymentStore(os.getenv("IDENTITY_USERS_FILE", "/root/xui-bot/users_identity.json"))
trial_store = PaymentStore(os.getenv("TRIAL_USERS_FILE", "/root/xui-bot/trial_users.json"))

def remember_identity(user):
    if not user or user.is_bot:
        return
    key = str(user.id)
    record = {"username": user.username, "name": user.full_name}
    if identity_store.records.get(key) != record:
        try:
            identity_store.put(key, record)
        except OSError:
            logging.warning("Identity journal write failed")


def user_label(uid):
    rec = identity_store.records.get(str(uid), {})
    name = rec.get("username")
    return f"{uid} | " + (f"@{name}" if name else rec.get("name") or "ник неизвестен")


async def refresh_identity(uid):
    try:
        chat = await bot.get_chat(uid)
        record = {"username": chat.username, "name": " ".join(x for x in (chat.first_name, chat.last_name) if x)}
        if identity_store.records.get(str(uid)) != record:
            identity_store.put(str(uid), record)
    except (TelegramAPIError, OSError):
        pass


# Ограничение обычных действий, платежные события не отбрасываются.

class AntiFlood(BaseMiddleware):
    def __init__(self):
        self.pending = {}
        self.last_heavy = {}
        self.active = 0
        self.max_active = 40
        self.delay = 2.0

        self.aliases = {
            "📊 Моя подписка": "my_sub",
            "🎁 Промо-доступ": "get_promo",
            "💎 Получить премиум": "get_premium",
            "🔄 Продлить премиум (+30 дней)": "renew_premium_1m",
        }

        self.heavy = {
            "my_sub",
            "get_promo",
            "get_premium",
            "renew_premium_1m",
        }

    async def acknowledge(self, event, text=None):
        if isinstance(event, types.CallbackQuery):
            try:
                await event.answer(text=text)
            except Exception:
                pass

    async def __call__(self, handler, event, data):
        # Платежи не ограничиваем антифлудом.
        if getattr(event, "successful_payment", None):
            return await handler(event, data)

        user = getattr(event, "from_user", None)
        if not user:
            return await handler(event, data)

        uid = user.id
        if uid == SUPPORT_ADMIN_ID:
            return await handler(event, data)
        if isinstance(event, types.Message) and getattr(data.get("handler"), "callback", None) in (support_receive, support_admin_reply):
            return await handler(event, data)
        action = (
            getattr(event, "data", None)
            or getattr(event, "text", None)
            or "unknown"
        )
        action = self.aliases.get(action, action)

        now = time.monotonic()

        if len(self.last_heavy) >= 10000:
            self.last_heavy = {
                k: v for k, v in self.last_heavy.items()
                if now - v < 60
            }

        # Повторное нажатие не создаёт новый запрос.
        actions = self.pending.get(uid, set())

        if action in actions:
            await self.acknowledge(event)
            return

        # Ограничиваем размер очереди.
        if len(actions) >= 2 or self.active >= self.max_active:
            await self.acknowledge(
                event, "⏳ Секундочку..."
            )
            return

        self.pending.setdefault(uid, set()).add(action)
        self.active += 1

        try:
            if action in self.heavy:
                now = time.monotonic()

                scheduled = max(
                    now,
                    self.last_heavy.get(uid, 0) + self.delay
                )

                self.last_heavy[uid] = scheduled
                wait = scheduled - now

                if wait > 0:
                    await self.acknowledge(
                        event, "⏳ Обрабатываем запрос..."
                    )
                    await asyncio.sleep(wait)

            return await handler(event, data)

        finally:
            self.active -= 1

            actions = self.pending.get(uid)
            if actions is not None:
                actions.discard(action)
                if not actions:
                    self.pending.pop(uid, None)


flood = AntiFlood()
dp.message.middleware(flood)
dp.callback_query.middleware(flood)
panel_slots = asyncio.Semaphore(3)

async def panel_call(fn, *args):
    async with panel_slots:
        return await asyncio.to_thread(fn, *args)


MENUS = {
    "subs": ("📊 Мой кабинет", [("Посмотреть подписки", "my_sub"), ("Продлить премиум", "renew_premium_1m")]),
    "tariffs": ("🛒 Тарифы и доступ", [("🎁 Промо-доступ", "get_promo"), ("💎 Пробный премиум", "get_premium"), ("⭐ Купить / продлить на 30 дней", "renew_premium_1m"), ("ℹ️ Инфо", "show_info")]),
    "tools": ("🛠 Халявные плюшки", [("🌐 DNS-туннель", "get_dns_tunnel"), ("📘 Руководство", "get_manual")]),
    "support": ("💬Инфо и Поддержка", [("✉️ Написать администратору", "support_open"), ("📬 Контакты", "show_contacts"), ("ℹ️ Условия", "show_info")]),
}

def get_main_reply_keyboard():
    labels = [v[0] for v in MENUS.values()]
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=x) for x in labels[:2]], [KeyboardButton(text=x) for x in labels[2:]]], resize_keyboard=True, is_persistent=True)

def section_keyboard(key):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=c)] for t,c in MENUS[key][1]] + [[InlineKeyboardButton(text="« Главное меню", callback_data="menu_home")]])

def get_start_inline_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=v[0], callback_data="menu_"+k)] for k,v in MENUS.items()])

@dp.message(F.text.in_([v[0] for v in MENUS.values()]))
async def section_reply(message):
    support_sessions.pop(message.from_user.id, None)
    key = next(k for k,v in MENUS.items() if v[0] == message.text)
    await message.answer(MENUS[key][0], reply_markup=section_keyboard(key))

@dp.callback_query(F.data.startswith("menu_"))
async def section_callback(callback):
    key = callback.data[5:]
    await callback.answer()
    if key == "home":
        await callback.message.edit_text("Главное меню", reply_markup=get_start_inline_keyboard())
    elif key in MENUS:
        await callback.message.edit_text(MENUS[key][0], reply_markup=section_keyboard(key))

async def show_my_payments(message, uid):
    rows = [(k, r) for k, r in payment_store.records.items() if str(r.get("tg_id")) == str(uid)]
    labels = {"completed": "Начислено", "processing": "Обрабатывается", "review": "На проверке", "refunded": "Возвращено", "refund_pending": "Возврат на проверке"}
    if not rows:
        await message.answer("В журнале нет платежей, привязанных к вашему аккаунту. Если платили раньше, обратитесь в поддержку.")
        return
    for charge, rec in sorted(rows, key=lambda x: x[1].get("time", 0), reverse=True)[:10]:
        await message.answer(f"ID платежа: {charge}\nДата: {audit_date(rec.get('time'))}\nСумма: {rec.get('amount', '?')} Stars\nСтатус: {labels.get(rec.get('status'), 'На проверке')}")


@dp.message(Command("mypayments"))
async def my_payments(message):
    await show_my_payments(message, message.from_user.id)


async def payment_help(message, uid):
    await message.answer("Для запроса возврата скопируйте ID платежа из /mypayments и отправьте его в поддержку вместе с причиной. Не отправляйте ссылку подписки.\n" + get_contacts_text(), parse_mode="Markdown")
    if not blocked(uid, "bot") and not blocked(uid, "mute"):
        await message.answer("Написать администратору: /support")
    await show_my_payments(message, uid)


@dp.message(Command("paysupport"))
async def pay_support(message):
    await payment_help(message, message.from_user.id)


@dp.callback_query(F.data == "pay_help")
async def pay_help(callback):
    await callback.answer()
    await payment_help(callback.message, callback.from_user.id)


def get_contacts_text() -> str:
    return (
        "📬 **Контакты:**\n\n"
        f"• **Email:** `{CONTACT_EMAIL}`\n"
        f"• **SimpleX:** {CONTACT_SIMPLEX}"
    )


def get_tariffs_info_text() -> str:
    """Информационный блок о сервисе, тарифах и условиях"""
    renew_price_note = (
        f" **{STARS_RENEW_PRICE} ⭐ XTR**"
        if RENEW_REQUIRES_STARS
        else "**бесплатно (тестовый режим без списания звёзд)**"
    )
    return (
        "ℹ️ **Информация о сервисе и условиях:**\n\n"
        "• **Формат работы:** сервис предоставляется **As Is** («как есть»), без каких-либо гарантий и SLA.\n"
        "• **Запрещено:**\n 1) Нарушение законодательства страны Вашего пребывания и стран, где расположены сервера, спам, DoS-атаки. \n"
        "2) Скачивание и разадча защищенного авторским правом контента через подключения, кроме тех, где разрешено явно.\n"
        "3) Использование сервиса в коммерческих целях, публичных VPN/proxy, создание чрезмерно выскокой нагрузки/объемов трафика без разрешения админа.\n"
        "• Нарушения могут привести к бану без компенсации.\n\n"
        "• **Характер проекта:** проект некоммерческий — донаты ставят целью отбить затраты на инфраструктуру. За донаты live-женскими нюдсами можно получить халявный вечный премиум\n"
        "• **Безопасность оплаты звёздами:** платить Telegram Stars безопасно, т.к. экстремист — Пабло, а не его телеграм.\n\n"
        "1️⃣ **Промо-доступ:**\n"
        f"• Трафик: Безлимит | Устройства: До {PROMO_LIMIT_IP} IP одновременно\n\n"
        "2️⃣ **Премиум:**\n"
        f"• «💎 Получить премиум» — **бесплатно (0 ⭐)** на **{PREMIUM_INITIAL_DAYS} дня** с лимитом **1 ТБ** (или синхронизация, если аккаунт уже создан)\n"
        f"• «🔄 Продлить премиум (+30 дней)» — продлевает на **+{PREMIUM_RENEW_DAYS} дней**, добавляет остаток старого лимита к новому лимиту **1 ТБ** ({renew_price_note})\n"
        f"• Устройства: До {PREMIUM_LIMIT_IP} IP одновременно\n\n"
        "3️⃣ **DNS-туннель (free):**\n"
        "• Резервный канал связи для мессенджеров при жёстких ограничениях мобильного интернета\n\n"
        "• LTE сейчас на т/о\n"
        f"{TERMS_NOTICE}"
    )


def get_dns_tunnel_text() -> str:
    """Формирует сообщение с параметрами DNS-туннеля, резолверами и клиентами"""
    resolvers_block = ""
    if os.path.isfile(RESOLVERS_FILE_PATH):
        try:
            with open(RESOLVERS_FILE_PATH, "r", encoding="utf-8") as f:
                raw_content = f.read().strip()
            if raw_content:
                if len(raw_content) > 2500:
                    raw_content = raw_content[:2500].rstrip() + "\n... (список обрезан)"
                resolvers_block = f"📋 **Список резолверов:**\n```\n{raw_content}\n```\n\n"
            else:
                resolvers_block = "📋 **Список резолверов:** файл пуст.\n\n"
        except Exception as e:
            logging.error("Не удалось прочитать ")
            resolvers_block = "📋 Список резолверов временно недоступен.\n\n"
    else:
        resolvers_block = "📋 Список резолверов временно недоступен.\n\n"

    return (
        "🌐 **DNS-туннель (free)**\n\n"
        f"• **Сервер:** `{DNS_TUNNEL_SERVER}`\n"
        f"• **Пароль:** `{DNS_TUNNEL_PASSWORD}`\n\n"
        f"{resolvers_block}"
        "📱 **Клиенты:**\n"
        "• [MasterDnsVPN](https://github.com/masterking32/MasterDnsVPN/blob/main/README_RU.MD)\n"
        "• Клиенты под Android: [MasterDnsVPN-AndroidClient](https://github.com/Hidden-Node/MasterDnsVPN-AndroidClient)\n"
        "• Для яблодрочеров [NexaTunel App](https://apps.apple.com/app/id6766783641)\n\n"
        "DNS-туннель -- заяц-тормоз, но чатиться позволит даже в условиях жесткого органичения мобильного интернета.\n\n"
        f"{TERMS_NOTICE}"
    )


def format_bytes(num_bytes: int | float) -> str:
    val = float(max(0, num_bytes or 0))
    for unit in ["Б", "КБ", "МБ", "ГБ", "ТБ"]:
        if val < 1024 or unit == "ТБ":
            return f"{val:.2f} {unit}"
        val /= 1024
    return f"{val:.2f} ТБ"


def format_expiry_human(expiry_ms: int) -> str:
    if not expiry_ms or expiry_ms <= 0:
        return "Без ограничения срока"
    return time.strftime("%d.%m.%Y %H:%M UTC", time.gmtime(expiry_ms / 1000))


def _normalize_total_bytes(raw_total: int | float) -> int:
    return max(0, int(raw_total or 0))


class XUIClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self._local = threading.local()

    @property
    def session(self):
        if not hasattr(self._local, "session"):
            session = requests.Session()
            session.verify = True
            session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            })
            self._local.session = session
        return self._local.session

    @staticmethod
    def _parse_clients(inbound_obj: dict) -> list[dict]:
        settings = inbound_obj.get("settings", {})
        if isinstance(settings, str):
            try:
                settings = json.loads(settings)
            except Exception:
                settings = {}
        clients = settings.get("clients", [])
        return clients if isinstance(clients, list) else []

    def get_all_inbounds(self) -> list[dict]:
        """Возвращает список всех инбаундов из панели"""
        url = f"{self.base_url}/panel/api/inbounds/list"
        res = self.session.get(url, timeout=10)
        if res.status_code == 200:
            data = res.json()
            if data.get("success") and isinstance(data.get("obj"), list):
                return data["obj"]
        raise RuntimeError("Panel list failed")

    def get_client_from_inbound(self, inbound_id: int, email: str) -> dict | None:
        """Ищет клиента в инбаунде через общий список."""
        inbound_id = int(inbound_id)

        for inbound in self.get_all_inbounds():
            if int(inbound.get("id") or 0) != inbound_id:
                continue

            for client in self._parse_clients(inbound):
                if client.get("email") == email:
                    return client

            return None

        raise RuntimeError(
            f"Inbound {inbound_id} not found in panel"
        )
    def add_client_to_inbound(
        self,
        inbound_id: int,
        client_uuid: str,
        sub_uuid: str,
        email: str,
        tg_id: int,
        group_name: str,
        total_gb: int = 0,
        expiry_time: int = 0,
        limit_ip: int = 2,
    ) -> bool:
        """Добавляет клиента в инбаунд с указанной группой"""
        payload = {
            "id": int(inbound_id),
            "inboundId": int(inbound_id),
            "inboundIds": [int(inbound_id)],
            "client": {
                "id": client_uuid,
                "subId": sub_uuid,
                "email": email,
                "enable": True,
                "tgId": int(tg_id),
                "group": group_name,
                "expiryTime": int(expiry_time),
                "limitIp": int(limit_ip),
                "totalGB": int(total_gb),
                "flow": "",
                "reset": 0,
            },
        }
        url = f"{self.base_url}/panel/api/clients/add"
        res = self.session.post(url, json=payload, timeout=10)
        ok = res.status_code == 200 and res.json().get("success", False)
        if not ok:
            raise RuntimeError("Panel add failed")
        return ok

    def delete_client_by_email(self, email: str, inbound_id: int | None = None) -> bool:
        """Удаляет клиента через /panel/api/clients/del/{email}"""
        url = f"{self.base_url}/panel/api/clients/del/{email}"
        payload = {"email": email}
        if inbound_id is not None:
            payload["id"] = int(inbound_id)
            payload["inboundId"] = int(inbound_id)

        res = self.session.post(url, json=payload, timeout=10)
        if res.status_code == 200 and res.json().get("success", False):
            return True

        res_del = self.session.delete(url, json=payload, timeout=10)
        if res_del.status_code == 200 and res_del.json().get("success", False):
            return True

        raise RuntimeError("Panel delete failed")

    def _sync_inbounds_exact(
        self,
        target_inbound_ids: list[int],
        email: str,
        tg_id: int,
        client_uuid: str,
        sub_uuid: str,
        group_name: str,
        total_gb: int,
        expiry_time: int,
        limit_ip: int,
    ):
        """
        Приводит инбаунды клиента в точное соответствие с target_inbound_ids:
        - добавляет в недостающие целевые инбаунды;
        - сохраняет остальные инбаунды, не удаляет клиента.
        """
        targets = set(map(int, target_inbound_ids))
        snapshot = self.get_all_inbounds()
        available = {int(ib["id"]) for ib in snapshot}
        if not targets <= available:
            raise RuntimeError("Configured inbound missing")
        entries = [(int(ib["id"]), cl) for ib in snapshot
                   for cl in self._parse_clients(ib) if cl.get("email") == email]
        present = {i for i, _ in entries}
        if targets <= present:
            return
        if entries:
            client = dict(entries[0][1])
            if any(any(c.get(k) != client.get(k) for k in ("id", "subId", "enable", "totalGB", "expiryTime")) for _, c in entries):
                raise RuntimeError("Inconsistent client records")
            self.update_profile(email, client, present | targets)
        else:
            for i in sorted(targets):
                self.add_client_to_inbound(i, client_uuid, sub_uuid, email, tg_id,
                                           group_name, total_gb, expiry_time, limit_ip)
        confirmed = self.get_all_inbounds()
        if not targets <= {int(ib["id"]) for ib in confirmed for c in self._parse_clients(ib) if c.get("email") == email and str(c.get("id")) == str(client_uuid)}:
            raise RuntimeError("Sync verification failed")

    def update_profile(self, email, client, ids):
        from urllib.parse import quote
        route = os.getenv("XUI_CLIENT_UPDATE_PATH", "/panel/api/clients/update/{email}")
        path = route.format(email=quote(email, safe=""), id=quote(str(client["id"]), safe=""))
        res = self.session.post(self.base_url + path, json={**client, "id": str(client["id"]), "email": email, "inboundIds": sorted(ids)}, timeout=10)
        if res.status_code != 200 or not res.json().get("success"):
            raise RuntimeError(f"Panel update failed (HTTP {res.status_code})")

    def process_user_promo(self, tg_id: int):
        email = f"tg_{tg_id}"
        existing_client = next((c for ib in self.get_all_inbounds() for c in self._parse_clients(ib) if c.get("email") == email), None)

        if not existing_client:
            client_uuid = str(uuid.uuid4())
            sub_uuid = str(uuid.uuid4())
            already_exists = False
        else:
            client_uuid = existing_client.get("id") or str(uuid.uuid4())
            sub_uuid = existing_client.get("subId") or client_uuid
            already_exists = True

        self._sync_inbounds_exact(
            target_inbound_ids=INBOUND_IDS,
            email=email,
            tg_id=tg_id,
            client_uuid=client_uuid,
            sub_uuid=sub_uuid,
            group_name=GROUP_PROMO,
            total_gb=0,
            expiry_time=0,
            limit_ip=PROMO_LIMIT_IP,
        )

        return sub_uuid, email, already_exists

    def _find_existing_premium_client(self, tg_id: int) -> dict | None:
        email = f"prem_{tg_id}"
        return next((c for ib in self.get_all_inbounds() for c in self._parse_clients(ib) if c.get("email") == email), None)

    def get_or_sync_user_premium_3d(self, tg_id: int):
        """
        Бесплатное получение премиум-аккаунта на 3 дня (1 ТБ, группа premium).
        Если аккаунт уже есть — синхронизирует инбаунды без пересоздания.
        """
        email = f"prem_{tg_id}"
        existing = self._find_existing_premium_client(tg_id)

        if existing:
            client_uuid = existing.get("id")
            sub_uuid = existing.get("subId") or client_uuid
            expiry_ms = int(existing.get("expiryTime") or 0)
            self._sync_inbounds_exact(
                target_inbound_ids=PREMIUM_INBOUND_IDS,
                email=email,
                tg_id=tg_id,
                client_uuid=client_uuid,
                sub_uuid=sub_uuid,
                group_name=GROUP_PREMIUM,
                total_gb=int(existing["totalGB"]),
                expiry_time=expiry_ms,
                limit_ip=PREMIUM_LIMIT_IP,
            )
            return sub_uuid, email, expiry_ms, True

        now_ms = int(time.time() * 1000)
        expiry_ms = now_ms + PREMIUM_INITIAL_MS
        client_uuid = str(uuid.uuid4())
        sub_uuid = str(uuid.uuid4())

        self._sync_inbounds_exact(
            target_inbound_ids=PREMIUM_INBOUND_IDS,
            email=email,
            tg_id=tg_id,
            client_uuid=client_uuid,
            sub_uuid=sub_uuid,
            group_name=GROUP_PREMIUM,
            total_gb=PREMIUM_TOTAL_GB,
            expiry_time=expiry_ms,
            limit_ip=PREMIUM_LIMIT_IP,
        )

        return sub_uuid, email, expiry_ms, False


    def renew_user_premium(self, tg_id: int, days=30, extra_bytes=PREMIUM_TOTAL_GB, plan=None, prepare=None, verify=None):
        """Update the existing global client without deleting or resetting traffic."""
        from urllib.parse import quote
        email = f"prem_{tg_id}"
        inbounds = self.get_all_inbounds()
        targets = set(PREMIUM_INBOUND_IDS)
        available = {int(ib["id"]) for ib in inbounds}
        if not targets <= available:
            raise RuntimeError("Configured premium inbound missing")
        entries = [(int(ib["id"]), cl) for ib in inbounds
                   for cl in self._parse_clients(ib) if cl.get("email") == email]
        before = audit_profiles(inbounds, traffic=True).get(email, [])
        now = int(time.time() * 1000)
        if not entries:
            if not days or not extra_bytes:
                raise RuntimeError("New premium requires both days and traffic")
            client_uuid, sub_uuid = str(uuid.uuid4()), str(uuid.uuid4())
            expiry, total = now + days * 86400000, extra_bytes
            if prepare:
                prepare({"id": client_uuid, "subId": sub_uuid, "expiry": expiry, "total": total, "ids": sorted(targets), "before": before, "days": days, "extra_bytes": extra_bytes})
            self._sync_inbounds_exact(PREMIUM_INBOUND_IDS, email, tg_id,
                                      client_uuid, sub_uuid, GROUP_PREMIUM,
                                      total, expiry, PREMIUM_LIMIT_IP)
            ids = targets
        else:
            client = dict(entries[0][1])
            client_uuid = str(client["id"])
            sub_uuid = client.get("subId") or client_uuid
            # Do not silently merge inconsistent client identities or limits.
            fields = ("id", "subId", "totalGB", "expiryTime", "enable")
            if any(any(cl.get(k) != client.get(k) for k in fields) for _, cl in entries):
                raise RuntimeError("Inconsistent premium client records")
            old_total = int(client["totalGB"])
            old_expiry = int(client["expiryTime"])
            if old_total < 0 or old_expiry < 0:
                raise RuntimeError("Unsupported premium limit or expiry")
            total = old_total + extra_bytes if old_total else 0
            expiry = (max(now, old_expiry) + days * 86400000 if old_expiry else 0) if days else old_expiry
            # Preserve existing memberships, add configured premium memberships.
            ids = {i for i, _ in entries} | targets
            if prepare:
                prepare({"id": client_uuid, "subId": sub_uuid, "expiry": expiry, "total": total, "ids": sorted(ids), "before": before, "days": days, "extra_bytes": extra_bytes})
            route = os.getenv("XUI_CLIENT_UPDATE_PATH", "/panel/api/clients/update/{email}")
            path = route.format(email=quote(email, safe=""), id=quote(client_uuid, safe=""))
            payload = {**client, "id": client_uuid, "email": email,
                       "totalGB": total, "expiryTime": expiry, "inboundIds": sorted(ids)}
            res = self.session.post(self.base_url + path, json=payload, timeout=10)
            if res.status_code != 200 or not res.json().get("success"):
                raise RuntimeError(f"Premium update failed (HTTP {res.status_code})")
        confirmed_snapshot = self.get_all_inbounds()
        confirmed = [(int(ib["id"]), cl) for ib in confirmed_snapshot
                     for cl in self._parse_clients(ib) if cl.get("email") == email]
        if not ids <= {i for i, _ in confirmed} or any(
            str(cl.get("id")) != client_uuid or (cl.get("subId") or client_uuid) != sub_uuid
            or int(cl.get("totalGB", -1)) != total or int(cl.get("expiryTime", -1)) != expiry
            for _, cl in confirmed):
            raise RuntimeError("Premium update verification failed")
        if verify:
            verify(audit_profiles(confirmed_snapshot, traffic=True).get(email, []))
        return sub_uuid, email, expiry, total

    def get_user_subscriptions_summary(self, tg_id: int) -> str:
        """Собирает сводку по подпискам и остаткам лимитов пользователя из панели"""
        all_inbounds = self.get_all_inbounds()
        promo_email = f"tg_{tg_id}"
        prem_email = f"prem_{tg_id}"

        promo_found = False
        promo_sub_id = None
        promo_used_bytes = 0

        prem_found = False
        prem_sub_id = None
        prem_used_bytes = 0
        prem_total_bytes = PREMIUM_TOTAL_GB
        prem_expiry = 0

        for ib in all_inbounds:
            client_stats = ib.get("clientStats") or []
            stats_by_email = {
                st.get("email"): st for st in client_stats if isinstance(st, dict) and st.get("email")
            }

            for cl in self._parse_clients(ib):
                em = cl.get("email")
                st = stats_by_email.get(em, {})
                used = int(st.get("up") or 0) + int(st.get("down") or 0)

                if em == promo_email:
                    promo_found = True
                    promo_sub_id = promo_sub_id or cl.get("subId") or cl.get("id")
                    promo_used_bytes += used

                elif em == prem_email:
                    prem_found = True
                    prem_sub_id = prem_sub_id or cl.get("subId") or cl.get("id")
                    prem_used_bytes += used
                    cl_expiry = int(cl.get("expiryTime") or 0)
                    if cl_expiry > prem_expiry:
                        prem_expiry = cl_expiry
                    cl_total = _normalize_total_bytes(cl.get("totalGB") or 0)
                    prem_total_bytes = cl_total

        lines = [f"📊 **Ваши подписки:**\n"]

        if promo_found:
            promo_link = f"{XUI_PUBLIC_URL}/pablodirov/{promo_sub_id}"
            lines.append(
                f"🎁 **Промо:**\n"
                f"• Использовано трафика: `{format_bytes(promo_used_bytes)}`\n"
                f"• Лимит: Безлимит | Устройства: до {PROMO_LIMIT_IP} IP\n"
                f"• Ссылка: `{promo_link}`\n"
            )
        else:
            lines.append("🎁 **Промо:** не оформлен\n")

        if prem_found:
            prem_link = f"{XUI_PUBLIC_URL}/pablodirov/{prem_sub_id}"
            rem_bytes = max(0, prem_total_bytes - prem_used_bytes)
            lines.append(
                f"💎 **Премиум:**\n"
                f"• Использовано: `{format_bytes(prem_used_bytes)}`\n"
                f"• Остаток лимита: `{format_bytes(rem_bytes) if prem_total_bytes else 'Безлимит'}` из `{format_bytes(prem_total_bytes) if prem_total_bytes else 'Безлимит'}`\n"
                f"• Действует до: `{format_expiry_human(prem_expiry)}`\n"
                f"• Ссылка: `{prem_link}`\n"
            )
        else:
            lines.append("💎 **Премиум:** не оформлен\n")

        lines.append(TERMS_NOTICE.strip())
        return "\n".join(lines)


try:
    xui = XUIClient(XUI_API_URL, API_TOKEN)
    logging.info("Клиент 3x-ui успешно инициализирован по токену!")
except Exception as e:
    logging.error("Ошибка инициализации X-UI")
    exit(1)


# Audit: one persisted baseline and per-user history; no traffic polling events.
audit_store = PaymentStore(os.getenv("SUBSCRIPTION_AUDIT_FILE", "/root/xui-bot/subscription_audit.json"))
audit_lock = threading.RLock()


def audit_profiles(inbounds, traffic=False):
    profiles = defaultdict(list)
    for ib in inbounds:
        settings = ib.get("settings", {})
        if isinstance(settings, str):
            settings = json.loads(settings)  # malformed snapshots must not look like deletions
        if not isinstance(settings, dict) or not isinstance(settings.get("clients", []), list):
            raise ValueError("Invalid inbound settings")
        stats = {st.get("email"): st for st in (ib.get("clientStats") or []) if isinstance(st, dict)}
        for c in settings.get("clients", []):
            email = c.get("email", "")
            if not isinstance(email, str) or not re.fullmatch(r"(?:tg|prem)_[0-9]+", email):
                continue
            # Hash identifiers: the audit must not duplicate usable subscription credentials.
            row = {"inbound": int(ib["id"]), "total": int(c.get("totalGB") or 0),
                   "expiry": int(c.get("expiryTime") or 0), "ip": c.get("limitIp"),
                   "identity": hashlib.sha256(json.dumps([c.get("id"), c.get("subId")]).encode()).hexdigest()}
            if traffic:
                st = stats.get(email)
                row["used"] = (int(st["up"]) + int(st["down"])) if st and st.get("up") is not None and st.get("down") is not None else None
            profiles[email].append(row)
    return {k: sorted(v, key=lambda r: (r["inbound"], r["identity"], r["total"], r["expiry"])) for k,v in profiles.items()}


def audit_observe(inbounds, source="panel", uid=None, charge=None, force=False):
    current = audit_profiles(inbounds)
    with audit_store.lock:
        data = audit_store.records
        previous = data.get("baseline")
        if previous is None:
            audit_store.replace({**data, "baseline": current})
            return
        events = dict(data.get("events", {}))
        changed = False
        for email in sorted(set(previous) | set(current)):
            before, after = previous.get(email, []), current.get(email, [])
            owner = email.split("_", 1)[1]
            own = uid is not None and owner == str(uid)
            if before == after and not (force and own and email.startswith("prem_")):
                continue
            event = {"time": int(time.time()), "profile": email, "source": source if own else "panel", "before": before, "after": after}
            if own and charge: event["charge"] = charge
            events[owner] = [*events.get(owner, []), event]
            changed = True
        if changed or previous != current:
            audit_store.replace({**data, "baseline": current, "events": events})


def audited_operation(fn, uid, source, charge, *args):
    # Serialize only audited mutations and scans, not ordinary read requests or bans.
    with audit_lock:
        try:
            audit_observe(xui.get_all_inbounds())
        except Exception:
            logging.exception("Audit before mutation unavailable")
        try:
            result = fn(uid, *args)
        except Exception:
            try:
                audit_observe(xui.get_all_inbounds(), source + " (не подтверждено)", uid, charge)
            except Exception:
                logging.exception("Audit after failed mutation unavailable")
            raise
        try:
            audit_observe(xui.get_all_inbounds(), source, uid, charge, force=source in ("payment", "grant", "free renewal"))
        except Exception:
            # Never turn a confirmed payment into a retry solely due to audit failure.
            logging.exception("Audit after confirmed mutation unavailable")
        return result


def audit_scan():
    with audit_lock:
        audit_observe(xui.get_all_inbounds())


async def audit_loop():
    while True:
        try:
            await panel_call(audit_scan)
        except Exception:
            logging.exception("Subscription audit scan failed")
        await asyncio.sleep(300)


def audit_date(ts):
    return time.strftime("%d.%m.%Y %H:%M:%S UTC", time.gmtime(ts)) if ts else "неизвестно"


def audit_state(rows):
    if rows is None: return "нет исторических данных"
    if not rows: return "профиль отсутствует"
    groups = defaultdict(list)
    for r in rows:
        groups[(r["total"], r["expiry"], r.get("ip"))].append(r["inbound"])
    lines = [f"Инбаунды {','.join(map(str, ids))}: лимит {format_bytes(total) if total else 'безлимит'}, до {format_expiry_human(expiry)}, IP {ip}" for (total, expiry, ip), ids in groups.items()]
    if any("used" in r for r in rows):
        lines.append("Расход по инбаундам: " + ", ".join(f"{r['inbound']}: {format_bytes(r['used']) if r.get('used') is not None else 'нет данных'}" for r in rows))
    return "\n".join(lines)


def payment_keyboard(charge):
    # Telegram callback_data is limited to 64 bytes; use a stable digest instead.
    token = hashlib.sha256(charge.encode()).hexdigest()[:32]
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Подробнее", callback_data="paydetail:"+token)]])


async def send_payment_detail(message, charge):
    rec = payment_store.records.get(charge)
    if rec is None:
        await message.answer("Платёж не найден."); return
    plan = rec.get("plan") or {}
    uid = rec.get("tg_id")
    lines = [f"Платёж {charge}", f"UID: {user_label(uid)}", f"Ник при оплате: {rec.get('username') or 'неизвестен'}", f"Дата: {audit_date(rec.get('time'))}", f"Сумма: {rec.get('amount','?')} Stars | {rec.get('status','?')}", "До начисления:\n"+audit_state(plan.get("before"))]
    if plan:
        lines.append(f"План: {plan.get('days','?')} дней, {format_bytes(plan['extra_bytes']) if 'extra_bytes' in plan else 'не записано'}; лимит {format_bytes(plan['total']) if plan['total'] else 'безлимит'}, до {format_expiry_human(plan['expiry'])}")
    lines.append(("Снимок при поздней сверке (не на момент оплаты):\n" if rec.get("reconciled") else "Подтверждённый снимок:\n")+audit_state(rec.get("after")))
    if rec.get("verified_at"): lines.append("Проверено: "+audit_date(rec["verified_at"]))
    if uid:
        try:
            ibs = await panel_call(xui.get_all_inbounds)
            lines.append("Сейчас в панели:\n"+audit_state(audit_profiles(ibs, True).get(f"prem_{uid}", [])))
        except Exception:
            lines.append("Текущее состояние недоступно.")
    lines.append("Расход показан отдельно по инбаундам: суммирование может дублировать глобальные счётчики.")
    text = "\n\n".join(lines)
    for start in range(0,len(text),3500):
        await message.answer(text[start:start+3500])


def build_qr_photo(link: str) -> BufferedInputFile:
    qr_img = qrcode.make(link)
    bio = BytesIO()
    qr_img.save(bio, "PNG")
    bio.seek(0)
    return BufferedInputFile(bio.read(), filename="qr.png")


async def send_promo_access(target_message: types.Message, tg_id: int):
    async with user_locks[tg_id]:
        if blocked(tg_id, "vpn") or blocked(tg_id, "bot"):
            raise RuntimeError("Access restricted")
        sub_uuid, email, already_exists = await panel_call(audited_operation, xui.process_user_promo, tg_id, "promo", None)

    sub_link = f"{XUI_PUBLIC_URL}/pablodirov/{sub_uuid}"
    photo = build_qr_photo(sub_link)

    header_text = (
        "ℹ️ **Промо-доступ обновлён:**\n\n"
        if already_exists
        else "✅ **Ваш промо-доступ успешно создан!**\n\n"
    )

    await target_message.answer_photo(
        photo=photo,
        caption=(
            header_text
            + "♾ **Трафик:** Безлимит\n"
            f"📱 **Устройства:** До {PROMO_LIMIT_IP} IP одновременно\n\n"
            "🔗 **Ваша ссылка на подписку:**\n"
            f"`{sub_link}`\n\n"
            "Рекомендуемые клиенты: Happ, Streisland, Shadowrocket, Eclave, v2rayNG, INCY, Throne.\n"
            "NO TORRENT! NO SPAM! Иначе - БАН!\n"
            f"{TERMS_NOTICE}"
        ),
        parse_mode="Markdown",
    )


async def send_premium_get_or_sync(target_message: types.Message, tg_id: int):
    async with user_locks[tg_id]:
        if blocked(tg_id, "vpn") or blocked(tg_id, "bot"):
            raise RuntimeError("Access restricted")
        existing = await panel_call(xui._find_existing_premium_client, tg_id)
        if unresolved(tg_id):
            await target_message.answer("Предыдущий платёж требует проверки. /paysupport")
            return
        if not existing and str(tg_id) in trial_store.records:
            await target_message.answer("Пробный премиум уже использован. Вы можете оформить платную подписку.")
            return
        trial_store.put(str(tg_id), {"status": "reserved", "time": int(time.time())})
        sub_uuid, email, expiry_ms, already_exists = await panel_call(
            audited_operation, xui.get_or_sync_user_premium_3d, tg_id, "trial/sync", None
        )

    sub_link = f"{XUI_PUBLIC_URL}/pablodirov/{sub_uuid}"

    if already_exists:
        await target_message.answer(
            "🔄 **Премиум-профиль уже существует — подписка актуализирована!**\n"
            f"Чтобы продлить на **+{PREMIUM_RENEW_DAYS} дней**, нажмите **«🔄 Продлить премиум (+30 дней)»**.\n\n"
            f"⏳ **Действует до:** `{format_expiry_human(expiry_ms)}`\n"
            f"🔗 **Ссылка:** `{sub_link}`\n\n"
            f"{TERMS_NOTICE}",
            parse_mode="Markdown",
        )
        return

    photo = build_qr_photo(sub_link)
    await target_message.answer_photo(
        photo=photo,
        caption=(
            f"💎 **Ваш бесплатный премиум-доступ на {PREMIUM_INITIAL_DAYS} дня создан!**\n\n"
            "📦 **Лимит трафика:** 1 ТБ\n"
            f"⏳ **Действует до:** `{format_expiry_human(expiry_ms)}`\n"
            f"📱 **Устройства:** До {PREMIUM_LIMIT_IP} IP одновременно\n\n"
            "🔗 **Ваша премиум-ссылка на подписку:**\n"
            f"`{sub_link}`\n\n"
            f"{TERMS_NOTICE}"
        ),
        parse_mode="Markdown",
    )


async def send_renew_result(message, result):
    sub_uuid, email, expiry, total = result
    link = f"{XUI_PUBLIC_URL}/pablodirov/{sub_uuid}"
    await message.answer_photo(photo=build_qr_photo(link), caption=(
        f"✅ Премиум активирован / продлён на {PREMIUM_RENEW_DAYS} дней!\n"
        f"Общий лимит: {format_bytes(total) if total else 'Безлимит'}\nДо: {format_expiry_human(expiry)}\n"
        f"Ссылка: `{link}`\n{TERMS_NOTICE}"), parse_mode="Markdown")

# Подписанный счёт: привязка к пользователю, цене и сроку действия.
def make_payload(tg_id):
    body = f"p1:{tg_id}:{STARS_RENEW_PRICE}:{int(time.time())}:{uuid.uuid4().hex[:16]}"
    sig = hmac.new(BOT_TOKEN.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return body + ":" + sig

def valid_payment(payload, tg_id, currency, amount, checkout=False):
    try:
        version, uid, price, ts, nonce, sig = payload.split(":")
        body = payload.rsplit(":", 1)[0]
        expected = hmac.new(BOT_TOKEN.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
        return (version == "p1" and hmac.compare_digest(sig, expected)
                and int(uid) == tg_id and currency == "XTR" and int(price) == amount
                and amount > 0 and (not checkout or (amount == STARS_RENEW_PRICE
                and 0 <= time.time()-int(ts) <= 3600)))
    except (ValueError, TypeError):
        return False

async def trigger_premium_renew_action(target_message, tg_id):
    if blocked(tg_id, "vpn") or blocked(tg_id, "bot"):
        await target_message.answer("Оформление доступа ограничено. Используйте контакты поддержки.")
        return
    if not RENEW_REQUIRES_STARS:
        async with user_locks[tg_id]:
            if blocked(tg_id, "vpn") or blocked(tg_id, "bot"):
                return
            if unresolved(tg_id):
                await target_message.answer("Предыдущий платёж требует проверки. /paysupport")
                return
            result = await panel_call(audited_operation, xui.renew_user_premium, tg_id, "free renewal", None)
        await send_renew_result(target_message, result)
        return
    await target_message.answer_invoice(
        title="Премиум на 30 дней", description="Создание или продление подписки на 30 дней, 1 ТБ плюс остаток.",
        payload=make_payload(tg_id), currency="XTR", provider_token="",
        prices=[LabeledPrice(label="30 дней", amount=STARS_RENEW_PRICE)])

@dp.pre_checkout_query()
async def on_pre_checkout_query(query):
    if blocked(query.from_user.id, "bot") or blocked(query.from_user.id, "vpn"):
        await query.answer(ok=False, error_message="Оформление доступа ограничено.")
        return
    if unresolved(query.from_user.id):
        await query.answer(ok=False, error_message="Предыдущий платёж требует проверки. /paysupport")
        return
    ok = valid_payment(query.invoice_payload, query.from_user.id, query.currency, query.total_amount, True)
    if ok:
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Счёт устарел или недействителен. Создайте новый.")

@dp.message(F.successful_payment)
async def on_successful_payment(message):
    p = message.successful_payment
    uid = message.from_user.id
    charge = p.telegram_payment_charge_id
    async with user_locks[uid]:
        if not charge:
            await message.answer("Не удалось идентифицировать платёж. Обратитесь в /paysupport.")
            return
        old = payment_store.records.get(charge)
        if old:
            await message.answer(("Платёж уже учтён." if old["status"] == "completed" else "Платёж уже зарегистрирован. Статус: " + old["status"]) + f"\nID платежа: {charge}\n/mypayments — история платежей")
            return
        record = {"tg_id": uid, "username": message.from_user.username, "amount": p.total_amount, "payload": p.invoice_payload, "currency": p.currency, "time": int(time.time()), "status": "review"}
        try:
            payment_store.put(charge, record)
            if not valid_payment(p.invoice_payload, uid, p.currency, p.total_amount):
                await message.answer(f"Платёж требует проверки. /paysupport. ID: {charge}")
                return
            if blocked(uid, "vpn") or blocked(uid, "bot"):
                await message.answer(f"Оплата получена и требует ручной проверки. /paysupport. ID: {charge}")
                if SUPPORT_ADMIN_ID:
                    try:
                        await bot.send_message(SUPPORT_ADMIN_ID, f"Платёж заблокированного пользователя {uid}: {charge}. Требуется ручная проверка или возврат.")
                    except TelegramAPIError:
                        logging.warning("Payment review notification failed")
                return
            payment_store.put(charge, {**record, "status": "processing"})
            if unresolved(uid, exclude=charge):
                raise RuntimeError("Earlier payment requires review")
            def prepare(plan):
                payment_store.put(charge, {**record, "status": "processing", "plan": plan})
            def verify(after):
                payment_store.put(charge, {**payment_store.records[charge], "after": after, "verified_at": int(time.time())})
            result = await panel_call(audited_operation, xui.renew_user_premium, uid, "payment", charge, 30, PREMIUM_TOTAL_GB, None, prepare, verify)
            payment_store.put(charge, {**payment_store.records[charge], "status": "completed"})
            trial_store.put(str(uid), {"status": "used"})
        except Exception:
            logging.error("Payment processing failed; manual reconciliation required; charge=%s", charge)
            if SUPPORT_ADMIN_ID:
                try:
                    await bot.send_message(SUPPORT_ADMIN_ID, f"Платёж {charge}, пользователь {uid}: требуется ручная проверка панели и журнала.")
                except TelegramAPIError:
                    logging.warning("Payment review notification failed")
            await message.answer(f"Оплата получена, но активация требует проверки. /paysupport. ID: {charge}")
            return
    # Ошибка доставки QR не должна приводить к повторному продлению.
    await message.answer(f"Оплата подтверждена: {p.total_amount} Stars.\nID платежа: {charge}\nИстория: /mypayments\nДля запроса возврата: /paysupport")
    await send_renew_result(message, result)


async def send_manual_pdf(target_message: types.Message):
    if not os.path.isfile(MANUAL_FILE_PATH):
        await target_message.answer("❌ Файл руководства не найден на сервере.")
        return

    doc = FSInputFile(MANUAL_FILE_PATH, filename="Manual.pdf")
    await target_message.answer_document(
        document=doc,
        caption=f"📘 **Руководство пользования сетью**\n\n{TERMS_NOTICE}",
        parse_mode="Markdown",
    )


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    support_sessions.pop(message.from_user.id, None)
    await message.answer(
        f"Привет, {message.from_user.first_name}!\n\n"
        f"{TERMS_NOTICE}"
        "Выберите нужный раздел в меню:",
        reply_markup=get_main_reply_keyboard(),
    )
    await message.answer(
        "Быстрые действия:",
        reply_markup=get_start_inline_keyboard(),
    )


# --- Обработчики кнопок нижней клавиатуры ---
@dp.message(F.text == "📊 Моя подписка")
async def reply_my_sub(message: types.Message):
    try:
        summary = await panel_call(xui.get_user_subscriptions_summary, message.from_user.id)
        await message.answer(summary, parse_mode="Markdown")
    except Exception as e:
        logging.error("Ошибка получения сводки подписки")
        await message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.message(F.text == "ℹ️ Инфо")
async def reply_info(message: types.Message):
    await message.answer(get_tariffs_info_text(), parse_mode="Markdown")


@dp.message(F.text == "📬 Контакты")
async def reply_contacts(message: types.Message):
    await message.answer(get_contacts_text(), parse_mode="Markdown")


@dp.message(F.text == "🎁 Промо-доступ")
async def reply_promo(message: types.Message):
    wait_msg = await message.answer("Обновляем промо-доступ...")
    try:
        await send_promo_access(message, message.from_user.id)
    except Exception as e:
        logging.error(
    "Ошибка создания промо-клиента: %s",
    type(e).__name__ + (
        ": " + str(e) if type(e) is RuntimeError else ""
    )
)
        await message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")
    finally:
        await wait_msg.delete()


@dp.message(F.text == "💎 Получить премиум")
async def reply_premium_get(message: types.Message):
    wait_msg = await message.answer(f"Проверяем / создаём премиум-доступ на {PREMIUM_INITIAL_DAYS} дня...")
    try:
        await send_premium_get_or_sync(message, message.from_user.id)
    except Exception as e:
        logging.error("Ошибка получения/синхронизации премиум-клиента")
        await message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")
    finally:
        await wait_msg.delete()


@dp.message(F.text == "🔄 Продлить премиум (+30 дней)")
async def reply_premium_renew(message: types.Message):
    try:
        await trigger_premium_renew_action(message, tg_id=message.from_user.id)
    except Exception as e:
        logging.error("Ошибка продления премиума")
        await message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.message(F.text == "🌐 DNS-туннель (free)")
async def reply_dns_tunnel(message: types.Message):
    await message.answer(get_dns_tunnel_text(), parse_mode="Markdown", disable_web_page_preview=True)


@dp.message(F.text == "📘 Руководство пользования сетью")
async def reply_manual(message: types.Message):
    try:
        await send_manual_pdf(message)
    except Exception as e:
        logging.error("Ошибка отправки руководства")
        await message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


# --- Обработчики inline-кнопок ---
@dp.callback_query(F.data == "my_sub")
async def cb_my_sub(callback: types.CallbackQuery):
    await callback.answer("Загружаем данные подписки...")
    try:
        summary = await panel_call(xui.get_user_subscriptions_summary, callback.from_user.id)
        await callback.message.answer(summary, parse_mode="Markdown")
    except Exception as e:
        logging.error("Ошибка получения сводки подписки")
        await callback.message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.callback_query(F.data == "show_info")
async def cb_show_info(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer(get_tariffs_info_text(), parse_mode="Markdown")


@dp.callback_query(F.data == "show_contacts")
async def cb_show_contacts(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer(get_contacts_text(), parse_mode="Markdown")


@dp.callback_query(F.data == "get_promo")
async def cb_promo(callback: types.CallbackQuery):
    await callback.answer("Обновляем промо...")
    try:
        await send_promo_access(callback.message, callback.from_user.id)
    except Exception as e:
        logging.exception("Ошибка создания промо-клиента")
        await callback.message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.callback_query(F.data == "get_premium")
async def cb_premium_get(callback: types.CallbackQuery):
    await callback.answer("Проверяем премиум...")
    try:
        await send_premium_get_or_sync(callback.message, callback.from_user.id)
    except Exception as e:
        logging.error("Ошибка получения/синхронизации премиум-клиента")
        await callback.message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.callback_query(F.data == "renew_premium_1m")
async def cb_premium_renew(callback: types.CallbackQuery):
    await callback.answer("Обрабатываем продление...")
    try:
        await trigger_premium_renew_action(callback.message, tg_id=callback.from_user.id)
    except Exception as e:
        logging.error("Ошибка продления премиума")
        await callback.message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


@dp.callback_query(F.data == "get_dns_tunnel")
async def cb_dns_tunnel(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.answer(get_dns_tunnel_text(), parse_mode="Markdown", disable_web_page_preview=True)


@dp.callback_query(F.data == "get_manual")
async def cb_manual(callback: types.CallbackQuery):
    await callback.answer("Отправляем руководство...")
    try:
        await send_manual_pdf(callback.message)
    except Exception as e:
        logging.error("Ошибка отправки руководства")
        await callback.message.answer("Сейчас не удалось выполнить запрос. Попробуйте позже или обратитесь в поддержку.")


# ==================== ПОДДЕРЖКА ====================
# Маршрут ответа подписан HMAC и хранится в сообщении бота у администратора.
# Поэтому ответы на старые обращения работают даже после перезапуска.
SUPPORT_ADMIN_ID = int(os.getenv("SUPPORT_ADMIN_ID", "0"))
support_sessions = {}
support_limits = {}
support_global = []
support_slots = asyncio.Semaphore(4)


def support_tag(uid):
    return hmac.new(BOT_TOKEN.encode(), f"support:{uid}".encode(), hashlib.sha256).hexdigest()[:24]


def support_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✖ Завершить обращение", callback_data="support_close")]])


async def support_open(message, uid):
    if blocked(uid, "mute"):
        await message.answer("Отправка сообщений в поддержку ограничена. Используйте контакты.")
        return
    if not SUPPORT_ADMIN_ID or uid == SUPPORT_ADMIN_ID:
        await message.answer("Для связи используйте контакты в разделе поддержки.")
        return
    now = time.monotonic()
    for key, expiry in list(support_sessions.items()):
        if expiry <= now:
            support_sessions.pop(key, None)
    if len(support_sessions) >= 5000 and uid not in support_sessions:
        await message.answer("Поддержка сейчас загружена. Попробуйте чуть позже.")
        return
    support_sessions[uid] = now + 1800
    await message.answer("✉️ Опишите проблему и приложите скриншоты, если нужно. Каждое сообщение отправляется администратору. Не присылайте пароли, QR-коды и ссылки подписок.\n\nДля выхода нажмите кнопку ниже или /cancel. Режим действует 30 минут.", reply_markup=support_keyboard())


@dp.callback_query(F.data == "support_open")
async def support_open_callback(callback):
    await callback.answer()
    await support_open(callback.message, callback.from_user.id)


@dp.message(Command("myid"))
async def support_myid(message):
    await message.answer(f"Ваш Telegram ID: {message.from_user.id}")


@dp.message(Command("support"))
async def support_open_command(message):
    await support_open(message, message.from_user.id)


@dp.callback_query(F.data == "support_close")
async def support_close_callback(callback):
    support_sessions.pop(callback.from_user.id, None)
    await callback.answer()
    await callback.message.answer("Режим отправки сообщений завершён. Ответ администратора всё равно придёт сюда.", reply_markup=get_main_reply_keyboard())


@dp.message(Command("cancel"))
async def support_cancel(message):
    support_sessions.pop(message.from_user.id, None)
    await message.answer("Режим отправки сообщений завершён.", reply_markup=get_main_reply_keyboard())


def support_media_ok(message):
    return bool(message.text or message.photo or (message.document and message.document.mime_type in {"image/png", "image/jpeg", "image/webp", "image/gif"} and (message.document.file_size or 0) <= 20 * 1024 * 1024))


def support_route(message):
    original = message.reply_to_message
    if not original or original.reply_to_message or not original.from_user or original.from_user.id != bot.id:
        return None
    # Заголовок создаёт только бот. Пользовательский контент копируется отдельно.
    text = original.text or ""
    first = text.split("\n", 1)[0]
    parts = first.split(":")
    if len(parts) != 3 or parts[0] != "SUPPORT" or not parts[1].isdigit():
        return None
    uid = int(parts[1])
    return uid if uid > 0 and uid != SUPPORT_ADMIN_ID and hmac.compare_digest(parts[2], support_tag(uid)) else None




# ==================== МОДЕРАЦИЯ ====================
BAN_FILE = os.getenv("BANNED_USERS_FILE", "/root/xui-bot/banned_users.json")
ban_store = PaymentStore(BAN_FILE)


def blocked(uid, kind):
    return bool(ban_store.records.get(str(uid), {}).get(kind))


def moderation_keyboard(uid):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=("Снять " if blocked(uid, kind) else "") + label,
                             callback_data=f"mod:{kind}:{uid}:{int(not blocked(uid, kind))}")
    ] for kind, label in (("bot", "🚫 Бан бота"), ("mute", "🔇 Мут"), ("vpn", "⛔ Бан VPN"))])


class ModerationMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        remember_identity(user)
        if not user or user.id == SUPPORT_ADMIN_ID or getattr(event, "successful_payment", None):
            return await handler(event, data)
        uid = user.id
        action = getattr(event, "data", None) or getattr(event, "text", None) or ""
        if blocked(uid, "bot") and action not in ("/mypayments", "/paysupport", "pay_help", "show_contacts", "📬 Контакты"):
            if isinstance(event, types.CallbackQuery):
                await event.answer("Доступ к боту ограничен.")
            elif action == "/start":
                await event.answer("Доступ к боту ограничен. " + CONTACT_EMAIL)
            return
        if blocked(uid, "vpn") and action in {"get_promo", "get_premium", "renew_premium_1m", "🎁 Промо-доступ", "💎 Получить премиум", "🔄 Продлить премиум (+30 дней)"}:
            if isinstance(event, types.CallbackQuery):
                await event.answer("Оформление доступа ограничено.")
            else:
                await event.answer("Оформление доступа ограничено.")
            return
        return await handler(event, data)


def set_vpn_enabled(uid, enabled, restore=None):
    # API update route is configurable because 3x-ui forks differ.
    route = os.getenv("XUI_CLIENT_UPDATE_PATH", "/panel/api/clients/update/{email}")
    clients = {}
    for ib in xui.get_all_inbounds():
        for cl in xui._parse_clients(ib):
            email = cl.get("email")
            if email in (f"tg_{uid}", f"prem_{uid}"):
                clients.setdefault(email, []).append((int(ib["id"]), cl))
    for email, entries in clients.items():
        target = bool(restore.get(email, True)) if enabled and restore is not None else enabled
        if all(bool(cl.get("enable")) == target for _, cl in entries):
            continue
        client = dict(entries[0][1], enable=target)
        ids = [i for i, _ in entries]
        from urllib.parse import quote
        path = route.format(email=quote(email, safe=""), id=quote(str(client.get("id", "")), safe=""))
        payload = {
            **client,
            "id": str(client["id"]),
            "email": email,
            "enable": target,
            "inboundIds": ids,
        }

        res = xui.session.post(
            xui.base_url + path,
            json=payload,
            timeout=10
        )

        if res.status_code != 200 or not res.json().get("success"):
            raise RuntimeError(
                f"Panel update failed (HTTP {res.status_code}): "
                f"{res.json().get('msg', 'No message')}"
            )
    # Never claim success until the panel confirms all matching records.
    seen = set()
    for ib in xui.get_all_inbounds():
        for cl in xui._parse_clients(ib):
            email = cl.get("email")
            if email in clients:
                seen.add((email, int(ib["id"])))
                target = bool(restore.get(email, True)) if enabled and restore is not None else enabled
                if bool(cl.get("enable")) != target:
                    raise RuntimeError("Panel verification failed")
    if not {(email, i) for email, entries in clients.items() for i, _ in entries} <= seen:
        raise RuntimeError("Panel client disappeared")
    return len(clients)


async def moderate(uid, kind, enabled):
    if uid <= 0 or uid == SUPPORT_ADMIN_ID:
        return "Недопустимый ID."
    async with user_locks[uid]:
        record = dict(ban_store.records.get(str(uid), {}))
        if kind != "vpn":
            record[kind] = enabled
            ban_store.put(str(uid), record)
            if enabled:
                support_sessions.pop(uid, None)
            return f"{kind}: {'включён' if enabled else 'снят'} для {uid}."
        if enabled:
            if not record.get("vpn"):
                inbounds = await panel_call(xui.get_all_inbounds)
                restore = {}
                for ib in inbounds:
                    for cl in xui._parse_clients(ib):
                        if cl.get("email") in (f"tg_{uid}", f"prem_{uid}"):
                            email = cl["email"]
                            state = bool(cl.get("enable"))
                            if email in restore and restore[email] != state:
                                return "Разные статусы клиента в инбаундах. Требуется ручная проверка."
                            restore[email] = state
                record["vpn_restore"] = restore
            record["vpn"] = True
            ban_store.put(str(uid), record)
        elif not record.get("vpn"):
            return "VPN-бан не установлен."
        try:
            count = await panel_call(set_vpn_enabled, uid, not enabled, record.get("vpn_restore", {}))
        except Exception as e:
            logging.warning(
    "VPN moderation failed: %s",
    str(e) if type(e) is RuntimeError else type(e).__name__
)
            return "VPN: операция не подтверждена панелью. Блокировка в боте сохранена. Повторите команду или проверьте панель вручную."
        if not enabled:
            record["vpn"] = False
            record.pop("vpn_restore", None)
            ban_store.put(str(uid), record)
        return f"VPN: {'отключён' if enabled else 'восстановлен'} для {uid}. Найдено профилей: {count}."


@dp.message(Command("ban", "unban", "mute", "unmute", "banvpn", "unbanvpn", "banlist"))
async def moderation_command(message):
    if message.from_user.id != SUPPORT_ADMIN_ID:
        return
    parts = message.text.split()
    cmd = parts[0].split("@")[0][1:]
    if cmd == "banlist":
        rows = [f"{user_label(uid)}: " + ", ".join(k for k in ("bot", "mute", "vpn") if rec.get(k)) for uid, rec in ban_store.records.items() if any(rec.get(k) for k in ("bot", "mute", "vpn"))]
        for i in range(0, len(rows), 50):
            await message.answer("\n".join(rows[i:i+50]))
        if not rows:
            await message.answer("Список пуст.")
        return
    if len(parts) != 2 or not parts[1].isdigit() or len(parts[1]) > 16:
        await message.answer(f"Использование: /{cmd} Telegram_ID")
        return
    kind = {"ban":"bot", "unban":"bot", "mute":"mute", "unmute":"mute", "banvpn":"vpn", "unbanvpn":"vpn"}[cmd]
    try:
        await message.answer(await moderate(int(parts[1]), kind, not cmd.startswith("un")))
    except Exception:
        logging.warning("Moderation command failed")
        await message.answer("Не удалось выполнить операцию. Проверьте журнал и панель.")


@dp.callback_query(F.data.startswith("mod:"))
async def moderation_callback(callback):
    if callback.from_user.id != SUPPORT_ADMIN_ID:
        await callback.answer()
        return
    _, kind, uid, enabled = callback.data.split(":")
    if kind not in ("bot", "mute", "vpn") or not uid.isdigit() or enabled not in ("0", "1"):
        await callback.answer()
        return
    await callback.answer()
    try:
        await callback.message.answer(await moderate(int(uid), kind, enabled == "1"))
        await callback.message.edit_reply_markup(reply_markup=moderation_keyboard(int(uid)))
    except Exception:
        logging.warning("Moderation callback failed")
        await callback.message.answer("Не удалось выполнить операцию. Проверьте панель.")


dp.message.outer_middleware(ModerationMiddleware())
dp.callback_query.outer_middleware(ModerationMiddleware())



def unresolved(uid, exclude=None):
    return any(k != exclude and r.get('tg_id') == uid and r.get('status') not in ('completed', 'refunded') for k,r in payment_store.records.items())

def admin_user_rows(inbounds):
    profiles = audit_profiles(inbounds, traffic=True)
    users = defaultdict(dict)
    for email, rows in profiles.items():
        kind, uid = email.split('_', 1)
        users[uid][kind] = rows
    return users


def profile_status(rows, now):
    if not rows:
        return 'нет'
    states = {('истёк' if r['expiry'] > 0 and r['expiry'] <= now else 'срок действителен') for r in rows}
    return '/'.join(sorted(states))


def user_page_keyboard(cmd, page, pages, mode='all'):
    buttons = []
    if page > 1:
        buttons.append(InlineKeyboardButton(text='◀', callback_data=f'admpage:{cmd}:{page-1}:{mode}'))
    if page < pages:
        buttons.append(InlineKeyboardButton(text='▶', callback_data=f'admpage:{cmd}:{page+1}:{mode}'))
    rows = [buttons] if buttons else []
    rows.append([InlineKeyboardButton(text='Админка', callback_data='adm:admin')])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def admin_overview(message, cmd, args):
    mode = 'all'
    page = 1
    if args and args[0] in ('all', 'panel', 'payment', 'grant', 'promo', 'premium', 'expired'):
        mode = args[0]; args = args[1:]
    allowed = {'changes': {'all','panel','payment','grant'}, 'users': {'all','promo','premium','expired'}, 'stats': {'all'}}
    if mode not in allowed[cmd] or len(args)>1 or (args and (not args[0].isdigit() or len(args[0])>8 or int(args[0])<1)):
        await message.answer(ADMIN_HELP[cmd]); return
    if args: page = int(args[0])
    if cmd == 'changes':
        try: await panel_call(audit_scan)
        except Exception: await message.answer('Панель недоступна; сохранённая история.')
        events = [(uid,e) for uid, es in audit_store.records.get('events',{}).items() for e in es if mode=='all' or e.get('source','').startswith(mode)]
        events.sort(key=lambda pair: pair[1].get('time',0), reverse=True)
        size=5; pages=max(1,(len(events)+size-1)//size); page=min(page,pages)
        await message.answer(f'Общая история: {len(events)} событий | {page}/{pages} | {mode}', reply_markup=user_page_keyboard(cmd,page,pages,mode))
        for uid,e in events[(page-1)*size:page*size]:
            before,after=e['before'],e['after']
            text=f"{audit_date(e['time'])} | {user_label(uid)} | {e['profile']} | {e['source']}\nДо: {audit_state(before)}\nПосле: {audit_state(after)}"
            if before and after and {r['identity'] for r in before}!={r['identity'] for r in after}: text+='\nИзменён UUID/subId.'
            if e.get('charge'): text+='\nПлатёж: '+e['charge']
            for i in range(0,len(text),3500): await message.answer(text[i:i+3500])
        return
    ibs=await panel_call(xui.get_all_inbounds)
    users=admin_user_rows(ibs); now=int(time.time()*1000)
    expired=lambda u: bool(u.get('prem')) and all(r['expiry']>0 and r['expiry']<=now for r in u['prem'])
    if cmd=='stats':
        promo=sum('tg' in u for u in users.values()); prem=sum('prem' in u for u in users.values()); exp=sum(expired(u) for u in users.values())
        payments=list(payment_store.records.values())
        await message.answer(f'📊 VPN-статистика\nУникальных пользователей: {len(users)}\nПромо: {promo}\nПремиум: {prem}\nОба профиля: {promo+prem-len(users)}\nПремиум с истёкшим сроком во всех инбаундах: {exp}\nПремиум с хотя бы одним неистёкшим/бессрочным профилем: {prem-exp}\nVPN-баны среди текущих пользователей: {sum(blocked(int(uid),"vpn") for uid in users)}\nИзвестные @ники: {sum(bool(identity_store.records.get(uid,{}).get("username")) for uid in users)}\nИнбаунды панели: {len(ibs)}\nПлатежи: {len(payments)}\nЗавершены: {sum(r.get("status")=="completed" for r in payments)}\nВозвращены: {sum(r.get("status")=="refunded" for r in payments)}\nОжидают проверки: {sum(r.get("status") not in ("completed","refunded") for r in payments)}\nСрок не гарантирует доступ: лимит или enable могут ограничивать подключение.', reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='👥 Пользователи',callback_data='adm:users'),InlineKeyboardButton(text='📜 Все изменения',callback_data='adm:changes')]])); return
    selected=[(uid,u) for uid,u in users.items() if mode=='all' or (mode=='promo' and 'tg' in u) or (mode=='premium' and 'prem' in u) or (mode=='expired' and expired(u))]
    selected.sort(key=lambda pair:int(pair[0])); size=8; pages=max(1,(len(selected)+size-1)//size); page=min(page,pages)
    await message.answer(f'👥 VPN-пользователи: {len(selected)} | {page}/{pages} | {mode}\nНики из локального журнала; расход по инбаундам без суммирования.',reply_markup=user_page_keyboard(cmd,page,pages,mode))
    for uid,u in selected[(page-1)*size:page*size]:
        lines=[user_label(uid)]
        for kind, label in [('tg','Промо'),('prem','Премиум')]:
            if kind in u: lines.append(f'{label}: {profile_status(u[kind],now)}\n{audit_state(u[kind])}')
        if blocked(int(uid),'vpn'): lines.append('VPN-бан в боте')
        text='\n'.join(lines)
        for i in range(0,len(text),3500): await message.answer(text[i:i+3500])
        await message.answer(f'Действия: {uid}',reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Профиль',callback_data=f'admuser:userinfo:{uid}'),InlineKeyboardButton(text='История',callback_data=f'admuser:history:{uid}')]]))


ADMIN_HELP = {
    'changes': '/changes [all|panel|payment|grant] [PAGE] — общая история',
    'users': '/users [all|promo|premium|expired] [PAGE] — список VPN-пользователей',
    'payment': '/payment CHARGE_ID — детали платежа', 'history': '/history ID — история подписок',
    'payments': '/payments — последние платежи', 'pending': '/pending — незавершённые платежи',
    'reconcile': '/reconcile CHARGE_ID — сверить начисление с панелью (без повторного начисления)',
    'refund': '/refund CHARGE_ID confirm — вернуть Stars (доступ не отзывается)',
    'userinfo': '/userinfo ID — информация о клиенте', 'grant': '/grant ID DAYS GB — начислить дни и GiB',
    'grantdays': '/grantdays ID DAYS — только дни', 'grantgb': '/grantgb ID GB — только GiB',
    'stats': '/stats — статистика', 'banlist': '/banlist — блокировки',
    'ban': '/ban ID — бан бота', 'unban': '/unban ID — снять бан', 'mute': '/mute ID — мут',
    'unmute': '/unmute ID — снять мут', 'banvpn': '/banvpn ID — отключить VPN', 'unbanvpn': '/unbanvpn ID — восстановить VPN',
}

def admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, callback_data='adm:'+cmd) for label,cmd in row] for row in [
        [('💳 Платежи','payments'),('⏳ Ожидают','pending')], [('🧾 Платёж','payment'),('📜 История','history')], [('👤 Клиент','userinfo'),('➕ Начислить','grant')],
        [('📅 Дни','grantdays'),('💾 Трафик','grantgb')], [('🔍 Сверка','reconcile'),('↩ Возврат','refund')], [('📊 Статистика','stats'),('🚫 Блокировки','banlist')], [('👥 Пользователи','users'),('📜 Все изменения','changes')], [('📖 Все команды','help')]]])

async def admin_run(message, cmd, args):
    if cmd in ('changes','users','stats'):
        await admin_overview(message,cmd,args); return
    if cmd in ('grantdays', 'grantgb'):
        if len(args) != 2:
            await message.answer(ADMIN_HELP[cmd]); return
        args = [args[0], args[1], '0'] if cmd == 'grantdays' else [args[0], '0', args[1]]
        cmd = 'grant'

    if cmd in ('admin','help'):
        await message.answer('Панель администратора\n\n'+'\n'.join(ADMIN_HELP.values()), reply_markup=admin_keyboard()); return
    if cmd == 'payment':
        if len(args)!=1: await message.answer(ADMIN_HELP[cmd]); return
        await send_payment_detail(message,args[0]); return
    if cmd == 'history':
        if len(args)!=1 or not args[0].isdigit(): await message.answer(ADMIN_HELP[cmd]); return
        uid = int(args[0])
        try: await panel_call(audit_scan)
        except Exception: await message.answer('Панель недоступна; показана сохранённая история.')
        rows = audit_store.records.get('events',{}).get(str(uid),[])
        await message.answer(f'История {user_label(uid)}: {len(rows)} событий; последние 15. Изменения панели — время обнаружения.')
        for event in reversed(rows[-15:]):
            before, after = event['before'], event['after']
            text = f"{audit_date(event['time'])} | {event['profile']} | {event['source']}\nДо: {audit_state(before)}\nПосле: {audit_state(after)}"
            if before and after and {r['identity'] for r in before} != {r['identity'] for r in after}: text += '\nИзменён UUID/subId.'
            if event.get('charge'): text += '\nПлатёж: '+event['charge']
            for start in range(0,len(text),3500): await message.answer(text[start:start+3500])
        return
    if cmd in ('payments','pending'):
        rows = [(k,r) for k,r in payment_store.records.items() if cmd=='payments' or r.get('status') not in ('completed','refunded')]
        for k,r in reversed(rows[-15:]):
            await message.answer(f"{k}\nUID: {user_label(r.get('tg_id','?'))} | {r.get('amount','?')} Stars | {r.get('status','?')}\n{audit_date(r.get('time'))}", reply_markup=payment_keyboard(k))
        if not rows: await message.answer('Нет записей.')
        return
    if cmd in ('reconcile','refund'):
        if not args: await message.answer(ADMIN_HELP[cmd]); return
        charge = args[0]; rec = payment_store.records.get(charge)
        if not rec or not rec.get('tg_id'): await message.answer('Нет записи с ID пользователя.'); return
        uid = rec['tg_id']
        async with user_locks[uid]:
            rec = payment_store.records[charge]
            if cmd == 'refund':
                if args[1:] != ['confirm']: await message.answer(ADMIN_HELP[cmd]); return
                if rec.get('status') in ('refunded','refund_pending'): await message.answer('Возврат уже выполнен или требует ручной сверки.'); return
                if rec.get('currency','XTR') != 'XTR': await message.answer('Не Stars.'); return
                payment_store.put(charge,{**rec,'status':'refund_pending','previous_status':rec.get('status')})
                await bot.refund_star_payment(user_id=uid, telegram_payment_charge_id=charge)
                payment_store.put(charge,{**rec,'status':'refunded'})
                await message.answer('Stars возвращены. VPN-доступ не изменён.'); return
            if rec.get('status') not in ('processing','review'): await message.answer('Статус не допускает сверку.'); return
            plan = rec.get('plan')
            if not plan: await message.answer('Нет сохранённого плана. Нужна ручная проверка.'); return
            ibs = await panel_call(xui.get_all_inbounds)
            entries = [(int(ib['id']),c) for ib in ibs for c in xui._parse_clients(ib) if c.get('email') == f'prem_{uid}']
            if set(plan['ids']) <= {i for i,c in entries} and all(str(c.get('id'))==plan['id'] and (c.get('subId') or plan['id'])==plan['subId'] and int(c.get('expiryTime',-1))==plan['expiry'] and int(c.get('totalGB',-1))==plan['total'] for i,c in entries):
                payment_store.put(charge,{**rec,'status':'completed','after':audit_profiles(ibs, True).get(f'prem_{uid}', []),'verified_at':int(time.time()),'reconciled':True}); await message.answer('Начисление подтверждено. Повторного продления нет.')
            else: await message.answer('План не совпадает с панелью. Автоматически ничего не начислено.')
        return
    if cmd in ('userinfo','grant'):
        if not args or not args[0].isdigit() or len(args[0])>16 or int(args[0])<=0: await message.answer(ADMIN_HELP[cmd]); return
        uid=int(args[0])
        if cmd=='userinfo':
            ibs=await panel_call(xui.get_all_inbounds)
            await refresh_identity(uid)
            lines=[f'UID: {user_label(uid)}', 'Блокировки: '+', '.join(k for k in ('bot','mute','vpn') if blocked(uid,k))]
            for ib in ibs:
                for c in xui._parse_clients(ib):
                    if c.get('email') in (f'tg_{uid}',f'prem_{uid}'):
                        lines.append(f"{c['email']} | inbound {ib['id']} | enable={c.get('enable')} | {format_expiry_human(int(c.get('expiryTime') or 0))} | {format_bytes(int(c.get('totalGB') or 0)) if c.get('totalGB') else 'Безлимит'}")
            await message.answer('\n'.join(lines)[:3900],reply_markup=moderation_keyboard(uid)); return
        if len(args)!=3 or not all(a.isdigit() and len(a)<=7 for a in args[1:]): await message.answer(ADMIN_HELP[cmd]); return
        days,gb=map(int,args[1:]);
        if not (0<=days<=3650 and 0<=gb<=100000 and (days or gb)): await message.answer('Допустимо 0–3650 дней, 0–100000 GiB; хотя бы одно значение больше нуля.'); return
        async with user_locks[uid]:
            if blocked(uid,'vpn') or unresolved(uid): await message.answer('VPN заблокирован или есть незавершённый платёж.'); return
            if not days or not gb:
                ibs = await panel_call(xui.get_all_inbounds)
                if not any(c.get('email') == f'prem_{uid}' for ib in ibs for c in xui._parse_clients(ib)):
                    await message.answer('Для нового клиента укажите и дни, и трафик.'); return
            result=await panel_call(audited_operation,xui.renew_user_premium,uid,"grant",None,days,gb*1024**3)
            trial_store.put(str(uid),{'status':'used'})
        await message.answer(f'Начислено: {user_label(uid)}, до {format_expiry_human(result[2])}, лимит {format_bytes(result[3]) if result[3] else "Безлимит"}.'); return
    await message.answer(ADMIN_HELP.get(cmd,'Используйте /admin'))

@dp.message(Command('admin','changes','users','payment','history','payments','pending','reconcile','refund','userinfo','grant','grantdays','grantgb','stats'))
async def admin_command(message):
    if message.from_user.id != SUPPORT_ADMIN_ID: return
    parts=message.text.split(); cmd=parts[0][1:].split('@')[0]
    try: await admin_run(message,cmd,parts[1:])
    except Exception as e:
        logging.warning('Admin operation %s failed: %s',cmd,type(e).__name__)
        await message.answer('Операция не подтверждена. Проверьте журнал и панель перед повтором.')

@dp.callback_query(F.data.startswith('paydetail:'))
async def payment_detail_callback(callback):
    await callback.answer()
    if callback.from_user.id != SUPPORT_ADMIN_ID: return
    token = callback.data.split(':',1)[1]
    charge = next((k for k in payment_store.records if hashlib.sha256(k.encode()).hexdigest()[:32] == token), None)
    if charge: await send_payment_detail(callback.message, charge)

@dp.callback_query(F.data.startswith('admpage:') | F.data.startswith('admuser:'))
async def admin_overview_callback(callback):
    await callback.answer()
    if callback.from_user.id != SUPPORT_ADMIN_ID: return
    try:
        parts=callback.data.split(':')
        if parts[0]=='admpage' and len(parts)==4 and parts[1] in ('users','changes'):
            await admin_run(callback.message,parts[1],[parts[3],parts[2]])
        elif parts[0]=='admuser' and len(parts)==3 and parts[1] in ('userinfo','history') and parts[2].isdigit():
            await admin_run(callback.message,parts[1],[parts[2]])
    except Exception:
        logging.exception('Admin overview failed')
        await callback.message.answer('Не удалось получить данные.')

@dp.callback_query(F.data.startswith('adm:'))
async def admin_callback(callback):
    await callback.answer()
    if callback.from_user.id != SUPPORT_ADMIN_ID: return
    cmd=callback.data[4:]
    try:
        if cmd=='banlist':
            rows=[f"{user_label(uid)}: "+', '.join(k for k in ('bot','mute','vpn') if r.get(k)) for uid,r in ban_store.records.items() if any(r.get(k) for k in ('bot','mute','vpn'))]
            for i in range(0,len(rows),50): await callback.message.answer('\n'.join(rows[i:i+50]))
            if not rows: await callback.message.answer('Список пуст.')
        else: await admin_run(callback.message,cmd,[])
    except Exception as e:
        logging.warning('Admin menu failed: %s',type(e).__name__)
        await callback.message.answer('Не удалось выполнить запрос.')

@dp.message(F.from_user.id == SUPPORT_ADMIN_ID, F.reply_to_message)
async def support_admin_reply(message):
    uid = support_route(message)
    if not uid:
        await message.answer("Ответьте на заголовок обращения SUPPORT, расположенный перед сообщением пользователя.")
        return
    if not support_media_ok(message):
        await message.answer("Можно отправить текст или изображение.")
        return
    try:
        await bot.copy_message(chat_id=uid, from_chat_id=message.chat.id, message_id=message.message_id)
    except Exception as e:
        logging.warning("Support reply failed: %s", type(e).__name__)
        await message.answer("Ответ не доставлен. Возможно, пользователь заблокировал бота.")
        return
    await message.answer("✓ Ответ доставлен.")


def support_is_active(message):
    return bool(message.from_user and message.from_user.id != SUPPORT_ADMIN_ID and support_sessions.get(message.from_user.id, 0) > time.monotonic())


@dp.message(support_is_active)
async def support_receive(message):
    uid = message.from_user.id
    if blocked(uid, "mute") or blocked(uid, "bot"):
        return
    if not support_media_ok(message):
        await message.answer("Пришлите текст, фото или изображение файлом до 20 МБ.")
        return
    now = time.monotonic()
    for key, stamps in list(support_limits.items()):
        if not stamps or now - stamps[-1] >= 60:
            support_limits.pop(key, None)
    stamps = support_limits.setdefault(uid, [])
    stamps[:] = [t for t in stamps if now - t < 60]
    support_global[:] = [t for t in support_global if now - t < 60]
    if len(stamps) >= 8 or len(support_global) >= 40 or support_slots.locked():
        await message.answer("Сообщение пока не отправлено. Подождите немного и повторите отправку.")
        return
    stamps.append(now)
    support_global.append(now)
    user = message.from_user
    try:
        async with support_slots:
            header = await bot.send_message(SUPPORT_ADMIN_ID, f"SUPPORT:{uid}:{support_tag(uid)}\n✉️ Обращение от {user.full_name}\nTelegram ID: {uid}\nUsername: @{user.username}\nОтветьте на этот заголовок." if user.username else f"SUPPORT:{uid}:{support_tag(uid)}\n✉️ Обращение от {user.full_name}\nTelegram ID: {uid}\nОтветьте на этот заголовок.")
            await header.edit_reply_markup(reply_markup=moderation_keyboard(uid))
            try:
                await bot.copy_message(chat_id=SUPPORT_ADMIN_ID, from_chat_id=message.chat.id, message_id=message.message_id, reply_parameters=types.ReplyParameters(message_id=header.message_id))
            except Exception:
                try:
                    await header.delete()
                except Exception:
                    pass
                raise
    except Exception as e:
        logging.warning("Support delivery failed: %s", type(e).__name__)
        await message.answer("Не удалось доставить сообщение. Попробуйте позже или используйте контакты поддержки.")
        return
    await message.answer("✓ Сообщение передано администратору.")


async def on_startup(bot: Bot):
    await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    try:
        await bot.set_my_commands([types.BotCommand(command=k, description=v) for k,v in [("start","Главное меню"),("mypayments","Мои платежи"),("paysupport","Помощь с оплатой"),("support","Поддержка"),("cancel","Закрыть обращение"),("myid","Мой Telegram ID")]])
    except TelegramAPIError:
        logging.warning("User command menu setup failed")
    if SUPPORT_ADMIN_ID:
        try:
            await bot.set_my_commands([types.BotCommand(command="admin", description="Панель администратора"), types.BotCommand(command="start", description="Главное меню")] + [types.BotCommand(command=k, description=v.split(" — ")[-1][:100]) for k,v in ADMIN_HELP.items()], scope=types.BotCommandScopeChat(chat_id=SUPPORT_ADMIN_ID))
        except TelegramAPIError:
            logging.warning("Admin command menu setup failed")


async def main():
    dp.startup.register(on_startup)
    logging.info("Бот запущен и ожидает сообщения...")
    task = asyncio.create_task(audit_loop())
    try:
        await dp.start_polling(bot, tasks_concurrency_limit=64)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
