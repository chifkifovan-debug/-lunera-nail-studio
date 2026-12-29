import asyncio
import logging
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID_RAW = os.getenv("ADMIN_ID")
WEBAPP_URL = os.getenv("WEBAPP_URL")

if not BOT_TOKEN:
    raise RuntimeError("Добавьте BOT_TOKEN в переменные окружения.")
if not ADMIN_ID_RAW:
    raise RuntimeError("Добавьте ADMIN_ID в переменные окружения.")
if not WEBAPP_URL or not WEBAPP_URL.startswith("https://"):
    raise RuntimeError("Добавьте публичный HTTPS-адрес сайта в WEBAPP_URL.")

ADMIN_ID = int(ADMIN_ID_RAW)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lunera")

bot = Bot(BOT_TOKEN)
dp = Dispatcher()


class BookingRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    contact: str = Field(min_length=3, max_length=120)
    service: str = Field(min_length=2, max_length=120)
    date: str = Field(default="Не указано", max_length=100)
    drink: str = Field(default="Не указано", max_length=50)
    sugar: str = Field(default="Не указано", max_length=50)
    atmosphere: str = Field(default="Не указано", max_length=150)
    extras: list[str] = Field(default_factory=list, max_length=10)
    comment: str = Field(default="Нет", max_length=1000)
    init_data: str = ""


@dp.message(CommandStart())
async def start(message: Message):
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[
            KeyboardButton(
                text="Открыть сайт и записаться",
                web_app=WebAppInfo(url=WEBAPP_URL)
            )
        ]],
        resize_keyboard=True,
        is_persistent=True
    )
    await message.answer(
        "Добро пожаловать в LUNÉRA NAIL STUDIO 🤍\n\n"
        "Нажмите кнопку ниже, чтобы открыть нашу страницу и заполнить запись. "
        "Всё оформление и вопросы будут на русском языке.",
        reply_markup=keyboard
    )


@dp.post("/api/booking")
async def create_booking(data: BookingRequest):
    extras = ", ".join(data.extras) if data.extras else "Без дополнительных пожеланий"
    text = (
        "НОВАЯ ЗАЯВКА — LUNÉRA NAIL STUDIO\n\n"
        f"Имя: {data.name}\n"
        f"Контакт: {data.contact}\n"
        f"Услуга: {data.service}\n"
        f"Дата / время: {data.date}\n"
        f"Напиток: {data.drink}\n"
        f"Сахар: {data.sugar}\n"
        f"Атмосфера: {data.atmosphere}\n"
        f"Дополнения: {extras}\n"
        f"Комментарий: {data.comment}"
    )
    try:
        await bot.send_message(ADMIN_ID, text)
    except Exception:
        logger.exception("Не удалось отправить заявку администратору")
        raise HTTPException(status_code=502, detail="Не удалось доставить заявку мастеру")
    return {"ok": True}


app = FastAPI(title="LUNÉRA NAIL STUDIO")
app.mount("/static", StaticFiles(directory="."), name="static")


@app.get("/")
async def home():
    return FileResponse("index.html")


@asynccontextmanager
async def lifespan(app: FastAPI):
    polling_task = asyncio.create_task(dp.start_polling(bot))
    try:
        yield
    finally:
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass
        await bot.session.close()


app.router.lifespan_context = lifespan
