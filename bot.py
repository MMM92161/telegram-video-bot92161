from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
import yt_dlp
import re
import datetime

TOKEN = "8292969014:AAFy--_yW0fo32-wyE19jbKFV2vmacnNOc8"  # توکن ربات تلگرام
CHANNEL_ID = -1002520892214  # آیدی عددی کانال (حواست باشه منفی باشه برای سوپرگروه/کانال)

user_limits = {}  # {user_id: {"count": int, "date": date}}

QUALITY_OPTIONS = {
    "144": "144",
    "240": "240",
    "360": "360",
    "480": "480",
    "720": "720",
    "1080": "1080"
}

def reset_limits():
    today = datetime.date.today()
    for user_id in list(user_limits.keys()):
        if user_limits[user_id]["date"] != today:
            user_limits[user_id] = {"count": 0, "date": today}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("سلام! لینک یوتیوب یا اینستاگرام بفرست تا کیفیت مورد نظر رو انتخاب کنی و لینک دانلود رو دریافت کنی.")

async def check_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    chat_member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
    if chat_member.status in ['member', 'administrator', 'creator']:
        return True
    else:
        await update.message.reply_text(f"برای ادامه لطفا در کانال عضو شوید.")
        return False

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reset_limits()

    user_id = update.message.from_user.id

    if user_id in user_limits and user_limits[user_id]["count"] >= 3:
        if not await check_member(update, context):
            return

    text = update.message.text

    # تشخیص لینک یوتیوب یا اینستا
    youtube_match = re.search(r"(https?://)?(www\.)?(youtube\.com|youtu\.be)/\S+", text)
    insta_match = re.search(r"(https?://)?(www\.)?instagram\.com/\S+", text)

    if youtube_match or insta_match:
        context.user_data["video_url"] = youtube_match.group(0) if youtube_match else insta_match.group(0)
        keyboard = [[InlineKeyboardButton(q, callback_data=q)] for q in QUALITY_OPTIONS.keys()]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text("کیفیت مورد نظر را انتخاب کنید:", reply_markup=reply_markup)
    else:
        await update.message.reply_text("لینک معتبر یوتیوب یا اینستاگرام ارسال کنید.")

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reset_limits()

    query = update.callback_query
    await query.answer()
    quality = query.data
    user_id = query.from_user.id

    video_url = context.user_data.get("video_url")
    if not video_url:
        await query.edit_message_text(text="خطا: لینک ویدئو پیدا نشد. لطفا مجدد لینک ارسال کنید.")
        return

    if user_id not in user_limits:
        user_limits[user_id] = {"count": 0, "date": datetime.date.today()}

    if user_limits[user_id]["count"] >= 3:
        chat_member = await context.bot.get_chat_member(CHANNEL_ID, user_id)
        if chat_member.status not in ['member', 'administrator', 'creator']:
            await query.edit_message_text(text=f"برای ادامه لطفا در کانال عضو شوید.")
            return

    ydl_opts = {
        'format': f'bestvideo[height<={quality}]+bestaudio/best[height<={quality}]',
        'noplaylist': True,
        'quiet': True,
        'skip_download': True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=False)
            formats = info.get('formats', [info])
            chosen_url = None
            target_height = int(quality)
            # اول دنبال ویدئو با کیفیت دقیق
            for f in formats:
                if f.get('height') == target_height and f.get('url'):
                    chosen_url = f['url']
                    break
            # اگر پیدا نکرد، بهترین کیفیت پایین‌تر رو بده
            if not chosen_url:
                filtered = [f for f in formats if f.get('height') and f['height'] <= target_height and f.get('url')]
                if filtered:
                    chosen_url = filtered[-1]['url']
                else:
                    chosen_url = info.get('url')

            if chosen_url:
                await query.edit_message_text(text=f"لینک دانلود با کیفیت {quality}:\n{chosen_url}")
                user_limits[user_id]["count"] += 1
            else:
                await query.edit_message_text(text="متأسفانه لینک دانلود پیدا نشد.")
    except Exception as e:
        await query.edit_message_text(text=f"خطا در پردازش ویدئو: {e}")

if __name__ == '__main__':
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.add_handler(CallbackQueryHandler(button))

    print("Bot started...")
    app.run_polling()
