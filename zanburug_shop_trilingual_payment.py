# -*- coding: utf-8 -*-
"""
ZANBURUG SHOP — Telegram shop bot
Pydroid 3:
    pip install -U pyTelegramBotAPI
Then paste the BotFather token into TOKEN and press Run.
"""
import sqlite3
from datetime import datetime, timedelta
import telebot
from telebot import types

TOKEN = "9110072857:AAGWHtEWsH0_aMfa0DPTMI6KFtqxd2fBMgQ"
ADMIN_ID = 6956220447
DB = "zanburug_shop_v3.db"
PAYMENT_PHONE = "759630303"
BONUS_RATE = 0.03

if "PASTE_YOUR" in TOKEN or ":" not in TOKEN:
    raise ValueError("TOKEN хато: BotFather токенини TOKEN қўштирноғи ичига тўлиқ қўйинг.")

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")
steps = {}
carts = {}

# -------------------- DATABASE --------------------

def db():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, pack TEXT NOT NULL,
            price REAL NOT NULL DEFAULT 0, stock REAL NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1)""")
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            uid INTEGER PRIMARY KEY, name TEXT, phone TEXT,
            bonus REAL NOT NULL DEFAULT 0)""")
        c.execute("""CREATE TABLE IF NOT EXISTS couriers(
            uid INTEGER PRIMARY KEY, name TEXT, added_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS admins(
            uid INTEGER PRIMARY KEY, name TEXT, added_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("INSERT OR IGNORE INTO admins(uid,name) VALUES(?,?)", (ADMIN_ID, 'Асосий админ'))
        c.execute("""CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER NOT NULL,
            customer TEXT, phone TEXT, address TEXT, payment TEXT,
            total REAL NOT NULL, bonus_used REAL NOT NULL DEFAULT 0,
            bonus_earned REAL NOT NULL DEFAULT 0,
            items TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Янги',
            courier INTEGER, bonus_credited INTEGER NOT NULL DEFAULT 0,
            stock_restored INTEGER NOT NULL DEFAULT 0,
            created TEXT DEFAULT CURRENT_TIMESTAMP, completed TEXT)""")
        # Backward-compatible fields for language and manual online-payment verification.
        cols = [r[1] for r in c.execute("PRAGMA table_info(users)").fetchall()]
        if "lang" not in cols:
            c.execute("ALTER TABLE users ADD COLUMN lang TEXT NOT NULL DEFAULT 'uz'")
        ocols = [r[1] for r in c.execute("PRAGMA table_info(orders)").fetchall()]
        if "payment_status" not in ocols:
            c.execute("ALTER TABLE orders ADD COLUMN payment_status TEXT NOT NULL DEFAULT 'Тасдиқланган'")
        if "receipt_id" not in ocols:
            c.execute("ALTER TABLE orders ADD COLUMN receipt_id TEXT")
        # Remove the five old demo champignon products. Other admin-added products stay.
        old_demo = [
            ("Шампиньон", "5 кг қути", 300),
            ("Шампиньон", "3 кг қути", 180),
            ("Шампиньон", "1 кг қути", 60),
            ("Шампиньон", "500 гр қути", 36),
            ("Шампиньон", "250 гр қути", 20),
        ]
        for nm, pack, price in old_demo:
            c.execute("UPDATE products SET active=0 WHERE name=? AND pack=? AND price=?", (nm, pack, price))

def is_admin(uid):
    if uid == ADMIN_ID:
        return True
    try:
        with db() as c:
            return c.execute("SELECT 1 FROM admins WHERE uid=?", (uid,)).fetchone() is not None
    except sqlite3.OperationalError:
        return False

def admin_ids():
    with db() as c:
        rows = c.execute("SELECT uid FROM admins").fetchall()
    ids = {int(r["uid"]) for r in rows}
    ids.add(ADMIN_ID)
    return sorted(ids)

def notify_admins(text, photo_id=None, caption=None, reply_markup=None):
    for aid in admin_ids():
        try:
            if photo_id:
                bot.send_photo(aid, photo_id, caption=caption or text, reply_markup=reply_markup)
            else:
                bot.send_message(aid, text, reply_markup=reply_markup)
        except Exception:
            pass

def is_courier(uid):
    with db() as c:
        return c.execute("SELECT 1 FROM couriers WHERE uid=?", (uid,)).fetchone() is not None

def save_user(uid, name=None):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO users(uid,name) VALUES(?,?)", (uid, name or ""))
        if name:
            c.execute("UPDATE users SET name=? WHERE uid=?", (name, uid))

def user_bonus(uid):
    save_user(uid)
    with db() as c:
        return float(c.execute("SELECT bonus FROM users WHERE uid=?", (uid,)).fetchone()["bonus"])

# -------------------- LANGUAGES --------------------
LANGS = {"uz": "🇺🇿 Ўзбекча", "ru": "🇷🇺 Русский", "tj": "🇹🇯 Тоҷикӣ"}
TEXTS = {
 "uz": {"welcome":"Хуш келибсиз! Тилни танланг:","saved":"Тил сақланди.","catalog":"🛒 Каталог","cart":"🧺 Сават","orders":"📦 Буюртмаларим","bonus":"⭐ Бонус ҳисобим","help":"ℹ️ Ёрдам","admin":"⚙️ Админ панель","courier":"🚚 Курьер буюртмалари","home":"⬅️ Асосий меню","empty":"Сават бўш.","pay":"Тўлов усулини танланг:","cash":"💵 Нақд пул","city":"🏦 Душанбе Сити","alif":"💳 Алиф Банк","receipt":"Тўловни қуйидаги рақамга ўтказинг: <b>759630303</b>. Кейин чек расмини юборинг.","pending":"Тўлов текшириш учун админга юборилди. Тасдиқлангач буюртма курьерга берилади."},
 "ru": {"welcome":"Добро пожаловать! Выберите язык:","saved":"Язык сохранён.","catalog":"🛒 Каталог","cart":"🧺 Корзина","orders":"📦 Мои заказы","bonus":"⭐ Мой бонус","help":"ℹ️ Помощь","admin":"⚙️ Панель администратора","courier":"🚚 Заказы курьера","home":"⬅️ Главное меню","empty":"Корзина пуста.","pay":"Выберите способ оплаты:","cash":"💵 Наличные","city":"🏦 Душанбе Сити","alif":"💳 Алиф Банк","receipt":"Переведите оплату на номер: <b>759630303</b>. Затем отправьте фото чека.","pending":"Чек отправлен администратору на проверку. После подтверждения заказ передадут курьеру."},
 "tj": {"welcome":"Хуш омадед! Забонро интихоб кунед:","saved":"Забон нигоҳ дошта шуд.","catalog":"🛒 Каталог","cart":"🧺 Сабад","orders":"📦 Фармоишҳои ман","bonus":"⭐ Бонуси ман","help":"ℹ️ Ёрӣ","admin":"⚙️ Панели маъмур","courier":"🚚 Фармоишҳои хаткашон","home":"⬅️ Менюи асосӣ","empty":"Сабад холӣ аст.","pay":"Усули пардохтро интихоб кунед:","cash":"💵 Нақдӣ","city":"🏦 Душанбе Сити","alif":"💳 Алиф Банк","receipt":"Пардохтро ба рақами <b>759630303</b> гузаронед. Сипас акси расидро фиристед.","pending":"Расид барои санҷиш ба маъмур фиристода шуд. Пас аз тасдиқ фармоиш ба хаткашон дода мешавад."}}
def get_lang(uid):
    with db() as c:
        row=c.execute("SELECT lang FROM users WHERE uid=?",(uid,)).fetchone()
    return row["lang"] if row and row["lang"] in LANGS else "uz"
def tr(uid,key): return TEXTS.get(get_lang(uid),TEXTS["uz"]).get(key,key)
def language_keyboard():
    k=types.InlineKeyboardMarkup()
    for code,label in LANGS.items(): k.add(types.InlineKeyboardButton(label,callback_data=f"lang:{code}"))
    return k

# -------------------- MENUS --------------------

def main_menu(uid):
    k = types.ReplyKeyboardMarkup(resize_keyboard=True)
    k.row("🛒 Каталог", "🧺 Сават")
    k.row("📦 Буюртмаларим", "⭐ Бонус ҳисобим")
    k.row("ℹ️ Ёрдам")
    if is_admin(uid):
        k.row("⚙️ Админ панель")
    if is_courier(uid):
        k.row("🚚 Курьер буюртмалари")
    return k

def admin_menu():
    k = types.ReplyKeyboardMarkup(resize_keyboard=True)
    k.row("➕ Товар қўшиш", "📋 Товарлар")
    k.row("💰 Нархни ўзгартириш")
    k.row("📥 Омборга кирим", "📊 Омбор ҳисоботи")
    k.row("📦 Барча буюртмалар", "📈 Статистика")
    k.row("🚚 Курьер қўшиш", "➖ Курьерни ўчириш")
    k.row("👤 Админ қўшиш", "➖ Админни ўчириш")
    k.row("⬅️ Асосий меню")
    return k

def back_home(chat, uid, text="Асосий меню"):
    bot.send_message(chat, text, reply_markup=main_menu(uid))

# -------------------- CUSTOMER CATALOG / CART --------------------

def get_product(pid):
    with db() as c:
        return c.execute(
            "SELECT * FROM products WHERE id=? AND active=1", (pid,)
        ).fetchone()

def show_catalog(chat):
    with db() as c:
        rows = c.execute("SELECT * FROM products WHERE active=1 AND stock>0 ORDER BY id").fetchall()
    if not rows:
        bot.send_message(chat, "Ҳозирча сотувда товар йўқ. Админ товар қўшиши ва омборга кирим қилиши керак.")
        return
    for p in rows:
        k = types.InlineKeyboardMarkup()
        k.add(types.InlineKeyboardButton("➕ Танлаш / Миқдорни белгилаш", callback_data=f"pick:{p['id']}"))
        bot.send_message(chat,
            f"🍄 <b>{p['name']}</b>\n📦 {p['pack']}\n"
            f"💰 {p['price']:.2f} сомонӣ\n📊 Омборда: {p['stock']:g} қути",
            reply_markup=k)

def quantity_keyboard(pid, qty, stock):
    k = types.InlineKeyboardMarkup()
    k.row(
        types.InlineKeyboardButton("➖", callback_data=f"qty:{pid}:{max(1, qty-1)}"),
        types.InlineKeyboardButton(f"{qty} та", callback_data="qty_noop"),
        types.InlineKeyboardButton("➕", callback_data=f"qty:{pid}:{min(int(stock), qty+1)}")
    )
    k.add(types.InlineKeyboardButton("🧺 Саватга қўшиш", callback_data=f"put:{pid}:{qty}"))
    return k

def show_cart(chat, uid):
    cart = carts.get(uid, {})
    if not cart:
        bot.send_message(chat, "Сават бўш.")
        return
    lines, total = [], 0.0
    for pid, qty in cart.items():
        p = get_product(pid)
        if p:
            subtotal = p["price"] * qty
            total += subtotal
            lines.append(f"• {p['name']} ({p['pack']}) × {qty} = {subtotal:.2f}")
    if not lines:
        bot.send_message(chat, "Сават бўш ёки товарлар мавжуд эмас.")
        return
    bonus = user_bonus(uid)
    k = types.InlineKeyboardMarkup()
    k.row(types.InlineKeyboardButton("✅ Буюртма бериш", callback_data="checkout"))
    k.add(types.InlineKeyboardButton("🗑 Саватни тозалаш", callback_data="clear_cart"))
    bot.send_message(
        chat, "🧺 <b>Саватингиз</b>\n" + "\n".join(lines) +
        f"\n\nТоварлар жами: {total:.2f} сомонӣ"
        f"\nБонус ҳисобингиз: {bonus:.2f} сомонӣ", reply_markup=k
    )

# -------------------- START / CUSTOMER MENUS --------------------

@bot.message_handler(commands=["start"])
def start(m):
    save_user(m.from_user.id, m.from_user.first_name)
    bot.send_message(m.chat.id, "🍄 <b>ZANBURUG SHOP</b>\n" + tr(m.from_user.id,"welcome"), reply_markup=language_keyboard())

@bot.callback_query_handler(func=lambda q: q.data.startswith("lang:"))
def set_language(q):
    code=q.data.split(":",1)[1]
    if code not in LANGS: return
    save_user(q.from_user.id,q.from_user.first_name)
    with db() as c: c.execute("UPDATE users SET lang=? WHERE uid=?",(code,q.from_user.id))
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id,TEXTS[code]["saved"],reply_markup=main_menu(q.from_user.id))

@bot.message_handler(commands=["id"])
def show_id(m):
    bot.reply_to(m, f"Telegram ID: <code>{m.from_user.id}</code>")

@bot.message_handler(func=lambda m: m.text == "🛒 Каталог")
def catalog_btn(m):
    show_catalog(m.chat.id)

@bot.message_handler(func=lambda m: m.text == "🧺 Сават")
def cart_btn(m):
    show_cart(m.chat.id, m.from_user.id)

@bot.message_handler(func=lambda m: m.text == "⭐ Бонус ҳисобим")
def bonus_btn(m):
    bot.send_message(m.chat.id, f"⭐ Сизнинг бонус балансингиз: <b>{user_bonus(m.from_user.id):.2f} сомонӣ</b>\n"
                     "Ҳар бир қабул қилинган буюртма учун 3% бонус берилади.")

@bot.message_handler(func=lambda m: m.text == "📦 Буюртмаларим")
def my_orders(m):
    with db() as c:
        rows = c.execute(
            "SELECT id,total,status,bonus_used,bonus_earned,created FROM orders WHERE uid=? ORDER BY id DESC LIMIT 20",
            (m.from_user.id,)
        ).fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Сизда ҳали буюртма йўқ.")
        return
    for r in rows:
        k = types.InlineKeyboardMarkup()
        if r["status"] in ("Янги", "Курьер кутилмоқда"):
            k.add(types.InlineKeyboardButton("❌ Буюртмани бекор қилиш", callback_data=f"cancel:{r['id']}"))
        if r["status"] == "Етказилди":
            k.add(types.InlineKeyboardButton("📦 Буюртмани қабул қилдим", callback_data=f"received:{r['id']}"))
        bot.send_message(m.chat.id,
            f"📦 <b>Буюртма №{r['id']}</b>\nЖами: {r['total']:.2f} сомонӣ\n"
            f"Ҳолат: {r['status']}\nИшлатилган бонус: {r['bonus_used']:.2f}\n"
            f"Олиниши мумкин бўлган бонус: {r['bonus_earned']:.2f}\nСана: {r['created']}",
            reply_markup=k)

@bot.message_handler(func=lambda m: m.text == "ℹ️ Ёрдам")
def help_btn(m):
    bot.send_message(m.chat.id, "Каталогдан маҳсулот танланг, саватга қўшинг ва буюртма беринг.\n"
                     "Буюртмани қабул қилганингиздан кейин 3% бонус ҳисобингизга тушади.")

# -------------------- ADMIN PANEL --------------------

@bot.message_handler(func=lambda m: m.text == "⚙️ Админ панель")
def admin_panel(m):
    if not is_admin(m.from_user.id):
        return
    bot.send_message(m.chat.id, "⚙️ <b>Администратор панели</b>", reply_markup=admin_menu())

@bot.message_handler(func=lambda m: m.text == "⬅️ Асосий меню")
def home(m):
    back_home(m.chat.id, m.from_user.id)

@bot.message_handler(func=lambda m: m.text == "➕ Товар қўшиш")
def add_product_start(m):
    if not is_admin(m.from_user.id):
        return
    steps[m.from_user.id] = {"action": "new_name"}
    bot.send_message(m.chat.id, "Маҳсулот номини ёзинг. Масалан: Шампиньон\nБекор қилиш: /cancel")

@bot.message_handler(func=lambda m: m.text == "📋 Товарлар")
def list_products(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT * FROM products WHERE active=1 ORDER BY id").fetchall()
    for p in rows:
        k = types.InlineKeyboardMarkup()
        k.add(types.InlineKeyboardButton("❌ Ўчириш", callback_data=f"delete_product:{p['id']}"))
        bot.send_message(m.chat.id,
            f"#{p['id']} {p['name']} — {p['pack']}\nНарх: {p['price']:.2f}\nОмбор: {p['stock']:g}",
            reply_markup=k)
    if not rows:
        bot.send_message(m.chat.id, "Фаол товар йўқ.")

@bot.message_handler(func=lambda m: m.text == "💰 Нархни ўзгартириш")
def price_change_start(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT id,name,pack,price FROM products WHERE active=1 ORDER BY id").fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Нархини ўзгартириш учун фаол товар йўқ.")
        return
    k = types.InlineKeyboardMarkup()
    for p in rows:
        k.add(types.InlineKeyboardButton(
            f"{p['name']} {p['pack']} — {p['price']:.2f} сомонӣ",
            callback_data=f"edit_price:{p['id']}"))
    bot.send_message(m.chat.id, "Қайси товарнинг нархини ўзгартирамиз?", reply_markup=k)

@bot.message_handler(func=lambda m: m.text == "📥 Омборга кирим")
def stock_start(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT id,name,pack,stock FROM products WHERE active=1 ORDER BY id").fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Аввал товар қўшинг.")
        return
    k = types.InlineKeyboardMarkup()
    for p in rows:
        k.add(types.InlineKeyboardButton(
            f"{p['name']} {p['pack']} (қолдиқ {p['stock']:g})",
            callback_data=f"stock:{p['id']}"))
    bot.send_message(m.chat.id, "Қайси товар омборига кирим қиламиз?", reply_markup=k)

@bot.message_handler(func=lambda m: m.text == "📊 Омбор ҳисоботи")
def stock_report(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT name,pack,price,stock FROM products WHERE active=1 ORDER BY id").fetchall()
    text = "📊 <b>ОМБОР ҚОЛДИҒИ</b>\n\n"
    for p in rows:
        text += f"{p['name']} {p['pack']} | {p['stock']:g} қути | {p['price']:.2f} сомонӣ\n"
    bot.send_message(m.chat.id, text or "Омборда товар йўқ.")

@bot.message_handler(func=lambda m: m.text == "🚚 Курьер қўшиш")
def courier_add_start(m):
    if not is_admin(m.from_user.id):
        return
    steps[m.from_user.id] = {"action": "courier_add"}
    bot.send_message(m.chat.id, "Курьернинг Telegram ID рақамини юборинг.\nКурьер ботда /start ва /id босиб ID олади.")

@bot.message_handler(func=lambda m: m.text == "➖ Курьерни ўчириш")
def courier_remove_start(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT uid,name FROM couriers ORDER BY uid").fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Ҳали курьер қўшилмаган.")
        return
    k = types.InlineKeyboardMarkup()
    for r in rows:
        k.add(types.InlineKeyboardButton(f"Ўчириш: {r['uid']} {r['name']}", callback_data=f"remove_courier:{r['uid']}"))
    bot.send_message(m.chat.id, "Қайси курьерни ўчирамиз?", reply_markup=k)

@bot.message_handler(func=lambda m: m.text == "👤 Админ қўшиш")
def admin_add_start(m):
    if m.from_user.id != ADMIN_ID:
        bot.reply_to(m, "⛔ Янги админни фақат асосий админ қўша олади.")
        return
    steps[m.from_user.id] = {"action": "admin_add"}
    bot.send_message(m.chat.id, "Янги админнинг Telegram ID рақамини юборинг. ID ни билиш учун у ботда /id буйруғини ишлатсин.\nБекор қилиш: /cancel")

@bot.message_handler(func=lambda m: m.text == "➖ Админни ўчириш")
def admin_remove_start(m):
    if m.from_user.id != ADMIN_ID:
        bot.reply_to(m, "⛔ Фақат асосий админ админларни ўчира олади.")
        return
    with db() as c:
        rows = c.execute("SELECT uid,name FROM admins WHERE uid<>? ORDER BY uid", (ADMIN_ID,)).fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Қўшимча админлар ҳали йўқ.")
        return
    k = types.InlineKeyboardMarkup()
    for r in rows:
        k.add(types.InlineKeyboardButton(f"❌ {r['uid']} — {r['name'] or 'Админ'}", callback_data=f"remove_admin:{r['uid']}"))
    bot.send_message(m.chat.id, "Қайси админнинг ҳуқуқини олиб ташлаймиз?", reply_markup=k)

@bot.message_handler(func=lambda m: m.text == "📦 Барча буюртмалар")
def all_orders(m):
    if not is_admin(m.from_user.id):
        return
    with db() as c:
        rows = c.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 30").fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Буюртмалар ҳали йўқ.")
        return
    for r in rows:
        k = types.InlineKeyboardMarkup()
        if r["status"] == "Янги":
            k.add(types.InlineKeyboardButton("🚚 Курьерларга юбориш", callback_data=f"offer:{r['id']}"))
            k.add(types.InlineKeyboardButton("❌ Бекор қилиш", callback_data=f"admin_cancel:{r['id']}"))
        bot.send_message(m.chat.id,
            f"📦 <b>№{r['id']}</b> | {r['status']}\nМижоз ID: {r['uid']}\n"
            f"Исм: {r['customer']}\nТелефон: {r['phone']}\nМанзил: {r['address']}\n"
            f"Тўлов: {r['payment']}\n{r['items']}\nЖами: {r['total']:.2f} сомонӣ\n"
            f"Бонус ишлатилган: {r['bonus_used']:.2f}", reply_markup=k)

# -------------------- STATISTICS --------------------

def report_text(period):
    now = datetime.now()
    if period == "day":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        title = "КУНЛИК"
    elif period == "week":
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        title = "ҲАФТАЛИК"
    else:
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        title = "ОЙЛИК"
    with db() as c:
        rows = c.execute(
            "SELECT COUNT(*) n, COALESCE(SUM(total),0) revenue "
            "FROM orders WHERE status IN ('Етказилди','Мижоз қабул қилди') AND created>=?",
            (start.strftime("%Y-%m-%d %H:%M:%S"),)
        ).fetchone()
        cancelled = c.execute(
            "SELECT COUNT(*) n FROM orders WHERE status='Бекор қилинди' AND created>=?",
            (start.strftime("%Y-%m-%d %H:%M:%S"),)
        ).fetchone()["n"]
        bonus = c.execute(
            "SELECT COALESCE(SUM(bonus_earned),0) b FROM orders WHERE bonus_credited=1 AND created>=?",
            (start.strftime("%Y-%m-%d %H:%M:%S"),)
        ).fetchone()["b"]
    return (f"📈 <b>{title} ҲИСОБОТИ</b>\nБошланиш: {start:%d.%m.%Y}\n"
            f"Якунланган буюртмалар: {rows['n']}\nТушум: {rows['revenue']:.2f} сомонӣ\n"
            f"Берилган бонус: {bonus:.2f} сомонӣ\nБекор қилинган буюртмалар: {cancelled}")

@bot.message_handler(func=lambda m: m.text == "📈 Статистика")
def stats_menu(m):
    if not is_admin(m.from_user.id):
        return
    k = types.InlineKeyboardMarkup()
    k.row(types.InlineKeyboardButton("Бугун", callback_data="report:day"),
          types.InlineKeyboardButton("Бу ҳафта", callback_data="report:week"),
          types.InlineKeyboardButton("Бу ой", callback_data="report:month"))
    bot.send_message(m.chat.id, "Қайси давр ҳисоботи керак?", reply_markup=k)

# -------------------- CALLBACKS --------------------

@bot.callback_query_handler(func=lambda q: q.data.startswith("pick:"))
def pick_product(q):
    pid = int(q.data.split(":")[1])
    p = get_product(pid)
    if not p or p["stock"] <= 0:
        bot.answer_callback_query(q.id, "Товар омборда йўқ.")
        return
    qty = 1
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id,
        f"🍄 <b>{p['name']} — {p['pack']}</b>\nНарх: {p['price']:.2f} сомонӣ\n"
        f"Омборда: {p['stock']:g} қути\n\nКеракли миқдорни танланг:",
        reply_markup=quantity_keyboard(pid, qty, p["stock"]))

@bot.callback_query_handler(func=lambda q: q.data.startswith("qty:"))
def change_quantity(q):
    _, pid_text, qty_text = q.data.split(":")
    pid, qty = int(pid_text), int(qty_text)
    p = get_product(pid)
    if not p or p["stock"] <= 0:
        bot.answer_callback_query(q.id, "Товар омборда йўқ.")
        return
    qty = max(1, min(qty, int(p["stock"])))
    bot.answer_callback_query(q.id)
    try:
        bot.edit_message_reply_markup(q.message.chat.id, q.message.message_id,
                                      reply_markup=quantity_keyboard(pid, qty, p["stock"]))
    except Exception:
        pass

@bot.callback_query_handler(func=lambda q: q.data == "qty_noop")
def quantity_noop(q):
    bot.answer_callback_query(q.id)

@bot.callback_query_handler(func=lambda q: q.data.startswith("put:"))
def add_selected_quantity(q):
    _, pid_text, qty_text = q.data.split(":")
    pid, qty = int(pid_text), int(qty_text)
    p = get_product(pid)
    if not p or p["stock"] <= 0:
        bot.answer_callback_query(q.id, "Товар омборда йўқ.")
        return
    cart = carts.setdefault(q.from_user.id, {})
    new_qty = cart.get(pid, 0) + qty
    if new_qty > p["stock"]:
        bot.answer_callback_query(q.id, f"Омборда фақат {p['stock']:g} қути бор.")
        return
    cart[pid] = new_qty
    bot.answer_callback_query(q.id, f"{qty} та саватга қўшилди.")
    bot.send_message(q.message.chat.id, f"✅ {p['name']} ({p['pack']}) — {qty} та саватга қўшилди.\nСаватни кўриш учун «🧺 Сават»ни босинг.")

@bot.callback_query_handler(func=lambda q: q.data == "clear_cart")
def clear_cart(q):
    carts[q.from_user.id] = {}
    bot.answer_callback_query(q.id, "Сават тозаланди.")
    bot.send_message(q.message.chat.id, "Сават тозаланди.")

@bot.callback_query_handler(func=lambda q: q.data == "checkout")
def checkout_start(q):
    if not carts.get(q.from_user.id):
        bot.answer_callback_query(q.id, "Сават бўш.")
        return
    steps[q.from_user.id] = {"action": "checkout_name"}
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id, "Исмингизни ёзинг:")

@bot.callback_query_handler(func=lambda q: q.data.startswith("edit_price:"))
def edit_price_select(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    try:
        pid = int(q.data.split(":", 1)[1])
    except ValueError:
        bot.answer_callback_query(q.id, "Товар ID хатоси.")
        return
    product = get_product(pid)
    if not product:
        bot.answer_callback_query(q.id, "Товар топилмади.")
        return
    steps[q.from_user.id] = {"action": "edit_price", "pid": pid}
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id,
        f"Товар: {product['name']} — {product['pack']}\n"
        f"Ҳозирги нарх: {product['price']:.2f} сомонӣ\n"
        "Янги нархни сомонида ёзинг. Бекор қилиш: /cancel")

@bot.callback_query_handler(func=lambda q: q.data.startswith("stock:"))
def stock_select(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    pid = int(q.data.split(":")[1])
    steps[q.from_user.id] = {"action": "stock_add", "pid": pid}
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id, "Омборга нечта қути қўшамиз? Фақат рақам ёзинг.")

@bot.callback_query_handler(func=lambda q: q.data.startswith("delete_product:"))
def delete_product(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    pid = int(q.data.split(":")[1])
    with db() as c:
        c.execute("UPDATE products SET active=0 WHERE id=?", (pid,))
    bot.answer_callback_query(q.id, "Товар ўчирилди.")

@bot.callback_query_handler(func=lambda q: q.data.startswith("remove_courier:"))
def remove_courier(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    cid = int(q.data.split(":")[1])
    with db() as c:
        c.execute("DELETE FROM couriers WHERE uid=?", (cid,))
    bot.answer_callback_query(q.id, "Курьер ҳуқуқи олиб ташланди.")
    bot.send_message(q.message.chat.id, f"Курьер {cid} ўчирилди.")

@bot.callback_query_handler(func=lambda q: q.data.startswith("remove_admin:"))
def remove_admin(q):
    if q.from_user.id != ADMIN_ID:
        bot.answer_callback_query(q.id, "Фақат асосий админ рухсатга эга.")
        return
    aid = int(q.data.split(":", 1)[1])
    if aid == ADMIN_ID:
        bot.answer_callback_query(q.id, "Асосий админни ўчириб бўлмайди.")
        return
    with db() as c:
        c.execute("DELETE FROM admins WHERE uid=?", (aid,))
    bot.answer_callback_query(q.id, "Админ ҳуқуқи олиб ташланди.")
    bot.send_message(q.message.chat.id, f"✅ {aid} ID ли админ ўчирилди.")
    try:
        bot.send_message(aid, "Администраторлик ҳуқуқингиз олиб ташланди.")
    except Exception:
        pass

@bot.callback_query_handler(func=lambda q: q.data.startswith("report:"))
def report_callback(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    period = q.data.split(":")[1]
    bot.answer_callback_query(q.id)
    bot.send_message(q.message.chat.id, report_text(period))

@bot.callback_query_handler(func=lambda q: q.data.startswith("offer:"))
def offer_to_couriers(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    oid = int(q.data.split(":")[1])
    with db() as c:
        order = c.execute("SELECT status,payment_status FROM orders WHERE id=?", (oid,)).fetchone()
        couriers = c.execute("SELECT uid FROM couriers").fetchall()
        if not order or order["status"] != "Янги" or order["payment_status"] != "Тасдиқланган":
            bot.answer_callback_query(q.id, "Буюртма ҳолатини текширинг.")
            return
        c.execute("UPDATE orders SET status='Курьер кутилмоқда' WHERE id=?", (oid,))
    sent = 0
    for row in couriers:
        cid = row["uid"]
        try:
            k = types.InlineKeyboardMarkup()
            k.add(types.InlineKeyboardButton("📥 Буюртмани қабул қилиш", callback_data=f"take:{oid}"))
            bot.send_message(cid, f"Янги етказиб бериш буюртмаси №{oid}", reply_markup=k)
            sent += 1
        except Exception:
            pass
    bot.answer_callback_query(q.id, f"{sent} курьерга юборилди.")
    bot.send_message(q.message.chat.id, f"Буюртма курьерларга юборилди: {sent}")

@bot.callback_query_handler(func=lambda q: q.data.startswith("take:"))
def take_order(q):
    cid, oid = q.from_user.id, int(q.data.split(":")[1])
    if not is_courier(cid):
        bot.answer_callback_query(q.id, "Сиз курьер эмассиз.")
        return
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not order or order["status"] != "Курьер кутилмоқда" or order["courier"] is not None:
            bot.answer_callback_query(q.id, "Буюртма бошқа курьер томонидан олинган.")
            return
        c.execute("UPDATE orders SET courier=?,status='Курьер олди' WHERE id=?",
                  (cid, oid))
    bot.answer_callback_query(q.id, "Буюртма сизга бириктирилди.")
    bot.send_message(q.message.chat.id, f"№{oid} буюртма сизга берилди.")
    try:
        bot.send_message(order["uid"], f"🚚 №{oid} буюртмангиз курьерга берилди.")
    except Exception:
        pass

@bot.callback_query_handler(func=lambda q: q.data.startswith("delivered:"))
def delivered(q):
    cid, oid = q.from_user.id, int(q.data.split(":")[1])
    if not is_courier(cid):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not order or order["courier"] != cid or order["status"] != "Курьер олди":
            bot.answer_callback_query(q.id, "Бу буюртма сизга бириктирилмаган.")
            return
        c.execute("UPDATE orders SET status='Етказилди' WHERE id=?", (oid,))
    bot.answer_callback_query(q.id, "Етказилди деб белгиланди.")
    bot.send_message(q.message.chat.id, f"№{oid} етказилди. Мижоз қабул қилганини тасдиқлаши керак.")
    try:
        k = types.InlineKeyboardMarkup()
        k.add(types.InlineKeyboardButton("📦 Буюртмани қабул қилдим", callback_data=f"received:{oid}"))
        bot.send_message(order["uid"], f"Буюртма №{oid} етказилди. Қабул қилганингизни тасдиқланг.", reply_markup=k)
    except Exception:
        pass

def credit_bonus(order_id, uid):
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if not order or order["uid"] != uid or order["status"] != "Етказилди" or order["bonus_credited"]:
            return False, 0
        earned = round(order["total"] * BONUS_RATE, 2)
        c.execute("UPDATE users SET bonus=bonus+? WHERE uid=?", (earned, uid))
        c.execute("UPDATE orders SET bonus_earned=?,bonus_credited=1,status='Мижоз қабул қилди',completed=CURRENT_TIMESTAMP WHERE id=?",
                  (earned, order_id))
    return True, earned

@bot.callback_query_handler(func=lambda q: q.data.startswith("received:"))
def customer_received(q):
    oid = int(q.data.split(":")[1])
    ok, earned = credit_bonus(oid, q.from_user.id)
    if not ok:
        bot.answer_callback_query(q.id, "Тасдиқлаш мумкин эмас ёки бонус аввал берилган.")
        return
    bot.answer_callback_query(q.id, "Қабул қилинди. Бонус ҳисобланди.")
    bot.send_message(q.message.chat.id,
        f"✅ Буюртма қабул қилинди.\n⭐ Сизга {earned:.2f} сомонӣ (3%) бонус берилди.\n"
        f"Янги бонус баланс: {user_bonus(q.from_user.id):.2f} сомонӣ")
    try:
        bot.send_message(ADMIN_ID, f"Мижоз {q.from_user.id} №{oid} буюртмани қабул қилди. Бонус: {earned:.2f} сомонӣ.")
    except Exception:
        pass

def cancel_order(oid, uid=None, by_admin=False):
    with db() as c:
        order = c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not order or (uid is not None and order["uid"] != uid):
            return False, "Буюртма топилмади."
        if order["status"] in ("Етказилди", "Мижоз қабул қилди", "Бекор қилинди"):
            return False, "Бу буюртмани бекор қилиб бўлмайди."
        if order["stock_restored"]:
            return False, "Омбор қолдиғи аввал тикланган."
        for line in order["items"].splitlines():
            # Product IDs are stored separately in order_items; this text is for display only.
            pass
        items = c.execute("SELECT product_id,qty FROM order_items WHERE order_id=?", (oid,)).fetchall()
        for item in items:
            c.execute("UPDATE products SET stock=stock+? WHERE id=?", (item["qty"], item["product_id"]))
        if order["bonus_used"] > 0:
            c.execute("UPDATE users SET bonus=bonus+? WHERE uid=?", (order["bonus_used"], order["uid"]))
        c.execute("UPDATE orders SET status='Бекор қилинди',stock_restored=1 WHERE id=?", (oid,))
    return True, "Буюртма бекор қилинди. Омбор ва ишлатилган бонус тикланди."

@bot.callback_query_handler(func=lambda q: q.data.startswith("cancel:"))
def customer_cancel(q):
    oid = int(q.data.split(":")[1])
    ok, msg = cancel_order(oid, uid=q.from_user.id)
    bot.answer_callback_query(q.id, msg[:180])
    bot.send_message(q.message.chat.id, msg)

@bot.callback_query_handler(func=lambda q: q.data.startswith("admin_cancel:"))
def admin_cancel(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id, "Рухсат йўқ.")
        return
    oid = int(q.data.split(":")[1])
    ok, msg = cancel_order(oid, by_admin=True)
    bot.answer_callback_query(q.id, msg[:180])
    bot.send_message(q.message.chat.id, msg)


@bot.message_handler(content_types=["photo"])
def payment_receipt_photo(m):
    uid=m.from_user.id
    st=steps.get(uid,{})
    if st.get("action")!="receipt_wait":
        return
    oid=st["order_id"]
    file_id=m.photo[-1].file_id
    with db() as c:
        row=c.execute("SELECT * FROM orders WHERE id=? AND uid=?",(oid,uid)).fetchone()
        if not row or row["payment_status"]!="Тўлов кутилмоқда":
            bot.send_message(m.chat.id,"Ушбу буюртма учун чек кутилмаяпти.")
            steps.pop(uid,None); return
        c.execute("UPDATE orders SET receipt_id=? WHERE id=?",(file_id,oid))
    k=types.InlineKeyboardMarkup()
    k.row(types.InlineKeyboardButton("✅ Тўловни тасдиқлаш",callback_data=f"payok:{oid}"),
          types.InlineKeyboardButton("❌ Рад этиш",callback_data=f"payno:{oid}"))
    notify_admins("", photo_id=file_id, caption=f"🧾 Чек. Буюртма №{oid}\nТўлов: {row['payment']}\nСумма: {row['total']:.2f} сомонӣ\nМижоз ID: {uid}", reply_markup=k)
    bot.send_message(m.chat.id,tr(uid,"pending"))
    steps.pop(uid,None)

@bot.callback_query_handler(func=lambda q: q.data.startswith("payok:"))
def payment_approve(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id,"Рухсат йўқ."); return
    oid=int(q.data.split(":")[1])
    with db() as c:
        row=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        if not row or row["payment_status"]!="Тўлов кутилмоқда" or not row["receipt_id"]:
            bot.answer_callback_query(q.id,"Чек топилмади ёки тўлов аввал кўрилган."); return
        c.execute("UPDATE orders SET payment_status='Тасдиқланган',status='Янги' WHERE id=?",(oid,))
    bot.answer_callback_query(q.id,"Тўлов тасдиқланди.")
    bot.send_message(row["uid"],f"✅ №{oid} буюртмангиз тўлови тасдиқланди. Энди курьерга берилади.")
    bot.send_message(q.message.chat.id,f"№{oid} тўлови тасдиқланди. Энди буюртмалардан курьерларга юбориш мумкин.")

@bot.callback_query_handler(func=lambda q: q.data.startswith("payno:"))
def payment_reject(q):
    if not is_admin(q.from_user.id):
        bot.answer_callback_query(q.id,"Рухсат йўқ."); return
    oid=int(q.data.split(":")[1])
    with db() as c:
        row=c.execute("SELECT * FROM orders WHERE id=?",(oid,)).fetchone()
        if not row or row["payment_status"]!="Тўлов кутилмоқда":
            bot.answer_callback_query(q.id,"Буюртма ҳолати ўзгарган."); return
        c.execute("UPDATE orders SET payment_status='Рад этилди' WHERE id=?",(oid,))
    bot.answer_callback_query(q.id,"Чек рад этилди.")
    bot.send_message(row["uid"],f"❌ №{oid} буюртма чеки тасдиқланмади. Админ билан боғланинг.")

# -------------------- MESSAGE INPUT WORKFLOWS --------------------

@bot.message_handler(commands=["cancel"])
def cancel_step(m):
    steps.pop(m.from_user.id, None)
    bot.send_message(m.chat.id, "Жорий амал бекор қилинди.", reply_markup=main_menu(m.from_user.id))

@bot.message_handler(content_types=["text"])
def text_steps(m):
    uid, txt = m.from_user.id, m.text.strip()
    s = steps.get(uid)
    if not s:
        bot.send_message(m.chat.id, "Менюдан бўлимни танланг.", reply_markup=main_menu(uid))
        return
    action = s["action"]

    if action == "edit_price":
        try:
            new_price = float(txt.replace(",", "."))
            if new_price <= 0:
                raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Нарх 0 дан катта мусбат рақам бўлиши керак. Масалан: 55 ёки 55.50")
            return
        with db() as c:
            cur = c.execute("UPDATE products SET price=? WHERE id=? AND active=1", (new_price, s["pid"]))
            if cur.rowcount == 0:
                bot.send_message(m.chat.id, "Товар топилмади ёки ўчирилган.", reply_markup=admin_menu())
                steps.pop(uid, None)
                return
            product = c.execute("SELECT name,pack FROM products WHERE id=?", (s["pid"],)).fetchone()
        steps.pop(uid, None)
        bot.send_message(m.chat.id,
            f"✅ Нарх ўзгартирилди: {product['name']} — {product['pack']}\n"
            f"Янги нарх: <b>{new_price:.2f} сомонӣ</b>\n"
            "Янги буюртмаларда янги нарх қўлланади.", reply_markup=admin_menu())
    elif action == "new_name":
        s["name"], s["action"] = txt, "new_pack"
        bot.send_message(m.chat.id, "Қадоқ номини ёзинг. Масалан: 2 кг қути")
    elif action == "new_pack":
        s["pack"], s["action"] = txt, "new_price"
        bot.send_message(m.chat.id, "Нархини сомонида ёзинг:")
    elif action == "new_price":
        try:
            value = float(txt.replace(",", "."))
            if value <= 0: raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Нарх мусбат рақам бўлиши керак.")
            return
        s["price"], s["action"] = value, "new_stock"
        bot.send_message(m.chat.id, "Омбордаги бошланғич миқдорини ёзинг (0 ҳам мумкин):")
    elif action == "new_stock":
        try:
            stock = float(txt.replace(",", "."))
            if stock < 0: raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Миқдор 0 ёки ундан катта рақам бўлиши керак.")
            return
        with db() as c:
            c.execute("INSERT INTO products(name,pack,price,stock) VALUES(?,?,?,?)",
                      (s["name"], s["pack"], s["price"], stock))
        steps.pop(uid, None)
        bot.send_message(m.chat.id, "✅ Янги товар қўшилди.", reply_markup=admin_menu())
    elif action == "stock_add":
        try:
            amount = float(txt.replace(",", "."))
            if amount <= 0: raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Миқдор 0 дан катта рақам бўлиши керак.")
            return
        with db() as c:
            c.execute("UPDATE products SET stock=stock+? WHERE id=?", (amount, s["pid"]))
        steps.pop(uid, None)
        bot.send_message(m.chat.id, f"✅ Омборга {amount:g} қути кирим қилинди.", reply_markup=admin_menu())
    elif action == "admin_add":
        if uid != ADMIN_ID:
            steps.pop(uid, None)
            bot.send_message(m.chat.id, "⛔ Фақат асосий админ янги админ қўша олади.")
            return
        try:
            aid = int(txt)
            if aid <= 0 or aid == ADMIN_ID:
                raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Telegram ID мусбат рақам бўлиши ва асосий админ ID сидан фарқ қилиши керак.")
            return
        with db() as c:
            c.execute("INSERT OR IGNORE INTO admins(uid,name) VALUES(?,?)", (aid, "Админ"))
        steps.pop(uid, None)
        bot.send_message(m.chat.id, f"✅ Янги админ қўшилди. ID: {aid}", reply_markup=admin_menu())
        try:
            bot.send_message(aid, "✅ Сиз ZANBURUG SHOP ботига админ сифатида қўшилдингиз. /start босинг.")
        except Exception:
            bot.send_message(m.chat.id, "Эслатма: янги админ аввал ботда /start босиши керак.")
    elif action == "courier_add":
        try:
            cid = int(txt)
            if cid <= 0: raise ValueError
        except ValueError:
            bot.send_message(m.chat.id, "Telegram ID фақат мусбат рақам бўлиши керак.")
            return
        with db() as c:
            c.execute("INSERT OR REPLACE INTO couriers(uid,name) VALUES(?,?)", (cid, "Курьер"))
        steps.pop(uid, None)
        bot.send_message(m.chat.id, f"✅ Курьер ҳуқуқи берилди. ID: {cid}", reply_markup=admin_menu())
        try:
            bot.send_message(cid, "🚚 Сиз ZANBURUG SHOP курьери сифатида қўшилдингиз. /start босинг.")
        except Exception:
            bot.send_message(m.chat.id, "Эслатма: курьер ботда аввал /start босиши керак.")
    elif action == "checkout_name":
        s["customer"], s["action"] = txt, "checkout_phone"
        bot.send_message(m.chat.id, "Телефон рақамингизни ёзинг:")
    elif action == "checkout_phone":
        s["phone"], s["action"] = txt, "checkout_address"
        bot.send_message(m.chat.id, "Етказиб бериш манзилини ёзинг:")
    elif action == "checkout_address":
        s["address"], s["action"] = txt, "checkout_bonus"
        k = types.InlineKeyboardMarkup()
        balance = user_bonus(uid)
        k.row(types.InlineKeyboardButton(f"Бонус ишлатиш ({balance:.2f})", callback_data="use_bonus"),
              types.InlineKeyboardButton("Бонус ишлатмаслик", callback_data="no_bonus"))
        bot.send_message(m.chat.id, f"Сизда {balance:.2f} сомонӣ бонус бор. Ишлатасизми?", reply_markup=k)
    elif action == "checkout_payment":
        paymap={tr(uid,"cash"):"Нақд пул",tr(uid,"city"):"Душанбе Сити",tr(uid,"alif"):"Алиф Банк"}
        if txt not in paymap:
            bot.send_message(m.chat.id, "Тугмалардан бирини танланг.")
            return
        finish_order(m, uid, s, paymap[txt])
    else:
        bot.send_message(m.chat.id, "Бу қадам тушунарсиз. /cancel юбориб қайта бошланг.")

@bot.callback_query_handler(func=lambda q: q.data in ("use_bonus", "no_bonus"))
def bonus_choice(q):
    uid = q.from_user.id
    s = steps.get(uid)
    if not s or s.get("action") != "checkout_bonus":
        bot.answer_callback_query(q.id, "Буюртма жараёни топилмади.")
        return
    cart_total = sum((get_product(pid)["price"] * qty) for pid, qty in carts.get(uid, {}).items() if get_product(pid))
    balance = user_bonus(uid)
    used = min(balance, cart_total) if q.data == "use_bonus" else 0.0
    s["bonus_used"] = round(used, 2)
    s["action"] = "checkout_payment"
    bot.answer_callback_query(q.id)
    k = types.ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    k.row(tr(uid,"cash"), tr(uid,"city"))
    k.row(tr(uid,"alif"))
    bot.send_message(q.message.chat.id,
        f"Ишлатиладиган бонус: {used:.2f} сомонӣ.\nТўлов усулини танланг:", reply_markup=k)

def finish_order(message, uid, state, payment):
    cart = carts.get(uid, {})
    lines, total = [], 0.0
    with db() as c:
        # Re-check stock and bonus balance inside the transaction.
        for pid, qty in cart.items():
            p = c.execute("SELECT name,pack,price,stock FROM products WHERE id=? AND active=1", (pid,)).fetchone()
            if not p or p["stock"] < qty:
                bot.send_message(message.chat.id, "Товар қолдиғи етарли эмас. Саватни қайта текширинг.", reply_markup=main_menu(uid))
                steps.pop(uid, None)
                return
            total += p["price"] * qty
            lines.append((pid, qty, p["name"], p["pack"], p["price"]))
        if not lines:
            bot.send_message(message.chat.id, "Сават бўш.", reply_markup=main_menu(uid))
            steps.pop(uid, None)
            return
        bonus_used = min(float(state.get("bonus_used", 0)), total)
        current_bonus = c.execute("SELECT bonus FROM users WHERE uid=?", (uid,)).fetchone()["bonus"]
        if bonus_used > current_bonus:
            bonus_used = current_bonus
        payable = round(total - bonus_used, 2)
        display = "\n".join(f"• {name} ({pack}) × {qty} = {price*qty:.2f}" for pid,qty,name,pack,price in lines)
        pay_status = "Тўлов кутилмоқда" if payment in ("Душанбе Сити", "Алиф Банк") and payable > 0 else "Тасдиқланган"
        order_status = "Тўлов кутилмоқда" if pay_status == "Тўлов кутилмоқда" else "Янги"
        cur = c.execute(
            "INSERT INTO orders(uid,customer,phone,address,payment,total,bonus_used,items,status,payment_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (uid, state["customer"], state["phone"], state["address"], payment, payable, bonus_used, display, order_status, pay_status)
        )
        oid = cur.lastrowid
        for pid, qty, name, pack, price in lines:
            c.execute("UPDATE products SET stock=stock-? WHERE id=?", (qty, pid))
            c.execute("INSERT INTO order_items(order_id,product_id,qty) VALUES(?,?,?)", (oid, pid, qty))
        c.execute("UPDATE users SET bonus=bonus-? WHERE uid=?", (bonus_used, uid))
    carts[uid] = {}
    steps.pop(uid, None)
    if pay_status == "Тўлов кутилмоқда":
        steps[uid]={"action":"receipt_wait","order_id":oid}
        bot.send_message(message.chat.id,
            f"🧾 Буюртма №{oid}. Тўлов: {payable:.2f} сомонӣ\n{tr(uid,'receipt')}\n\n" +
            "Тўловдан кейин чек расмини шу ерга юборинг.",reply_markup=main_menu(uid))
    else:
        bot.send_message(message.chat.id,
            f"✅ Буюртма №{oid} қабул қилинди.\nТоварлар жами: {total:.2f}\n"
            f"Бонус ишлатилди: {bonus_used:.2f}\nТўланади: {payable:.2f} сомонӣ\n"
            "Буюртма етказилиб, сиз қабул қилганингизни тасдиқлагандан кейингина 3% бонус берилади.",
            reply_markup=main_menu(uid))
    try:
        notify_admins(
            f"🆕 <b>Янги буюртма №{oid}</b>\nТўлов ҳолати: {pay_status}\nМижоз: {state['customer']} (ID {uid})\n"
            f"Телефон: {state['phone']}\nМанзил: {state['address']}\nТўлов: {payment}\n"
            f"{display}\nТоварлар жами: {total:.2f}\nБонус: -{bonus_used:.2f}\nТўланади: {payable:.2f}")
    except Exception:
        pass

# Create the order_items table after all tables are initialized.
def ensure_order_items():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS order_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL, qty REAL NOT NULL)""")

# -------------------- COURIER PANEL --------------------

@bot.message_handler(func=lambda m: m.text == "🚚 Курьер буюртмалари")
def courier_orders(m):
    uid = m.from_user.id
    if not is_courier(uid):
        bot.reply_to(m, "Сизга курьер ҳуқуқи берилмаган.")
        return
    with db() as c:
        rows = c.execute(
            "SELECT * FROM orders WHERE courier=? AND status='Курьер олди' ORDER BY id",
            (uid,)
        ).fetchall()
    if not rows:
        bot.send_message(m.chat.id, "Сизга бириктирилган фаол буюртма йўқ.")
        return
    for r in rows:
        k = types.InlineKeyboardMarkup()
        k.add(types.InlineKeyboardButton("✅ Етказиб берилди", callback_data=f"delivered:{r['id']}"))
        bot.send_message(m.chat.id,
            f"📦 №{r['id']}\nМижоз: {r['customer']}\nТелефон: {r['phone']}\n"
            f"Манзил: {r['address']}\n{r['items']}\nТўлов: {r['total']:.2f} сомонӣ",
            reply_markup=k)

# -------------------- RUN --------------------

if __name__ == "__main__":
    init_db()
    ensure_order_items()
    print("ZANBURUG SHOP бот ишга тушди...")
    bot.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=30)
