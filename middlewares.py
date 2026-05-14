from collections import deque
import asyncio
import time
from typing import Any, Awaitable, Callable

from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, TelegramObject
from database import get_all_active_meetups, is_user_banned


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(self) -> None:
        super().__init__()
        self._events: dict[int, deque[float]] = {}
        self._blocked_until: dict[int, float] = {}
        self._notified_during_block: set[int] = set()
        self.max_messages = 3
        self.window_seconds = 5
        self.block_seconds = 60

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Always bypass throttling/registration-related checks for group contexts.
        if isinstance(event, Message) and event.chat.type in {"group", "supergroup"}:
            return await handler(event, data)
        if isinstance(event, CallbackQuery) and event.message and event.message.chat.type in {"group", "supergroup"}:
            return await handler(event, data)

        uid: int | None = None
        if isinstance(event, Message) and event.from_user:
            uid = event.from_user.id
        elif isinstance(event, CallbackQuery) and event.from_user:
            uid = event.from_user.id
        if uid is not None and await is_user_banned(uid):
            return None

        if not isinstance(event, Message):
            return await handler(event, data)
        if not event.from_user or event.chat.type != "private":
            return await handler(event, data)

        state: FSMContext | None = data.get("state")
        if state is not None:
            current_state = await state.get_state()
            if current_state and (
                current_state.startswith("Register:")
                or current_state.startswith("SupportStates:")
                or current_state.startswith("WithdrawStates:")
                or current_state.startswith("EditProfile:")
                or current_state.startswith("WalletStates:")
                or current_state.startswith("UserChatStates:")
                or current_state.startswith("OrganizerReplyStates:")
                or current_state.startswith("AdminBroadcastStates:")
                or current_state.startswith("TargetedBroadcastStates:")
            ):
                return await handler(event, data)

        user_id = event.from_user.id
        now = time.monotonic()
        blocked_until = self._blocked_until.get(user_id, 0.0)
        if blocked_until > now:
            if user_id not in self._notified_during_block:
                await event.answer(
                    "⚠️ شما به دلیل فعالیت سریع (اسپم) به مدت ۶۰ ثانیه محدود شدید. لطفا کمی صبر کنید."
                )
                self._notified_during_block.add(user_id)
            return None

        if user_id in self._notified_during_block:
            self._notified_during_block.discard(user_id)

        events = self._events.setdefault(user_id, deque())
        events.append(now)
        while events and now - events[0] > self.window_seconds:
            events.popleft()

        if len(events) > self.max_messages:
            self._blocked_until[user_id] = now + self.block_seconds
            self._notified_during_block.add(user_id)
            await event.answer(
                "⚠️ شما به دلیل فعالیت سریع (اسپم) به مدت ۶۰ ثانیه محدود شدید. لطفا کمی صبر کنید."
            )
            events.clear()
            return None

        return await handler(event, data)


class GroupMessageBannerMiddleware(BaseMiddleware):
    def __init__(
        self,
        *,
        threshold: int = 200,
        excluded_chat_ids: set[int] | None = None,
        banner_formatter: Callable[[dict], str] | None = None,
    ) -> None:
        super().__init__()
        self.threshold = max(1, int(threshold))
        self.excluded_chat_ids = set(excluded_chat_ids or set())
        self.banner_formatter = banner_formatter
        self.current_meetup_index = 0
        self._lock = asyncio.Lock()

    @staticmethod
    def _ensure_bot_data(bot: Any) -> dict[str, Any]:
        store = getattr(bot, "data", None)
        if isinstance(store, dict):
            return store
        try:
            setattr(bot, "data", {})
            store = getattr(bot, "data", None)
            if isinstance(store, dict):
                return store
        except Exception:
            pass
        return {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)
        if not event.chat or event.chat.type not in {"group", "supergroup"}:
            return await handler(event, data)
        if int(event.chat.id) in self.excluded_chat_ids:
            return await handler(event, data)
        if not event.from_user or event.from_user.is_bot:
            return await handler(event, data)

        bot = data.get("bot") or getattr(event, "bot", None)
        if bot is None:
            return await handler(event, data)

        send_banner = False
        send_game_menu = False
        async with self._lock:
            store = self._ensure_bot_data(bot)
            banner_current = int(store.get("banner_message_count", 0)) + 1
            if banner_current >= self.threshold:
                store["banner_message_count"] = 0
                send_banner = True
                print(f"DEBUG: Attempting to send banner to chat {event.chat.id}")
            else:
                store["banner_message_count"] = banner_current

            game_current = int(store.get("game_message_count", 0)) + 1
            if game_current >= 243:
                store["game_message_count"] = 0
                send_game_menu = True
            else:
                store["game_message_count"] = game_current

        if send_banner:
            asyncio.create_task(self._send_round_robin_banner(bot, event.chat.id))
        if send_game_menu:
            asyncio.create_task(self._send_group_game_menu(bot, event.chat.id))

        return await handler(event, data)

    async def _send_round_robin_banner(self, bot: Any, chat_id: int) -> None:
        active_meetups = await get_all_active_meetups()
        if not active_meetups:
            return

        meetup = active_meetups[self.current_meetup_index % len(active_meetups)]
        self.current_meetup_index += 1

        if not self.banner_formatter:
            return
        try:
            base_text = self.banner_formatter(meetup)
        except Exception as e:
            print(f"DEBUG: banner formatter failed: {e}")
            return
        banner_text = base_text
        meetup_id = int(meetup.get("id") or 0)
        try:
            me = await bot.get_me()
            bot_uname = (getattr(me, "username", None) or "kouroshing_bot").lstrip("@")
        except Exception:
            bot_uname = "kouroshing_bot"
        reserve_url = f"https://ble.ir/{bot_uname}?start=meetup_{meetup_id}"
        banner_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="رزرو و مشاهده جزئیات",
                        url=reserve_url,
                    )
                ]
            ]
        )

        try:
            if meetup.get("photo_id"):
                sent = await bot.send_photo(
                    chat_id=chat_id,
                    photo=meetup["photo_id"],
                    caption=banner_text,
                    parse_mode="Markdown",
                    reply_markup=banner_kb,
                )
            else:
                sent = await bot.send_message(
                    chat_id=chat_id,
                    text=banner_text,
                    parse_mode="Markdown",
                    reply_markup=banner_kb,
                )
        except Exception as e:
            print(f"DEBUG: failed to send banner message: {e}")
            return

        try:
            await bot.pin_chat_message(
                chat_id=chat_id,
                message_id=sent.message_id,
                disable_notification=True,
            )
        except Exception:
            pass

    async def _send_group_game_menu(self, bot: Any, chat_id: int) -> None:
        try:
            me = await bot.get_me()
            start_username = (getattr(me, "username", None) or "kouroshing_bot").lstrip("@")
            bot_entry_url = f"https://t.me/{start_username}?start=start"
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(text="فال حافظ 📜", callback_data="play_fal"),
                        InlineKeyboardButton(text="ایونت‌مچ 🤝", callback_data="play_crush"),
                    ],
                    [
                        InlineKeyboardButton(text="صندلی داغ 🔥", callback_data="play_hotseat"),
                    ],
                    [
                        InlineKeyboardButton(text="سنجش تفاهم 🤝❤️", callback_data="help_matchmaker"),
                    ],
                    [
                        InlineKeyboardButton(text="کراشم کیه ؟ (واقعی) 💘", callback_data="play_my_crush"),
                    ],
                    [
                        InlineKeyboardButton(text="🏆 برترین‌های امپراتوری (XP)", callback_data="show_leaderboard"),
                    ],
                    [
                        InlineKeyboardButton(text="💎 کسب درآمد / دعوت", callback_data="games_referral_earn"),
                    ],
                    [
                        InlineKeyboardButton(text="🤫 راهنمای نجوا (پیام مخفی)", callback_data="help_whisper"),
                    ],
                    [
                        InlineKeyboardButton(text="ورود به ربات 🤖", url=bot_entry_url),
                    ],
                ]
            )
            await bot.send_message(
                chat_id=chat_id,
                text="🎮 به مینی‌گیم‌های کوروشینگ خوش اومدی!\n\nهر بازی ۱ امتیاز (XP) ازت کم می‌کنه. انتخاب کن:",
                reply_markup=keyboard,
            )
        except Exception as e:
            print(f"DEBUG: failed to send game menu message: {e}")
