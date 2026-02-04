import logging
from aiogram import Bot, Dispatcher, types, executor
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup

from spend_bot.config import load_bot_config
from spend_bot.location import get_location_reply
from spend_bot.sheets import save_to_sheet


config = load_bot_config()
bot = Bot(token=config.api_token)
dp = Dispatcher(bot, storage=MemoryStorage())

logging.basicConfig(level=logging.INFO)

CATEGORIES = config.categories
CURRENCIES = config.currencies
BANKS = config.banks


class RegisterSpend(StatesGroup):
    waiting_money = State()
    waiting_currency = State()
    waiting_category = State()
    waiting_comment = State()
    waiting_record = State()
    waiting_bank = State()


def build_keyboard(options):
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    for option in options:
        keyboard.add(option)
    return keyboard


def parse_amount(text):
    return float(text.replace(",", "."))


async def update_choice(
    message: types.Message,
    state: FSMContext,
    allowed,
    data_key,
    error_text,
):
    if message.text not in allowed:
        await message.answer(error_text)
        return False
    await state.update_data(**{data_key: message.text})
    return True


def format_spend_message(data):
    return (
        f"{data.get('value')} {data.get('currency').lower()} потрачено на {data.get('category').lower()}."
        f" {data.get('comment')}"
    )


@dp.message_handler(commands='start', state='*')
async def start(message: types.Message, state: FSMContext):
    await state.finish()
    await message.answer(
        "Запиши свои траты:",
        reply_markup=types.ReplyKeyboardRemove(),
    )


@dp.message_handler(commands='country', state='*')
async def country(message: types.Message, state: FSMContext):
    await state.finish()
    keyboard = types.ReplyKeyboardMarkup(row_width=1, resize_keyboard=True)
    await message.answer(
        "Поделись своей локацией:",
        reply_markup=keyboard.add(types.KeyboardButton("Share location", request_location=True)),
    )


@dp.message_handler(content_types=['location'])
async def handle_location(message: types.Message):
    await message.answer(get_location_reply(message.location), reply_markup=types.ReplyKeyboardRemove())


@dp.message_handler()
async def start_bot(message: types.Message, state: FSMContext):
    await state.finish()
    try:
        spend = parse_amount(message.text)
    except ValueError:
        await message.answer('Введи нормальное число!')
        return
    else:
        await state.update_data(value=spend)
        keyboard = build_keyboard(CURRENCIES)
        await RegisterSpend.waiting_currency.set()
        await message.answer("Выбери валюту:", reply_markup=keyboard)


@dp.message_handler(state=RegisterSpend.waiting_currency)
async def choose_currency(message: types.Message, state: FSMContext):
    is_valid = await update_choice(message, state, CURRENCIES, "currency", "Выбери валюту!")
    if not is_valid:
        return
    keyboard = build_keyboard(CATEGORIES)
    await RegisterSpend.waiting_category.set()
    await message.answer(
        "Теперь выбери категорию трат:",
        reply_markup=keyboard,
    )


@dp.message_handler(state=RegisterSpend.waiting_category)
async def choose_category(message: types.Message, state: FSMContext):
    is_valid = await update_choice(message, state, CATEGORIES, "category", "Выбери категорию!")
    if not is_valid:
        return
    keyboard = build_keyboard(BANKS)

    await RegisterSpend.waiting_bank.set()

    await message.answer(
        'Выбери банк:',
        reply_markup=keyboard,
    )


@dp.message_handler(state=RegisterSpend.waiting_bank)
async def choose_bank(message: types.Message, state: FSMContext):
    is_valid = await update_choice(message, state, BANKS, "bank", "Выбери банк!")
    if not is_valid:
        return

    await RegisterSpend.waiting_comment.set()

    await message.answer(
        "Введи комментарий:",
        reply_markup=types.ReplyKeyboardRemove(),
    )


@dp.message_handler(state=RegisterSpend.waiting_comment)
async def comment(message: types.Message, state: FSMContext):
    await state.update_data(comment=message.text)

    # Get data
    data = await state.get_data()
    # Restart bot
    await start(message, state)
    # Write data into Google Sheet and chat
    await message.bot.send_message(
        config.chat_id,
        text=format_spend_message(data),
    )
    await save_to_sheet(data)


if __name__ == '__main__':
    executor.start_polling(dp, skip_updates=True)
