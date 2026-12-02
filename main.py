import asyncio
import logging
import os
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.utils.keyboard import InlineKeyboardBuilder

TOKEN = "9263272191:AAFr4RaFu2qju1fEY_bETAtFnsHS8lsqH3k"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, 'base.db')
LOG_PATH = os.path.join(DATA_DIR, 'bot.log')

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

file_handler = logging.FileHandler(LOG_PATH, encoding='utf-8')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

ANNOTATIONS = {
    1: "В рассказе поднимается тема травли и одиночества подростка, сознательно отверженного коллективом. Движимый стадным инстинктом и непониманием, сознательно исключает из своей жизни того, кто от них отличается. История Светы Сергеевой — это рассказ о том, как равнодушие и жестокость взрослых и сверстников оставляют глубокие раны на душе, а также о том, как талант и сила воли помогают выстоять перед лицом несправедливости.",
    2: "В центре повествования — сложные отношения в семье, в которой постоянные ссоры родителей и безразличие взрослых создают для детей невыносимую атмосферу. Рассказчица, вспоминая своё детство, показывает, как токсичная семейная среда — крики родителей, ложь, лицемерие и отсутствие защиты — калечит характеры девочек и отравляет их жизнь.",
    3: "В рассказе поднимается тема взаимоотношения родителей и детей. Очень трудный ребёнок — и терпение и любовь родителей. Эта история о том, какие последствия оставляют детские попытки привлечь внимание и как отсутствие взаимопонимания и эмоциональная холодность родителей сказываются на формировании личности ребёнка.",
    4: "Аннотация готовится, скоро появится"
}

user_messages = {}


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, greeted INTEGER DEFAULT 0)")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS deliveries (user_id INTEGER, story_id INTEGER, sent_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (user_id, story_id))")
        conn.commit()
    logger.info("База данных инициализирована")


def is_greeted(user_id: int) -> bool:
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.execute("SELECT greeted FROM users WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
        if row and row[0] == 1:
            return True
        conn.execute("INSERT OR REPLACE INTO users (user_id, greeted) VALUES (?, 1)", (user_id,))
        conn.commit()
        return False


def log_delivery(user_id: int, story_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("INSERT OR IGNORE INTO deliveries (user_id, story_id) VALUES (?, ?)", (user_id, story_id))
        conn.commit()


def get_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="1. Елена Габова — «Не пускайте Рыжую на озеро»", callback_data="story:1")
    builder.button(text="2. Ирина Полянская — «Утюжок и мороженое»", callback_data="story:2")
    builder.button(text="3. Вячеслав Комков — «Я — немец»", callback_data="story:3")
    builder.button(text="4. Мария Зубарева — «Загадки зла»", callback_data="story:4")
    builder.button(text="Показать все аннотации", callback_data="all")
    builder.adjust(1)
    return builder.as_markup()


def get_back_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Список", callback_data="menu")
    return builder.as_markup()


async def safe_send(func, *args, **kwargs):
    try:
        return await func(*args, **kwargs)
    except Exception as e:
        logger.error(f"Ошибка при отправке сообщения: {e}")
        await asyncio.sleep(1)
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            logger.error(f"Повторная ошибка при отправке сообщения: {e}")
            return None


async def clean_chat(bot: Bot, chat_id: int, user_id: int, msg_id: int = None):
    if msg_id:
        try:
            await bot.delete_message(chat_id, msg_id)
            logger.info(f"Удалено сообщение пользователя {msg_id}")
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение пользователя {msg_id}: {e}")

    old_bot_msg = user_messages.pop(user_id, None)
    if old_bot_msg:
        try:
            await bot.delete_message(chat_id, old_bot_msg)
            logger.info(f"Удалено предыдущее сообщение бота {old_bot_msg}")
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение бота {old_bot_msg}: {e}")


async def send_single_message(bot: Bot, chat_id: int, user_id: int, text: str, reply_markup=None):
    msg = await safe_send(bot.send_message, chat_id, text, reply_markup=reply_markup, parse_mode=None)
    if msg:
        user_messages[user_id] = msg.message_id
        logger.info(f"Отправлено новое сообщение бота {msg.message_id}")


bot = Bot(token=TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    logger.info(f"Команда /start от {message.from_user.id}")
    await clean_chat(bot, message.chat.id, message.from_user.id, message.message_id)

    user_id = message.from_user.id
    name = message.from_user.first_name or ""
    if not is_greeted(user_id):
        greeting = f"Привет, {name}!\n\n" if name else "Привет!\n\n"
        greeting += "Этот бот поможет вам выбрать рассказ о том, как равнодушие и жестокость взрослых и сверстников ломают ребёнка, и как выстоять.\nВыберите один или несколько рассказов из списка ниже, и я пришлю краткую аннотацию к ним."
        await send_single_message(bot, message.chat.id, user_id, greeting, get_menu_keyboard())
    else:
        await send_single_message(bot, message.chat.id, user_id, "Выберите рассказ:", get_menu_keyboard())


@dp.message(Command("menu"))
async def cmd_menu(message: types.Message):
    logger.info(f"Команда /menu от {message.from_user.id}")
    await clean_chat(bot, message.chat.id, message.from_user.id, message.message_id)
    await send_single_message(bot, message.chat.id, message.from_user.id, "Выберите рассказ:", get_menu_keyboard())


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    logger.info(f"Команда /help от {message.from_user.id}")
    await clean_chat(bot, message.chat.id, message.from_user.id, message.message_id)
    text = "Этот бот присылает аннотации к рассказам. Выберите один или несколько пунктов из списка ниже, чтобы получить краткое описание."
    await send_single_message(bot, message.chat.id, message.from_user.id, text, get_menu_keyboard())


@dp.callback_query(F.data == "menu")
async def cb_menu(call: types.CallbackQuery):
    logger.info(f"Нажата кнопка 'Список' пользователем {call.from_user.id}")
    await clean_chat(bot, call.message.chat.id, call.from_user.id)
    await send_single_message(bot, call.message.chat.id, call.from_user.id, "Выберите рассказ:", get_menu_keyboard())
    await call.answer()


@dp.callback_query(F.data.startswith("story:"))
async def cb_story(call: types.CallbackQuery):
    story_id = int(call.data.split(":")[1])
    user_id = call.from_user.id

    log_delivery(user_id, story_id)

    await clean_chat(bot, call.message.chat.id, user_id)
    await send_single_message(bot, call.message.chat.id, user_id, ANNOTATIONS[story_id], get_back_keyboard())
    logger.info(f"Пользователю {user_id} отправлен рассказ {story_id}")
    await call.answer()


@dp.callback_query(F.data == "all")
async def cb_all(call: types.CallbackQuery):
    user_id = call.from_user.id
    logger.info(f"Запрос всех аннотаций от {user_id}")

    await clean_chat(bot, call.message.chat.id, user_id)

    text = ""
    for i in range(1, 5):
        text += ANNOTATIONS[i] + "\n\n"
        log_delivery(user_id, i)

    if text:
        await send_single_message(bot, call.message.chat.id, user_id, text.strip(), get_back_keyboard())
    await call.answer()


@dp.message()
async def fallback(message: types.Message):
    logger.info(f"Неизвестный текст от {message.from_user.id}")
    await clean_chat(bot, message.chat.id, message.from_user.id, message.message_id)
    await send_single_message(bot, message.chat.id, message.from_user.id, "Пожалуйста, нажмите кнопку с рассказом.",
                              get_menu_keyboard())


async def main():
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Бот запущен")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
