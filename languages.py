from telegram import InlineKeyboardButton, InlineKeyboardMarkup


LANGUAGES = {"uz": "🇺🇿 O‘zbekcha", "ru": "🇷🇺 Русский", "en": "🇬🇧 English"}
LANGUAGE_MENU = InlineKeyboardMarkup([[
    InlineKeyboardButton(label, callback_data=f"lang:{code}")
    for code, label in LANGUAGES.items()
]])
PLATFORMS = "\n• YouTube\n• Instagram\n• TikTok\n• Pinterest\n\n<i>@downjonrobot</i>"

EN = {
    "join_required": "Join the required channels below, then tap “I joined”.",
    "joined_button": "I joined",
    "join_success": "Membership confirmed. Send your media link to download it.",
    "join_error": "Downjon couldn’t verify channel membership right now. Please try again later.",
    "welcome": "<b>Hi! This is a bot for downloading videos/photos/audio from popular social networks.</b>\n\n"
               "<b>How to use it:</b>\n1. Open one of the social networks.\n"
               "2. Choose an interesting video/photo.\n3. Click the \"Copy link\" button.\n"
               "4. Send the link to the bot and get the downloaded file!\n\n"
               "🔗 <b>The bot can download from:</b>",
    "help": "Send a link from Instagram, TikTok, YouTube, Pinterest, or a public Telegram Story. Use /audio followed by a video link to get an MP3.",
    "one_link": "Send one supported link at a time.",
    "downloading": "Downloading…",
    "no_media": "No media was found. Check whether the post is still available and whether it requires sign-in.",
    "instagram_sign_in": "Instagram didn’t make this post available for public download right now.",
    "skipped": "Skipped {count} empty or oversized file(s). Telegram allows up to 50 MB per file.",
    "timeout": "The download timed out. Try again in a moment.",
    "failed": "Downjon couldn’t finish this request. Try again in a moment.",
    "network": "The bot server couldn’t reach YouTube or its media servers.",
    "rate_limit": "YouTube is limiting downloads from the bot server. Try again later.",
    "js_runtime": "The bot server needs an up-to-date yt-dlp and a supported JavaScript runtime for YouTube.",
    "youtube_unavailable": "YouTube reported that this video is unavailable or requires sign-in.",
    "youtube_size": "YouTube returned no downloadable video that fits Telegram’s 50 MB upload limit.",
    "ffmpeg": "Audio downloads require FFmpeg on the bot server.",
    "no_audio": "No audio track was found in this media.",
    "stories_disabled": "Telegram story downloads are disabled on this bot.",
    "story_id": "That Telegram story link has an invalid ID.",
    "story_unavailable": "That story is unavailable for public download.",
    "story_size": "That story exceeds Telegram’s 50 MB upload limit.",
    "story_empty": "That story has no downloadable photo or video.",
}

UZ = {
    "join_required": "Quyidagi majburiy kanallarga a’zo bo‘ling, so‘ng «A’zo bo‘ldim» tugmasini bosing.",
    "joined_button": "A’zo bo‘ldim",
    "join_success": "A’zolik tasdiqlandi. Yuklab olish uchun media havolasini yuboring.",
    "join_error": "Hozir kanalga a’zolikni tekshirib bo‘lmadi. Keyinroq qayta urinib ko‘ring.",
    "welcome": "<b>Salom! Bu bot mashhur ijtimoiy tarmoqlardan video, rasm va audio yuklab beradi.</b>\n\n"
               "<b>Qanday foydalaniladi?</b>\n1. Ijtimoiy tarmoqni oching.\n"
               "2. Kerakli video yoki rasmni tanlang.\n3. «Havolani nusxalash» tugmasini bosing.\n"
               "4. Havolani botga yuboring va faylni oling!\n\n🔗 <b>Yuklab olish mumkin:</b>",
    "help": "Instagram, TikTok, YouTube, Pinterest yoki ochiq Telegram hikoyasi havolasini yuboring. MP3 olish uchun /audio buyrug‘idan keyin video havolasini yozing.",
    "one_link": "Har safar bitta mos havola yuboring.",
    "downloading": "Yuklanmoqda…",
    "no_media": "Media topilmadi. Post hali mavjudligini va tizimga kirish kerakligini tekshiring.",
    "instagram_sign_in": "Instagram hozir bu postni ochiq yuklab olishga ruxsat bermayapti.",
    "skipped": "{count} ta bo‘sh yoki katta fayl o‘tkazib yuborildi. Telegram har bir fayl uchun 50 MB gacha ruxsat beradi.",
    "timeout": "Yuklash vaqti tugadi. Birozdan so‘ng qayta urinib ko‘ring.",
    "failed": "So‘rov bajarilmadi. Birozdan so‘ng qayta urinib ko‘ring.",
    "network": "Bot serveri YouTube yoki uning media serverlariga ulana olmadi.",
    "rate_limit": "YouTube bot serveridan yuklashni cheklayapti. Keyinroq qayta urinib ko‘ring.",
    "js_runtime": "YouTube uchun bot serveriga yangilangan yt-dlp va mos JavaScript muhiti kerak.",
    "youtube_unavailable": "YouTube videosi mavjud emas yoki uni ko‘rish uchun tizimga kirish kerak.",
    "youtube_size": "YouTube Telegramning 50 MB chegarasiga mos videoni qaytarmadi.",
    "ffmpeg": "Audio yuklash uchun bot serveriga FFmpeg kerak.",
    "no_audio": "Bu mediada audio yo‘li topilmadi.",
    "stories_disabled": "Bu botda Telegram hikoyalarini yuklash o‘chirilgan.",
    "story_id": "Telegram hikoyasi havolasidagi ID noto‘g‘ri.",
    "story_unavailable": "Bu hikoyani ochiq yuklab olish imkoni yo‘q.",
    "story_size": "Hikoya Telegramning 50 MB chegarasidan katta.",
    "story_empty": "Bu hikoyada yuklab olinadigan rasm yoki video yo‘q.",
}

RU = {
    "join_required": "Подпишитесь на указанные каналы, затем нажмите «Я подписался».",
    "joined_button": "Я подписался",
    "join_success": "Подписка подтверждена. Пришлите ссылку на медиа для скачивания.",
    "join_error": "Сейчас не удалось проверить подписку на каналы. Попробуйте позже.",
    "welcome": "<b>Привет! Этот бот скачивает видео, фото и аудио из популярных соцсетей.</b>\n\n"
               "<b>Как пользоваться?</b>\n1. Откройте одну из соцсетей.\n"
               "2. Выберите нужное видео или фото.\n3. Нажмите «Скопировать ссылку».\n"
               "4. Отправьте ссылку боту и получите файл!\n\n🔗 <b>Бот скачивает из:</b>",
    "help": "Пришлите ссылку из Instagram, TikTok, YouTube, Pinterest или на публичную историю Telegram. Чтобы получить MP3, напишите /audio и добавьте ссылку на видео.",
    "one_link": "Отправляйте по одной поддерживаемой ссылке.",
    "downloading": "Скачиваю…",
    "no_media": "Медиа не найдено. Проверьте, доступна ли публикация и требуется ли вход в аккаунт.",
    "instagram_sign_in": "Instagram сейчас не позволяет скачать эту публикацию без входа.",
    "skipped": "Пропущено пустых или слишком больших файлов: {count}. Лимит Telegram — 50 МБ на файл.",
    "timeout": "Истекло время ожидания загрузки. Попробуйте немного позже.",
    "failed": "Не удалось выполнить запрос. Попробуйте немного позже.",
    "network": "Сервер бота не смог подключиться к YouTube или его медиасерверам.",
    "rate_limit": "YouTube ограничивает загрузки с сервера бота. Попробуйте позже.",
    "js_runtime": "Для YouTube на сервере бота нужны актуальный yt-dlp и поддерживаемая среда JavaScript.",
    "youtube_unavailable": "Видео недоступно или YouTube требует входа в аккаунт.",
    "youtube_size": "YouTube не вернул видео, которое укладывается в лимит Telegram в 50 МБ.",
    "ffmpeg": "Для скачивания аудио на сервере бота нужен FFmpeg.",
    "no_audio": "В этом медиафайле не найдено звуковой дорожки.",
    "stories_disabled": "В этом боте отключено скачивание историй Telegram.",
    "story_id": "В ссылке на историю Telegram указан неверный ID.",
    "story_unavailable": "Эта история недоступна для публичного скачивания.",
    "story_size": "История превышает лимит Telegram в 50 МБ.",
    "story_empty": "В этой истории нет фото или видео для скачивания.",
}
DIALOGS = {"en": EN, "uz": UZ, "ru": RU}


def dialog(update, context):
    user = update.effective_user
    if user is None:
        return EN
    saved = context.bot_data["audience"].language(user.id)
    fallback = (user.language_code or "en").lower().split("-")[0]
    return DIALOGS.get(saved or fallback, EN)


async def language_command(update, context):
    await update.effective_message.reply_text(
        "Tilni tanlang · Выберите язык · Choose a language", reply_markup=LANGUAGE_MENU
    )


async def change_language(update, context):
    query = update.callback_query
    if update.effective_chat.type != "private":
        await query.answer()
        return
    code = query.data.split(":", 1)[1]
    context.bot_data["audience"].language(update.effective_user.id, code)
    await query.answer()
    await query.edit_message_text(
        DIALOGS[code]["welcome"] + PLATFORMS, parse_mode="HTML", reply_markup=LANGUAGE_MENU
    )
