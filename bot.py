# -*- coding: utf-8 -*-
"""Экономический RPG-бот. Все команды на русском, валютa виртуальная."""
import asyncio
import html
import json
import os
import random
import time

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import data
import persist
from db import DB

def _load_env(path: str = ".env"):
    """Простой загрузчик .env без внешних зависимостей."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _setup_logging():
    import logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler("bot.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


_load_env()
_setup_logging()
TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMINS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
DB_PATH = os.getenv("DB_PATH", "game.db")
try:
    persist.restore(DB_PATH)
except Exception:
    pass
db = DB(DB_PATH)
router = Router()


# ---------------- helpers ----------------
def money(n: float) -> str:
    if abs(n) >= 1e15:
        return f"${n:.2e}"
    return "$" + f"{int(round(n)):,}".replace(",", " ")


def esc(s: str) -> str:
    return html.escape(s or "")


def is_admin(uid: int) -> bool:
    return uid in ADMINS


def get_user(m: Message):
    row = db.ensure_user(m.from_user.id, m.from_user.username or "")
    if row["banned"]:
        return None
    return row


def income_mult(row) -> float:
    mult = 1 + 0.05 * (row["level"] - 1)
    if row["married"]:
        mult += 0.05
    return mult


def parse_int(s: str) -> int:
    s = (s or "").replace(" ", "").replace("к", "000").replace("kk", "000000")
    try:
        return int(float(s))
    except ValueError:
        return 0


def target_id(m: Message, args: list[str]) -> int | None:
    if m.reply_to_message and m.reply_to_message.from_user:
        return m.reply_to_message.from_user.id
    if not args:
        return None
    a = args[0]
    if a.lstrip("-").isdigit():
        return int(a)
    if a.startswith("@"):
        row = db.by_username(a)
        return row["tg_id"] if row else None
    return None


def need(m: Message, text: str = "Не хватает аргументов."):
    return m.answer(text)


async def get_target(m: Message, args: list[str]):
    tid = target_id(m, args)
    if tid is None:
        await need(m, "Укажи пользователя: @ник, id или ответь на сообщение.")
        return None
    row = db.user(tid)
    if not row:
        await need(m, "Этот игрок ещё не заходил в игру.")
        return None
    return row


def top_block(rows, value, suffix=""):
    lines = []
    medals = ["🥇", "🥈", "🥉"] + ["▫️"] * 7
    for i, r in enumerate(rows, 1):
        lines.append(f"{medals[min(i-1, 9)]} {i}. {esc(r['nick'])} — {value(r)}{suffix}")
    return "\n".join(lines) or "Пока пусто."


# ---------------- start / help ----------------
HELP = (
    "🎮 <b>ЭКОНОМИЧЕСКИЙ БОТ</b>\n\n"
    "<b>Деньги</b>\n"
    "/профиль — твой профиль\n/баланс — наличные и депозит\n"
    "/передать @ник 500 — перевод\n/депозит 1000 — положить в банк\n"
    "/снять 1000 — снять из банка\n/лимит — лимит переводов\n"
    "/бонус — ежедневный бонус\n/ник НовыйНик — сменить ник\n"
    "/топ · /топопыт · /топбиткоин · /топсловаа · /топчат · /топклан\n\n"
    "<b>Работа</b>\n"
    "/шахта · /копать · /руда · /руда продать\n"
    "/ферма · /ферма купить · /ферма собрать · /ферма продать\n"
    "/карьер · /карьер построить · /карьер продать\n"
    "/генератор · /генератор построить · /генератор собрать\n"
    "/дерево · /дерево посадить · /дерево полить · /дерево собрать\n"
    "/сад · /сад построить · /сад полить · /сад собрать · /зелья\n\n"
    "<b>Магазин</b>\n/магазин · /магазин машины · /купить car_2 · /продать car_2 · /инвентарь\n"
    "/бизнесы · /бизнес купить coffee · /собрать\n\n"
    "<b>Казино</b>\n/казино · /кубики 500 · /дартс 500 · /футбол 500 · /боулинг 500\n"
    "/спин 500 · /ставка 500 · /трейд вверх 500 · /трейд вниз 500\n"
    "/шар вопрос · /фраза · /удача\n\n"
    "<b>Кейсы и слова</b>\n/кейсы · /кейс купить rare · /кейс открыть rare\n"
    "/слово молоко · /топслова\n\n"
    "<b>Кланы</b>\n/клан · /клан создать Название · /клан вступить Название\n"
    "/клан добавить · /клан кик · /клан повысить · /клан ник\n"
    "/клан казна · /клан взнос 1000 · /клан ограбить · /клан выйти\n\n"
    "<b>Прочее</b>\n/казна · /ограбить казну · /брак · /обнять · /поцеловать · /правила\n"
)


@router.message(Command("старт"))
@router.message(Command("start"))
async def cmd_start(m: Message):
    row = get_user(m)
    if not row:
        return await m.answer("⛔ Ты забанен.")
    await m.answer(
        f"👋 Привет, <b>{esc(row['nick'])}</b>!\n"
        f"На счету {money(row['money'])}. Начни с /бонус и /копать.\n\n"
        "Все команды: /помощь",
    )


@router.message(Command("помощь"))
@router.message(Command("help"))
async def cmd_help(m: Message):
    await m.answer(HELP)


@router.message(Command("правила"))
async def cmd_rules(m: Message):
    await m.answer(data.RULES)


# ---------------- profile / money ----------------
@router.message(Command("профиль"))
async def cmd_profile(m: Message):
    row = get_user(m)
    if not row:
        return
    inv = db.get_json(row["tg_id"], "inv")
    biz = db.get_json(row["tg_id"], "biz")
    clan = db.clan(row["clan"]) if row["clan"] else None
    married = db.user(row["married"]) if row["married"] else None
    await m.answer(
        f"👤 <b>{esc(row['nick'])}</b> (id {row['tg_id']})\n"
        f"💰 Наличные: {money(row['money'])}\n"
        f"🏦 Депозит: {money(row['bank'])}\n"
        f"⭐ Опыт: {row['exp']} · уровень {row['level']}\n"
        f"₿ Биткоин: {row['btc']:.6f}\n"
        f"⛏ Руда: {row['ore']} шт.\n"
        f"🎒 Предметов: {sum(inv.values())} · бизнесов: {len(biz)}\n"
        f"🏰 Клан: {esc(clan['name']) if clan else '—'}\n"
        f"💍 Брак: {esc(married['nick']) if married else '—'}\n"
        f"📊 Рейтинг: {row['rating']}"
    )


@router.message(Command("баланс"))
async def cmd_balance(m: Message):
    row = get_user(m)
    if not row:
        return
    await m.answer(
        f"💰 Наличные: <b>{money(row['money'])}</b>\n"
        f"🏦 Депозит: <b>{money(row['bank'])}</b>\n"
        f"₿ BTC: {row['btc']:.6f} · ⛏ руда: {row['ore']}"
    )


@router.message(Command("ник"))
async def cmd_nick(m: Message, command=None):
    row = get_user(m)
    if not row:
        return
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2:
        return await m.answer(f"Твой ник: <b>{esc(row['nick'])}</b>\nСмена стоит {money(data.NICK_COST)}: /ник НовыйНик")
    nick = parts[1].strip()[:24]
    if len(nick) < 2:
        return await m.answer("Ник слишком короткий.")
    if row["money"] < data.NICK_COST:
        return await m.answer("Не хватает денег на смену ника.")
    db.add_money(row["tg_id"], -data.NICK_COST)
    db.update(row["tg_id"], nick=nick)
    await m.answer(f"✅ Ник изменён на <b>{esc(nick)}</b>.")


@router.message(Command("лимит"))
async def cmd_limit(m: Message):
    row = get_user(m)
    if not row:
        return
    today = time.strftime("%Y-%m-%d")
    used = row["day_limit"] if row["day_limit_date"] == today else 0
    await m.answer(
        f"📈 Лимит переводов: {money(data.TRANSFER_LIMIT_DAY)} в день.\n"
        f"Использовано сегодня: {money(used)}."
    )


@router.message(Command("передать"))
async def cmd_transfer(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if len(args) < 2:
        return await m.answer("Формат: /передать @ник 500 или ответом на сообщение.")
    tgt = await get_target(m, args)
    if not tgt:
        return
    amount = parse_int(args[-1])
    if amount <= 0:
        return await m.answer("Сумма должна быть больше нуля.")
    if row["money"] < amount:
        return await m.answer("Недостаточно наличных.")
    if tgt["tg_id"] == row["tg_id"]:
        return await m.answer("Себе переводить нельзя.")
    today = time.strftime("%Y-%m-%d")
    used = row["day_limit"] if row["day_limit_date"] == today else 0
    if used + amount > data.TRANSFER_LIMIT_DAY:
        return await m.answer(f"Превышен дневной лимит {money(data.TRANSFER_LIMIT_DAY)}.")
    tax = int(amount * data.TAX_INCOME)
    db.add_money(row["tg_id"], -amount)
    db.update(row["tg_id"], day_limit=used + amount, day_limit_date=today)
    db.add_money(tgt["tg_id"], amount - tax)
    db.state_add(tax)
    db.log("transfer", row["tg_id"], tgt["tg_id"], amount)
    await m.answer(
        f"💸 Переведено {money(amount - tax)} игроку <b>{esc(tgt['nick'])}</b> "
        f"(налог {money(tax)})."
    )


@router.message(Command("депозит"))
async def cmd_deposit(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    amount = parse_int(args[0]) if args else 0
    if amount <= 0:
        return await m.answer("Формат: /депозит 1000")
    if row["money"] < amount:
        return await m.answer("Недостаточно наличных.")
    db.add_money(row["tg_id"], -amount)
    db.update(row["tg_id"], bank=row["bank"] + amount)
    await m.answer(f"🏦 Внесено {money(amount)}. Депозит: {money(row['bank'] + amount)}. Ставка 3%/сутки.")


@router.message(Command("снять"))
async def cmd_withdraw(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    amount = parse_int(args[0]) if args else 0
    if amount <= 0:
        return await m.answer("Формат: /снять 1000")
    if row["bank"] < amount:
        return await m.answer("На депозите меньше.")
    db.update(row["tg_id"], bank=row["bank"] - amount)
    db.add_money(row["tg_id"], amount)
    await m.answer(f"💵 Снято {money(amount)}.")


@router.message(Command("бонус"))
async def cmd_daily(m: Message):
    row = get_user(m)
    if not row:
        return
    if time.time() - row["daily"] < 86400:
        left = 86400 - int(time.time() - row["daily"])
        h, rem = divmod(left, 3600)
        return await m.answer(f"Бонус уже получен. Следующий через {h} ч {rem // 60} мин.")
    streak = row["streak"] + 1 if time.time() - row["daily"] < 172800 else 1
    amount = min(data.DAILY_MAX, data.DAILY_BASE + data.DAILY_STREAK_STEP * (streak - 1))
    db.add_money(row["tg_id"], amount)
    db.update(row["tg_id"], daily=time.time(), streak=streak)
    db.add_exp(row["tg_id"], 25)
    await m.answer(f"🎁 Ежедневный бонус: {money(amount)} (серия {streak} дн.).")


# ---------------- tops ----------------
@router.message(Command("топ"))
async def cmd_top(m: Message):
    rows = db.top("money + bank")
    await m.answer("🏆 <b>ТОП-10 ПО ДЕНЬГАМ</b>\n\n" + top_block(rows, lambda r: money(r["money"] + r["bank"])))


@router.message(Command("топопыт"))
async def cmd_top_exp(m: Message):
    rows = db.top("exp")
    await m.answer("⭐ <b>ТОП-10 ПО ОПЫТУ</b>\n\n" + top_block(rows, lambda r: f"{r['exp']} оп. (ур. {r['level']})"))


@router.message(Command("топбиткоин"))
async def cmd_top_btc(m: Message):
    rows = db.top("btc")
    await m.answer("₿ <b>ТОП-10 ПО БИТКОИНУ</b>\n\n" + top_block(rows, lambda r: f"{r['btc']:.6f} BTC"))


@router.message(Command("топслова"))
async def cmd_top_words(m: Message):
    rows = db.top("words_won")
    await m.answer("📖 <b>ТОП-10 ПО СЛОВАМ</b>\n\n" + top_block(rows, lambda r: f"{r['words_won']} слов"))


@router.message(Command("топчат"))
async def cmd_top_chats(m: Message):
    rows = db.top_chats(10)
    if not rows:
        return await m.answer("Пока ни одного слова в чатах.")
    lines = [f"{i}. чат {r['chat_id']} — {r['words_count']} слов" for i, r in enumerate(rows, 1)]
    await m.answer("💬 <b>ТОП-10 ЧАТОВ</b>\n\n" + "\n".join(lines))


# ---------------- shop ----------------
TYPES = {"машины": "car", "дома": "house", "яхты": "yacht", "самолеты": "plane",
         "телефоны": "phone", "вертолеты": "heli"}


@router.message(Command("магазин"))
async def cmd_shop(m: Message):
    args = (m.text or "").split()[1:]
    if not args:
        return await m.answer("Разделы: " + ", ".join(TYPES) + "\nНапример: /магазин машины")
    t = TYPES.get(args[0].lower())
    if not t:
        return await m.answer("Неизвестный раздел. Есть: " + ", ".join(TYPES))
    lines = [f"🛒 <b>{args[0].upper()}</b>"]
    for key, it in data.ITEMS.items():
        if it["type"] == t:
            lines.append(f"<code>{key}</code> — {esc(it['name'])} · {money(it['price'])}")
    lines.append("\nКупить: /купить <code>car_2</code>")
    await m.answer("\n".join(lines))


@router.message(Command("купить"))
async def cmd_buy(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if not args:
        return await m.answer("Формат: /купить car_2")
    key = args[0].lower()
    if key not in data.ITEMS:
        return await m.answer("Такого товара нет. Смотри /магазин.")
    it = data.ITEMS[key]
    if row["money"] < it["price"]:
        return await m.answer(f"Не хватает {money(it['price'] - row['money'])}.")
    inv = db.get_json(row["tg_id"], "inv")
    inv[key] = inv.get(key, 0) + 1
    db.add_money(row["tg_id"], -it["price"])
    db.set_json(row["tg_id"], "inv", inv)
    db.update(row["tg_id"], rating=row["rating"] + max(1, it["price"] // 10000))
    db.add_exp(row["tg_id"], 30)
    await m.answer(f"✅ Куплено: <b>{esc(it['name'])}</b> за {money(it['price'])}.")


@router.message(Command("продать"))
async def cmd_sell(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if not args:
        return await m.answer("Формат: /продать car_2")
    key = args[0].lower()
    inv = db.get_json(row["tg_id"], "inv")
    if not inv.get(key):
        return await m.answer("Такого предмета нет в инвентаре.")
    it = data.ITEMS.get(key)
    if not it:
        return await m.answer("Неизвестный предмет.")
    price = int(it["price"] * 0.6)
    inv[key] -= 1
    if inv[key] <= 0:
        inv.pop(key)
    db.set_json(row["tg_id"], "inv", inv)
    db.add_money(row["tg_id"], price)
    await m.answer(f"💵 Продано <b>{esc(it['name'])}</b> за {money(price)} (60% цены).")


@router.message(Command("инвентарь"))
async def cmd_inv(m: Message):
    row = get_user(m)
    if not row:
        return
    inv = db.get_json(row["tg_id"], "inv")
    biz = db.get_json(row["tg_id"], "biz")
    if not inv and not biz:
        return await m.answer("Инвентарь пуст. /магазин")
    lines = ["🎒 <b>ИНВЕНТАРЬ</b>"]
    for key, cnt in inv.items():
        it = data.ITEMS.get(key)
        if it:
            lines.append(f"• {esc(it['name'])} × {cnt} (<code>{key}</code>)")
    if biz:
        lines.append("\n🏢 <b>Бизнесы</b>")
        for key, lvl in biz.items():
            b = data.BIZ.get(key)
            if b:
                lines.append(f"• {esc(b['name'])} · ур. {lvl} · {money(b['income'] * lvl)}/час")
    await m.answer("\n".join(lines))


# ---------------- businesses ----------------
@router.message(Command("бизнесы"))
async def cmd_biz(m: Message):
    lines = ["🏢 <b>КАТАЛОГ БИЗНЕСОВ</b>"]
    for key, b in data.BIZ.items():
        lines.append(f"<code>{key}</code> — {esc(b['name'])} · {money(b['price'])} · {money(b['income'])}/час")
    lines.append("\nКупить: /бизнес купить coffee")
    await m.answer("\n".join(lines))


@router.message(Command("бизнес"))
async def cmd_biz_action(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if len(args) < 2 or args[0].lower() != "купить":
        return await m.answer("Формат: /бизнес купить coffee")
    key = args[1].lower()
    b = data.BIZ.get(key)
    if not b:
        return await m.answer("Такого бизнеса нет: /бизнесы")
    biz = db.get_json(row["tg_id"], "biz")
    if key in biz:
        return await m.answer("Он у тебя уже есть. Уровни пока не поддерживаются.")
    if row["money"] < b["price"]:
        return await m.answer(f"Не хватает {money(b['price'] - row['money'])}.")
    biz[key] = 1
    db.set_json(row["tg_id"], "biz", biz)
    db.add_money(row["tg_id"], -b["price"])
    await m.answer(f"✅ Куплен бизнес <b>{esc(b['name'])}</b>, доход {money(b['income'])}/час.")


@router.message(Command("собрать"))
async def cmd_collect(m: Message):
    row = get_user(m)
    if not row:
        return
    biz = db.get_json(row["tg_id"], "biz")
    if not biz:
        return await m.answer("У тебя нет бизнесов: /бизнесы")
    hours = max(0.0, (time.time() - row["last_collect"]) / 3600) if row["last_collect"] else 1.0
    hours = min(hours, 24)
    income = sum(data.BIZ[k]["income"] * lvl for k, lvl in biz.items() if k in data.BIZ)
    amount = int(income * hours * income_mult(row))
    db.update(row["tg_id"], last_collect=time.time())
    if amount <= 0:
        return await m.answer("Пока нечего собирать, подожди немного.")
    db.add_money(row["tg_id"], amount)
    await m.answer(f"🏦 Собрано с бизнесов: {money(amount)} за {hours:.1f} ч.")


# ---------------- mine / ore ----------------
ORE_BASE = 260


@router.message(Command("руда"))
async def cmd_ore(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if args and args[0].lower() == "продать":
        if row["ore"] <= 0:
            return await m.answer("У тебя нет руды.")
        price = int(row["ore"] * ORE_BASE * (1 + random.uniform(-0.1, 0.1)))
        db.update(row["tg_id"], ore=0)
        db.add_money(row["tg_id"], price)
        return await m.answer(f"⛏ Продано {row['ore']} руды за {money(price)}.")
    await m.answer(f"⛏ У тебя {row['ore']} руды.\nКурс: ~{money(ORE_BASE)}/шт.\nПродать: /руда продать")


@router.message(Command("шахта"))
async def cmd_mine_info(m: Message):
    row = get_user(m)
    if not row:
        return
    up = db.get_json(row["tg_id"], "up")
    lvl = up.get("mine", 0)
    await m.answer(
        f"⛏ <b>ШАХТА</b>\nУровень: {lvl}\n"
        f"Добыча: {2 + lvl}–{4 + lvl * 2} руды за копку.\n"
        f"Перезарядка: 60 сек.\n\n/копать — добыть руду"
    )


@router.message(Command("копать"))
async def cmd_dig(m: Message):
    row = get_user(m)
    if not row:
        return
    if time.time() - row["last_dig"] < 60:
        return await m.answer(f"Отдыхай, кирка остывает: ещё {60 - int(time.time() - row['last_dig'])} сек.")
    up = db.get_json(row["tg_id"], "up")
    lvl = up.get("mine", 0)
    found = random.randint(2 + lvl, 4 + lvl * 2)
    db.update(row["tg_id"], ore=row["ore"] + found, last_dig=time.time())
    db.add_exp(row["tg_id"], 5)
    await m.answer(f"⛏ Найдено {found} руды. Всего: {row['ore'] + found}.")


# ---------------- farm (bitcoin) ----------------
BTC_PRICE = 6_500_000


@router.message(Command("ферма"))
async def cmd_farm(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    up = db.get_json(row["tg_id"], "up")
    rigs = up.get("rigs", 0)
    if args:
        act = args[0].lower()
        if act == "купить":
            cost = 60_000
            if row["money"] < cost:
                return await m.answer(f"Оборудование стоит {money(cost)}.")
            up["farm"] = up.get("farm", 1)
            up["rigs"] = rigs + 1
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], -cost)
            return await m.answer(f"🖥 Куплена ферма-стойка. Всего стоек: {rigs + 1}.")
        if act == "собрать":
            hours = max(0.0, (time.time() - row["last_gen"]) / 3600) if row["last_gen"] else 1.0
            hours = min(hours, 24)
            gained = rigs * 0.0005 * hours
            if gained <= 0:
                return await m.answer("Ферма ещё не намайнила.")
            db.update(row["tg_id"], btc=row["btc"] + gained, last_gen=time.time())
            return await m.answer(f"₿ Намайнено {gained:.6f} BTC.")
        if act == "продать":
            if row["btc"] <= 0:
                return await m.answer("Биткоина нет.")
            price = int(row["btc"] * BTC_PRICE)
            db.update(row["tg_id"], btc=0)
            db.add_money(row["tg_id"], price)
            return await m.answer(f"₿ Продано {row['btc']:.6f} BTC за {money(price)}.")
    await m.answer(
        f"🖥 <b>МАЙНИНГ-ФЕРМА</b>\nСтоек: {rigs}\n"
        f"Добыча: {rigs * 0.0005:.6f} BTC/час\nКурс BTC: {money(BTC_PRICE)}\n\n"
        "/ферма купить · /ферма собрать · /ферма продать"
    )


# ---------------- quarry / generator ----------------
@router.message(Command("карьер"))
async def cmd_quarry(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    up = db.get_json(row["tg_id"], "up")
    lvl = up.get("quarry", 0)
    if args:
        act = args[0].lower()
        if act == "построить":
            cost = data.UPGRADES["quarry"]["price"]
            if lvl:
                return await m.answer("Карьер уже построен.")
            if row["money"] < cost:
                return await m.answer(f"Нужно {money(cost)}.")
            up["quarry"] = 1
            up["quarry_ts"] = time.time()
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], -cost)
            return await m.answer("🏗 Карьер построен. Приходи за рудой каждые 30 минут.")
        if act == "собрать":
            ts = up.get("quarry_ts", 0)
            cycles = int((time.time() - ts) // 1800)
            if lvl == 0:
                return await m.answer("Сначала построй карьер.")
            if cycles <= 0:
                return await m.answer("Руда ещё не накопилась.")
            cycles = min(cycles, 16)
            up["quarry_ts"] = time.time()
            db.set_json(row["tg_id"], "up", up)
            found = cycles * random.randint(6, 12)
            db.update(row["tg_id"], ore=row["ore"] + found)
            return await m.answer(f"⛏ Карьер дал {found} руды.")
        if act == "продать":
            if not lvl:
                return await m.answer("Карьера нет.")
            up.pop("quarry", None)
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], data.UPGRADES["quarry"]["price"] // 2)
            return await m.answer("Карьер продан за половину цены.")
    await m.answer(
        f"🏗 <b>КАРЬЕР</b>\nСтатус: {'построен' if lvl else 'нет'}\n"
        "/карьер построить · /карьер собрать · /карьер продать"
    )


@router.message(Command("генератор"))
async def cmd_gen(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    up = db.get_json(row["tg_id"], "up")
    has = up.get("generator", 0)
    if args:
        act = args[0].lower()
        if act == "построить":
            cost = data.UPGRADES["generator"]["price"]
            if has:
                return await m.answer("Генератор уже есть.")
            if row["money"] < cost:
                return await m.answer(f"Нужно {money(cost)}.")
            up["generator"] = 1
            up["gen_ts"] = time.time()
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], -cost)
            return await m.answer("⚡ Генератор построен, приносит 2 000 в час.")
        if act == "собрать":
            if not has:
                return await m.answer("Сначала построй генератор.")
            hours = min(24, (time.time() - up.get("gen_ts", time.time())) / 3600)
            amount = int(2000 * hours * income_mult(row))
            if amount <= 0:
                return await m.answer("Ещё не наработал.")
            up["gen_ts"] = time.time()
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], amount)
            return await m.answer(f"⚡ Собрано {money(amount)}.")
        if act == "продать":
            if not has:
                return await m.answer("Генератора нет.")
            up.pop("generator", None)
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], data.UPGRADES["generator"]["price"] // 2)
            return await m.answer("Генератор продан.")
    await m.answer(
        f"⚡ <b>ГЕНЕРАТОР</b>\nСтатус: {'работает' if has else 'нет'}\n"
        "/генератор построить · /генератор собрать · /генератор продать"
    )


# ---------------- tree / garden / potions ----------------
@router.message(Command("дерево"))
async def cmd_tree(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    up = db.get_json(row["tg_id"], "up")
    st = up.get("tree", {})
    if args:
        act = args[0].lower()
        if act == "посадить":
            cost = data.UPGRADES["tree"]["price"]
            if st:
                return await m.answer("Дерево уже растёт.")
            if row["money"] < cost:
                return await m.answer(f"Саженец стоит {money(cost)}.")
            up["tree"] = {"grow": 0, "water": 0}
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], -cost)
            return await m.answer("🌱 Дерево посажено. Поливай раз в 8 часов.")
        if act == "полить":
            if not st:
                return await m.answer("Сначала посади: /дерево посадить")
            if time.time() - st.get("water", 0) < 8 * 3600:
                return await m.answer("Ещё рано поливать.")
            st["water"] = time.time()
            st["grow"] = min(100, st.get("grow", 0) + 25)
            up["tree"] = st
            db.set_json(row["tg_id"], "up", up)
            return await m.answer(f"💧 Полито. Рост: {st['grow']}%.")
        if act == "собрать":
            if not st or st.get("grow", 0) < 100:
                return await m.answer("Урожай ещё не созрел.")
            amount = int(40_000 * income_mult(row))
            up["tree"] = {"grow": 0, "water": time.time()}
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], amount)
            db.add_exp(row["tg_id"], 40)
            return await m.answer(f"🧺 Урожай денежного дерева: {money(amount)}.")
        if act == "продать":
            if not st:
                return await m.answer("Дерева нет.")
            up.pop("tree", None)
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], data.UPGRADES["tree"]["price"] // 2)
            return await m.answer("Дерево продано.")
    grow = st.get("grow", 0) if st else 0
    await m.answer(
        f"🌳 <b>ДЕНЕЖНОЕ ДЕРЕВО</b>\nРост: {grow}%\n"
        "/дерево посадить · /дерево полить · /дерево собрать · /дерево продать"
    )


@router.message(Command("сад"))
async def cmd_garden(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    up = db.get_json(row["tg_id"], "up")
    st = up.get("garden", {})
    if args:
        act = args[0].lower()
        if act == "построить":
            cost = data.UPGRADES["garden"]["price"]
            if st:
                return await m.answer("Сад уже есть.")
            if row["money"] < cost:
                return await m.answer(f"Сад стоит {money(cost)}.")
            up["garden"] = {"grow": 0, "water": 0}
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], -cost)
            return await m.answer("🌿 Сад разбит. Поливай и собирай урожай.")
        if act == "полить":
            if not st:
                return await m.answer("Сначала построй сад.")
            if time.time() - st.get("water", 0) < 6 * 3600:
                return await m.answer("Земля ещё влажная.")
            st["water"] = time.time()
            st["grow"] = min(100, st.get("grow", 0) + 35)
            up["garden"] = st
            db.set_json(row["tg_id"], "up", up)
            return await m.answer(f"💧 Полито. Урожайность: {st['grow']}%.")
        if act == "собрать":
            if not st or st.get("grow", 0) < 100:
                return await m.answer("Урожай не готов.")
            amount = int(60_000 * income_mult(row))
            up["garden"] = {"grow": 0, "water": time.time()}
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], amount)
            return await m.answer(f"🍎 Урожай сада: {money(amount)}.")
        if act == "продать":
            if not st:
                return await m.answer("Сада нет.")
            up.pop("garden", None)
            db.set_json(row["tg_id"], "up", up)
            db.add_money(row["tg_id"], data.UPGRADES["garden"]["price"] // 2)
            return await m.answer("Сад продан.")
    grow = st.get("grow", 0) if st else 0
    await m.answer(
        f"🌿 <b>САД</b>\nУрожайность: {grow}%\n"
        "/сад построить · /сад полить · /сад собрать · /сад продать"
    )


@router.message(Command("зелья"))
async def cmd_potions(m: Message):
    row = get_user(m)
    if not row:
        return
    inv = db.get_json(row["tg_id"], "inv")
    lines = ["🧪 <b>ЗЕЛЬЯ</b>"]
    for num, p in data.POTIONS.items():
        cnt = inv.get(f"potion_{num}", 0)
        lines.append(f"{num}. {esc(p['name'])} — {money(p['price'])} · у тебя {cnt}")
    lines.append("\nСоздать: /зелье создать 1 · Выпить: /зелье выпить 1")
    await m.answer("\n".join(lines))


@router.message(Command("зелье"))
async def cmd_potion(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if len(args) < 2:
        return await m.answer("Формат: /зелье создать 1 или /зелье выпить 1")
    act, num = args[0].lower(), parse_int(args[1])
    p = data.POTIONS.get(num)
    if not p:
        return await m.answer("Такого зелья нет: /зелья")
    inv = db.get_json(row["tg_id"], "inv")
    key = f"potion_{num}"
    if act == "создать":
        hay = db.get_json(row["tg_id"], "up").get("garden", {})
        if hay.get("grow", 0) < 50:
            return await m.answer("Нужен сад с урожайностью хотя бы 50%.")
        if row["money"] < p["price"]:
            return await m.answer(f"Ингредиенты стоят {money(p['price'])}.")
        inv[key] = inv.get(key, 0) + 1
        db.set_json(row["tg_id"], "inv", inv)
        db.add_money(row["tg_id"], -p["price"])
        return await m.answer(f"🧪 Создано: {esc(p['name'])}.")
    if act == "выпить":
        if not inv.get(key):
            return await m.answer("Этого зелья нет.")
        inv[key] -= 1
        if inv[key] <= 0:
            inv.pop(key)
        db.set_json(row["tg_id"], "inv", inv)
        if num == 1:
            db.add_money(row["tg_id"], 25_000)
            return await m.answer("🍀 Удача с тобой: +25 000.")
        if num == 2:
            db.add_money(row["tg_id"], 20_000)
            return await m.answer("💰 Зелье богатства: +20 000.")
        if num == 3:
            db.add_money(row["tg_id"], 10_000)
            return await m.answer("🛡 Защита активна: ограбления будут проваливаться.")
    await m.answer("Неизвестное действие. /зелья")


# ---------------- casino ----------------
def bet_of(m: Message, minimum: int = 100) -> int:
    args = (m.text or "").split()[1:]
    amount = parse_int(args[0]) if args else 0
    return amount if amount >= minimum else 0


async def casino_play(m: Message, name: str, chance: float = 0.45, mult: float = 1.9):
    row = get_user(m)
    if not row:
        return
    amount = bet_of(m)
    if amount <= 0:
        return await m.answer(f"Ставка от 100. Пример: /{name} 500")
    if row["money"] < amount:
        return await m.answer("Недостаточно наличных.")
    won = random.random() < chance
    if won:
        payout = int(amount * mult)
        db.add_money(row["tg_id"], payout - amount)
        db.add_exp(row["tg_id"], max(1, amount // 200))
        text = f"🎉 Победа! +{money(payout - amount)}"
    else:
        db.add_money(row["tg_id"], -amount)
        text = f"😔 Проигрыш −{money(amount)}"
    db.state_add(int(amount * data.TAX_BET))
    await m.answer(f"<b>{name.upper()}</b>\nСтавка {money(amount)}\n{text}")


@router.message(Command("казино"))
async def cmd_casino(m: Message):
    await m.answer(
        "🎰 <b>КАЗИНО</b>\n"
        "Шанс выигрыша 45%, выплата ×1.9.\n\n"
        "/кубики 500 · /дартс 500 · /футбол 500 · /боулинг 500\n"
        "/спин 500 · /ставка 500 · /трейд вверх 500\n"
        "/шар вопрос · /фраза · /удача"
    )


@router.message(Command("кубики"))
async def cmd_dice(m: Message):
    await casino_play(m, "кубики", 0.45, 1.9)


@router.message(Command("дартс"))
async def cmd_darts(m: Message):
    await casino_play(m, "дартс", 0.40, 2.1)


@router.message(Command("футбол"))
async def cmd_football(m: Message):
    await casino_play(m, "футбол", 0.42, 2.0)


@router.message(Command("боулинг"))
async def cmd_bowling(m: Message):
    await casino_play(m, "боулинг", 0.48, 1.8)


@router.message(Command("спин"))
async def cmd_spin(m: Message):
    row = get_user(m)
    if not row:
        return
    amount = bet_of(m)
    if amount <= 0:
        return await m.answer("Формат: /спин 500")
    if row["money"] < amount:
        return await m.answer("Недостаточно наличных.")
    sectors = [(0, 0.35), (1.5, 0.4), (2, 0.18), (3, 0.06), (5, 0.01)]
    r, acc = random.random(), 0.0
    mult = 0
    for value, p in sectors:
        acc += p
        if r <= acc:
            mult = value
            break
    delta = int(amount * mult) - amount
    db.add_money(row["tg_id"], delta)
    db.state_add(int(amount * data.TAX_BET))
    if mult == 0:
        await m.answer(f"🎡 Сектор «пусто». −{money(amount)}")
    else:
        await m.answer(f"🎡 Сектор ×{mult}. {'+' if delta >= 0 else ''}{money(delta)}")


@router.message(Command("ставка"))
async def cmd_bet(m: Message):
    await casino_play(m, "ставка", 0.45, 1.9)


@router.message(Command("трейд"))
async def cmd_trade(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if len(args) < 2 or args[0].lower() not in ("вверх", "вниз"):
        return await m.answer("Формат: /трейд вверх 500 или /трейд вниз 500")
    amount = parse_int(args[1])
    if amount <= 0:
        return await m.answer("Ставка должна быть больше нуля.")
    if row["money"] < amount:
        return await m.answer("Недостаточно наличных.")
    up = args[0].lower() == "вверх"
    change = random.uniform(-3.5, 4.0)
    correct = (change > 0) == up
    if correct:
        profit = int(amount * min(2.5, 0.8 + abs(change) / 4))
        db.add_money(row["tg_id"], profit)
        text = f"📈 Курс {change:+.2f}%. Ты угадал: +{money(profit)}"
    else:
        db.add_money(row["tg_id"], -amount)
        text = f"📉 Курс {change:+.2f}%. Мимо: −{money(amount)}"
    db.state_add(int(amount * data.TAX_BET))
    await m.answer(text)


@router.message(Command("шар"))
async def cmd_ball(m: Message):
    args = (m.text or "").split(maxsplit=1)
    if len(args) < 2:
        return await m.answer("Спроси: /шар Стоит ли покупать кейс?")
    await m.answer(f"🔮 {random.choice(data.MAGIC)}")


@router.message(Command("фраза"))
async def cmd_phrase(m: Message):
    row = get_user(m)
    if not row:
        return
    db.add_exp(row["tg_id"], 1)
    await m.answer(f"✨ {random.choice(data.PHRASES)}")


@router.message(Command("удача"))
async def cmd_luck(m: Message):
    row = get_user(m)
    if not row:
        return
    if time.time() - row["last_quest"] < 600:
        return await m.answer("Удача отдыхает 10 минут.")
    db.update(row["tg_id"], last_quest=time.time())
    amount = random.randint(*random.choice(data.LUCK_REWARDS))
    db.add_money(row["tg_id"], amount)
    await m.answer(f"🍀 Тебе повезло на {money(amount)}.")


# ---------------- cases ----------------
@router.message(Command("кейсы"))
async def cmd_cases(m: Message):
    lines = ["🎁 <b>КЕЙСЫ</b>"]
    for key, c in data.CASES.items():
        lines.append(f"<code>{key}</code> — {esc(c['name'])} · {money(c['price'])}")
    lines.append("\nКупить: /кейс купить rare · Открыть: /кейс открыть rare")
    await m.answer("\n".join(lines))


@router.message(Command("кейс"))
async def cmd_case(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if len(args) < 2:
        return await m.answer("Формат: /кейс купить rare или /кейс открыть rare")
    act, key = args[0].lower(), args[1].lower()
    c = data.CASES.get(key)
    if not c:
        return await m.answer("Такого кейса нет: /кейсы")
    cases = db.get_json(row["tg_id"], "cases")
    if act == "купить":
        if row["money"] < c["price"]:
            return await m.answer(f"Кейс стоит {money(c['price'])}.")
        cases[key] = cases.get(key, 0) + 1
        db.set_json(row["tg_id"], "cases", cases)
        db.add_money(row["tg_id"], -c["price"])
        return await m.answer(f"🎁 Куплен {esc(c['name'])}.")
    if act == "открыть":
        if not cases.get(key):
            return await m.answer("Сначала купи кейс.")
        cases[key] -= 1
        if cases[key] <= 0:
            cases.pop(key)
        db.set_json(row["tg_id"], "cases", cases)
        kind, a, b, tag = random.choice(c["rewards"])
        if kind == "money":
            amount = random.randint(int(a), int(b))
            db.add_money(row["tg_id"], amount)
            text = f"💰 Выпало {money(amount)}"
        elif kind == "btc":
            amount = random.uniform(a, b)
            db.update(row["tg_id"], btc=row["btc"] + amount)
            text = f"₿ Выпало {amount:.6f} BTC"
        else:
            inv = db.get_json(row["tg_id"], "inv")
            inv[a] = inv.get(a, 0) + 1
            db.set_json(row["tg_id"], "inv", inv)
            text = f"🚗 Выпал предмет: {esc(data.ITEMS.get(a, {}).get('name', a))}"
        db.add_exp(row["tg_id"], 15)
        return await m.answer(f"🎁 <b>{esc(c['name'])}</b> открыт!\n{text}")
    await m.answer("Действия: купить или открыть.")


# ---------------- word game ----------------
@router.message(Command("слово"))
async def cmd_word(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split(maxsplit=1)
    if len(args) < 2:
        return await m.answer("Напиши слово: /слово молоко")
    word = args[1].strip().lower()
    if len(word) < 3 or not word.isalpha():
        return await m.answer("Слово должно быть из букв, минимум 3.")
    chat = db.chat(m.chat.id)
    used = json.loads(chat["words"] or "[]")
    last = (chat["last_letter"] or "").lower()
    if last and word[0] != last:
        return await m.answer(f"Слово должно начинаться на «{last.upper()}».")
    if word in used:
        return await m.answer("Это слово уже было в этом чате.")
    used.append(word)
    if len(used) > 300:
        used = used[-300:]
    db.chat_update(
        m.chat.id,
        words=json.dumps(used, ensure_ascii=False),
        last_letter=word[-1],
        words_count=(chat["words_count"] or 0) + 1,
    )
    db.update(row["tg_id"], words=row["words"] + 1, words_won=row["words_won"] + 1)
    amount = 150 + 50 * min(10, len(word))
    db.add_money(row["tg_id"], amount)
    db.add_exp(row["tg_id"], 10)
    await m.answer(
        f"✅ «{esc(word)}» принято! +{money(amount)}\n"
        f"Следующее слово на «{word[-1].upper()}»."
    )


# ---------------- clans ----------------
def clan_role(row, clan):
    if not clan:
        return ""
    if clan["owner"] == row["tg_id"]:
        return "владелец"
    try:
        officers = json.loads(clan["settings"] or "{}").get("officers", [])
    except ValueError:
        officers = []
    return "офицер" if row["tg_id"] in officers else "участник"


async def clan_info(m: Message, row):
    if not row["clan"]:
        return await m.answer("Ты без клана. /клан создать Название или /клан вступить Название")
    clan = db.clan(row["clan"])
    members = db.clan_members(clan["id"])
    await m.answer(
        f"🏰 <b>{esc(clan['name'])}</b>\n"
        f"Владелец: {esc(db.user(clan['owner'])['nick'])}\n"
        f"Казна: {money(clan['treasury'])}\n"
        f"Участников: {len(members)}\n"
        f"Твоя роль: {clan_role(row, clan)}"
    )


@router.message(Command("клан"))
async def cmd_clan(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()
    if len(args) < 2:
        return await clan_info(m, row)
    act = args[1].lower()
    if act == "создать":
        if row["clan"]:
            return await m.answer("Ты уже в клане.")
        name = " ".join(args[2:])[:20]
        if len(name) < 2:
            return await m.answer("Формат: /клан создать Название")
        if db.clan_by_name(name):
            return await m.answer("Клан с таким названием уже есть.")
        if row["money"] < data.CLAN_CREATE_COST:
            return await m.answer(f"Создание стоит {money(data.CLAN_CREATE_COST)}.")
        cid = db.create_clan(name, row["tg_id"])
        db.add_money(row["tg_id"], -data.CLAN_CREATE_COST)
        db.update(row["tg_id"], clan=cid)
        return await m.answer(f"🏰 Клан «{esc(name)}» создан.")
    if act == "вступить":
        name = " ".join(args[2:])
        clan = db.clan_by_name(name)
        if not clan:
            return await m.answer("Клан не найден.")
        if row["clan"]:
            return await m.answer("Сначала выйди из текущего клана.")
        db.update(row["tg_id"], clan=clan["id"])
        return await m.answer(f"✅ Ты в клане «{esc(clan['name'])}».")
    if act == "топ":
        rows = db.top_clans(10)
        lines = [f"{i}. {esc(c['name'])} — казна {money(c['treasury'])}, участников {c['members']}"
                 for i, c in enumerate(rows, 1)]
        return await m.answer("🏆 <b>ТОП-10 КЛАНОВ</b>\n\n" + ("\n".join(lines) or "Пусто."))
    if act == "выйти":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        if clan["owner"] == row["tg_id"]:
            members = db.clan_members(clan["id"])
            if len(members) > 1:
                return await m.answer("Сначала передай владение или распусти клан.")
            with db.conn() as c:
                c.execute("DELETE FROM clans WHERE id=?", (clan["id"],))
            db.update(row["tg_id"], clan=0)
            return await m.answer("Клан распущен.")
        db.update(row["tg_id"], clan=0)
        return await m.answer("Ты вышел из клана.")
    if act == "казна":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        return await m.answer(f"🏦 Казна клана «{esc(clan['name'])}»: {money(clan['treasury'])}")
    if act == "взнос":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        amount = parse_int(args[2]) if len(args) > 2 else 0
        if amount <= 0:
            return await m.answer("Формат: /клан взнос 1000")
        if row["money"] < amount:
            return await m.answer("Недостаточно наличных.")
        clan = db.clan(row["clan"])
        db.add_money(row["tg_id"], -amount)
        with db.conn() as c:
            c.execute("UPDATE clans SET treasury=treasury+? WHERE id=?", (amount, clan["id"]))
        return await m.answer(f"🏦 Внесено в казну клана {money(amount)}.")
    if act == "ник":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        if clan["owner"] != row["tg_id"]:
            return await m.answer("Только владелец может переименовать клан.")
        name = " ".join(args[2:])[:20]
        if len(name) < 2:
            return await m.answer("Формат: /клан ник НовоеИмя")
        with db.conn() as c:
            c.execute("UPDATE clans SET name=? WHERE id=?", (name, clan["id"]))
        return await m.answer(f"✅ Клан переименован в «{esc(name)}».")
    if act in ("добавить", "кик", "повысить", "исключить"):
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        role = clan_role(row, clan)
        if role not in ("владелец", "офицер"):
            return await m.answer("Нужны права офицера или владельца.")
        tgt = await get_target(m, args[2:])
        if not tgt:
            return
        if tgt["clan"] != clan["id"] and act == "добавить":
            db.update(tgt["tg_id"], clan=clan["id"])
            return await m.answer(f"✅ {esc(tgt['nick'])} добавлен в клан.")
        if act in ("кик", "исключить"):
            if tgt["tg_id"] == clan["owner"]:
                return await m.answer("Владельца исключить нельзя.")
            db.update(tgt["tg_id"], clan=0)
            return await m.answer(f"👋 {esc(tgt['nick'])} исключён из клана.")
        if act == "повысить":
            settings = json.loads(clan["settings"] or "{}")
            officers = settings.get("officers", [])
            if tgt["tg_id"] not in officers:
                officers.append(tgt["tg_id"])
            settings["officers"] = officers
            with db.conn() as c:
                c.execute("UPDATE clans SET settings=? WHERE id=?",
                          (json.dumps(settings), clan["id"]))
            return await m.answer(f"⭐ {esc(tgt['nick'])} повышен до офицера.")
    if act == "ограбить":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        if time.time() - row["last_rob"] < 1800:
            return await m.answer("Слишком часто. Подожди 30 минут.")
        db.update(row["tg_id"], last_rob=time.time())
        if random.random() < 0.6:
            db.update(row["tg_id"], clan=0)
            with db.conn() as c:
                c.execute("UPDATE clans SET treasury=treasury/2 WHERE id=?", (clan["id"],))
            return await m.answer("🚨 Тебя поймали на краже из казны клана! Изгнан, половина казны потеряна.")
        amount = max(1, int(clan["treasury"] * random.uniform(0.05, 0.15)))
        with db.conn() as c:
            c.execute("UPDATE clans SET treasury=treasury-? WHERE id=?", (amount, clan["id"]))
        db.add_money(row["tg_id"], amount)
        return await m.answer(f"🕶 Ты вынес из казны клана {money(amount)}.")
    if act == "настройки":
        if not row["clan"]:
            return await m.answer("Ты не в клане.")
        clan = db.clan(row["clan"])
        settings = json.loads(clan["settings"] or "{}")
        if len(args) > 2 and clan["owner"] == row["tg_id"]:
            settings["open"] = args[2].lower() in ("открыт", "open", "1", "да")
            with db.conn() as c:
                c.execute("UPDATE clans SET settings=? WHERE id=?",
                          (json.dumps(settings), clan["id"]))
            return await m.answer("Настройки сохранены.")
        return await m.answer(
            f"⚙️ <b>НАСТРОЙКИ КЛАНА</b>\n"
            f"Офицеров: {len(settings.get('officers', []))}\n"
            f"Приём открыт: {'да' if settings.get('open', True) else 'нет'}\n"
            "Изменить: /клан настройки открыт|закрыт"
        )
    await m.answer("Неизвестное действие. /помощь")


# ---------------- state treasury / robbery ----------------
@router.message(Command("казна"))
async def cmd_state(m: Message):
    row = get_user(m)
    if not row:
        return
    await m.answer(
        f"🏛 <b>КАЗНА ШТАТА</b>\n{money(db.state_treasury())}\n\n"
        "Пополняется налогами с переводов и ставок.\n"
        "Попробовать ограбить: /ограбить казну"
    )


@router.message(Command("ограбить"))
async def cmd_rob(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if args and args[0].lower() == "казну":
        if time.time() - row["last_rob"] < 1800:
            return await m.answer("Слишком часто. Подожди 30 минут.")
        db.update(row["tg_id"], last_rob=time.time())
        treasury = db.state_treasury()
        if treasury < 1000:
            return await m.answer("Казна пуста.")
        if random.random() < 0.15:
            amount = max(1, int(treasury * random.uniform(0.02, 0.08)))
            db.state_add(-amount)
            db.add_money(row["tg_id"], amount)
            return await m.answer(f"🕶 Успех! Ты вынес из казны штата {money(amount)}.")
        fine = min(row["money"], int(treasury * 0.01) + 500)
        db.add_money(row["tg_id"], -fine)
        return await m.answer(f"🚔 Охрана поймала! Штраф {money(fine)}.")
    tgt = await get_target(m, args)
    if not tgt:
        return
    if tgt["tg_id"] == row["tg_id"]:
        return await m.answer("Себя грабить нельзя.")
    if time.time() - row["last_rob"] < 600:
        return await m.answer("Отдышись: грабёж раз в 10 минут.")
    db.update(row["tg_id"], last_rob=time.time())
    if random.random() < 0.3:
        amount = max(1, int(tgt["money"] * random.uniform(0.05, 0.2)))
        db.add_money(tgt["tg_id"], -amount)
        db.add_money(row["tg_id"], amount)
        return await m.answer(f"🕶 Ты ограбил {esc(tgt['nick'])} на {money(amount)}.")
    fine = min(row["money"], 1000)
    db.add_money(row["tg_id"], -fine)
    await m.answer(f"🚔 Неудача, штраф {money(fine)}.")


# ---------------- marriage / RP ----------------
@router.message(Command("брак"))
async def cmd_marry(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if args and args[0].lower() == "принять":
        tgt = await get_target(m, [])
        if not tgt:
            return
        if row["married"] or tgt["married"]:
            return await m.answer("Кто-то уже в браке.")
        db.update(row["tg_id"], married=tgt["tg_id"])
        db.update(tgt["tg_id"], married=row["tg_id"])
        db.add_money(row["tg_id"], 5_000)
        return await m.answer(
            f"💍 Брак заключён: {esc(row['nick'])} и {esc(tgt['nick'])}. Бонус к доходу +5%."
        )
    tgt = await get_target(m, args)
    if not tgt:
        return
    if row["married"] or tgt["married"]:
        return await m.answer("Один из вас уже в браке.")
    if row["tg_id"] == tgt["tg_id"]:
        return await m.answer("На себе жениться нельзя.")
    await m.answer(
        f"💍 {esc(tgt['nick'])}, {esc(row['nick'])} предлагает тебе брак!\n"
        f"Принять: ответь на это сообщение командой /брак принять."
    )


@router.message(Command("брак_принять"))
async def cmd_marry_accept(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    tgt = await get_target(m, args)
    if not tgt:
        return
    if row["married"] or tgt["married"]:
        return await m.answer("Кто-то уже в браке.")
    db.update(row["tg_id"], married=tgt["tg_id"])
    db.update(tgt["tg_id"], married=row["tg_id"])
    db.add_money(row["tg_id"], 5_000)
    await m.answer(f"💍 Брак заключён: {esc(row['nick'])} и {esc(tgt['nick'])}. Бонус к доходу +5%.")


@router.message(Command("развод"))
async def cmd_divorce(m: Message):
    row = get_user(m)
    if not row:
        return
    if not row["married"]:
        return await m.answer("Ты не в браке.")
    partner = row["married"]
    db.update(row["tg_id"], married=0)
    db.update(partner, married=0)
    await m.answer("💔 Брак расторгнут.")


def rp(text: str, target: bool = True):
    async def handler(m: Message):
        row = get_user(m)
        if not row:
            return
        args = (m.text or "").split()[1:]
        if target:
            tgt = await get_target(m, args)
            if not tgt:
                return
            await m.answer(f"{esc(row['nick'])} {text} {esc(tgt['nick'])}")
        else:
            await m.answer(f"{esc(row['nick'])} {text}")
    return handler


router.message(Command("обнять"))(rp("обнимает"))
router.message(Command("поцеловать"))(rp("целует"))
router.message(Command("ударить"))(rp("бьёт"))
router.message(Command("погладить"))(rp("гладит"))


# ---------------- admin ----------------
@router.message(Command("админ"))
async def cmd_admin(m: Message):
    if not is_admin(m.from_user.id):
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Выдать", callback_data="adm:give"),
         InlineKeyboardButton(text="💸 Забрать", callback_data="adm:take")],
        [InlineKeyboardButton(text="🎟 Промокод", callback_data="adm:promo"),
         InlineKeyboardButton(text="🎪 Ивент", callback_data="adm:event")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="adm:stats")],
    ])
    await m.answer("🛠 <b>АДМИН-ПАНЕЛЬ</b>", reply_markup=kb)


@router.callback_query(F.data.startswith("adm:"))
async def adm_callback(cb: CallbackQuery):
    if not is_admin(cb.from_user.id):
        return await cb.answer("Нет прав", show_alert=True)
    action = cb.data.split(":")[1]
    texts = {
        "give": "Выдать: /выдать @ник 5000",
        "take": "Забрать: /забрать @ник 5000",
        "promo": "Промокод: /промо создать КОД 10000 50",
        "event": "Ивент: /ивент создать Название | 100000",
        "stats": None,
    }
    if action == "stats":
        users = len(db.top("tg_id", 1))
        with db.conn() as c:
            total = c.execute("SELECT COUNT(*), COALESCE(SUM(money+bank),0) FROM users").fetchone()
            clans = c.execute("SELECT COUNT(*) FROM clans").fetchone()[0]
        await cb.message.answer(
            f"📊 Игроков: {total[0]}\nДенег в игре: {money(total[1])}\nКланов: {clans}\n"
            f"Казна штата: {money(db.state_treasury())}"
        )
    else:
        await cb.message.answer(texts[action])
    await cb.answer()


@router.message(Command("выдать"))
async def cmd_give(m: Message):
    if not is_admin(m.from_user.id):
        return
    args = (m.text or "").split()[1:]
    tgt = await get_target(m, args)
    if not tgt:
        return
    amount = parse_int(args[-1])
    if amount <= 0:
        return await m.answer("Формат: /выдать @ник 5000")
    db.add_money(tgt["tg_id"], amount)
    db.log("admin_give", m.from_user.id, tgt["tg_id"], amount)
    await m.answer(f"✅ Выдано {money(amount)} игроку {esc(tgt['nick'])}.")


@router.message(Command("забрать"))
async def cmd_take(m: Message):
    if not is_admin(m.from_user.id):
        return
    args = (m.text or "").split()[1:]
    tgt = await get_target(m, args)
    if not tgt:
        return
    amount = parse_int(args[-1])
    if amount <= 0:
        return await m.answer("Формат: /забрать @ник 5000")
    db.add_money(tgt["tg_id"], -amount)
    db.log("admin_take", m.from_user.id, tgt["tg_id"], amount)
    await m.answer(f"✅ Забрано {money(amount)} у {esc(tgt['nick'])}.")


@router.message(Command("бан"))
async def cmd_ban(m: Message):
    if not is_admin(m.from_user.id):
        return
    args = (m.text or "").split()[1:]
    tgt = await get_target(m, args)
    if not tgt:
        return
    db.update(tgt["tg_id"], banned=1)
    await m.answer(f"⛔ {esc(tgt['nick'])} забанен.")


@router.message(Command("разбан"))
async def cmd_unban(m: Message):
    if not is_admin(m.from_user.id):
        return
    args = (m.text or "").split()[1:]
    tgt = await get_target(m, args)
    if not tgt:
        return
    db.update(tgt["tg_id"], banned=0)
    await m.answer(f"✅ {esc(tgt['nick'])} разбанен.")


@router.message(Command("промо"))
async def cmd_promo(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()[1:]
    if not args:
        return await m.answer("Введи код: /промо ЛЕТО2026")
    if args[0].lower() == "создать":
        if not is_admin(m.from_user.id):
            return
        if len(args) < 4:
            return await m.answer("Формат: /промо создать КОД 10000 50")
        code = args[1].upper()
        amount = parse_int(args[2])
        uses = parse_int(args[3])
        db.promo_create(code, amount, uses, 30 * 86400)
        return await m.answer(f"🎟 Промокод {code} на {money(amount)}, использований {uses}.")
    code = args[0].upper()
    p = db.promo(code)
    if not p or p["uses"] <= 0 or p["expires"] < time.time():
        return await m.answer("Промокод недействителен.")
    if not db.promo_use(code):
        return await m.answer("Промокод закончился.")
    db.add_money(row["tg_id"], p["amount"])
    await m.answer(f"🎁 Промокод активирован: +{money(p['amount'])}.")


@router.message(Command("ивент"))
async def cmd_event(m: Message):
    row = get_user(m)
    if not row:
        return
    args = (m.text or "").split()
    if len(args) < 2:
        ev = db.event_open()
        if not ev:
            return await m.answer("Активных ивентов нет.")
        parts = json.loads(ev["participants"] or "[]")
        return await m.answer(
            f"🎪 <b>{esc(ev['title'])}</b>\nПриз: {money(ev['prize'])}\n"
            f"Участников: {len(parts)}\nВступить: /ивент вступить"
        )
    act = args[1].lower()
    if act == "вступить":
        ev = db.event_open()
        if not ev:
            return await m.answer("Сейчас нет ивента.")
        if db.event_join(ev["id"], row["tg_id"]):
            return await m.answer("✅ Ты в списке участников.")
        return await m.answer("Ты уже участвуешь.")
    if act == "создать":
        if not is_admin(m.from_user.id):
            return
        text = (m.text or "").split(maxsplit=2)
        if len(text) < 3:
            return await m.answer("Формат: /ивент создать Название | 100000")
        body = text[2]
        if "|" not in body:
            return await m.answer("Укажи приз через вертикальную черту: Название | 100000")
        title, prize = body.rsplit("|", 1)
        prize = parse_int(prize)
        if prize <= 0:
            return await m.answer("Приз должен быть больше нуля.")
        db.event_create(title.strip()[:60], prize)
        return await m.answer(f"🎪 Ивент «{esc(title.strip())}» создан, приз {money(prize)}.")
    if act == "итог":
        if not is_admin(m.from_user.id):
            return
        ev = db.event_open()
        if not ev:
            return await m.answer("Нет активного ивента.")
        parts = json.loads(ev["participants"] or "[]")
        if not parts:
            return await m.answer("Никто не участвует.")
        winner = random.choice(parts)
        db.event_finish(ev["id"], winner)
        db.add_money(winner, ev["prize"])
        db.add_exp(winner, 100)
        u = db.user(winner)
        await m.answer(f"🏆 Победитель ивента: {esc(u['nick'] if u else winner)}. Приз {money(ev['prize'])}.")
    await m.answer("Действия: вступить · создать · итог")


# ---------------- diagnostic + fallback ----------------
@router.message()
async def any_message(m: Message):
    """Команды без слэша + лог входящих."""
    import logging
    logging.info(
        "UPDATE message chat=%s type=%s text=%r caption=%r",
        m.chat.id if m.chat else None,
        m.chat.type if m.chat else None,
        m.text,
        m.caption,
    )
    text = (m.text or "").strip()
    if not text:
        return
    word = text.split(maxsplit=1)[0].lower().lstrip("/")
    handler = ALIASES.get(word)
    if handler is not None:
        try:
            await handler(m)
        except Exception:
            logging.exception("alias %s failed", word)
        return
    if text.startswith("/"):
        await m.answer("Неизвестная команда. Список: /помощь")


# ---------------- broadcast ----------------
@router.message(Command("рассылка"))
async def cmd_broadcast(m: Message):
    if not is_admin(m.from_user.id):
        return
    parts = (m.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        return await m.answer("Формат: /рассылка текст сообщения")
    body = parts[1].strip()
    with db.conn() as c:
        rows = c.execute("SELECT tg_id FROM users WHERE banned=0").fetchall()
    sent = failed = 0
    for row in rows:
        try:
            await m.bot.send_message(row["tg_id"], body)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await m.answer(f"📢 Рассылка: доставлено {sent}, не доставлено {failed}.")


# ---------------- plain-text aliases ----------------
async def _alias_hug(m):
    await (rp("обнимает"))(m)


async def _alias_kiss(m):
    await (rp("целует"))(m)


async def _alias_hit(m):
    await (rp("бьёт"))(m)


async def _alias_pat(m):
    await (rp("гладит"))(m)


ALIASES = {
    "старт": cmd_start,
    "б": cmd_balance, "баланс": cmd_balance, "бабки": cmd_balance,
    "профиль": cmd_profile, "п": cmd_profile, "я": cmd_profile,
    "помощь": cmd_help, "хелп": cmd_help, "команды": cmd_help,
    "правила": cmd_rules,
    "топ": cmd_top, "топопыт": cmd_top_exp, "топбиткоин": cmd_top_btc,
    "топслова": cmd_top_words, "топчат": cmd_top_chats,
    "магазин": cmd_shop, "купить": cmd_buy, "продать": cmd_sell,
    "инвентарь": cmd_inv,
    "бизнесы": cmd_biz, "бизнес": cmd_biz_action, "собрать": cmd_collect,
    "шахта": cmd_mine_info, "копать": cmd_dig, "руда": cmd_ore,
    "ферма": cmd_farm, "карьер": cmd_quarry, "генератор": cmd_gen,
    "дерево": cmd_tree, "сад": cmd_garden, "зелья": cmd_potions, "зелье": cmd_potion,
    "казино": cmd_casino, "кубики": cmd_dice, "дартс": cmd_darts,
    "футбол": cmd_football, "боулинг": cmd_bowling, "спин": cmd_spin,
    "ставка": cmd_bet, "трейд": cmd_trade, "шар": cmd_ball, "фраза": cmd_phrase,
    "удача": cmd_luck, "кейсы": cmd_cases, "кейс": cmd_case,
    "слово": cmd_word, "клан": cmd_clan, "казна": cmd_state, "ограбить": cmd_rob,
    "брак": cmd_marry, "развод": cmd_divorce,
    "обнять": _alias_hug, "поцеловать": _alias_kiss,
    "ударить": _alias_hit, "погладить": _alias_pat,
    "рассылка": cmd_broadcast, "выдать": cmd_give, "забрать": cmd_take,
    "бан": cmd_ban, "разбан": cmd_unban, "промо": cmd_promo,
    "ивент": cmd_event, "админ": cmd_admin,
}

# ---------------- seeded top ----------------
SEED_TOP = [
    ("хомак", 6.26e20),
    ("huisos_vrot2009", 4.88e18),
    ("крутой пацанчек", 4.83e18),
    ("игрок", 4.50e18),
    ("серго", 1.95e18),
]


def seed_top():
    with db.conn() as c:
        for i, (nick, amount) in enumerate(SEED_TOP, 1):
            row = c.execute("SELECT tg_id FROM users WHERE nick=?", (nick,)).fetchone()
            if row:
                c.execute("UPDATE users SET money=MAX(money, ?) WHERE tg_id=?", (amount, row["tg_id"]))
            else:
                c.execute(
                    "INSERT INTO users(tg_id, nick, money, created) VALUES(?,?,?,?)",
                    (900000000 + i, nick, amount, time.time()),
                )


seed_top()


# ---------------- launch ----------------
async def _serve_health():
    """Мини-HTTP-сервер для хостингов, которым нужен порт (HF Spaces и т.п.)."""
    from aiohttp import web

    async def ok(_request):
        return web.Response(text="ok")

    app = web.Application()
    app.router.add_get("/", ok)
    app.router.add_get("/health", ok)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", "7860")))
    await site.start()
    print("HTTP health on :" + os.getenv("PORT", "7860"))


async def _keep_alive():
    """Самопинг публичного URL: не даёт бесплатному инстансу Render заснуть."""
    url = (os.getenv("RENDER_EXTERNAL_URL") or os.getenv("PUBLIC_URL") or "").rstrip("/")
    if not url:
        return
    import aiohttp

    async with aiohttp.ClientSession() as session:
        while True:
            await asyncio.sleep(240)
            try:
                async with session.get(url + "/health", timeout=20) as r:
                    await r.read()
            except Exception:
                pass


async def main():
    if not TOKEN:
        raise SystemExit(
            "Не задан BOT_TOKEN.\nСоздай .env по образцу .env.example или задай переменную окружения."
        )
    if os.getenv("PORT"):
        await _serve_health()
    asyncio.create_task(_keep_alive())
    asyncio.create_task(persist.backup_loop(DB_PATH))
    proxy = os.getenv("PROXY", "").strip()
    session = None
    if proxy:
        from aiogram.client.session.aiohttp import AiohttpSession
        session = AiohttpSession(proxy=proxy)
    bot = Bot(TOKEN, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.include_router(router)
    print("Бот запущен. Ctrl+C для остановки.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit) as e:
        print(e if str(e) else "Остановлено.")

