import logging
import json
import os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)
from dotenv import load_dotenv
import pickle
import sqlite3

# Logging konfiguratsiyasi
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Environment variables
load_dotenv()
TOKEN = os.getenv('8103236910:AAGS4YR_YGEfK3__VDCzYFPPYN1taN5a3rs')

# Ma'lumotlarni saqlash uchun SQLite bazasi
class Database:
    def __init__(self):
        self.conn = sqlite3.connect('bot_data.db', check_same_thread=False)
        self.create_tables()
    
    def create_tables(self):
        cursor = self.conn.cursor()
        # Guruhlar jadvali
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS groups (
                group_id INTEGER PRIMARY KEY,
                group_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Ogohlantirishlar jadvali
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER,
                user_id INTEGER,
                warnings_count INTEGER DEFAULT 0,
                last_warning TIMESTAMP,
                FOREIGN KEY (group_id) REFERENCES groups (group_id)
            )
        ''')
        # Bloklangan foydalanuvchilar
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS banned_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_id INTEGER,
                user_id INTEGER,
                banned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                reason TEXT,
                FOREIGN KEY (group_id) REFERENCES groups (group_id)
            )
        ''')
        self.conn.commit()
    
    def add_group(self, group_id, group_name):
        cursor = self.conn.cursor()
        cursor.execute('INSERT OR IGNORE INTO groups (group_id, group_name) VALUES (?, ?)', 
                      (group_id, group_name))
        self.conn.commit()
    
    def get_user_warnings(self, group_id, user_id):
        cursor = self.conn.cursor()
        cursor.execute(
            'SELECT warnings_count FROM warnings WHERE group_id = ? AND user_id = ?',
            (group_id, user_id)
        )
        result = cursor.fetchone()
        return result[0] if result else 0
    
    def add_warning(self, group_id, user_id):
        cursor = self.conn.cursor()
        # Foydalanuvchini qidirish
        cursor.execute(
            'SELECT id, warnings_count FROM warnings WHERE group_id = ? AND user_id = ?',
            (group_id, user_id)
        )
        result = cursor.fetchone()
        
        if result:
            new_count = result[1] + 1
            cursor.execute(
                'UPDATE warnings SET warnings_count = ?, last_warning = CURRENT_TIMESTAMP WHERE id = ?',
                (new_count, result[0])
            )
        else:
            cursor.execute(
                'INSERT INTO warnings (group_id, user_id, warnings_count, last_warning) VALUES (?, ?, 1, CURRENT_TIMESTAMP)',
                (group_id, user_id)
            )
        self.conn.commit()
        return self.get_user_warnings(group_id, user_id)
    
    def reset_warnings(self, group_id, user_id):
        cursor = self.conn.cursor()
        cursor.execute(
            'DELETE FROM warnings WHERE group_id = ? AND user_id = ?',
            (group_id, user_id)
        )
        self.conn.commit()
    
    def add_banned_user(self, group_id, user_id, reason):
        cursor = self.conn.cursor()
        cursor.execute(
            'INSERT INTO banned_users (group_id, user_id, reason) VALUES (?, ?, ?)',
            (group_id, user_id, reason)
        )
        self.conn.commit()
    
    def get_group_stats(self, group_id):
        cursor = self.conn.cursor()
        cursor.execute('SELECT COUNT(*) FROM warnings WHERE group_id = ?', (group_id,))
        total_warned = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM banned_users WHERE group_id = ?', (group_id,))
        total_banned = cursor.fetchone()[0]
        
        return total_warned, total_banned

db = Database()

# Start komandasi
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("➕ Guruhga qo'shish", url=f"https://t.me/reklama_tarqatma1_bot?startgroup=true")],
        [InlineKeyboardButton("📋 Qo'llanma", callback_data='help')],
        [InlineKeyboardButton("📊 Statistika", callback_data='stats')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "👋 Salom! Men reklama tarqatuvchilarni nazorat qiluvchi botman.\n\n"
        "✅ **Ko'p guruhlarda ishlay olaman!**\n"
        "❌ **Har qanday reklama tarqatish taqiqlanadi!**\n"
        "⚠️ **3 ogohlantirishdan so'ng ban!**\n\n"
        "Botni istagan guruhga qo'shing va admin qiling.",
        reply_markup=reply_markup
    )

# Qo'llanma
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
📚 **QO'LLANMA**

✅ **Botni qo'shish:**
1. Botni har qanday guruhga qo'shing
2. Botni ADMIN qiling
3. Bot quyidagi vakolatlarga ega bo'lishi kerak:
   - ✏️ Xabarlarni o'chirish
   - 🚫 Foydalanuvchilarni bloklash
   - 👁️ Barcha xabarlarni ko'rish

⚠️ **Ogohlantirish tizimi:**
1. Reklama topilsa → ogohlantirish 1/3
2. Yana reklama → ogohlantirish 2/3
3. Yana reklama → BAN (3/3)

🛠 **Admin komandalari:**
/reset [user_id] - Ogohlantirishlarni tozalash
/stats - Guruh statistikasi
/settings - Sozlamalar

🔧 **Bot har qanday ko'p guruhda ishlaydi!**
"""
    await update.message.reply_text(help_text)

# Guruhga qo'shilganda
async def group_joined(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.message.chat
    chat_id = chat.id
    chat_title = chat.title or f"Guruh {chat_id}"
    
    # Guruhni bazaga qo'shish
    db.add_group(chat_id, chat_title)
    
    welcome_text = f"""
✅ **{chat_title}** guruhiga qo'shildim!

🎯 **Men bu guruhda:**
• Reklama tarqatuvchilarni aniqlayman
• 3 ogohlantirishdan keyin ban qilaman
• Guruhni spamdan himoya qilaman

🔧 **Meni admin qiling va quyidagi huquqlarni bering:**
1. ✏️ Xabarlarni o'chirish
2. 🚫 Foydalanuvchilarni bloklash
3. 👁️ Barcha xabarlarni ko'rish

📊 **Statistika uchun:** /stats
🛠 **Sozlamalar:** /settings

🤖 Bot ko'p guruhlarda bir vaqtda ishlay oladi!
    """
    
    await update.message.reply_text(welcome_text)

# Reklama aniqlash va ogohlantirish
async def detect_advertisement(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Faqat guruh xabarlarini tekshirish
    if update.message.chat.type not in ['group', 'supergroup']:
        return
    
    user_id = update.message.from_user.id
    chat_id = update.message.chat.id
    chat_title = update.message.chat.title or f"Guruh {chat_id}"
    
    # Adminlarni tekshirish (adminlarga ogohlantirish bermaslik)
    try:
        chat_member = await context.bot.get_chat_member(chat_id, user_id)
        if chat_member.status in ['administrator', 'creator']:
            return
    except:
        pass
    
    # Reklama belgilari (to'liq ro'yxat)
    ad_keywords = [
        # Savdo va sotish
        'sotaman', 'sotiladi', 'narxi', 'narx', 'arzon', 'chegirma',
        'aksiya', 'skidka', 'sotib olish', 'sotib ol', 'sotib',
        # Mahsulotlar
        'telefon', 'smartfon', 'noutbuk', 'kompyuter', 'planshet',
        'televizor', 'tv', 'kamera', 'fotoapparat', 'kitob',
        # Xizmatlar
        'do\'kon', 'magazin', 'market', 'bozor', 'savdo',
        'xizmat', 'yetkazib', 'delivery', 'yetkazish',
        # Kontaktlar
        'aloqa', 'bog\'lanish', 'telefon raqam', 'raqam',
        'manzil', 'adres', 'lokatsiya', 'location',
        # Linklar va kanallar
        'kanal', 'guruh', 'gruppa', 'channel', 'group',
        't.me/', '@', 'https://', 'http://', 'www.',
        'link', 'havola', 'url', 'site', 'sayt',
        # Taklif va reklama
        'taklif', 'taklif etaman', 'reklama', 'reklam',
        'elon', 'e\'lon', 'announcement',
        # Xarajatlar
        'pul', 'to\'lov', 'narxlar', 'price', 'summa',
        'so\'m', 'dollar', 'valyuta', 'currency',
        # Boshqa
        'topishim kerak', 'kerak', 'izlayman', 'qidiryapman',
        'buyurtma', 'zakaz', 'order', 'mahsulot', 'tovar'
    ]
    
    message_text = update.message.text or ""
    message_text_lower = message.text.lower()
    
    # Reklama aniqlash
    is_advertisement = False
    
    # Keyword tekshirish
    for keyword in ad_keywords:
        if keyword in message_text_lower:
            is_advertisement = True
            break
    
    # Link tekshirish
    if 'http' in message_text_lower or 't.me' in message_text_lower or 'www.' in message_text_lower:
        is_advertisement = True
    
    # Telefon raqam tekshirish (9 ta raqam ketma-ket)
    import re
    phone_pattern = r'\b\d{9,}\b'
    if re.search(phone_pattern, message_text):
        is_advertisement = True
    
    if is_advertisement:
        # Ogohlantirish qo'shish
        warnings_count = db.add_warning(chat_id, user_id)
        
        # Xabarni o'chirish
        try:
            await update.message.delete()
        except Exception as e:
            logger.error(f"Xabarni o'chirishda xatolik: {e}")
        
        # Username olish
        username = update.message.from_user.username
        user_mention = f"@{username}" if username else update.message.from_user.first_name
        
        # Ogohlantirishlar asosida harakat
        if warnings_count == 1:
            warning_msg = f"""
⚠️ **{user_mention} ogohlantirish 1/3**
📌 **Guruh:** {chat_title}
ℹ️ Reklama tarqatish taqiqlanadi!
🎯 Qolgan imkoniyat: 2
            """
            await context.bot.send_message(chat_id, warning_msg)
            
        elif warnings_count == 2:
            warning_msg = f"""
⚠️ **{user_mention} ogohlantirish 2/3**
📌 **Guruh:** {chat_title}
🚫 Reklama tarqatish taqiqlanadi!
🎯 Qolgan imkoniyat: 1
            """
            await context.bot.send_message(chat_id, warning_msg)
            
        elif warnings_count >= 3:
            # Ban qilish
            try:
                # Guruhdan chiqarish
                await context.bot.ban_chat_member(
                    chat_id, 
                    user_id,
                    until_date=datetime.now().timestamp() + 86400  # 24 soat
                )
                
                # Bazaga qo'shish
                db.add_banned_user(chat_id, user_id, "3 ogohlantirish")
                
                ban_msg = f"""
🚫 **{user_mention} 24 soatlik ban!**
📌 **Guruh:** {chat_title}
📊 **Sabab:** 3 marta reklama tarqatish
⚖️ **Ogohlantirishlar:** 3/3
                """
                await context.bot.send_message(chat_id, ban_msg)
                
                # Ogohlantirishlarni tozalash
                db.reset_warnings(chat_id, user_id)
                
            except Exception as e:
                logger.error(f"Ban qilishda xatolik: {e}")
                error_msg = f"❌ {user_mention} ni ban qilishda xatolik. Admin huquqlarimni tekshiring!"
                await context.bot.send_message(chat_id, error_msg)

# Admin komandalari
async def reset_warnings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat.id
    user_id = update.message.from_user.id
    
    # Admin tekshirish
    try:
        chat_member = await context.bot.get_chat_member(chat_id, user_id)
        if chat_member.status not in ['administrator', 'creator']:
            await update.message.reply_text("❌ Bu buyruq faqat adminlar uchun!")
            return
    except:
        await update.message.reply_text("❌ Xatolik yuz berdi!")
        return
    
    if context.args:
        try:
            target_user_id = int(context.args[0])
            db.reset_warnings(chat_id, target_user_id)
            await update.message.reply_text("✅ Ogohlantirishlar tozalandi!")
        except ValueError:
            await update.message.reply_text("❌ Noto'g'ri format. /reset <user_id>")
    else:
        await update.message.reply_text("ℹ️ Foydalanish: /reset <user_id>")

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat.id
    
    total_warned, total_banned = db.get_group_stats(chat_id)
    group_name = update.message.chat.title or f"Guruh {chat_id}"
    
    stats_text = f"""
📊 **{group_name} Statistikasi**

⚠️ **Ogohlantirilganlar:** {total_warned}
🚫 **Bloklanganlar:** {total_banned}
🔄 **Faol foydalanuvchilar:** {total_warned - total_banned}

📈 **Bot holati:** Faol
🕐 **Vaqt:** {datetime.now().strftime('%H:%M:%S')}
    """
    
    await update.message.reply_text(stats_text)

async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat.id
    user_id = update.message.from_user.id
    
    # Admin tekshirish
    try:
        chat_member = await context.bot.get_chat_member(chat_id, user_id)
        if chat_member.status not in ['administrator', 'creator']:
            await update.message.reply_text("❌ Bu buyruq faqat adminlar uchun!")
            return
    except:
        pass
    
    settings_text = """
⚙️ **Bot Sozlamalari**

✅ **Aktiv funksiyalar:**
• Reklama aniqlash - ✅ Yoqilgan
• 3 ogohlantirish - ✅ Yoqilgan
• Avtomatik ban - ✅ Yoqilgan
• Xabarlarni o'chirish - ✅ Yoqilgan

🔧 **Sozlash uchun admin bilan bog'laning.**

📞 **Bot yaratuvchi:** @reklama_tarqatma1_bot
    """
    
    await update.message.reply_text(settings_text)

# Barcha guruhlar statistikasi (faqat bot egasi uchun)
async def all_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    # Bot egasi ID sini qo'ying (o'z ID ingizni)
    BOT_OWNER_ID = 123456789  # O'z ID ingizni qo'ying
    
    if user_id != BOT_OWNER_ID:
        await update.message.reply_text("❌ Bu buyruq faqat bot egasi uchun!")
        return
    
    cursor = db.conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM groups')
    total_groups = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM warnings')
    total_warnings = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM banned_users')
    total_banned = cursor.fetchone()[0]
    
    all_stats_text = f"""
🤖 **BOT UMUMIY STATISTIKASI**

🏢 **Guruhlar soni:** {total_groups}
⚠️ **Umumiy ogohlantirishlar:** {total_warnings}
🚫 **Umumiy banlar:** {total_banned}
📊 **Faollik:** {total_warnings // max(total_groups, 1)}/guruh

⏰ **Vaqt:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """
    
    await update.message.reply_text(all_stats_text)

# Callback query handler
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == 'help':
        await query.edit_message_text("""
📚 **QO'LLANMA**

✅ **Botni qo'shish:**
1. Botni har qanday guruhga qo'shing
2. Botni ADMIN qiling
3. Bot quyidagi vakolatlarga ega bo'lishi kerak:
   - ✏️ Xabarlarni o'chirish
   - 🚫 Foydalanuvchilarni bloklash
   - 👁️ Barcha xabarlarni ko'rish
        """)
    
    elif query.data == 'stats':
        chat_id = query.message.chat.id
        total_warned, total_banned = db.get_group_stats(chat_id)
        
        stats_text = f"""
📊 **Statistika**

⚠️ Ogohlantirilganlar: {total_warned}
🚫 Bloklanganlar: {total_banned}
        """
        await query.edit_message_text(stats_text)

# Xatolik handler
async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Xatolik yuz berdi: {context.error}")

def main():
    # Application yaratish
    application = Application.builder().token(TOKEN).build()
    
    # Handlerlar
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("reset", reset_warnings))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CommandHandler("allstats", all_stats))
    application.add_handler(CallbackQueryHandler(button_handler))
    
    # Guruhga qo'shilish
    application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, group_joined))
    
    # Reklama aniqlash (barcha guruhlar uchun)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & (filters.ChatType.GROUPS | filters.ChatType.SUPERGROUP),
        detect_advertisement
    ))
    
    # Xatoliklar
    application.add_error_handler(error_handler)
    
    # Botni ishga tushurish
    print("🤖 Bot ishga tushdi...")
    print("📞 @reklama_tarqatma1_bot")
    print("✅ Ko'p guruhlarda ishlash rejimi yoqildi!")
    application.run_polling(allowed_updates=Update.ALL_UPDATES)

if __name__ == '__main__':
    main()
