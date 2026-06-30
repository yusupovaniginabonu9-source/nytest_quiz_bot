import os
import re
import asyncio
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery, PollAnswer
from docx import Document

# 1. BOT SOZLAMALARI
BOT_TOKEN = "8840306907:AAH-4VKhwrU7PG7T8uF4H85_W_q0xDOfzsY"
PROVIDER_TOKEN = "398062629:TEST:999999999_F91D8F69C042267444B74CC0B3C747757EB0E065" # Click/Payme'dan olingan billing token
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Vaqtincha ma'lumotlarni saqlash bazasi
USERS_DB = {}
USER_DATA = {}

# 2. WORD (.DOCX) FAYLDAN KALITLARSIZ HAM TESTLARNI AJRATIB OLUVCHI AQLLI PARSER
def parse_docx(file_path, correct_sign="*"):
    doc = Document(file_path)
    questions = []
    current_q = None
    harflar = ["A", "B", "C", "D", "E", "F"]
    
    for p in doc.paragraphs:
        text = p.text.strip()
        if not text:
            continue
            
        # Agar satr raqam va nuqta/qavs bilan boshlansa -> BU SAVOL
        if re.match(r'^\d+[\.\)]', text):
            if current_q and current_q["options"]:
                questions.append(current_q)
            current_q = {"question": text, "options": [], "correct": None}
            
        # Variantlar kelsa
        elif current_q:
            clean_text = re.sub(r'^[A-F][\.\)]\s*', '', text).strip()
            is_correct = False
            if correct_sign in clean_text:
                is_correct = True
                clean_text = clean_text.replace(correct_sign, "").strip()
            
            opt_idx = len(current_q["options"])
            if opt_idx < len(harflar):
                avto_harf = harflar[opt_idx]
                formatted_option = f"{avto_harf}) {clean_text}"
                current_q["options"].append(formatted_option)
                
                if is_correct:
                    current_q["correct"] = avto_harf
                    
    if current_q and current_q["options"]:
        questions.append(current_q)
    return questions

# 3. ASOSIY MENYU (REPLY KEYBOARD)
def get_main_menu():
    kb = [
        [
            types.KeyboardButton(text="👨‍🎓 Test ishlash"),
            types.KeyboardButton(text="➕ Yangi test yaratish")
        ],
        [
            types.KeyboardButton(text="📂 Mening testlarim"),
            types.KeyboardButton(text="📊 Statistika")
        ],
        [
            types.KeyboardButton(text="💰 Obuna sotib olish"),
            types.KeyboardButton(text="⚙️ Sozlamalar")
        ],
        [
            types.KeyboardButton(text="ℹ️ Yordam")
        ]
    ]
    return types.ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

# 4. START BUYRUG'I
@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    user_id = message.from_user.id
    if user_id not in USERS_DB:
        USERS_DB[user_id] = {
            "expires_at": datetime.now() + timedelta(days=1), # 1 kun bepul sinov
            "is_premium": False
        }
    await message.answer(
        f"👋 Xush kelibsiz, {message.from_user.full_name}!\n\n"
        f"📚 **Quiz Test Bot** orqali PDF/DOCX fayllarni haqiqiy Telegram Viktorinasiga aylantiring.\n"
        f"💰 Botdan foydalanish narxi: Oyiga 15,000 so'm.", 
        reply_markup=get_main_menu()
    )

# PREMIUM OBUNANI TEKSHIRISH
def check_premium(user_id):
    if user_id in USERS_DB:
        if USERS_DB[user_id]["expires_at"] > datetime.now():
            return True
    return False

# 5. TO'LOV TIZIMI
@dp.message(F.text == "💰 Obuna sotib olish")
async def buy_subscription(message: types.Message):
    await message.answer_invoice(
        title="Botga 1 oylik obuna",
        description="Premium obuna: Oyiga 15,000 so'm.",
        payload="month_subscription",
        provider_token=PROVIDER_TOKEN,
        currency="UZS",
        prices=[LabeledPrice(label="Premium", amount=1500000)]
    )

@dp.pre_checkout_query()
async def checkout_process(pre_checkout_query: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@dp.message(F.successful_payment)
async def successful_payment(message: types.Message):
    user_id = message.from_user.id
    USERS_DB[user_id] = {"expires_at": datetime.now() + timedelta(days=30), "is_premium": True}
    await message.answer("🎉 Bot 30 kunga faollashtirildi!", reply_markup=get_main_menu())

# 6. TEST YARATISH BOSQICHLARI
@dp.message(F.text == "➕ Yangi test yaratish")
async def create_test(message: types.Message):
    if not check_premium(message.from_user.id):
        kb = [[InlineKeyboardButton(text="💳 15,000 so'm to'lash", callback_data="pay_now")]]
        await message.answer("❌ Faol obuna topilmadi.", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
        return
    await message.answer("📄 Iltimos, test savollari bo'lgan .docx faylingizni yuboring.")

@dp.callback_query(F.data == "pay_now")
async def pay_callback(callback: types.CallbackQuery):
    await buy_subscription(callback.message)

@dp.message(F.document)
async def handle_docx(message: types.Message):
    if not check_premium(message.from_user.id): return
    if not message.document.file_name.endswith('.docx'):
        await message.answer("⚠️ Faqat .docx formatidagi fayllarni yuboring!")
        return

    file = await bot.get_file(message.document.file_id)
    local_path = f"downloads/{message.from_user.id}_{message.document.file_name}"
    os.makedirs("downloads", exist_ok=True)
    await bot.download_file(file.file_path, local_path)
    
    USER_DATA[message.from_user.id] = {"file_path": local_path}
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="A*", callback_data="sign_*"), InlineKeyboardButton(text="✔", callback_data="sign_✔")],
        [InlineKeyboardButton(text="A)", callback_data="sign_)")]
    ])
    await message.answer("✅ To'g'ri javob faylda qanday belgi bilan ajratilgan?", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("sign_"))
async def select_sign(callback: types.CallbackQuery):
    USER_DATA[callback.from_user.id]["sign"] = callback.data.split("_")[1]
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="15 soniya", callback_data="time_15"), InlineKeyboardButton(text="30 soniya", callback_data="time_30")],
        [InlineKeyboardButton(text="45 soniya", callback_data="time_45"), InlineKeyboardButton(text="Cheklanmagan", callback_data="time_0")]
    ])
    await callback.message.edit_text("⏱ Har bir test uchun vaqtni tanlang:", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("time_"))
async def select_time(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    USER_DATA[user_id]["time_limit"] = int(callback.data.split("_")[1])
    
    questions = parse_docx(USER_DATA[user_id]["file_path"], USER_DATA[user_id]["sign"])
    USER_DATA[user_id]["all_questions"] = questions
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="20 tadan", callback_data="split_20"), InlineKeyboardButton(text="30 tadan", callback_data="split_30")],
        [InlineKeyboardButton(text="50 tadan", callback_data="split_50"), InlineKeyboardButton(text="Barchasi", callback_data="split_all")]
    ])
    await callback.message.edit_text(f"📦 Jami {len(questions)} ta savol topildi. Nechtadan bo'lib chiqay?", reply_markup=keyboard)

@dp.callback_query(F.data.startswith("split_"))
async def split_test(callback: types.CallbackQuery):
    split_type = callback.data.split("_")[1]
    user_id = callback.from_user.id
    questions = USER_DATA[user_id]["all_questions"]
    step = len(questions) if split_type == "all" else int(split_type)
    USER_DATA[user_id]["step"] = step
    
    buttons = []
    part = 1
    for i in range(0, len(questions), step):
        end = min(i + step, len(questions))
        buttons.append([InlineKeyboardButton(text=f"{part}-qism ({i+1}-{end})", callback_data=f"startpart_{i}")])
        part += 1
        
    await callback.message.edit_text("🗂 Qismlardan birini tanlab testni boshlang:", reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons))

# 7. HAQIQIY TELEGRAM QUIZ (VIKTORINA) YUBORISH FUNKSIYASI
async def send_question(message: types.Message, user_id: int):
    data = USER_DATA[user_id]
    idx = data["current_index"]
    quiz_list = data["current_quiz"]
    
    if idx < len(quiz_list):
        q = quiz_list[idx]
        options_text = []
        correct_option_id = 0
        
        for i, opt in enumerate(q["options"]):
            clean_opt = re.sub(r'^[A-F][\.\)]\s*', '', opt).strip()
            options_text.append(clean_opt)
            if q["correct"] and opt.startswith(q["correct"]):
                correct_option_id = i
        
        poll_title = f"[{idx+1}/{len(quiz_list)}] {q['question'].split('.', 1)[-1].strip()}"
        if len(poll_title) > 300: poll_title = poll_title[:297] + "..."
            
        await bot.send_poll(
            chat_id=user_id,
            question=poll_title,
            options=options_text,
            type="quiz",
            correct_option_id=correct_option_id,
            is_anonymous=False,
            open_period=data["time_limit"] if data["time_limit"] > 0 else None
        )
    else:
        # TEST YAKUNLANGANDA NATIJA PANELINI CHIQARISH
        correct = data["correct_count"]
        total = len(quiz_list)
        wrong = len(data["wrong_questions"])
        percent = int((correct / total) * 100) if total > 0 else 0
        
        kb = []
        if wrong > 0:
            kb.append([InlineKeyboardButton(text="❌ Xatolarni qayta ishlash", callback_data="fix_errors")])
        kb.append([InlineKeyboardButton(text="🔁 Testni boshidan ishlash", callback_data="restart_quiz")])
        
        result_text = f"🏁 **Natija**\n\n✅ To'g'ri: {correct} / {total}\n📈 Foiz: {percent} %\n❌ Xato: {wrong} ta"
        await bot.send_message(chat_id=user_id, text=result_text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("startpart_"))
async def start_quiz(callback: types.CallbackQuery):
    start_index = int(callback.data.split("_")[1])
    user_id = callback.from_user.id
    
    USER_DATA[user_id]["current_quiz"] = USER_DATA[user_id]["all_questions"][start_index : start_index + USER_DATA[user_id]["step"]]
    USER_DATA[user_id]["current_index"] = 0
    USER_DATA[user_id]["correct_count"] = 0
    USER_DATA[user_id]["wrong_questions"] = []
    
    await send_question(callback.message, user_id)

# 8. QUIZ JAVOBLARINI USHLASH (POLL ANSWER)
@dp.poll_answer()
async def handle_poll_answer(poll_answer: PollAnswer):
    user_id = poll_answer.user.id
    chosen_options = poll_answer.option_ids
    if not chosen_options or user_id not in USER_DATA: return
        
    chosen_id = chosen_options[0]
    data = USER_DATA[user_id]
    idx = data["current_index"]
    current_q = data["current_quiz"][idx]
    
    correct_id = 0
    for i, opt in enumerate(current_q["options"]):
        if current_q["correct"] and opt.startswith(current_q["correct"]):
            correct_id = i
            break
            
    if chosen_id == correct_id:
        data["correct_count"] += 1
    else:
        data["wrong_questions"].append(current_q)
        
    data["current_index"] += 1
    await asyncio.sleep(1.0) # Foydalanuvchi yashil/qizil chiroqni ko'rishi uchun 1 soniya kutamiz
    await send_question(types.Message(message_id=0, date=datetime.now(), chat=types.Chat(id=user_id, type="private")), user_id)

# 9. XATOLAR USTIDA ISHLASH VA RESTART
@dp.callback_query(F.data == "fix_errors")
async def fix_errors(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    USER_DATA[user_id]["current_quiz"] = USER_DATA[user_id]["wrong_questions"].copy()
    USER_DATA[user_id]["current_index"] = 0
    USER_DATA[user_id]["correct_count"] = 0
    USER_DATA[user_id]["wrong_questions"] = []
    await callback.answer("Faqat xatolar yuklandi!")
    await send_question(callback.message, user_id)

@dp.callback_query(F.data == "restart_quiz")
async def restart_quiz(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    USER_DATA[user_id]["current_index"] = 0
    USER_DATA[user_id]["correct_count"] = 0
    USER_DATA[user_id]["wrong_questions"] = []
    await send_question(callback.message, user_id)

# QUYI MENYULAR JAVOBI
@dp.message(F.text == "📂 Mening testlarim")
async def my_tests(message: types.Message): await message.answer("📂 Testlaringiz ro'yxati.")
@dp.message(F.text == "📊 Statistika")
async def show_stats(message: types.Message): await message.answer("📊 Statistika bo'limi.")
@dp.message(F.text == "⚙️ Sozlamalar")
async def settings(message: types.Message): await message.answer("⚙️ Sozlamalar.")
@dp.message(F.text == "ℹ️ Yordam")
async def help_info(message: types.Message): await message.answer("ℹ️ @nigin29 Yordam bo'limi.")

async def main(): await dp.start_polling(bot)
if __name__ == "__main__": asyncio.run(main())