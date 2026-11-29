import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path
from secrets import token_hex

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest, ChatMigrated, Forbidden, RetryAfter, TelegramError
from telegram.ext import (
    ApplicationHandlerStop, CallbackQueryHandler, ChatMemberHandler, CommandHandler,
    MessageHandler, filters,
)


AUDIENCES = {"users": "private", "groups": "group", "everyone": None}
ADMIN_MENU = InlineKeyboardMarkup([
    [InlineKeyboardButton("Stats", callback_data="dj-menu:stats")],
    [
        InlineKeyboardButton("Send message", callback_data="dj-menu:message"),
        InlineKeyboardButton("Send ad", callback_data="dj-menu:ad"),
    ],
])


class Audience:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY, kind TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS languages (id INTEGER PRIMARY KEY, code TEXT NOT NULL)")

    def language(self, user_id, code=None):
        with closing(sqlite3.connect(self.path)) as db, db:
            if code is not None:
                db.execute("INSERT OR REPLACE INTO languages VALUES (?, ?)", (user_id, code))
                return code
            row = db.execute("SELECT code FROM languages WHERE id = ?", (user_id,)).fetchone()
            return row[0] if row else None

    def update(self, chat_id, kind=None):
        with closing(sqlite3.connect(self.path)) as db, db:
            if kind:
                db.execute("INSERT OR REPLACE INTO chats VALUES (?, ?)", (chat_id, kind))
            else:
                db.execute("DELETE FROM chats WHERE id = ?", (chat_id,))

    def ids(self, kind=None):
        with closing(sqlite3.connect(self.path)) as db:
            return [row[0] for row in db.execute(
                "SELECT id FROM chats WHERE ? IS NULL OR kind = ? ORDER BY id", (kind, kind)
            )]

    def counts(self):
        with closing(sqlite3.connect(self.path)) as db:
            return dict(db.execute("SELECT kind, COUNT(*) FROM chats GROUP BY kind"))


async def record_chat(update, context):
    registry = context.bot_data["audience"]
    chat = update.effective_chat
    if chat.type not in {"private", "group", "supergroup"}:
        return
    kind = "private" if chat.type == "private" else "group"
    if change := update.my_chat_member:
        member = change.new_chat_member
        active = member.status not in {"left", "kicked"} and (
            member.status != "restricted" or member.is_member
        )
        registry.update(chat.id, kind if active else None)
        return
    message = update.effective_message
    if message.migrate_to_chat_id:
        registry.update(chat.id)
        registry.update(message.migrate_to_chat_id, "group")
    elif message.left_chat_member and message.left_chat_member.id == context.bot.id:
        registry.update(chat.id)
    else:
        registry.update(chat.id, kind)


def is_admin(update, context):
    return (
        update.effective_chat and update.effective_chat.type == "private"
        and update.effective_user
        and update.effective_user.id in context.bot_data["admins"]
    )


def panel_buttons(draft_id):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Users", callback_data=f"dj:{draft_id}:users"),
            InlineKeyboardButton("Groups", callback_data=f"dj:{draft_id}:groups"),
        ],
        [InlineKeyboardButton("All (users and groups)", callback_data=f"dj:{draft_id}:everyone")],
        [InlineKeyboardButton("Cancel", callback_data=f"dj:{draft_id}:cancel")],
    ])


async def open_panel(update, context):
    if not is_admin(update, context):
        return
    context.user_data.pop("broadcast", None)
    await update.effective_message.reply_text("Downjon admin panel", reply_markup=ADMIN_MENU)


async def admin_menu_action(update, context):
    query = update.callback_query
    if not is_admin(update, context):
        await query.answer()
        return
    action = query.data.split(":", 1)[1]
    await query.answer()
    if action == "stats":
        counts = context.bot_data["audience"].counts()
        try:
            await query.edit_message_text(
                f"Downjon stats\nUsers: {counts.get('private', 0)}\nGroups: {counts.get('group', 0)}",
                reply_markup=ADMIN_MENU,
            )
        except BadRequest as error:
            if "message is not modified" not in str(error).lower():
                raise
        return
    draft_id = token_hex(8)
    context.user_data["broadcast"] = {"id": draft_id, "kind": action}
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("Cancel", callback_data=f"dj:{draft_id}:cancel"),
    ]])
    await query.edit_message_text(
        f"Send your {action} as text, a photo, or a video with an optional caption.",
        reply_markup=keyboard,
    )


async def capture_post(update, context):
    if not is_admin(update, context):
        return
    draft = context.user_data.get("broadcast")
    if not draft:
        return
    message = update.effective_message
    if message.media_group_id or not (message.text or message.photo or message.video):
        await message.reply_text("Send one text message, photo or video at a time.")
        raise ApplicationHandlerStop
    draft["id"] = token_hex(8)
    draft["message_id"] = message.message_id
    await message.reply_text(
        f"Who should receive this {draft['kind']}?", reply_markup=panel_buttons(draft["id"])
    )
    raise ApplicationHandlerStop


async def broadcast_action(update, context):
    query = update.callback_query
    if not is_admin(update, context):
        await query.answer()
        return
    _, draft_id, action = query.data.split(":")
    draft = context.user_data.get("broadcast")
    if not draft or draft["id"] != draft_id:
        await query.answer("This draft is no longer active.")
        return
    if action == "cancel":
        context.user_data.pop("broadcast")
        await query.answer()
        await query.edit_message_text("Broadcast cancelled.", reply_markup=ADMIN_MENU)
    elif action in AUDIENCES and "message_id" in draft:
        draft["target"] = action
        draft["id"] = token_hex(8)
        draft["recipients"] = context.bot_data["audience"].ids(AUDIENCES[action])
        count = len(draft["recipients"])
        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("Send now", callback_data=f"dj:{draft['id']}:send"),
            InlineKeyboardButton("Cancel", callback_data=f"dj:{draft['id']}:cancel"),
        ]])
        await query.answer()
        await query.edit_message_text(
            f"Send this {draft['kind']} to {count} chat(s)?", reply_markup=keyboard
        )
    elif action == "send" and "target" in draft:
        context.user_data.pop("broadcast")
        await query.answer()
        await query.edit_message_text("Broadcast queued.", reply_markup=ADMIN_MENU)
        context.application.create_task(
            deliver(context.bot, context.bot_data, update.effective_chat.id, draft)
        )
    else:
        await query.answer()


async def deliver(bot, settings, sender, draft):
    registry = settings["audience"]
    async with settings["broadcast_lock"]:
        kind = AUDIENCES[draft["target"]]
        sent = failed = 0
        delivered = set()
        active_chats = set(registry.ids(kind))
        for chat_id in draft["recipients"]:
            if chat_id not in active_chats or chat_id in delivered:
                continue
            for _ in range(3):
                try:
                    await bot.copy_message(chat_id, sender, draft["message_id"])
                except RetryAfter as error:
                    delay = error.retry_after
                    await asyncio.sleep(delay.total_seconds() if hasattr(delay, "total_seconds") else delay)
                except ChatMigrated as error:
                    registry.update(chat_id)
                    chat_id = error.new_chat_id
                    registry.update(chat_id, "group")
                    if chat_id in delivered:
                        break
                except Forbidden:
                    if chat_id > 0:
                        registry.update(chat_id)
                    failed += 1
                    break
                except TelegramError:
                    failed += 1
                    break
                else:
                    delivered.add(chat_id)
                    sent += 1
                    await asyncio.sleep(0.05)
                    break
            else:
                failed += 1
        await bot.send_message(sender, f"Broadcast complete. Sent to {sent} chat(s). Failed for {failed}.")


def register_admin(application, admins):
    application.bot_data.update(
        admins=admins,
        audience=Audience(Path(__file__).with_name("downjon.sqlite3")),
        broadcast_lock=asyncio.Lock(),
    )
    application.add_handler(ChatMemberHandler(record_chat, ChatMemberHandler.MY_CHAT_MEMBER), group=-2)
    application.add_handler(MessageHandler(filters.ALL, record_chat), group=-2)
    private = filters.ChatType.PRIVATE
    application.add_handler(CommandHandler("admkai123", open_panel, filters=private), group=-1)
    application.add_handler(CallbackQueryHandler(
        admin_menu_action, pattern=r"^dj-menu:(?:stats|message|ad)$"
    ), group=-1)
    application.add_handler(CallbackQueryHandler(
        broadcast_action, pattern=r"^dj:[0-9a-f]{16}:(?:users|groups|everyone|send|cancel)$"
    ), group=-1)
    application.add_handler(MessageHandler(private & ~filters.COMMAND, capture_post), group=-1)
