import os
import cv2
import qrcode
from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.filters import Command
import asyncio
import json


TOKEN = "8499904012:AAFBj0PE3gM-0U0-cCcQA7IPmTCKXk2CGmY"

# Aiogram 3.x to'g'ri yozilishi
bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# ---------- TEMP PAPKA ----------
TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)

# ---------- STATISTIKA ----------
STATS_FILE = "stats.json"


def load_stats():
    if not os.path.exists(STATS_FILE):
        return {"users": [], "qr_created": 0, "qr_scanned": 0}
    with open(STATS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_stats(data):
    with open(STATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def add_user(user_id):
    data = load_stats()
    if user_id not in data["users"]:
        data["users"].append(user_id)
        save_stats(data)


def inc_created():
    data = load_stats()
    data["qr_created"] += 1
    save_stats(data)


def inc_scanned():
    data = load_stats()
    data["qr_scanned"] += 1
    save_stats(data)


# ---------- MENYU ----------
def menu_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📝 Matn → QR kod", callback_data="make_qr"),
            InlineKeyboardButton(text="📷 QR kod → Matn", callback_data="read_qr")
        ],
        [
            InlineKeyboardButton(text="ℹ️ Ma'lumot", callback_data="info"),
            InlineKeyboardButton(text="📊 Statistika", callback_data="stats")
        ]
    ])


# ---------- STATE BOSHQARUVI ----------
user_states = {}


# ---------- START ----------
@dp.message(Command("start"))
async def start(msg: Message):
    add_user(msg.from_user.id)
    user_states[msg.from_user.id] = None
    await msg.answer(
        "<b>🤖 QR Code Bot ga xush kelibsiz!</b>\n\n"
        "Funktsiyani tanlang:",
        reply_markup=menu_keyboard()
    )


# =============== CALLBACK HANDLERS ==================
@dp.callback_query(F.data == "make_qr")
async def cb_make_qr(call: CallbackQuery):
    user_states[call.from_user.id] = "waiting_text"
    await call.message.answer(
        "📝 <b>QR kod yaratish uchun matn yuboring:</b>\n\n"
        "Misol: https://t.me/sizning_kanal"
    )
    await call.answer()


@dp.callback_query(F.data == "read_qr")
async def cb_read_qr(call: CallbackQuery):
    user_states[call.from_user.id] = "waiting_photo"
    await call.message.answer(
        "📷 <b>QR kod rasmini yuboring:</b>\n\n"
        "Rasm sifatli bo'lishi kerak."
    )
    await call.answer()


@dp.callback_query(F.data == "info")
async def cb_info(call: CallbackQuery):
    await call.message.answer(
        "<b>ℹ️ QR Bot haqida:</b>\n\n"
        "🔹 Matndan QR kod yaratadi\n"
        "🔹 QR kod rasmini matnga o'giradi\n"
        "🔹 Statistika yuritadi\n"
        "🔹 Tez va oson ishlatish\n\n"
        "Bot ishlab chiqaruvchi: <b>JamoStar Dev</b>",
        reply_markup=menu_keyboard()
    )
    await call.answer()


@dp.callback_query(F.data == "stats")
async def cb_stats(call: CallbackQuery):
    stats = load_stats()
    await call.message.answer(
        "<b>📊 Statistika:</b>\n\n"
        f"👤 Foydalanuvchilar: <b>{len(stats['users'])}</b>\n"
        f"📝 Yaratilgan QR: <b>{stats['qr_created']}</b>\n"
        f"📷 O'qilgan QR: <b>{stats['qr_scanned']}</b>",
        reply_markup=menu_keyboard()
    )
    await call.answer()


# =============== MATN → QR ===============
@dp.message(F.text & ~F.via_bot)
async def create_qr(msg: Message):
    # Agar user state waiting_text bo'lmasa, hech narsa qilmaymiz
    if msg.from_user.id not in user_states or user_states[msg.from_user.id] != "waiting_text":
        return
    
    text = msg.text.strip()
    
    if not text:
        await msg.answer("❌ Matn bo'sh bo'lmasligi kerak!")
        return
    
    file_path = f"{TEMP_DIR}/qr_{msg.from_user.id}.png"
    
    try:
        # QR kod yaratish
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(text)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        img.save(file_path)
        
        inc_created()
        
        # FSInputFile ishlatish kerak
        photo = FSInputFile(file_path)
        
        await msg.answer_photo(
            photo=photo,
            caption=f"✅ <b>QR kod yaratildi!</b>\n\n📄 Matn:\n<code>{text}</code>",
            reply_markup=menu_keyboard()
        )
        
        # State ni tozalaymiz
        user_states[msg.from_user.id] = None
        
    except Exception as e:
        await msg.answer(f"❌ Xatolik yuz berdi: {str(e)}")
    
    finally:
        # Rasmni o'chiramiz
        if os.path.exists(file_path):
            os.remove(file_path)


# =============== QR → MATN ===============
@dp.message(F.photo)
async def read_qr(msg: Message):
    # Agar user state waiting_photo bo'lmasa, hech narsa qilmaymiz
    if msg.from_user.id not in user_states or user_states[msg.from_user.id] != "waiting_photo":
        return
    
    try:
        # Rasmni yuklab olish
        file = await bot.get_file(msg.photo[-1].file_id)
        file_path = f"{TEMP_DIR}/qr_scan_{msg.from_user.id}.jpg"
        await bot.download_file(file.file_path, file_path)
        
        # QR-ni o'qish
        img = cv2.imread(file_path)
        detector = cv2.QRCodeDetector()
        data, bbox, _ = detector.detectAndDecode(img)
        
        # Agar topilmasa
        if not data:
            await msg.answer(
                "❌ <b>QR kod topilmadi!</b>\n\n"
                "Iltimos, aniqroq rasm yuboring.",
                reply_markup=menu_keyboard()
            )
        else:
            inc_scanned()
            await msg.answer(
                f"🔍 <b>QR kod o'qildi!</b>\n\n📄 Matn:\n<code>{data}</code>",
                reply_markup=menu_keyboard()
            )
        
        # State ni tozalaymiz
        user_states[msg.from_user.id] = None
        
    except Exception as e:
        await msg.answer(f"❌ Xatolik yuz berdi: {str(e)}")
    
    finally:
        # Rasmni o'chiramiz
        if os.path.exists(file_path):
            os.remove(file_path)


# =============== ISHGA TUSHIRISH ===============
async def main():
    print("🚀 Bot ishga tushdi!")
    print(f"Bot username: {(await bot.get_me()).username}")
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
