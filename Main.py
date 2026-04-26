from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from datetime import datetime
import os
from openai import OpenAI
import base64
from dotenv import load_dotenv
load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
router_client = OpenAI(api_key=os.getenv("OPENROUTER_KEY"), base_url="https://openrouter.ai/api/v1")
MODELS = [
    "google/gemma-4-26b-a4b-it:free",
    "google/gemma-4-31b-it:free",
    "deepseek/deepseek-v3-base:free",
    "mistralai/mistral-small-3.1-24b-instruct:free",
]
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        ["Посчитай КБЖУ по описанию", "Посчитай КБЖУ по фото"],
        ["Покажи все команды"]
    ]
    markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    name = update.effective_user.first_name
    await update.message.reply_text(
        f"Привет, {name}!\nЯ чат-бот, который будет помогать тебе считать калории и бжу.",
        reply_markup=markup
    )

async def newstart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        ["Посчитай КБЖУ по описанию", "Посчитай КБЖУ по фото"],
        ["Покажи все команды"]
    ]
    markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("Окей, чем я могу еще помочь?", reply_markup=markup)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    if text == "Отмена":
        context.user_data["mode"] = None
        await newstart(update, context)
        return
    if text == "🔄 Еще раз":
        last_food = context.user_data.get("last_food")
        if last_food:
            await update.message.reply_text("Анализирую блюдо... 🔍")
            await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
            response = None
            for model in MODELS:
                try:
                    response = router_client.chat.completions.create(
                        model=model,
                        messages=[{
                            "role": "user",
                            "content": [{"type": "text",
                                         "text": f"Посчитай КБЖУ блюда по тексту: {last_food}. Ответь на русском в формате:\nКалории:\nБелки:\nЖиры:\nУглеводы:"}]
                        }]
                    )
                    break
                except Exception as e:
                    print(f"Модель {model} не сработала: {e}")
                    continue
            if response:
                result = response.choices[0].message.content
                context.user_data["pending_result"] = result
                context.user_data["mode"] = "waiting_history"
                keyboard = [["✅ Добавить в историю", "❌ Не добавлять"]]
                markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
                await update.message.reply_text(result, reply_markup=markup)
            else:
                keyboard = [["🔄 Еще раз", "Отмена"]]
                markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
                await update.message.reply_text("Все модели перегружены 😔", reply_markup=markup)
        return
    if context.user_data.get("mode") == "waiting_history":
        text = context.user_data.pop("override_text", None) or text
        context.user_data["mode"] = None
        if text == "✅ Добавить в историю":
            if "history" not in context.user_data:
                context.user_data["history"] = []
            context.user_data["history"].append(context.user_data.get("pending_result"))
            await update.message.reply_text("Добавлено! ✅")
        await newstart(update, context)
        return
    if context.user_data.get("mode") == "waiting_food":
        await update.message.reply_text("Анализирую блюдо... 🔍")
        context.user_data["mode"] = None
        context.user_data["last_food"] = text
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
        response = None
        for model in MODELS:
            try:
                response = router_client.chat.completions.create(
                    model=model,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text",
                             "text": f"Посчитай КБЖУ блюда по тексту: {text}. Ответь на русском в формате:\nКалории:\nБелки:\nЖиры:\nУглеводы: . много не расписывай и в конце обьязательно пиши тотал КБЖУ Ответ должен быть не длиннее 200 слов"}
                        ]
                    }]
                )
                break
            except Exception as e:
                print(f"Модель {model} не сработала: {e}")
                continue
        if response:
            result = response.choices[0].message.content
            context.user_data["pending_result"] = result
            context.user_data["mode"] = "waiting_history"
            keyboard = [["✅ Добавить в историю", "❌ Не добавлять"]]
            markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            await update.message.reply_text(result, reply_markup=markup)
        else:
            context.user_data["mode"] = "waiting_history"
            keyboard = [["🔄 Еще раз", "Отмена"],
                        ["✅ Добавить в историю", "❌ Не добавлять"]]
            markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
            await update.message.reply_text(
                "Все модели сейчас перегружены 😔",
                reply_markup=markup

            )
        return
    if text == "Посчитай КБЖУ по описанию":
        context.user_data["mode"] = "waiting_food"
        keyboard = [["Отмена"]]
        markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text(
            "Опиши блюдо, например: 'тарелка гречки с курицей'",
            reply_markup = markup)
    elif text == "Посчитай КБЖУ по фото":
        keyboard = [["Отмена"]]
        markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        await update.message.reply_text(
            "Отправь фото еды!",
            reply_markup=markup)
    elif text == "Покажи все команды":
        await update.message.reply_text("Вот все команды:\n/help\n/date\n/history\n/total")
    elif text == "В главное меню":
        await newstart(update, context)
    else:
        await update.message.reply_text("Такой команды не существует")
async def help_func(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        ["В главное меню"]
    ]
    markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text("This is calorie counter bot", reply_markup=markup)
async def date_func(update: Update, context: ContextTypes.DEFAULT_TYPE):
    today = datetime.now()
    date_str = today.strftime("%d.%m.%Y\n%Hh %M min")
    await update.message.reply_text(date_str)
async def handle_photo(update, context):
    if context.user_data.get("mode") == "waiting_food":
        context.user_data["mode"] = None
    await update.message.reply_text("Анализирую блюдо... 🔍")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    photo = update.message.photo[-1]
    file = await context.bot.get_file(photo.file_id)
    await file.download_to_drive("food.jpg")
    with open("food.jpg", "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")
    os.remove("food.jpg")
    response = None
    for model in MODELS:
        try:
            response = router_client.chat.completions.create(
                model=model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_data}"}},
                        {"type": "text", "text": "Посчитай КБЖУ блюда на фото. Ответь на русском в формате:\nКалории:\nБелки:\nЖиры:\nУглеводы: много не расписывай и в конце обьязательно пиши тотал КБЖУ Ответ должен быть не длиннее 200 слов"}
                    ]
                }]
            )
            break
        except Exception as e:
            print(f"Модель {model} не сработала: {e}")
            continue
    if response:
        await update.message.reply_text(response.choices[0].message.content)
        if "history" not in context.user_data:
            context.user_data["history"] = []
        context.user_data["history"].append(result)
        await update.message.reply_text(result)
    else:
        await update.message.reply_text("Все модели сейчас перегружены, попробуй позже 😔")

async def total_func(update, context):
    history = context.user_data.get("history", [])
    if not history:
        await update.message.reply_text("Вы сегодня ничего не добавляли 🍽")
        return
    else:
        for model in MODELS:
            try:
                response = router_client.chat.completions.create(
                    model=model,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "text",
                             "text": f"Посчитай общее КБЖУпо истории {history}. Ответь на русском в формате:\nКалории:\nБелки:\nЖиры:\nУглеводы: . много не расписывай и в конце обьязательно пиши тотал КБЖУ Ответ должен быть не длиннее 200 слов"}
                        ]
                    }]
                )
                break
            except Exception as e:
                print(f"Модель {model} не сработала: {e}")
                continue
        if response:
            result = response.choices[0].message.content
            await update.message.reply_text(result)
        else:
            await update.message.reply_text("Все модели сейчас перегружены, попробуй позже 😔")
        return
async def history_func(update, context):
    history = context.user_data.get("history", [])
    if not history:
        await update.message.reply_text("История пуста 🍽")
        return
    text = "\n---\n".join(history)
    await update.message.reply_text(text)
app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("help", help_func))
app.add_handler(CommandHandler("date", date_func))
app.add_handler(CommandHandler("history", history_func))
app.add_handler(CommandHandler("total", total_func))
app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling()