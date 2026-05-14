import asyncio
from collections import deque
from datetime import date, datetime, timedelta
import json
import io
import os
import random
import re
import sqlite3
import time
import urllib.request
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ChatType, ContentType
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import BaseFilter, Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    ChatPermissions,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    MessageOriginUser,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    User,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web
from dotenv import load_dotenv
import jdatetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

from database import (
    DB_PATH,
    king_level_from_xp,
    king_level_label_persian,
    king_rank_name_fa,
    king_title_display,
    get_active_meetup_provinces,
    get_active_meetups_by_province,
    book_meetup_ticket,
    create_meetup_engine,
    add_user,
    create_new_campaign,
    increment_campaign_click,
    get_all_campaigns,
    add_warn,
    remove_warn,
    reset_warns,
    add_meetup,
    approve_organizer,
    deactivate_organizer_subscription,
    create_withdrawal_request,
    count_user_meetup_registrations,
    get_all_registered_user_ids,
    get_all_users,
    get_last_ticket_time,
    get_organizer_dashboard_metrics,
    get_organizer_confirmed_meetups_for_pinning,
    feature_meetup_for_organizer,
    settle_due_meetups,
    get_organizer_upgrade_progress,
    get_pending_withdrawals_total,
    get_referrer_dashboard_stats,
    get_top_inviter_of_month,
    get_user_referral_stats,
    get_upcoming_meetups,
    get_user,
    get_user_xp,
    add_user_xp,
    get_user_meetups_upcoming_and_past,
    get_wallet_balance,
    create_payment_transaction,
    attach_authority_to_payment,
    get_payment_transaction_by_authority,
    mark_payment_transaction_success,
    mark_payment_transaction_failed,
    get_due_meetups_for_survey,
    get_filtered_users,
    get_organizer_average_rating,
    get_user_registration_status,
    increment_user_security_warns,
    get_paid_registration_user_ids,
    get_meetup_by_id,
    get_meetup_paid_registrations_count,
    init_db,
    mark_meetup_survey_sent,
    mark_withdrawal_request_paid,
    mark_withdrawal_request_paid_by_id,
    mark_withdrawal_request_rejected,
    mark_withdrawal_request_rejected_by_id,
    get_withdrawal_request_by_id,
    join_waitlist,
    get_waitlist_user_ids,
    cancel_registration_with_refund,
    create_whisper,
    get_whisper,
    mark_whisper_as_read,
    set_user_banned,
    set_last_ticket_time,
    upsert_review_rating,
    update_review_comment,
    update_organizer_application,
    update_meetup_status,
    update_user_profile_fields,
    update_user_registration,
    update_wallet_balance,
    user_has_paid_registration,
    user_has_meetup_registration,
)
from middlewares import GroupMessageBannerMiddleware, ThrottlingMiddleware


HOTSEAT_QUESTIONS = [
    "اولین باری که اومدی میتینگ حضوری یا آنلاین چه حسی داشتی؟ استرس داشتی؟ 😂",
    "خجالت‌آورترین سوتی که تو یکی از میتینگ‌ها دادی چی بود؟ 🤦‍♂️",
    "اگه قرار باشه یه نفر رو از گروه برای رفتن به یه کافه تاریک انتخاب کنی، اون کیه؟ 👀",
    "تو میتینگ‌ها بیشتر شنونده‌ای یا گوینده؟ چرا؟ 🎧",
    "با کدوم یکی از بچه‌های گروه تو میتینگ اول خیلی فرق داشتی نسبت به الان؟ 🤝",
    "اگه تو میتینگ حواست پرت بشه و سوتی بدی، چطوری جمعش می‌کنی؟ 🛠️",
    "تاحالا شده تو میتینگ از یکی خوشت بیاد ولی روت نشه بگی؟ 💘",
    "بدترین بهونه‌ای که آوردی تا از یه میتینگ زودتر جیم بشی چی بوده؟ 🏃‍♂️",
    "به نظرت کی تو میتینگ‌ها همیشه دیر میاد یا دیر جوین میشه؟ ⏰",
    "اگه قرار باشه مدیر دورهمی بعدی تو باشی، چه قانونی می‌ذاری؟ 📜",
    "دوست داری تو میتینگ حضوری بعدی، چه برنامه‌ای داشته باشیم؟ 🎉",
    "اگه قرار باشه فقط با ۳ نفر از گروه بری یه سفر چند روزه، کیارو می‌بری؟ 🚗",
    "عجیب‌ترین چیزی که تو یکی از میتینگ‌ها دیدی یا شنیدی چی بوده؟ 👽",
    "اگه تو یه میتینگ گیر کنی و نتونی حرف بزنی، با ایما و اشاره به کی پیامتو می‌رسونی؟ 🤫",
    "دوست داری دورهمی‌ها بیشتر شلوغ باشن یا خلوت و VIP؟ 🥂",
    "تاحالا شده تو میتینگ حرفی بزنی که بعدش به شدت پشیمون بشی؟ 🤐",
    "کی تو گروه صدای ویس یا حرف زدنش تو میتینگ بهت آرامش میده؟ 🎙️",
    "اگه یه بودجه نامحدود برای دورهمی داشتیم، کجا برگزارش می‌کردی؟ 🏰",
    "کی تو گروه بیشترین پتانسیل رو داره که تو میتینگ یه دعوای الکی راه بندازه؟ 🥊",
    "بهترین و موندگارترین خاطره‌ای که از دورهمی‌ها داری چیه؟ ✨",
    "اگه مجبور باشی راز یکی از بچه‌های گروه رو همین الان فاش کنی، اون چیه و مال کیه؟ 😈",
    "تاحالا شده تو میتینگ یکی رو رو مخ بدونی ولی الکی بهش بخندی و تاییدش کنی؟ 😬",
    "کی تو گروه از همه بیشتر سعی می‌کنه تو میتینگ‌ها جلب توجه کنه؟ 🌟",
    "اگه تو یه دورهمی حضوری یه نفر بهت پیشنهاد دوستی بده، واکنشت همون لحظه چیه؟ 💍",
    "دوست داری تو میتینگ بعدی کدوم عضو خاموشِ گروه بیشتر حرف بزنه؟ 🗣️",
    "تاحالا شده صرفاً به خاطر یه نفر خاص بیای تو دورهمی؟ 😍",
    "کی تو گروه به نظرت خیلی مرموزه و تو میتینگ‌ها خودِ واقعیش نیست؟ 🎭",
    "اگه قرار باشه تو میتینگ حضوری جرئت و حقیقت بازی کنیم، به کی سخت‌ترین جرئت رو میدی؟ 🎯",
    "کی تو گروه از همه بیشتر قابلیت اینو داره که وسط یه میتینگ مهم خوابش ببره؟ 😴",
    "جذاب‌ترین آدم تو دورهمی‌ها از نظر تو کیه؟ (بدون تعارف بگو) 🔥",
    "دوست داری موضوع یا تم (Theme) اصلی میتینگ بعدی چی باشه؟ 🎭",
    "اگه بتونی یه قانونِ سفت‌وسخت برای ورود آدمای جدید به دورهمی‌ها بذاری، اون چیه؟ ⛔",
    "کی تو گروه به نظرت بهترین سنگ‌صبور و شنونده تو دورهمی‌هاست؟ 🫂",
    "تا حالا شده وسط یه میتینگ آنلاین نتت قطع بشه و یه حرف مهمت نصفه بمونه؟ چی بود؟ 🌐",
    "اگه قرار باشه یکی از بچه‌های گروه رو به عنوان پارتنرِ همیشگیِ میتینگ‌رفتنت انتخاب کنی کیه؟ 👯",
    "چه اخلاق یا رفتاری تو دورهمی‌ها بیشتر از همه عصبانیت می‌کنه؟ 😡",
    "دوست داری میتینگ‌های حضوری شب باشن یا روز؟ چرا؟ 🌙",
    "کی تو گروه همیشه تو میتینگ‌ها بهترین ایده‌ها رو برای خوش‌گذرونی میده؟ 💡",
    "تاحالا شده بعد از یه دورهمی، تا صبح بیدار بمونی و به حرفایی که زده شد فکر کنی؟ 💭",
    "اگه بتونی یه سلبریتی رو دعوت کنی تو دورهمی بچه‌ها، کیو میاری؟ 🤩",
    "تاحالا تو دورهمی حضوری با کسی بحثت شده؟ سر چی؟ ⚔️",
    "کی تو گروه از همه خوش‌تیپ‌تر یا خوش‌صدا تر تو دورهمی‌ها ظاهر میشه؟ 👔",
    "اگه تو یه میتینگ یکی بهت تیکه بندازه، همونجا جلو بقیه جوابشو میدی یا تو پی‌وی؟ 💬",
    "عجیب‌ترین لوکیشنی که تاحالا توش بودی و به یه میتینگ آنلاین جوین دادی کجا بوده؟ 🌍",
    "اگه یه روزی دورهمی‌های ما برای همیشه تعطیل بشه، دلت برای کی بیشتر تنگ میشه؟ 💔",
    "کی تو گروه همیشه سعی می‌کنه جوِ سنگین میتینگ رو عوض کنه و همه رو بخندونه؟ 🤡",
    "اگه قرار باشه تو میتینگ بعدی یه اعتراف بزرگ جلوی همه بکنی، اون چیه؟ 🎤",
    "تا حالا شده تو یه دورهمی حضوری پول کم بیاری یا کارتت نکشه؟ چطور جمعش کردی؟ 💳",
    "اگه تو گروه یکی بخواد عمداً تو یه میتینگ خرابکاری کنه، فکر می‌کنی اون کیه؟ 💣",
    "دوست داری تو دورهمی‌ها، چه سرگرمی یا بازی جدیدی اضافه بشه که تا حالا نداشتیم؟ 🎲",
]

contract_text = (
    "⚖️ **قرارداد حقوقی و تعهدنامه قطعی برگزارکنندگان کوروشینگ**\n\n"
    "کاربر گرامی، جایگاه «برگزارکننده» دارای مسئولیت‌های سنگین حقوقی و اخلاقی است. پیش از ارسال مدارک هویتی، مفاد این قرارداد را با دقت مطالعه کنید:\n\n"
    "۱. **ممنوعیت ارتباط خصوصی (PV):** هرگونه مراجعه به چت شخصی اعضا تحت هر عنوانی اکیداً ممنوع است. تمام هماهنگی‌ها و ارتباطات باید منحصراً از طریق گروه اصلی یا بخش «ارتباط با برگزارکننده» انجام شود.\n"
    "۲. **سلب مسئولیت از پلتفرم:** صفر تا صد مسئولیت مدنی، کیفری و اخلاقیِ هرگونه اتفاق، حادثه یا تنش در زمان برگزاری دورهمی‌ها، مستقیماً بر عهده شخص برگزارکننده است و مدیریت کوروشینگ هیچ‌گونه مسئولیتی در این قبال ندارد.\n"
    "۳. **قوانین مالی و تسویه‌حساب:** مبالغ پرداختی/درآمدها، دقیقاً ۷ روز پس از انجام تراکنش و تایید حسن انجام رویداد، به حساب بانکی برگزارکننده واریز خواهد شد.\n"
    "۴. **حریم خصوصی اعضا:** عکس‌برداری، فیلم‌برداری یا انتشار اطلاعات هویتی شرکت‌کنندگان بدون رضایت قطعی آن‌ها تخلف محسوب شده و پیگرد قانونی دارد.\n"
    "۵. **حفظ شأن برند:** هرگونه سوءاستفاده از نام پلتفرم یا رفتار خارج از عرف، منجر به لغو دائمی دسترسی و بلوکه شدن مبالغ خواهد شد.\n\n"
    "📹 **دستورالعمل احراز هویت و امضای ویدیویی:**\n"
    "دوربین را روی حالت سلفی قرار داده، کارت ملی خود را کنار صورتتان نگه دارید و دقیقاً این متن را با صدای واضح بخوانید:\n\n"
    "🗣️ *«من [نام و نام خانوادگی] با کدملی [کد ملی]، تمام بندهای قرارداد کوروشینگ را پذیرفته، مسئولیت صفر تا صد دورهمی‌ها را شخصاً به عهده می‌گیرم و تایید می‌کنم هیچ ارتباط خصوصی با اعضا نخواهم داشت.»*\n\n"
    "👇 **لطفاً ویدیوی خود را با شرایط فوق در همین چت ارسال کنید.**\n"
    "(ارسال ویدیو به منزله امضای حقوقی و پذیرش قطعی مفاد فوق است)"
)


def normalize_url(url: str) -> str:
    if url.startswith(("http://", "https://")):
        return url
    return f"https://{url}"


PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
ENGLISH_DIGITS = "0123456789"
PERSIAN_TO_EN = str.maketrans(PERSIAN_DIGITS, ENGLISH_DIGITS)
ARABIC_TO_EN = str.maketrans(ARABIC_DIGITS, ENGLISH_DIGITS)
EN_TO_PERSIAN = str.maketrans(ENGLISH_DIGITS, PERSIAN_DIGITS)


def to_persian_digits(value: int | str) -> str:
    return str(value).translate(EN_TO_PERSIAN)


def convert_persian_numbers(text: str) -> str:
    return (text or "").translate(PERSIAN_TO_EN).translate(ARABIC_TO_EN)


def parse_jalali_datetime(datetime_str: str) -> datetime | None:
    normalized = convert_persian_numbers(datetime_str).strip()
    match = re.search(
        r"(?P<y>\d{4})/(?P<m>\d{1,2})/(?P<d>\d{1,2}).*?(?P<h>\d{1,2}):(?P<min>\d{1,2})",
        normalized,
    )
    if not match:
        return None
    try:
        jy = int(match.group("y"))
        jm = int(match.group("m"))
        jd = int(match.group("d"))
        hh = int(match.group("h"))
        mm = int(match.group("min"))
        g_date = jdatetime.date(jy, jm, jd).togregorian()
        return datetime(g_date.year, g_date.month, g_date.day, hh, mm)
    except Exception:
        return None


def parse_jalali_date_string_to_gregorian(raw: str) -> date | None:
    """Parse Shamsi date YYYY/MM/DD (Persian digits ok) to Gregorian date."""
    normalized = convert_persian_numbers((raw or "").strip())
    if not re.match(r"^\d{4}/\d{2}/\d{2}$", normalized):
        return None
    try:
        parts = normalized.split("/")
        jy, jm, jd = int(parts[0]), int(parts[1]), int(parts[2])
        g = jdatetime.date(jy, jm, jd).togregorian()
        return date(g.year, g.month, g.day)
    except Exception:
        return None


MEETUP_DATE_TOO_SOON = (
    "❌ *خطا:* تاریخ دورهمی باید حداقل ۲ روز آینده باشد. لطفاً تاریخ معتبری وارد کنید."
)
MEETUP_DATE_SUBSCRIPTION_LIMIT = (
    "❌ *محدودیت اشتراک:* تاریخ دورهمی شما خارج از بازه مجاز است. شما فقط تا ۷ روز قبل از پایان اشتراک خود مجاز به برگزاری دورهمی هستید. "
    "لطفاً تاریخ نزدیک‌تری انتخاب کنید یا اشتراک خود را تمدید نمایید."
)

EARLY_BIRD_PRICE_PROMPT = (
    "🎟 **تعیین بلیت زودهنگام (Early Bird):**\n\n"
    "بلیت زودهنگام یک ترفند فروش و تخفیف ویژه برای کسانی است که در روزهای اول ثبت‌نام می‌کنند و باعث پر شدن سریع‌تر ظرفیت می‌شود.\n\n"
    "لطفاً مبلغ بلیت زودهنگام را به تومان وارد کنید (مثلاً: 150000). اگر این ایونت بلیت زودهنگام ندارد، عدد 0 را بفرستید."
)


def _subscription_expiry_date(user_data: dict | None) -> date | None:
    exp_raw = str((user_data or {}).get("subscription_expiry") or "").strip()
    if not exp_raw:
        return None
    try:
        return datetime.strptime(exp_raw[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


class ZarinPalProvider:
    def __init__(self, merchant_id: str, callback_url: str) -> None:
        self.merchant_id = merchant_id
        self.callback_url = callback_url
        self.request_url = "https://api.zarinpal.com/pg/v4/payment/request.json"
        self.verify_url = "https://api.zarinpal.com/pg/v4/payment/verify.json"
        self.startpay_prefix = "https://payment.zarinpal.com/pg/StartPay/"

    async def request_payment(
        self,
        amount_toman: int,
        user_id: int,
        description: str,
        *,
        purpose: str,
        meta: dict | None = None,
    ) -> tuple[str, str]:
        amount_rial = int(amount_toman) * 10
        query = f"user_id={int(user_id)}&purpose={purpose}"
        callback_url = self.callback_url
        if "?" in callback_url:
            callback_url = f"{callback_url}&{query}"
        else:
            callback_url = f"{callback_url}?{query}"
        payload = {
            "merchant_id": self.merchant_id,
            "amount": amount_rial,
            "callback_url": callback_url,
            "description": description,
            "metadata": meta or {},
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(self.request_url, json=payload, timeout=20) as resp:
                data = await resp.json(content_type=None)
        body = data.get("data") or {}
        errors = data.get("errors") or {}
        authority = str(body.get("authority") or "")
        code = int(body.get("code") or 0)
        if code != 100 or not authority:
            raise RuntimeError(f"ZarinPal request failed: {errors or body or data}")
        return authority, f"{self.startpay_prefix}{authority}"

    async def verify_payment(self, authority: str, amount_toman: int) -> tuple[bool, str]:
        payload = {
            "merchant_id": self.merchant_id,
            "amount": int(amount_toman) * 10,
            "authority": authority,
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(self.verify_url, json=payload, timeout=20) as resp:
                data = await resp.json(content_type=None)
        body = data.get("data") or {}
        code = int(body.get("code") or 0)
        ref_id = str(body.get("ref_id") or "")
        if code in {100, 101} and ref_id:
            return True, ref_id
        return False, ref_id


zarinpal_provider: ZarinPalProvider | None = None


def format_time_left(target: datetime) -> str:
    delta = target - datetime.now()
    if delta.total_seconds() <= 0:
        return "کمتر از ۱ ساعت"
    total_hours = int(delta.total_seconds() // 3600)
    days = total_hours // 24
    hours = total_hours % 24
    if days > 0:
        return f"{to_persian_digits(days)} روز و {to_persian_digits(hours)} ساعت"
    return f"{to_persian_digits(hours)} ساعت"


def build_rating_stars(avg_rating: float) -> str:
    value = max(0.0, min(5.0, float(avg_rating or 0.0)))
    filled = int(round(value))
    return ("⭐" * filled) + ("☆" * (5 - filled))


def format_organizer_rating_text(avg_rating: float | None) -> str:
    if avg_rating is None:
        return "⭐️ جدید (بدون امتیاز)"
    value = max(0.0, min(5.0, float(avg_rating)))
    stars = build_rating_stars(value)
    return f"{stars} ({value:.1f} / 5)"


def is_user_fully_registered(user_data: dict | None) -> bool:
    return bool(
        user_data
        and user_data.get("full_name")
        and user_data.get("gender")
        and user_data.get("is_registered")
    )


def is_user_under_18(user_data: dict | None) -> bool:
    if not user_data:
        return False
    try:
        return int(user_data.get("age") or 0) < 18
    except (TypeError, ValueError):
        return False


def meetup_age_limit_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔞 ۱۸ تا ۲۵ سال"), KeyboardButton(text="🔞 ۲۶ تا ۳۹ سال")],
            [KeyboardButton(text="🔞 ۴۰ سال به بالا"), KeyboardButton(text="🔞 بدون محدودیت")],
            [KeyboardButton(text="🔙 انصراف و بازگشت")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def meetup_province_reply_keyboard() -> ReplyKeyboardMarkup:
    rows: list[list[KeyboardButton]] = []
    for i in range(0, len(IRAN_PROVINCES_ORDERED), 3):
        chunk = IRAN_PROVINCES_ORDERED[i:i + 3]
        rows.append([KeyboardButton(text=item) for item in chunk])
    rows.append([KeyboardButton(text="🔙 انصراف و بازگشت")])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def build_meetup_detail_caption(meetup: dict, organizer_name: str, participants_count: int = 0) -> str:
    target_dt = parse_jalali_datetime(str(meetup.get("datetime_str", "")))
    time_left_str = format_time_left(target_dt) if target_dt else "نامشخص"
    early_price = int(meetup.get("early_bird_price") or meetup.get("price") or 0)
    regular_price = int(meetup.get("regular_price") or meetup.get("price") or early_price)
    price_male = int(meetup.get("price_male") or regular_price)
    price_female = int(meetup.get("price_female") or regular_price)
    early_limit = int(meetup.get("early_bird_limit") or 0)
    capacity = int(meetup.get("capacity") or 0)
    remaining_slots = max(0, capacity - int(participants_count or 0))
    province = _strip_md_special(str(meetup.get("province") or meetup.get("area") or "نامشخص"))
    age_limit = _strip_md_special(str(meetup.get("age_limit") or "بدون محدودیت (فقط بالای ۱۸)"))
    end_time = _strip_md_special(str(meetup.get("end_time") or "نامشخص"))
    start_date = _strip_md_special(str(meetup.get("start_date") or "").strip())
    end_date = _strip_md_special(str(meetup.get("end_date") or "").strip())
    safe_title = _strip_md_special(str(meetup.get("title", "")))
    safe_category = _strip_md_special(str(meetup.get("category", "عمومی")))
    safe_organizer = _strip_md_special(organizer_name)
    safe_desc = _strip_md_special(str(meetup.get("description", "")))
    if len(safe_desc) > 350:
        safe_desc = safe_desc[:347] + "..."

    if not start_date:
        start_date = _strip_md_special(str(meetup.get("datetime_str") or "").split(" ", maxsplit=1)[0])
    if not end_date:
        end_date = start_date
    date_label = f"تاریخ: {start_date}" if start_date == end_date else f"🗓 دوره: از {start_date} تا {end_date}"
    pinned_badge = "🔝 *پین‌شده ویژه*" if bool(meetup.get("is_pinned_effective")) else ""
    if price_male == price_female:
        price_line = f"💰 قیمت بلیت: {price_male:,} تومان"
    else:
        price_line = f"💰 قیمت آقایان: {price_male:,} | 💰 قیمت بانوان: {price_female:,} تومان"

    raw_avg = meetup.get("organizer_avg_rating")
    avg_rating: float | None = None
    if raw_avg is not None:
        try:
            avg_rating = float(raw_avg)
        except (TypeError, ValueError):
            avg_rating = None
    rating_text = format_organizer_rating_text(avg_rating)
    start_time_text = _strip_md_special(
        str(meetup.get("datetime_str", "")).split(" ", maxsplit=1)[-1]
        if str(meetup.get("datetime_str", "")).strip()
        else "نامشخص"
    )

    return (
        f"*🎉 {safe_title}*\n"
        f"{pinned_badge}\n"
        f"*🎭 دسته‌بندی:* {safe_category}\n"
        f"👤 *برگزارکننده:* {safe_organizer}\n"
        f"⭐ *امتیاز و اعتبار:* {rating_text}\n"
        f"*📍 استان:* {province}\n"
        f"🔞 *رده سنی:* {age_limit}\n"
        f"*📝 توضیحات:* {safe_desc}\n\n"
        f"*👥 ظرفیت:* {participants_count:,} از {capacity:,} نفر\n"
        f"{price_line}\n"
        f"🎟 بلیت زودهنگام: {early_limit:,} نفر اول با قیمت {early_price:,} تومان\n"
        f"⚠️ *فقط {remaining_slots:,} جایگاه باقی‌مانده است!*\n\n"
        f"*📅 {date_label}*\n"
        f"*⏰ ساعت شروع:* {start_time_text}\n"
        f"*🕕 ساعت پایان:* {end_time}\n"
        f"*⏳ زمان باقیمانده:* {time_left_str}"
    )


def format_meetup_banner(meetup: dict) -> str:
    """Default meetup banner template (shared by admin preview and ad server)."""
    organizer_name = str(meetup.get("organizer_full_name") or "نامشخص").strip() or "نامشخص"
    participants_count = int(meetup.get("participants_count") or 0)
    return build_meetup_detail_caption(
        meetup,
        organizer_name=organizer_name,
        participants_count=participants_count,
    )


async def send_meetup_detail_to_chat(
    chat_id: int,
    user_id: int,
    meetup_id: int,
    *,
    full_name_override: str | None = None,
) -> None:
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup or str(meetup.get("status") or "").strip().lower() not in {"confirmed", "active"}:
        await bot.send_message(
            chat_id=chat_id,
            text="این دورهمی یافت نشد یا هنوز منتشر نشده است.",
        )
        return

    organizer = await get_user(int(meetup.get("organizer_id", 0)))
    organizer_name = (organizer or {}).get("full_name") or "نامشخص"
    participants_count = await get_meetup_paid_registrations_count(meetup_id)
    caption = build_meetup_detail_caption(
        meetup,
        organizer_name=organizer_name,
        participants_count=participants_count,
    )

    user_data = await get_user(user_id)
    user_full_name = (
        (full_name_override or "").strip()
        or (user_data or {}).get("full_name")
        or "کاربر"
    )
    under_18 = is_user_under_18(user_data)
    join_button = (
        InlineKeyboardButton(text="⚠️ این دورهمی برای سن شما مناسب نیست", callback_data="age_restricted_info")
        if under_18
        else InlineKeyboardButton(
            text=f"🎟 خرید بلیت / پرداخت به اسم {user_full_name}",
            callback_data=f"join_meetup_{meetup_id}",
        )
    )
    join_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [join_button]
        ]
    )
    try:
        if meetup.get("photo_id"):
            await bot.send_photo(
                chat_id=chat_id,
                photo=meetup["photo_id"],
                caption=caption,
                parse_mode="Markdown",
                reply_markup=join_keyboard,
            )
        else:
            await bot.send_message(
                chat_id=chat_id,
                text=caption,
                parse_mode="Markdown",
                reply_markup=join_keyboard,
            )
    except Exception as e:
        print(f"Error in send_meetup_detail_to_chat: {e}")
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=caption.replace("*", ""),
                parse_mode=None,
                reply_markup=join_keyboard,
            )
        except Exception:
            pass


async def send_meetup_detail_to_user(message: Message, meetup_id: int) -> None:
    if not message.from_user:
        return
    await send_meetup_detail_to_chat(
        chat_id=message.chat.id,
        user_id=message.from_user.id,
        meetup_id=meetup_id,
        full_name_override=message.from_user.full_name,
    )


async def send_deep_link_meetup_view(message: Message, meetup_id: int) -> bool:
    if not message.from_user:
        return False
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup or str(meetup.get("status") or "").strip().lower() not in {"approved", "confirmed", "active"}:
        return False
    organizer = await get_user(int(meetup.get("organizer_id") or 0))
    organizer_name = (organizer or {}).get("full_name") or "نامشخص"
    participants_count = await get_meetup_paid_registrations_count(meetup_id)
    base_caption = build_meetup_detail_caption(
        meetup,
        organizer_name=organizer_name,
        participants_count=participants_count,
    )
    user_xp = await get_user_xp(message.from_user.id)
    user_level = get_achaemenid_level(user_xp)
    gender_filter = str(meetup.get("gender_filter") or "all")
    gender_text = {
        "all": "آزاد (همه)",
        "girls_only": "فقط دختران",
        "boys_only": "فقط پسران",
        "equal": "پسر و دختر (ظرفیت برابر)",
    }.get(gender_filter, "آزاد (همه)")
    price_male = int(meetup.get("price_male") or meetup.get("regular_price") or meetup.get("price") or 0)
    price_female = int(meetup.get("price_female") or meetup.get("regular_price") or meetup.get("price") or 0)
    caption = (
        f"{base_caption}\n\n"
        f"*🚻 فیلتر جنسیتی:* {gender_text}\n"
        f"*💳 قیمت آقایان:* {price_male:,} تومان\n"
        f"*💳 قیمت بانوان:* {price_female:,} تومان\n\n"
        "--------------------------------\n"
        f"👑 *سطح پادشاهی شما:* {user_level}\n"
        f"✨ *XP شما:* {user_xp}"
    )
    requester = await get_user(message.from_user.id)
    if is_user_under_18(requester):
        reserve_button_text = "⚠️ این دورهمی برای سن شما مناسب نیست"
        reserve_callback = "age_restricted_info"
    else:
        already_registered = await user_has_meetup_registration(message.from_user.id, meetup_id)
        reserve_button_text = (
            "✅ شما قبلاً ثبت‌نام کرده‌اید"
            if already_registered
            else "💳 رزرو و خرید بلیت"
        )
        reserve_callback = (
            "deep_already_registered"
            if already_registered
            else f"buy_ticket:{meetup_id}"
        )
    deep_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=reserve_button_text, callback_data=reserve_callback)],
            [InlineKeyboardButton(text="🎡 مشاهده سایر دورهمی‌ها", callback_data="show_meetups")],
            [InlineKeyboardButton(text="🔙 منوی اصلی", callback_data="deep_back_main")],
        ]
    )
    photo_id = meetup.get("photo_id")
    if photo_id:
        await bot.send_photo(
            chat_id=message.chat.id,
            photo=photo_id,
            caption=caption,
            parse_mode="Markdown",
            reply_markup=deep_kb,
        )
    else:
        await message.answer(
            caption,
            parse_mode="Markdown",
            reply_markup=deep_kb,
        )
    return True


def _build_meetups_page_text(meetups: list[dict], page: int) -> str:
    lines: list[str] = [
        f"📅 *دورهمی‌های پیش‌رو* (صفحه {page + 1})",
        "⚠️ **قوانین لغو بلیت:** لغو بلیت فقط تا ۴۸ ساعت قبل از شروع امکان‌پذیر است (با ۵۰٪ استرداد وجه).",
        "--------------------------------",
    ]
    for idx, meetup in enumerate(meetups, start=1):
        lines.append(_build_meetup_storefront_line(idx, meetup))
    lines.extend(
        [
            "--------------------------------",
            "👇 برای مشاهده جزئیات و رزرو هر دورهمی از دکمه‌های زیر استفاده کنید.",
        ]
    )
    return "\n".join(lines)


def _build_meetups_page_markup(meetups: list[dict], page: int) -> InlineKeyboardMarkup:
    kb_rows: list[list[InlineKeyboardButton]] = []
    for meetup in meetups:
        title = _strip_md_special(str(meetup.get("title") or "بدون عنوان"))[:34]
        prefix = "🔝 " if int(meetup.get("is_featured") or 0) == 1 else ""
        kb_rows.append(
            [
                InlineKeyboardButton(
                    text=f"{prefix}{title}",
                    callback_data=f"view_meetup:{int(meetup['id'])}",
                )
            ]
        )
    nav_row: list[InlineKeyboardButton] = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ قبلی", callback_data=f"list_page:{page - 1}"))
    if len(meetups) == MEETUPS_PER_PAGE:
        nav_row.append(InlineKeyboardButton(text="بعدی ➡️", callback_data=f"list_page:{page + 1}"))
    if nav_row:
        kb_rows.append(nav_row)
    return InlineKeyboardMarkup(inline_keyboard=kb_rows)


async def send_meetups_summary(chat_id: int, page: int = 0) -> None:
    await settle_due_meetups()
    safe_page = max(0, int(page))
    offset = safe_page * MEETUPS_PER_PAGE
    meetups = await get_upcoming_meetups(limit=MEETUPS_PER_PAGE, offset=offset)
    if not meetups:
        if safe_page > 0:
            await bot.send_message(
                chat_id=chat_id,
                text="صفحه بعدی خالی است. از دکمه «قبلی» استفاده کنید.",
                parse_mode="Markdown",
            )
            return
        await bot.send_message(
            chat_id=chat_id,
            text="در حال حاضر دورهمی فعالی در لیست تمام دورهمی‌های پیش‌رو وجود ندارد. ⭕️",
            parse_mode="Markdown",
        )
        return
    await bot.send_message(
        chat_id=chat_id,
        text=_build_meetups_page_text(meetups, safe_page),
        parse_mode="Markdown",
        reply_markup=_build_meetups_page_markup(meetups, safe_page),
    )


async def send_meetup_list_ui(
    message_or_call: Message | CallbackQuery,
    state: FSMContext | None = None,
    page: int = 0,
) -> None:
    if state is not None:
        await state.clear()
    await settle_due_meetups()
    safe_page = max(0, int(page))
    offset = safe_page * MEETUPS_PER_PAGE
    limit = MEETUPS_PER_PAGE
    meetups = await get_upcoming_meetups(limit=limit, offset=offset)
    if isinstance(message_or_call, CallbackQuery):
        callback = message_or_call
        if not callback.message:
            await callback.answer()
            return
        if not meetups:
            if safe_page > 0:
                await callback.answer("صفحه بعدی دورهمی‌ای ندارد.", show_alert=True)
                return
            await callback.answer()
            await callback.message.edit_text("در حال حاضر دورهمی فعالی وجود ندارد.", parse_mode="Markdown")
            return
        await callback.answer()
        await callback.message.edit_text(
            _build_meetups_page_text(meetups, safe_page),
            parse_mode="Markdown",
            reply_markup=_build_meetups_page_markup(meetups, safe_page),
        )
        return

    message = message_or_call
    if not meetups:
        await message.answer(
            "در حال حاضر دورهمی فعالی وجود ندارد.",
            parse_mode="Markdown",
        )
        return
    await message.answer(
        _build_meetups_page_text(meetups, safe_page),
        parse_mode="Markdown",
        reply_markup=_build_meetups_page_markup(meetups, safe_page),
    )


async def send_active_cities_ui(
    message_or_call: Message | CallbackQuery,
    state: FSMContext | None = None,
) -> None:
    if state is not None:
        await state.clear()
    provinces = await get_active_meetup_provinces()
    if isinstance(message_or_call, CallbackQuery):
        callback = message_or_call
        if not callback.message:
            await callback.answer()
            return
        if not provinces:
            await callback.answer()
            await callback.message.answer("متاسفانه در حال حاضر دورهمی فعالی وجود ندارد.")
            return
        kb_rows: list[list[InlineKeyboardButton]] = [
            [InlineKeyboardButton(text="🌍 همه استان‌ها", callback_data="filter_prov:all")]
        ]
        for prov in provinces:
            kb_rows.append(
                [InlineKeyboardButton(text=f"📍 {prov}", callback_data=f"filter_prov:{prov}")]
            )
        await callback.answer()
        await callback.message.answer(
            "📍 *انتخاب استان*\nلطفاً برای مشاهده دورهمی‌ها، استان خود را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
        )
        return

    message = message_or_call
    if not provinces:
        await message.answer("متاسفانه در حال حاضر دورهمی فعالی وجود ندارد.")
        return
    kb_rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text="🌍 همه استان‌ها", callback_data="filter_prov:all")]
    ]
    for prov in provinces:
        kb_rows.append(
            [InlineKeyboardButton(text=f"📍 {prov}", callback_data=f"filter_prov:{prov}")]
        )
    await message.answer(
        "📍 *انتخاب استان*\nلطفاً برای مشاهده دورهمی‌ها، استان خود را انتخاب کنید:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
    )


MEETUP_HUB_INTRO_TEXT = (
    "✨ **دورهمی‌های امپراتوری کوروشینگ** ✨\n\n"
    "برای برنامه‌ریزی یک دیدار جذاب آماده‌ای؟ لطفاً مسیر خودت رو انتخاب کن: 👇"
)
MEETUP_HUB_INLINE = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(
                text="🔥 دورهمی‌های آینده (بلیت‌ها) 🎟",
                callback_data="view_future_meetups",
            )
        ],
        [
            InlineKeyboardButton(
                text="👑 دورهمی‌های من (رزرو شده‌ها) ✅",
                callback_data="view_my_meetups",
            )
        ],
    ]
    )


def _meetup_inline_button_label(title: str, max_len: int = 48) -> str:
    t = _strip_md_special((title or "").strip()) or "بدون عنوان"
    if len(t) <= max_len:
        return t
    return t[: max_len - 1] + "…"


async def send_my_meetups_dashboard_for_user(answer_into: Message, user_id: int) -> None:
    """پیام «دورهمی‌های من» — همان منطق قبلی؛ ارسال به چت answer_into."""
    user_data = await get_user(user_id)
    if not user_data or not user_data.get("is_registered"):
        await answer_into.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return

    upcoming, past = await get_user_meetups_upcoming_and_past(user_id)

    lines: list[str] = [
        "💼 **داشبورد دورهمی‌های من** 💼",
        "--------------------------------",
        "🗓 **پیش‌رو (پرداخت‌شده / رزرو قطعی):**",
    ]
    if not upcoming:
        lines.append("• هنوز دورهمی رزرو شده‌ای ندارید.")
    else:
        for m in upcoming:
            title = _strip_md_special(str(m.get("title") or "بدون عنوان"))
            dt = _strip_md_special(str(m.get("datetime_str") or "").strip()) or "زمان نامشخص"
            lines.append(f"• *{title}* — {dt}")

    lines.append("")
    lines.append("✅ **تاریخچه حضور (شرکت کرده‌اید):**")
    if not past:
        lines.append("• تاریخچه‌ای ثبت نشده است.")
    else:
        for m in past:
            title = _strip_md_special(str(m.get("title") or "بدون عنوان"))
            dt = _strip_md_special(str(m.get("datetime_str") or "").strip()) or "زمان نامشخص"
            lines.append(f"• *{title}* — {dt}")

    lines.extend(
        [
            "--------------------------------",
            "💡 با دکمهٔ زیر برای هر رویداد پیش‌رو، بلیت و جزئیات کامل (از جمله آدرس) را ببینید.",
        ]
    )

    kb_rows: list[list[InlineKeyboardButton]] = []
    for m in upcoming:
        mid = int(m["id"])
        title_part = _meetup_inline_button_label(str(m.get("title") or ""), max_len=22)
        view_label = f"👁 مشاهده بلیت و جزئیات: {title_part}"
        if len(view_label) > 64:
            view_label = view_label[:61] + "…"
        kb_rows.append(
            [
                InlineKeyboardButton(
                    text=view_label,
                    callback_data=f"my_meetup_view:{mid}",
                )
            ]
        )
        kb_rows.append(
            [
                InlineKeyboardButton(
                    text="❌ لغو بلیت و استرداد وجه",
                    callback_data=f"cancel_meetup:{mid}",
                )
            ]
        )

    reply_markup = InlineKeyboardMarkup(inline_keyboard=kb_rows) if kb_rows else None
    await answer_into.answer(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=reply_markup,
    )


async def check_and_send_reminders(bot: Bot) -> None:
    now = datetime.now()
    target_time = now + timedelta(days=1)

    def _collect_due() -> list[dict]:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT id, title, datetime_str, exact_location, status, reminder_sent
                FROM meetups
                WHERE reminder_sent = 0 AND status IN ('active', 'confirmed')
                """
            ).fetchall()
            result: list[dict] = []
            for row in rows:
                item = dict(row)
                dt = parse_jalali_datetime(str(item.get("datetime_str", "")))
                if not dt:
                    continue
                if now < dt <= target_time:
                    result.append(item)
            return result

    due_meetups = await asyncio.to_thread(_collect_due)
    for meetup in due_meetups:
        meetup_id = int(meetup["id"])
        title = _strip_md_special(str(meetup.get("title") or ""))
        dt_str = _strip_md_special(str(meetup.get("datetime_str") or ""))
        exact_location = _strip_md_special(
            str(meetup.get("exact_location") or "آدرس هنوز توسط برگزارکننده ثبت نشده است.")
        )

        def _users_for_meetup() -> list[int]:
            with sqlite3.connect(DB_PATH) as db:
                rows = db.execute(
                    "SELECT DISTINCT user_id FROM registrations WHERE meetup_id = ?",
                    (meetup_id,),
                ).fetchall()
                return [int(r[0]) for r in rows]

        user_ids = await asyncio.to_thread(_users_for_meetup)
        for user_id in user_ids:
            try:
                await bot.send_message(
                    chat_id=user_id,
                    text=(
                        "⏳ *یادآوری: دورهمی شما فردا برگزار می‌شود!*\n"
                        "--------------------------------\n"
                        f"🔖 *عنوان:* {title}\n"
                        f"🕒 *زمان:* {dt_str}\n"
                        "📍 *آدرس دقیق:* \n"
                        f"{exact_location}\n"
                        "--------------------------------\n"
                        "💡 در صورت نیاز به راهنمایی، می‌توانید از بخش جزئیات دورهمی با برگزارکننده در ارتباط باشید. منتظر دیدار شما هستیم!"
                    ),
                    parse_mode="Markdown",
                )
            except Exception:
                continue

        def _mark_sent() -> None:
            with sqlite3.connect(DB_PATH) as db:
                db.execute(
                    "UPDATE meetups SET reminder_sent = 1 WHERE id = ?",
                    (meetup_id,),
                )
                db.commit()

        await asyncio.to_thread(_mark_sent)


async def check_and_send_surveys(bot: Bot) -> None:
    due_meetups = await get_due_meetups_for_survey(hours_after=5)
    for meetup in due_meetups:
        meetup_id = int(meetup.get("id") or 0)
        if not meetup_id:
            continue
        await send_survey_for_meetup(bot, meetup_id, str(meetup.get("title") or "بدون عنوان"))


async def send_survey_for_meetup(bot: Bot, meetup_id: int, meetup_title: str) -> None:
    title = _strip_md_special(meetup_title or "بدون عنوان")
    user_ids = await get_paid_registration_user_ids(meetup_id)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="⭐️", callback_data=f"rate:{meetup_id}:1"),
                InlineKeyboardButton(text="⭐️⭐️", callback_data=f"rate:{meetup_id}:2"),
                InlineKeyboardButton(text="⭐️⭐️⭐️", callback_data=f"rate:{meetup_id}:3"),
                InlineKeyboardButton(text="⭐️⭐️⭐️⭐️", callback_data=f"rate:{meetup_id}:4"),
                InlineKeyboardButton(text="⭐️⭐️⭐️⭐️⭐️", callback_data=f"rate:{meetup_id}:5"),
            ],
            [
                InlineKeyboardButton(
                    text="📝 ثبت نظر/گزارش",
                    callback_data=f"report_meetup:{meetup_id}",
                )
            ],
        ]
    )
    for user_id in user_ids:
        try:
            await bot.send_message(
                chat_id=user_id,
                text=(
                    f"👑 *پادشاه عزیز، امیدواریم از دورهمی '{title}' لذت برده باشید!*\n"
                    "برای ارتقای کیفیت امپراتوری کوروشینگ، لطفاً به این دورهمی و لیدر آن امتیاز دهید."
                ),
                parse_mode="Markdown",
                reply_markup=kb,
            )
        except Exception:
            continue
    await mark_meetup_survey_sent(meetup_id)


async def ensure_meetups_schema_updates() -> None:
    def _ensure() -> None:
        with sqlite3.connect(DB_PATH) as db:
            cols = {row[1] for row in db.execute("PRAGMA table_info(meetups)").fetchall()}
            user_cols = {row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()}
            if "start_date" not in cols:
                db.execute("ALTER TABLE meetups ADD COLUMN start_date TEXT")
            if "end_date" not in cols:
                db.execute("ALTER TABLE meetups ADD COLUMN end_date TEXT")
            if "end_time" not in cols:
                db.execute("ALTER TABLE meetups ADD COLUMN end_time TEXT")
            if "gender_balance_required" not in cols:
                db.execute("ALTER TABLE meetups ADD COLUMN gender_balance_required INTEGER DEFAULT 0")
            if "relationship_status" not in user_cols:
                db.execute("ALTER TABLE users ADD COLUMN relationship_status TEXT DEFAULT 'نامشخص'")
            db.commit()

    await asyncio.to_thread(_ensure)


def _build_meetup_storefront_line(idx: int, meetup: dict) -> str:
    title = _strip_md_special(str(meetup.get("title") or "بدون عنوان"))
    province = _strip_md_special(str(meetup.get("province") or "نامشخص"))
    regular_price = int(meetup.get("regular_price") or meetup.get("price") or 0)
    pin_prefix = "[پین شده] " if meetup.get("is_pinned_effective") else ""
    return f"{idx}. {pin_prefix}{title} (📍 {province}) - 💰 {regular_price:,} ت"


load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
MANDATORY_GROUP_ID = int(os.getenv("MANDATORY_GROUP_ID", "-1000000000000"))
ADMIN_GROUP_ID = int(os.getenv("ADMIN_GROUP_ID", 0))
SUPPORT_GROUP_ID = int(os.getenv("SUPPORT_GROUP_ID", 0))
MONITORING_GROUP_ID = int(os.getenv("MONITORING_GROUP_ID", 0))
# Platform super-admins (Telegram user_id). Keep in sync with /godmode allowlist (1002489873).
MAIN_ADMIN_USER_IDS: frozenset[int] = frozenset({1002489873})
GROUP_LOCKS = {
    "لینک": False,
    "یوزرنیم": False,
    "هشتگ": False,
    "متن": False,
    "فحش": False,
    "گیف": False,
    "عکس": False,
    "ویدیو": False,
    "ویس": False,
    "فوروارد": False,
    "لوکیشن": False,
    "فایل": False,
    "اسپم": False,
    "گروه": False,
}
BAD_WORDS_FILE = "bad_words.txt"
BAD_WORDS: list[str] = []
HAFEZ_FILE = "hafez.json"
HAFEZ_POEMS = []


def load_bad_words():
    global BAD_WORDS
    if not os.path.exists(BAD_WORDS_FILE):
        print("Downloading bad words list from GitHub...")
        url = "https://raw.githubusercontent.com/amirshnll/Persian-Swear-Words/master/data.txt"
        try:
            urllib.request.urlretrieve(url, BAD_WORDS_FILE)
            print("Download successful!")
        except Exception as e:
            print(f"Failed to download: {e}")
            BAD_WORDS = ["احمق", "بیشعور"]
            return

    try:
        with open(BAD_WORDS_FILE, "r", encoding="utf-8") as f:
            content = f.read()
            # Split by comma, then strip whitespace and remove extra quotes
            BAD_WORDS = [word.strip().strip('"').strip("'") for word in content.split(',') if word.strip()]

        print(f"✅ Loaded {len(BAD_WORDS)} restricted words successfully.")
    except Exception as e:
        print(f"Error reading {BAD_WORDS_FILE}: {e}")


load_bad_words()


def ensure_hafez_loaded():
    global HAFEZ_POEMS
    if HAFEZ_POEMS:
        return
        
    import os, json
    # Use absolute path based on the location of main.py
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    possible_names = ["Hafez.json", "hafez.json"]
    file_path = None
    for name in possible_names:
        test_path = os.path.join(base_dir, name)
        if os.path.exists(test_path):
            file_path = test_path
            break
            
    if not file_path:
        print(f"❌ ERROR: Hafez JSON file not found in {base_dir}")
        return
        
    try:
        with open(file_path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
            if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                HAFEZ_POEMS.clear()
                HAFEZ_POEMS.extend(data)
                print(f"✅ SUCCESS: Loaded {len(HAFEZ_POEMS)} fal entries into memory.")
            else:
                print("❌ ERROR: JSON structure is not a flat list of dictionaries.")
    except Exception as e:
        print(f"❌ ERROR parsing Hafez JSON: {e}")


ensure_hafez_loaded()

POLITICAL_WORDS = [
    "سیاست", "سیاسی", "دولت", "حکومت", "رژیم", "انتخابات", "تظاهرات",
    "اعتراض", "اعتراضات", "اغتشاش", "رهبر", "رئیس جمهور", "مجلس", "برانداز",
    "انقلاب", "سپاه", "بسیج", "جمهوری اسلامی", "پهلوی", "شاه", "اپوزیسیون",
    "خامنه ای", "خمینی", "رئیسی", "پزشکیان", "روحانی", "اصلاح طلب", "اصولگرا",
    "آخوند", "ملا", "ساندیس", "عرزشی", "دیکتاتور", "مزدور", "وطن فروش"
]
ALL_RESTRICTED_WORDS = BAD_WORDS + POLITICAL_WORDS
SPAM_CACHE: dict[int, list[float]] = {}
RECENT_CHATTERS = deque(maxlen=50)
DAILY_GROUP_MESSAGES = 0
GROUP_LINK = normalize_url(os.getenv("GROUP_LINK", "ble.ir/join/CYDasKTQhm"))
BOT_USERNAME = "kouroshing_bot"
# Targeted broadcast (پیام همگانی هدفمند) — فقط این آیدی در پی‌وی.
BROADCAST_CEO_USER_ID = 1002489873
BACK_TO_MENU_TEXT = "🔙 بازگشت به منوی اصلی"
ZARINPAL_MERCHANT_ID = str(os.getenv("ZARINPAL_MERCHANT_ID", "")).strip()
ZARINPAL_CALLBACK_URL = str(os.getenv("ZARINPAL_CALLBACK_URL", "")).strip()
WEB_SERVER_PORT = int(os.getenv("WEB_SERVER_PORT", "8080"))
TEHRAN_TZ = ZoneInfo("Asia/Tehran")
MIN_TICKET_PRICE = 100_000
MIN_TICKET_PRICE_ERROR = (
    "❌ *حداقل قیمت مجاز برای هر بلیت ۱۰۰,۰۰۰ تومان است.* لطفاً مبلغ معتبری وارد کنید:"
)
MEETUPS_PER_PAGE = 6
GROUP_VALID_MESSAGE_COUNTER: dict[int, int] = {}
game_cooldowns: dict[int, float] = {}
# Last time we handled an unverified user's message (debounce duplicate deletes/warnings).
processed_users: dict[int, float] = {}
# Last time we posted the registration warning in group (one warning per ~2 minutes per user).
unverified_last_warning_at: dict[int, float] = {}
# User IDs known to be fully registered (avoids per-message get_user in busy groups).
VERIFIED_CACHE: set[int] = set()
# Group ASL text triggers.
ASL_GROUP_TEXT_TRIGGERS: frozenset[str] = frozenset({"اصل", "asl", "اصل بده", "اصل؟"})
# Group /unban (slash only). Persian «حذف بن» uses `_PERSIAN_UNBAN_PATTERN` + separate handler.
_UNBAN_CMD_PATTERN = r"^\s*/unban(?:@\S+)?(?:\s+(\d+))?\s*$"
_PERSIAN_UNBAN_PATTERN = re.compile(r"^حذف بن(?:\s+(\d+))?\s*$")


def _is_asl_group_text_trigger(text: str | None) -> bool:
    if not text:
        return False
    s = text.strip()
    if s.lower() == "asl":
        return True
    return s in ASL_GROUP_TEXT_TRIGGERS


def _parse_user_created_at_naive(raw: object) -> datetime | None:
    """Parse ``users.created_at`` from mixed DB formats (ISO with T, SQL space, fractions, Z/offset)."""
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None) if raw.tzinfo else raw
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw))
        except (OSError, ValueError, OverflowError):
            return None

    s = str(raw).strip()
    if not s:
        return None

    candidates: list[str] = [s]
    if s.endswith("Z"):
        candidates.append(s[:-1].strip())
    if " " in s and "T" not in s:
        candidates.append(s.replace(" ", "T", 1))

    seen: set[str] = set()
    for cand in candidates:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        v = cand.strip()
        if "." in v and ":" in v:
            dot_i = v.find(".")
            colon_i = v.rfind(":")
            if dot_i > colon_i >= 0:
                v = v.split(".", 1)[0]
        try:
            dt = datetime.fromisoformat(v)
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            continue

    fmt_lens = (
        ("%Y-%m-%d %H:%M:%S", 19),
        ("%Y-%m-%d %H:%M", 16),
        ("%Y-%m-%dT%H:%M:%S", 19),
        ("%Y-%m-%dT%H:%M", 16),
        ("%Y-%m-%d", 10),
    )
    for fmt, n in fmt_lens:
        if len(s) >= n:
            try:
                return datetime.strptime(s[:n], fmt)
            except ValueError:
                continue
    return None


def _auth_history_label_from_created_at(raw: object) -> str:
    """Calendar-day tenure: same calendar day → امروز; else N روز; unknown → نامشخص."""
    reg_dt = _parse_user_created_at_naive(raw)
    if reg_dt is None:
        return "نامشخص"
    today = datetime.now().date()
    reg_day = reg_dt.date()
    delta_days = (today - reg_day).days
    if delta_days < 0:
        delta_days = 0
    if delta_days == 0:
        return "امروز"
    return f"{delta_days} روز"


_GROUP_REPLY_MODERATION_KEYWORDS: tuple[str, ...] = (
    "اخطار",
    "بن",
    "اخراج",
    "مسدود",
    "حذف",
    "سکوت",
)

_GROUP_ADMIN_EXACT_REPLY_COMMANDS: frozenset[str] = frozenset(
    {
        "افزودن ادمین",
        "حذف ادمین",
        "بازکردن سکوت",
    }
)


def _is_group_moderation_reply_command(text: str | None) -> bool:
    """Reply shortcuts for admins; must not be swallowed by whisper or smart-police."""
    t = (text or "").strip()
    if not t:
        return False
    if t in _GROUP_ADMIN_EXACT_REPLY_COMMANDS:
        return True
    if re.match(r"^\s*سکوت\s+", t):
        return True
    for kw in _GROUP_REPLY_MODERATION_KEYWORDS:
        if t == kw or t.startswith(kw):
            return True
    return False


class NotReservedGroupReplyCommandFilter(BaseFilter):
    """
    Whisper handler matches ``reply + any text`` early in the file; without this filter it would
    consume updates for «اصل» / «تفاهم» / admin moderation replies before their handlers run.
    Returning ``False`` skips the whisper route so the update can reach dedicated handlers below.
    """

    async def __call__(self, message: Message) -> bool:
        if _is_asl_group_text_trigger(message.text):
            return False
        if (message.text or "").strip() == "تفاهم":
            return False
        if _is_group_moderation_reply_command(message.text):
            return False
        return True


# Throttles deleteMessage API calls per user (Bale/Telegram rate limits).
last_delete_time: dict[int, float] = {}
# Snapshot rows from get_user_identity_snapshot for fast ASL (invalidated on PV profile edits).
USER_PROFILE_CACHE: dict[int, dict[str, Any]] = {}

if ADMIN_GROUP_ID == 0 or SUPPORT_GROUP_ID == 0 or MONITORING_GROUP_ID == 0:
    print("⚠️ WARNING: Group IDs are not set properly in the .env file!")

_REF_START_RE = re.compile(r"ref_(\d+)")


def is_main_admin(user_id: int) -> bool:
    return user_id in MAIN_ADMIN_USER_IDS


async def _is_group_admin_user(chat_id: int, user_id: int) -> bool:
    return await is_bot_admin(user_id)


def _unban_resolve_target_user_id(message: Message) -> int | None:
    """Target user for /unban: explicit id, forward author, or replied message author."""
    m = re.match(_UNBAN_CMD_PATTERN, (message.text or "").strip(), re.IGNORECASE)
    if not m:
        return None
    cap = m.group(1)
    if cap and cap.isdigit():
        return int(cap)
    reply = message.reply_to_message
    if not reply:
        return None
    if reply.forward_from:
        return int(reply.forward_from.id)
    fo = getattr(reply, "forward_origin", None)
    if isinstance(fo, MessageOriginUser) and fo.sender_user:
        return int(fo.sender_user.id)
    if reply.from_user and not reply.from_user.is_bot:
        return int(reply.from_user.id)
    return None


def _persian_unban_resolve_target_user_id(message: Message) -> int | None:
    """«حذف بن» / «حذف بن 123»: optional id in text, else user from reply (no forward heuristics)."""
    raw = (message.text or "").strip()
    m = _PERSIAN_UNBAN_PATTERN.match(raw)
    if not m:
        return None
    cap = m.group(1)
    if cap and cap.isdigit():
        return int(cap)
    reply = message.reply_to_message
    if not reply or not reply.from_user or reply.from_user.is_bot:
        return None
    return int(reply.from_user.id)


async def _group_moderation_display_name(user_id: int) -> str:
    row = await get_user(user_id)
    if row:
        fn = str(row.get("full_name") or "").strip()
        if fn:
            return _strip_md_special(fn)
        un = str(row.get("username") or "").strip().lstrip("@")
        if un:
            return f"@{un}"
    return str(user_id)


async def _throttled_group_delete(message: Message, user_id: int) -> None:
    """At most one delete per user every ~2s to reduce API rate-limit pressure."""
    now = time.time()
    elapsed = now - last_delete_time.get(user_id, 0.0)
    if elapsed < 2.0:
        await asyncio.sleep(2.0 - elapsed)
    try:
        await message.delete()
    except Exception:
        pass
    last_delete_time[user_id] = time.time()


async def _group_immediate_delete(message: Message) -> None:
    """Shoot-first: first awaited step on violations (ignore missing message)."""
    try:
        await message.delete()
    except Exception:
        pass


async def _security_warn_pipeline(message: Message, user_id: int) -> bool:
    """After a violation delete: persist strike; at 5 bans and announces (uses bot.send_message). Returns True if banned."""
    fu = message.from_user
    username = fu.username if fu else None
    wc = await increment_user_security_warns(user_id, username)
    if wc < 5:
        return False
    try:
        await bot.ban_chat_member(chat_id=message.chat.id, user_id=user_id)
    except Exception:
        pass
    if fu and fu.username:
        user_name = f"@{fu.username.lstrip('@')}"
    elif fu and (fu.first_name or fu.last_name):
        user_name = (fu.first_name or "").strip() or "کاربر"
    else:
        user_name = "کاربر"
    await bot.send_message(
        message.chat.id,
        f"🚫 کاربر {user_name} به دلیل عدم احراز هویت و دریافت ۵ اخطار امنیتی، برای همیشه از امپراتوری اخراج شد.",
    )
    processed_users.pop(user_id, None)
    unverified_last_warning_at.pop(user_id, None)
    VERIFIED_CACHE.discard(user_id)
    return True


def invalidate_user_profile_cache(user_id: int) -> None:
    USER_PROFILE_CACHE.pop(user_id, None)


def schedule_optional_message_delete(message: Message) -> None:
    """Fire-and-forget delete for non-critical cleanup (does not block handler)."""

    async def _run() -> None:
        try:
            await message.delete()
        except Exception:
            pass

    asyncio.create_task(_run())


async def _apply_registered_group_activity(message: Message, user_id: int, text: str) -> None:
    """Registered-only: total_messages + periodic XP (never deletes or warns)."""
    if not text or text.startswith("/"):
        return
    global DAILY_GROUP_MESSAGES
    DAILY_GROUP_MESSAGES += 1

    def _inc_total_messages() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "UPDATE users SET total_messages = COALESCE(total_messages, 0) + 1 WHERE user_id = ?",
                (user_id,),
            )
            db.commit()

    await asyncio.to_thread(_inc_total_messages)
    current_count = GROUP_VALID_MESSAGE_COUNTER.get(user_id, 0) + 1
    if current_count >= 100:
        current_count -= 100
        await add_user_xp(user_id, 1)
        new_xp = await get_user_xp(user_id)
        if new_xp > 0 and new_xp % 10 == 0:
            await message.reply(
                f"🎉 بابا دمت گرم! شما با فعالیت مستمرت تو گروه الان به {new_xp} امتیاز (XP) رسیدی! 🪙"
            )
    GROUP_VALID_MESSAGE_COUNTER[user_id] = current_count


async def _track_group_chatter_and_reply_interaction(message: Message) -> None:
    """Recent chatters list + reply interaction counts (shared by verified pass + moderation)."""
    if not message.from_user:
        return
    user_info = {"id": message.from_user.id, "name": message.from_user.first_name or "کاربر"}
    try:
        me = await bot.get_me()
        bot_id = me.id
    except Exception:
        bot_id = 0
    if user_info["id"] not in [bot_id, 1002489873]:
        existing = next((u for u in RECENT_CHATTERS if u.get("id") == user_info["id"]), None)
        if existing:
            RECENT_CHATTERS.remove(existing)
        RECENT_CHATTERS.append(user_info)
    if message.reply_to_message and message.reply_to_message.from_user:
        sender_id = int(message.from_user.id)
        receiver = message.reply_to_message.from_user
        receiver_id = int(receiver.id)
        if not receiver.is_bot and sender_id != receiver_id:
            try:
                with sqlite3.connect(DB_PATH) as db:
                    db.execute(
                        """
                        INSERT INTO interactions (sender_id, receiver_id, count)
                        VALUES (?, ?, 1)
                        ON CONFLICT(sender_id, receiver_id) DO UPDATE SET count = count + 1
                        """,
                        (sender_id, receiver_id),
                    )
                    db.commit()
            except Exception:
                pass


async def is_bot_admin(user_id: int) -> bool:
    def _check() -> bool:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute("SELECT 1 FROM bot_admins WHERE user_id = ?", (user_id,)).fetchone()
            return row is not None

    return await asyncio.to_thread(_check)


async def _get_user_warns(user_id: int) -> int:
    def _get() -> int:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute("SELECT COALESCE(warns, 0) FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_get)


async def _set_user_warns(user_id: int, warns: int) -> None:
    def _set() -> None:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("UPDATE users SET warns = ? WHERE user_id = ?", (max(0, int(warns)), user_id))
            db.commit()

    await asyncio.to_thread(_set)


async def _increment_user_warns(user_id: int) -> int:
    def _inc() -> int:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("UPDATE users SET warns = COALESCE(warns, 0) + 1 WHERE user_id = ?", (user_id,))
            db.commit()
            row = db.execute("SELECT COALESCE(warns, 0) FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return int(row[0]) if row and row[0] is not None else 0

    return await asyncio.to_thread(_inc)


def _parse_silence_duration(raw: str) -> timedelta | None:
    text = (raw or "").strip().lower()
    match = re.fullmatch(r"(\d+)\s*([mhd])", text)
    if not match:
        return None
    value = int(match.group(1))
    unit = match.group(2)
    if value <= 0:
        return None
    if unit == "m":
        return timedelta(minutes=value)
    if unit == "h":
        return timedelta(hours=value)
    return timedelta(days=value)


def parse_mute_time(time_str: str) -> int:
    import re
    match = re.match(r"(\d+)([smhd])", time_str.lower())
    if not match:
        return 0
    amount = int(match.group(1))
    unit = match.group(2)
    if unit == "s":
        return amount
    if unit == "m":
        return amount * 60
    if unit == "h":
        return amount * 3600
    if unit == "d":
        return amount * 86400
    return 0


def _shape_persian_text(text: str) -> str:
    reshaped = arabic_reshaper.reshape(text or "")
    return get_display(reshaped)


def _build_user_stats_card_image(
    user_name: str,
    total_messages: int,
    attended_meetups: int,
    warns: int,
    days_in_group: int,
) -> bytes:
    img = Image.new("RGB", (600, 400), "#151515")
    draw = ImageDraw.Draw(img)
    try:
        # TODO: Put a Persian .ttf font (e.g., Vazirmatn-Regular.ttf) in project root.
        title_font = ImageFont.truetype("Vazirmatn-Regular.ttf", 34)
        body_font = ImageFont.truetype("Vazirmatn-Regular.ttf", 28)
    except Exception:
        title_font = ImageFont.load_default()
        body_font = ImageFont.load_default()

    lines = [
        f"آمار کاربر: {user_name}",
        f"💬 تعداد چت‌ها: {total_messages}",
        f"🎟 دورهمی‌های رفته: {attended_meetups}",
        f"⚠️ اخطارها: {warns}/3",
        f"⏳ سابقه حضور: {days_in_group} روز",
    ]
    y = 45
    for idx, line in enumerate(lines):
        font = title_font if idx == 0 else body_font
        shaped = _shape_persian_text(line)
        draw.text((560, y), shaped, fill="#f5f5f5", font=font, anchor="ra")
        y += 68 if idx == 0 else 55

    bio = io.BytesIO()
    img.save(bio, format="PNG")
    return bio.getvalue()


def _build_group_stats_text(total_users: int, active_meetups: int) -> str:
    return (
        "📊 **آمار زنده امپراتوری کوروشینگ**\n"
        f"💬 چت‌های امروز گروه: {DAILY_GROUP_MESSAGES}\n"
        f"👥 کل شهروندان ثبت‌نام شده: {total_users}\n"
        f"🎡 دورهمی‌های در حال ثبت‌نام: {active_meetups}"
    )


async def _promote_organizer_in_mandatory_group(user_id: int) -> None:
    try:
        await bot.promote_chat_member(
            MANDATORY_GROUP_ID,
            user_id,
            can_manage_chat=True,
            can_delete_messages=True,
        )
        user_data = await get_user(user_id)
        org_name = _strip_md_special(str((user_data or {}).get("full_name") or "لیدر"))
        await bot.set_chat_administrator_custom_title(
            MANDATORY_GROUP_ID,
            user_id,
            f"برگزارکننده {org_name}",
        )
    except Exception as e:
        print(f"Promotion failed: {e}")


async def _demote_organizer_in_mandatory_group(user_id: int) -> None:
    try:
        await bot.promote_chat_member(
            MANDATORY_GROUP_ID,
            user_id,
            can_manage_chat=False,
            can_delete_messages=False,
            can_restrict_members=False,
            can_invite_users=False,
            can_pin_messages=False,
            can_manage_video_chats=False,
            can_manage_topics=False,
            can_change_info=False,
            can_post_messages=False,
            can_edit_messages=False,
        )
    except Exception as e:
        print(f"Demotion failed: {e}")


def parse_referral_id_from_start(message: Message) -> int | None:
    if not message.from_user:
        return None
    raw = (message.text or "").strip()
    m = _REF_START_RE.search(raw)
    if not m:
        return None
    try:
        rid = int(m.group(1))
    except ValueError:
        return None
    if rid == message.from_user.id:
        return None
    return rid


def parse_view_meetup_id_from_start(message: Message) -> int | None:
    raw = (message.text or "").strip()
    if not raw:
        return None
    parts = raw.split(maxsplit=1)
    if len(parts) < 2:
        return None
    payload = parts[1].strip()
    if not payload.startswith("view_m_"):
        return None
    meetup_raw = payload.removeprefix("view_m_")
    return int(meetup_raw) if meetup_raw.isdigit() else None


def parse_start_payload(message: Message) -> str:
    raw = (message.text or "").strip()
    parts = raw.split(maxsplit=1)
    return parts[1].strip() if len(parts) > 1 else ""


def _is_whisper_group_trigger(text: str | None) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if t.casefold() == "/najva":
        return True
    return t == "نجوا"


def _whisper_alert_text(body: str, max_len: int = 180) -> str:
    s = (body or "").strip().replace("\n", " ")
    if len(s) <= max_len:
        return s
    return s[: max_len - 1] + "…"


async def _whisper_announcement_display_name(
    user_id: int,
    db_row: dict | None,
    telegram_user: User | None = None,
) -> str:
    """Prefer @username (live Telegram > DB) so announcements match real handles; fallback to profile name."""
    if telegram_user and getattr(telegram_user, "username", None):
        un = str(telegram_user.username).strip().lstrip("@")
        if un:
            return f"@{un}"
    if db_row:
        db_un = str(db_row.get("username") or "").strip().lstrip("@")
        if db_un:
            return f"@{db_un}"
    try:
        chat = await bot.get_chat(user_id)
        if getattr(chat, "username", None):
            un = str(chat.username).strip().lstrip("@")
            if un:
                return f"@{un}"
        title = getattr(chat, "full_name", None) or getattr(chat, "first_name", None)
        if title:
            return _strip_md_special(str(title))
    except Exception:
        pass
    prof = sanitize_user_profile(db_row, fallback_name="کاربر")
    return prof["full_name"]


async def safe_callback_answer(
    callback: CallbackQuery,
    text: str | None = None,
    show_alert: bool = False,
) -> None:
    try:
        if text is None:
            await callback.answer()
        else:
            await callback.answer(text, show_alert=show_alert)
    except TelegramBadRequest:
        pass


_TICKET_UID_RE = re.compile(r"TICKET_USER_ID:(\d+)")
_REPORT_UID_RE = re.compile(r"REPORT_USER_ID:(\d+)")
_NUMERIC_UID_RE = re.compile(r"آیدی عددی:\s*`?(\d+)`?")
_SUPPORT_REPLY_UID_RE = re.compile(r"🆔(?:\s*(?:ID|آیدی(?:\s*عددی)?))?\s*:?\s*`?(\d+)`?")


def extract_support_target_user_id(msg: Message) -> int | None:
    parts: list[str] = []
    if msg.text:
        parts.append(msg.text)
    if msg.caption:
        parts.append(msg.caption)
    blob = "\n".join(parts)
    m = _NUMERIC_UID_RE.search(blob) or _TICKET_UID_RE.search(blob) or _REPORT_UID_RE.search(blob)
    if not m:
        return None
    return int(m.group(1))


def support_root_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❓ سوالات متداول", callback_data="sfaq")],
            [InlineKeyboardButton(text="📞 ارتباط با پشتیبانی", callback_data="stkt")],
            [
                InlineKeyboardButton(
                    text="🚫 گزارش تخلف (جایزه ۵۰۰ تومانی)",
                    callback_data="srpt",
                )
            ],
        ]
    )


def faq_questions_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏛 ما کیستیم؟", callback_data="sfq:about")],
            [InlineKeyboardButton(text="💰 ثروت‌سازی و دعوت", callback_data="sfq:revenue")],
            [InlineKeyboardButton(text="📜 منشور قوانین", callback_data="sfq:rules")],
            [InlineKeyboardButton(text="💳 خزانه‌داری و استرداد", callback_data="sfq:wallet")],
            [InlineKeyboardButton(text="👑 نظام پادشاهی و XP", callback_data="sfq:xp")],
            [InlineKeyboardButton(text="◀️ بازگشت", callback_data="sroot")],
        ]
    )


FAQ_ANSWERS: dict[str, str] = {
    "about": (
        "🏛 *ما کیستیم؟*\n"
        "--------------------------------\n"
        "کوروشینگ (Kouroshing) اولین و بزرگ‌ترین پلتفرم مدیریت هوشمند دورهمی و شبکه‌سازی با هویت اصیل ایرانی است. "
        "ما اینجا هستیم تا بستری امن، منظم و حرفه‌ای برای لیدرها و شرکت‌کنندگان فراهم کنیم تا تجربه‌ای فراتر از یک میتینگ ساده داشته باشند."
    ),
    "revenue": (
        "💰 *ثروت‌سازی و دعوت*\n"
        "--------------------------------\n"
        "شما می‌توانید با دعوت از دوستان خود، در پادشاهی ما سهیم شوید:\n"
        "• از منوی اصلی دکمه «دعوت دوستان» را بزنید و لینک اختصاصی خود را دریافت کنید.\n"
        "• به ازای اولین خرید هر دوست، مبلغ ۲۰,۰۰۰ تومان هدیه نقد و ۱۰ امتیاز XP دریافت می‌کنید.\n"
        "• پاداش‌ها بلافاصله به کیف پول شما واریز شده و قابل استفاده برای رزروهای بعدی است."
    ),
    "rules": (
        "📜 *منشور قوانین*\n"
        "--------------------------------\n"
        "اعتماد شما، سرمایه ماست. رعایت این قوانین الزامی است:\n"
        "• ممنوعیت خارج از پلتفرم: برگزاری هرگونه دورهمی با اعضای کوروشینگ خارج از نظارت ربات، جرم تلقی شده و منجر به مسدودسازی دائم اکانت (Ban) و پیگرد قانونی خواهد شد.\n"
        "• مسئولیت اجرا: تمام مسئولیت‌های اجرایی و امنیت زمان برگزاری بر عهده «برنامه‌گذار» (لیدر) است و پلتفرم نقش واسط هوشمند را دارد.\n"
        "• احترام متقابل: هرگونه بی‌احترامی در گروه‌ها منجر به کسر امتیاز XP خواهد شد."
    ),
    "wallet": (
        "💳 *خزانه‌داری و استرداد*\n"
        "--------------------------------\n"
        "مدیریت مالی در کوروشینگ شفاف و دقیق است:\n"
        "• حداقل قیمت: طبق قوانین امپراتوری، مبلغ هیچ بلیطی نمی‌تواند کمتر از ۱۰۰,۰۰۰ تومان باشد.\n"
        "• قانون ۵۰ درصد: در صورت لغو رزرو توسط کاربر تا ۲۴ ساعت قبل از برنامه، ۵۰٪ مبلغ به کیف پول باز می‌گردد.\n"
        "• کنسلی دیرهنگام: در کمتر از ۲۴ ساعت مانده به ایونت، هیچ وجهی مسترد نمی‌شود (به دلیل ضرر وارده به لیدر)."
    ),
    "xp": (
        "👑 *نظام پادشاهی و XP*\n"
        "--------------------------------\n"
        "اعتبار شما با حضور مستمر افزایش می‌یابد:\n"
        "• شرکت در هر میتینگ: ۲۰ امتیاز XP\n"
        "• دعوت از هر دوست: ۱۰ امتیاز XP\n"
        "• سطوح: از «بردیا» شروع کرده و با کسب امتیاز به جایگاه «کوروش بزرگ» برسید تا از اولویت رزرو و تخفیف‌های ویژه بهره‌مند شوید."
    ),
}


def _strip_md_special(s: str) -> str:
    return (
        (s or "")
        .replace("*", "")
        .replace("_", "")
        .replace("`", "")
        .replace("[", "")
        .replace("]", "")
        .strip()
    )


def _safe_parse_user_timestamp(raw_value: Any) -> datetime | None:
    text = str(raw_value or "").strip()
    if not text:
        return None
    # Supports common SQLite/ISO-like formats safely.
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:
        normalized = text.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is not None:
            return parsed.astimezone(TEHRAN_TZ).replace(tzinfo=None)
        return parsed
    except ValueError:
        return None


def get_achaemenid_level(xp: int) -> str:
    """User-facing king title from XP (7-tier system; see database.king_*)."""
    return king_title_display(xp)


def _admin_user_tag_from_telegram(from_user: Any) -> str:
    if not from_user:
        return "کاربر"
    if getattr(from_user, "username", None):
        return f"@{from_user.username}"
    return getattr(from_user, "first_name", None) or "کاربر"


def _admin_user_tag_from_row(user_row: dict[str, Any] | None) -> str:
    if not user_row:
        return "کاربر"
    raw_u = str(user_row.get("username") or "").strip()
    if raw_u:
        return f"@{raw_u.lstrip('@')}"
    return str(user_row.get("full_name") or "").strip() or "کاربر"


def format_admin_user_footer(full_name: str, user_id: int, user_tag: str | None = None) -> str:
    safe_name = _strip_md_special(full_name) or "کاربر"
    xp = 0
    try:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                "SELECT COALESCE(xp, 0) FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            xp = int(row[0]) if row and row[0] is not None else 0
    except Exception:
        xp = 0
    level = get_achaemenid_level(xp)
    name_line = f"👤 کاربر: {safe_name}"
    if user_tag:
        name_line += f" | {user_tag}"
    return (
        f"{name_line}\n"
        f"🆔 آیدی: `{user_id}`\n"
        f"🆔 آیدی عددی: `{user_id}`\n"
        f"سطح پادشاهی: {level} ({xp} XP)"
    )


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def sanitize_user_profile(
    user_data: dict[str, Any] | None,
    *,
    fallback_name: str = "کاربر",
) -> dict[str, Any]:
    raw = user_data or {}
    full_name = _strip_md_special(str(raw.get("full_name") or fallback_name)) or "کاربر"
    xp = _safe_int(raw.get("xp"), 0)
    membership_type = str(raw.get("membership_type") or "normal").strip().lower() or "normal"
    organizer_level = str(raw.get("organizer_level") or "bronze").strip().lower() or "bronze"
    is_organizer = bool(raw.get("is_organizer"))
    king_title = get_achaemenid_level(xp)
    return {
        "full_name": full_name,
        "xp": xp,
        "membership_type": membership_type,
        "organizer_level": organizer_level,
        "is_organizer": is_organizer,
        "king_title": king_title,
    }


def admin_log_to_group_text(action_line: str, full_name: str, user_id: int, user_tag: str | None = None) -> str:
    return f"{action_line}\n\n{format_admin_user_footer(full_name, user_id, user_tag)}"


FAQ_ANSWERS: dict[str, str] = {
    "reg": (
        "ثبت‌نام با دستور /start آغاز می‌شود. مراحل شامل نام، تأیید شماره موبایل، سن، جنسیت و استان است. "
        "تا تکمیل ثبت‌نام، امکان استفاده از بخش‌های اصلی ربات برای شما فعال نمی‌شود."
    ),
    "pay": (
        "پرداخت بلیت دورهمی و اشتراک لیدر از طریق همان مسیرهای اعلام‌شده داخل ربات انجام می‌شود. "
        "موجودی کیف پول را از منوی «کیف پول» ببینید. اگر تراکنش مشکل داشت، زمان، مبلغ و هر پیام خطا را برای پشتیبانی ارسال کنید."
    ),
    "ldr": (
        "لیدرهای تأییدشده موظف به رعایت قرارداد، زمان‌بندی اعلام‌شده و قوانین پلتفرم هستند. "
        "تخلف می‌تواند به تعلیق یا لغو دسترسی منجر شود. جزئیات بیشتر در متن درخواست ارتقا به برگزارکننده آمده است."
    ),
}


def ticket_header_block(
    full_name: str,
    user_id: int,
    role: str = "کاربر",
    user_tag: str | None = None,
) -> str:
    tag_part = f" | {user_tag}" if user_tag else ""
    return (
        "📞 *پیام جدید پشتیبانی*\n"
        f"👤 کاربر: {_strip_md_special(full_name)}{tag_part} | 🆔 `{user_id}`\n"
        "--------------------------------\n"
        f"🎭 نقش: {role}\n"
        f"{format_admin_user_footer(full_name, user_id, user_tag)}\n"
        f"TICKET_USER_ID:{user_id}"
    )


def report_header_block(
    full_name: str,
    user_id: int,
    role: str = "کاربر",
    user_tag: str | None = None,
) -> str:
    return (
        "🚨 گزارش تخلف لیدر! بررسی فوری لازم است.\n\n"
        f"🎭 نقش: {role}\n"
        f"{format_admin_user_footer(full_name, user_id, user_tag)}\n\n"
        f"REPORT_USER_ID:{user_id}"
    )


if not TOKEN:
    raise ValueError("BOT_TOKEN is not set in .env")

bale_server = TelegramAPIServer.from_base("https://tapi.bale.ai/")
session = AiohttpSession(api=bale_server)
bot = Bot(token=TOKEN, session=session)
dp = Dispatcher()


@dp.message(lambda msg: msg.text and "معرفی نامه ای ثبت نکرده" in msg.text)
async def brute_force_sniper(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass
    return


dp.message.middleware(
    GroupMessageBannerMiddleware(
        threshold=200,
        excluded_chat_ids={ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID},
        banner_formatter=format_meetup_banner,
    )
)
dp.message.middleware(ThrottlingMiddleware())
dp.callback_query.middleware(ThrottlingMiddleware())


@dp.message(F.chat.id == SUPPORT_GROUP_ID, F.reply_to_message, StateFilter("*"))
async def admin_ticket_reply_handler(message: Message, state: FSMContext) -> None:
    print(f"🟢 [DEBUG] Admin Reply Triggered in Chat ID: {message.chat.id}")

    if not message.from_user or message.from_user.is_bot or not message.reply_to_message:
        return

    text_to_search = message.reply_to_message.text or message.reply_to_message.caption or ""
    print(f"🔵 [DEBUG] Text to search: {text_to_search}")

    match = re.search(
        r"(?:TICKET_USER_ID:|آیدی عددی:\s*`?|ID\s*`?)(\d+)",
        text_to_search,
    )
    if not match:
        fallback_match = re.search(r"\b(100\d{7,10}|\d{8,12})\b", text_to_search)
        if fallback_match:
            user_id = int(fallback_match.group(1))
        else:
            await message.reply("❌ خطا: نتوانستم آیدی عددی کاربر را از پیامِ ریپلای شده استخراج کنم.")
            return
    else:
        user_id = int(match.group(1))

    print(f"🟣 [DEBUG] Extracted User ID: {user_id}")
    text_body = (message.text or "").strip()
    if not text_body:
        await message.reply("❌ لطفاً متن پاسخ را ارسال کنید.")
        return

    try:
        await bot.send_message(
            chat_id=user_id,
            text=f"📞 *پاسخ پشتیبانی به پیام شما:*\n\n{text_body}",
            parse_mode="Markdown",
        )
        await message.reply("✅ پاسخ با موفقیت برای کاربر ارسال شد.")
    except Exception as e:
        await message.reply(
            "❌ خطا در ارسال پیام به کاربر. ممکن است ربات را بلاک کرده باشد.\n"
            f"جزئیات: {e}"
        )
        print(f"🔴 [DEBUG] Error sending message: {e}")


@dp.message(Command("adstatus"))
async def adstatus_handler(message: Message) -> None:
    if not message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    store = getattr(bot, "data", {}) or {}
    banner_count = int(store.get("banner_message_count", 0))
    game_count = int(store.get("game_message_count", 0))
    await message.reply(
        "📊 وضعیت سیستم تبلیغات خودکار:\n"
        f"▫️ کنتور بنر میتینگ: {banner_count}/200\n"
        f"▫️ کنتور بازی گروهی: {game_count}/243"
    )


@dp.callback_query(F.data.startswith("approve_id:"))
async def approve_ids_callback(callback: CallbackQuery) -> None:
    await callback.answer("این دکمه مربوط به نسخه قدیمی فرایند است.", show_alert=True)


@dp.callback_query(F.data.startswith("reject_id:"))
async def reject_ids_callback(callback: CallbackQuery) -> None:
    await callback.answer("این دکمه مربوط به نسخه قدیمی فرایند است.", show_alert=True)


@dp.callback_query(F.data.startswith("approve_vid:"))
async def approve_video_callback(callback: CallbackQuery) -> None:
    await callback.answer("این دکمه مربوط به نسخه قدیمی فرایند است.", show_alert=True)


@dp.callback_query(F.data.startswith("reject_vid:"))
async def reject_video_callback(callback: CallbackQuery) -> None:
    await callback.answer("این دکمه مربوط به نسخه قدیمی فرایند است.", show_alert=True)


async def _finalize_subscription_after_gateway(user_id: int, plan: str, is_upgrade_flow: bool) -> None:
    user_data = await get_user(user_id)
    if not user_data:
        return
    if is_upgrade_flow:
        expiry_days = 31 if plan == "bronze" else 365
        level = "bronze" if plan == "bronze" else "gold"
        base_date = datetime.now().date()
        current_expiry_raw = str(user_data.get("subscription_expiry") or "").strip()
        if current_expiry_raw:
            try:
                current_expiry_date = datetime.strptime(current_expiry_raw[:10], "%Y-%m-%d").date()
                if current_expiry_date > base_date:
                    base_date = current_expiry_date
            except ValueError:
                pass
        expiry = (base_date + timedelta(days=expiry_days)).strftime("%Y-%m-%d")
        await approve_organizer(
            user_id,
            organizer_level=level,
            subscription_expiry=expiry,
        )
        await _promote_organizer_in_mandatory_group(user_id)
        updated_user_data = await get_user(user_id)
        await bot.send_message(
            chat_id=user_id,
            text=(
                "✅ *حساب لیدری شما با موفقیت فعال شد!*\n\n"
                "سیستم درآمدزایی و سطوح لیدری کوروشینگ به شرح زیر است:\n\n"
                "🥉 *سطح برنزی (شروع کار):* سهم شما ۵۰٪ از کل فروش بلیت‌هاست.\n\n"
                "🥈 *سطح نقره‌ای (پس از ۱۰ دورهمی موفق):* سهم شما به ۶۰٪ افزایش می‌یابد + دریافت تگ ویژه 🥈 در ربات.\n\n"
                "🥇 *سطح طلایی:* سهم شما به ۷۰٪ افزایش می‌یابد + میتینگ‌های شما همیشه در صدر لیست پین می‌شوند 🥇.\n"
                "(شرایط ارتقا به طلایی: کسب امتیاز بالای ۴.۵ و بیش از ۵۰ دورهمی موفق، *یا* خرید اشتراک VIP سالانه).\n\n"
                "💡 برای هرگونه سوال یا راهنمایی، می‌توانید از بخش *پشتیبانی/راهنما* با ادمین‌ها در ارتباط باشید."
            ),
            parse_mode="Markdown",
        )
        await bot.send_message(
            chat_id=user_id,
            text="منوی کاربری شما بروزرسانی شد 👇",
            reply_markup=get_dashboard_menu(updated_user_data),
        )
        return
    await update_organizer_application(user_id, application_status="pending_verification")
    ctx = dp.fsm.get_context(bot=bot, chat_id=user_id, user_id=user_id)
    await ctx.set_state(OrganizerVerification.waiting_for_id)
    await ctx.update_data(
        paid_plan=plan,
        paid_cost=900000 if plan == "bronze" else 10000000,
    )
    await bot.send_message(
        chat_id=user_id,
        text=(
            "✅ *پرداخت شما با موفقیت انجام شد!*\n"
            "برای فعال‌سازی نهایی حساب لیدری، نیاز به احراز هویت داریم.\n"
            "📸 لطفاً یک عکس واضح از *پشت و روی کارت ملی* خود در یک تصویر ارسال کنید:"
        ),
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data.startswith("buy_sub:"))
async def organizer_paid_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        plan = callback.data.split(":")[1]
    except Exception:
        await callback.answer("فرمت داده نامعتبر است", show_alert=True)
        return

    if plan not in {"bronze", "gold"}:
        await callback.answer("پلن نامعتبر است.", show_alert=True)
        return

    user_id = callback.from_user.id
    user_data = await get_user(user_id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    is_upgrade_flow = bool(user_data.get("is_organizer"))
    if user_data.get("application_status") not in {"pending_payment", "pending_verification"} and not is_upgrade_flow:
        await callback.answer("در حال حاضر امکان خرید اشتراک برای شما فعال نیست.", show_alert=True)
        return
    if is_upgrade_flow and plan != "gold":
        await callback.answer("برای ارتقا فقط پلن طلایی فعال است.", show_alert=True)
        return

    cost = 900000 if plan == "bronze" else 10000000
    wallet_balance = await get_wallet_balance(user_id)
    if wallet_balance >= cost:
        await update_wallet_balance(user_id, wallet_balance - cost)
        await callback.answer("هزینه از کیف پول کسر شد", show_alert=True)
        if callback.message:
            await callback.message.edit_reply_markup(reply_markup=None)
        await _finalize_subscription_after_gateway(user_id, plan, is_upgrade_flow)
        return
    if not zarinpal_provider:
        await callback.answer("درگاه پرداخت پیکربندی نشده است.", show_alert=True)
        return
    txn_id = await create_payment_transaction(
        user_id=user_id,
        amount_toman=cost,
        purpose="subscription_purchase",
        meta={"plan": plan, "is_upgrade_flow": is_upgrade_flow},
    )
    try:
        authority, pay_url = await zarinpal_provider.request_payment(
            amount_toman=cost,
            user_id=user_id,
            description=f"Kouroshing Subscription: {plan}",
            purpose="subscription_purchase",
            meta={"txn_id": txn_id, "plan": plan},
        )
        await attach_authority_to_payment(txn_id, authority)
    except Exception as e:
        await callback.answer("خطا در اتصال به درگاه پرداخت. لطفاً کمی بعد تلاش کنید.", show_alert=True)
        print(f"ZarinPal subscription request error: {e}")
        return
    if callback.message:
        await callback.message.answer(
            "💳 *لینک پرداخت اشتراک شما آماده است*\n"
            f"پلن: *{plan}*\n"
            f"مبلغ: *{cost:,} تومان*\n"
            f"{pay_url}",
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )
        await callback.message.edit_reply_markup(reply_markup=None)
    if callback.message:
        await callback.answer("لینک پرداخت ارسال شد ✅", show_alert=True)
    else:
        await callback.answer()


@dp.callback_query(F.data.startswith("approve_org:"))
async def approve_org_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        _, user_id_raw, plan = callback.data.split(":", maxsplit=2)
        user_id = int(user_id_raw)
    except Exception:
        await callback.answer("فرمت داده نامعتبر است.", show_alert=True)
        return
    if plan not in {"bronze", "gold"}:
        await callback.answer("پلن نامعتبر است.", show_alert=True)
        return
    user_data = await get_user(user_id)
    if not user_data or str(user_data.get("application_status") or "") != "pending_verification":
        await callback.answer("درخواست قابل تایید نیست یا قبلا پردازش شده است.", show_alert=True)
        return
    level = "bronze" if plan == "bronze" else "gold"
    expiry_days = 31 if level == "bronze" else 365
    expiry = (datetime.now().date() + timedelta(days=expiry_days)).strftime("%Y-%m-%d")
    await approve_organizer(user_id, organizer_level=level, subscription_expiry=expiry)
    await _promote_organizer_in_mandatory_group(user_id)
    await update_organizer_application(user_id, application_status="approved")
    try:
        await bot.send_message(
            chat_id=user_id,
            text="✅ مدارک شما تایید شد و حساب لیدری شما فعال شد. خوش آمدید! 🎉",
        )
    except Exception:
        pass
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("حساب لیدری فعال شد.", show_alert=True)


@dp.callback_query(F.data.startswith("reject_org:"))
async def reject_org_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        _, user_id_raw, cost_raw = callback.data.split(":", maxsplit=2)
        user_id = int(user_id_raw)
        cost = int(cost_raw)
    except Exception:
        await callback.answer("فرمت داده نامعتبر است.", show_alert=True)
        return
    user_data = await get_user(user_id)
    if not user_data or str(user_data.get("application_status") or "") != "pending_verification":
        await callback.answer("درخواست قابل رد نیست یا قبلا پردازش شده است.", show_alert=True)
        return
    current_balance = await get_wallet_balance(user_id)
    await update_wallet_balance(user_id, current_balance + max(0, cost))
    await update_organizer_application(user_id, application_status="none")
    try:
        await bot.send_message(
            chat_id=user_id,
            text="❌ متاسفانه مدارک شما تایید نشد. مبلغ پرداختی به کیف پول شما برگشت داده شد.",
        )
    except Exception:
        pass
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("درخواست رد شد و مبلغ عودت داده شد.", show_alert=True)

def main_menu(user: dict | None) -> ReplyKeyboardMarkup:
    buttons: list[list[KeyboardButton]] = [
        [KeyboardButton(text="🎟 مشاهده دورهمی‌ها")],
        [KeyboardButton(text="👤 پروفایل من"), KeyboardButton(text="💰 کیف پول")],
        [KeyboardButton(text="🛠 پشتیبانی/راهنما"), KeyboardButton(text="🔗 لینک گروه")],
        [KeyboardButton(text="🤝 دعوت دوستان و درآمدزایی")],
    ]
    if user and user.get("is_organizer"):
        buttons.insert(
            0,
            [KeyboardButton(text="➕ ثبت دورهمی جدید"), KeyboardButton(text="💼 داشبورد لیدر")],
        )
        level = str(user.get("organizer_level") or "bronze").lower()
        if level in {"bronze", "silver"}:
            buttons.append([KeyboardButton(text="👑 ارتقا به سطح طلایی (VIP)")])
    else:
        buttons.append([KeyboardButton(text="👑 درخواست ارتقا به حساب برگزارکننده")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

phone_keyboard = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="📱 ارسال شماره تماس", request_contact=True)]],
    resize_keyboard=True,
    one_time_keyboard=True,
)

register_phone_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="ارسال شماره تماس 📱", request_contact=True)],
        [KeyboardButton(text=BACK_TO_MENU_TEXT)],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

back_only_keyboard = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BACK_TO_MENU_TEXT)]],
    resize_keyboard=True,
    one_time_keyboard=True,
)

register_gender_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="مرد 👨"), KeyboardButton(text="زن 👩")],
        [KeyboardButton(text=BACK_TO_MENU_TEXT)],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

register_province_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="آذربایجان شرقی"), KeyboardButton(text="آذربایجان غربی"), KeyboardButton(text="اردبیل")],
        [KeyboardButton(text="اصفهان"), KeyboardButton(text="البرز"), KeyboardButton(text="ایلام")],
        [KeyboardButton(text="بوشهر"), KeyboardButton(text="تهران"), KeyboardButton(text="چهارمحال و بختیاری")],
        [KeyboardButton(text="خراسان جنوبی"), KeyboardButton(text="خراسان رضوی"), KeyboardButton(text="خراسان شمالی")],
        [KeyboardButton(text="خوزستان"), KeyboardButton(text="زنجان"), KeyboardButton(text="سمنان")],
        [KeyboardButton(text="سیستان و بلوچستان"), KeyboardButton(text="فارس"), KeyboardButton(text="قزوین")],
        [KeyboardButton(text="قم"), KeyboardButton(text="کردستان"), KeyboardButton(text="کرمان")],
        [KeyboardButton(text="کرمانشاه"), KeyboardButton(text="کهگیلویه و بویراحمد"), KeyboardButton(text="گلستان")],
        [KeyboardButton(text="گیلان"), KeyboardButton(text="لرستان"), KeyboardButton(text="مازندران")],
        [KeyboardButton(text="مرکزی"), KeyboardButton(text="هرمزگان"), KeyboardButton(text="همدان")],
        [KeyboardButton(text="یزد")],
        [KeyboardButton(text=BACK_TO_MENU_TEXT)],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

VALID_IRAN_PROVINCES: frozenset[str] = frozenset(
    {
        "آذربایجان شرقی",
        "آذربایجان غربی",
        "اردبیل",
        "اصفهان",
        "البرز",
        "ایلام",
        "بوشهر",
        "تهران",
        "چهارمحال و بختیاری",
        "خراسان جنوبی",
        "خراسان رضوی",
        "خراسان شمالی",
        "خوزستان",
        "زنجان",
        "سمنان",
        "سیستان و بلوچستان",
        "فارس",
        "قزوین",
        "قم",
        "کردستان",
        "کرمان",
        "کرمانشاه",
        "کهگیلویه و بویراحمد",
        "گلستان",
        "گیلان",
        "لرستان",
        "مازندران",
        "مرکزی",
        "هرمزگان",
        "همدان",
        "یزد",
    }
)

meetup_gender_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="هر دو")],
        [KeyboardButton(text="فقط آقایان")],
        [KeyboardButton(text="فقط بانوان")],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

IRAN_PROVINCES_ORDERED: tuple[str, ...] = (
    "آذربایجان شرقی",
    "آذربایجان غربی",
    "اردبیل",
    "اصفهان",
    "البرز",
    "ایلام",
    "بوشهر",
    "تهران",
    "چهارمحال و بختیاری",
    "خراسان جنوبی",
    "خراسان رضوی",
    "خراسان شمالی",
    "خوزستان",
    "زنجان",
    "سمنان",
    "سیستان و بلوچستان",
    "فارس",
    "قزوین",
    "قم",
    "کردستان",
    "کرمان",
    "کرمانشاه",
    "کهگیلویه و بویراحمد",
    "گلستان",
    "گیلان",
    "لرستان",
    "مازندران",
    "مرکزی",
    "هرمزگان",
    "همدان",
    "یزد",
)

MEETUP_AGE_LIMIT_OPTIONS: dict[str, str] = {
    "🔞 ۱۸ تا ۲۵ سال": "۱۸ تا ۲۵ سال",
    "🔞 ۲۶ تا ۳۹ سال": "۲۶ تا ۳۹ سال",
    "🔞 ۴۰ سال به بالا": "۴۰ سال به بالا",
    "🔞 بدون محدودیت": "بدون محدودیت",
}

meetup_age_limit_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="۱۸ تا ۲۵ سال"), KeyboardButton(text="۲۶ تا ۳۹ سال")],
        [KeyboardButton(text="۴۰ سال به بالا"), KeyboardButton(text="بدون محدودیت (فقط بالای ۱۸)")],
        [KeyboardButton(text=BACK_TO_MENU_TEXT)],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)

ORGANIZER_CONTRACT_TEXT = (
    "💎 به دنیای لیدرهای کوروشینگ خوش آمدید!\n"
    "آیا می‌خواهید فراتر از یک شرکت‌کننده باشید؟ در کوروشینگ، ما به شما قدرت می‌دهیم تا جامعه (Community) خود را بسازید، "
    "رویدادهای رویایی‌تان را برگزار کنید و از اشتیاق خود درآمدزایی کنید.\n\n"
    "🚀 مزایای لیدر شدن:\n"
    "• دسترسی به پنل مدیریت اختصاصی دورهمی.\n"
    "• سیستم پرداخت امن و تسویه حساب منظم.\n"
    "• جذب مخاطب هوشمند توسط پلتفرم ما.\n"
    "• شبکه تخصصی از لیدرهای حرفه‌ای.\n\n"
    "🏅 سطح‌های لیدری و کمیسیون:\n"
    "• Bronze: کمیسیون ۵۰٪\n"
    "• Silver: بعد از ۱۰ دورهمی، کمیسیون ۴۰٪\n"
    "• Gold (VIP): بعد از ۵۰ دورهمی/ویژه، کمیسیون ۳۰٪\n\n"
    "💳 پلن‌های اشتراک:\n"
    "• اشتراک ماهانه Bronze: ۹۰۰,۰۰۰ تومان\n"
    "• اشتراک سالانه Gold VIP: ۱۰,۰۰۰,۰۰۰ تومان\n\n"
    "⚖️ قوانین انضباطی:\n"
    "• احترام کامل به شرکت‌کنندگان و قوانین پلتفرم.\n"
    "• ممنوعیت هرگونه سوءاستفاده مالی یا اطلاعاتی.\n"
    "• مسئولیت‌پذیری در اجرای دقیق برنامه و زمان‌بندی.\n"
    "• در صورت تخلف، تعلیق یا لغو دائمی دسترسی لیدری.\n\n"
    "در صورت موافقت، روی دکمه زیر بزنید تا احراز هویت شروع شود."
)


class Register(StatesGroup):
    name = State()
    phone = State()
    age = State()
    gender = State()
    province = State()


class OrganizerApply(StatesGroup):
    id_front = State()
    id_back = State()
    waiting_for_video = State()
    waiting_for_payment = State()


class OrganizerVerification(StatesGroup):
    waiting_for_id = State()
    waiting_for_video = State()


class MeetupCreate(StatesGroup):
    waiting_for_photo = State()
    waiting_for_title = State()
    waiting_for_category = State()
    waiting_for_description = State()
    waiting_for_capacity = State()
    waiting_for_gender_pref = State()
    waiting_for_age_limit = State()
    waiting_for_area = State()
    waiting_for_datetime = State()
    waiting_for_price = State()


class CreateMeetup(StatesGroup):
    title = State()
    photo = State()
    waiting_for_start_date = State()
    waiting_for_end_date = State()
    time = State()
    waiting_for_end_time = State()
    category = State()
    area = State()
    capacity = State()
    waiting_for_gender_filter = State()
    waiting_for_price_mode = State()
    waiting_for_price_male = State()
    waiting_for_price_female = State()
    early_bird_price = State()
    early_bird_limit = State()
    regular_price = State()
    description = State()
    waiting_for_age_limit = State()
    waiting_for_province = State()
    exact_location = State()


class AdminProcess(StatesGroup):
    waiting_for_rejection_reason = State()
    waiting_for_withdraw_reject_reason = State()


class SupportStates(StatesGroup):
    waiting_for_ticket = State()
    waiting_for_report = State()


class WithdrawStates(StatesGroup):
    waiting_for_card = State()
    waiting_for_sheba = State()
    waiting_for_account_name = State()
    confirm_info = State()
    waiting_for_amount = State()


class WalletStates(StatesGroup):
    waiting_for_custom_amount = State()


class UserChatStates(StatesGroup):
    waiting_for_message = State()


class OrganizerReplyStates(StatesGroup):
    waiting_for_reply_message = State()


class AdminBroadcastStates(StatesGroup):
    waiting_for_content = State()


class TargetedBroadcastStates(StatesGroup):
    """فیلترشده پیام همگانی — فقط مدیر (BROADCAST_CEO_USER_ID)."""

    choosing_gender = State()
    choosing_status = State()
    choosing_age = State()
    waiting_content = State()
    confirming = State()


class CampaignStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_code = State()


class EditProfile(StatesGroup):
    full_name = State()
    age = State()
    province = State()
    gender = State()
    relationship_status = State()


class MeetupApprovalStates(StatesGroup):
    waiting_for_rejection_reason = State()


class ReviewStates(StatesGroup):
    waiting_for_comment = State()


class ReportStates(StatesGroup):
    waiting_for_report = State()


class WhisperStates(StatesGroup):
    waiting_for_text = State()


PROFILE_EDIT_INLINE = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="⚙️ ویرایش پروفایل", callback_data="edit_profile:menu")],
    ]
)

EDIT_PROFILE_FIELD_INLINE = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="تغییر نام", callback_data="edit_profile:name")],
        [InlineKeyboardButton(text="تغییر سن", callback_data="edit_profile:age")],
        [InlineKeyboardButton(text="تغییر استان", callback_data="edit_profile:province")],
        [InlineKeyboardButton(text="تغییر جنسیت", callback_data="edit_profile:gender")],
        [InlineKeyboardButton(text="💍 تغییر وضعیت رابطه", callback_data="edit_profile:rel_status")],
    ]
)

rel_status_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="سینگل 🕊"), KeyboardButton(text="در رابطه 💍")],
        [KeyboardButton(text="نامشخص 🤐")],
        [KeyboardButton(text=BACK_TO_MENU_TEXT)],
    ],
    resize_keyboard=True,
    one_time_keyboard=True,
)


def _next_achaemenid_level_progress(xp: int) -> tuple[int, str] | None:
    value = int(xp or 0)
    if value <= 50:
        return 51 - value, "👑 کمبوجیه (Cambyses)"
    if value <= 150:
        return 151 - value, "👑 داریوش (Darius)"
    if value <= 350:
        return 351 - value, "👑 خشایارشا (Xerxes)"
    if value <= 700:
        return 701 - value, "👑 کوروش بزرگ (Cyrus the Great)"
    return None


def build_profile_summary_markdown(user_data: dict, wallet_balance: int, xp: int) -> str:
    name = _strip_md_special(str(user_data.get("full_name") or "ثبت نشده"))
    rel_status = str(user_data.get("relationship_status") or "نامشخص")
    level_title = get_achaemenid_level(xp)
    profile_text = (
        "👤 *پروفایل کاربری*\n"
        "--------------------------------\n"
        f"🆔 نام شما: {name}\n"
        f"💍 وضعیت رابطه: {rel_status}\n"
        f"👑 سطح پادشاهی: {level_title}\n"
        f"✨ امتیاز تجربه (XP): {xp}\n"
        f"💰 موجودی کیف پول: {wallet_balance:,} تومان\n"
        "--------------------------------\n"
        "📈 با شرکت در هر دورهمی، ۲۰ امتیاز XP بگیرید و سطح پادشاهی خود را ارتقا دهید!"
    )
    next_progress = _next_achaemenid_level_progress(xp)
    if next_progress and next_progress[0] <= 10:
        remaining_xp, next_level_title = next_progress
        profile_text += f"\n\n💡 فقط {remaining_xp} امتیاز تا رسیدن به سطح {next_level_title} مانده است!"
    return profile_text


async def answer_profile_with_edit_button(message: Message, user_data: dict) -> None:
    if not message.from_user:
        return
    user_id = message.from_user.id
    wallet_balance = await get_wallet_balance(user_id)
    xp = await get_user_xp(user_id)
    await message.answer(
        build_profile_summary_markdown(user_data, wallet_balance, xp),
        parse_mode="Markdown",
        reply_markup=PROFILE_EDIT_INLINE,
    )


def get_dashboard_menu(user_data: dict | None) -> ReplyKeyboardMarkup:
    return main_menu(user_data)


async def check_subscription_status(user_id: int) -> bool:
    user_data = await get_user(user_id)
    if not user_data or not user_data.get("is_organizer"):
        return False

    expiry_date = str(user_data.get("subscription_expiry") or "").strip()
    if not expiry_date:
        return True

    # Keep date-only format for robust lexical compare in YYYY-MM-DD.
    normalized_expiry = expiry_date[:10]
    today_str = datetime.now().strftime("%Y-%m-%d")
    if today_str > normalized_expiry:
        await deactivate_organizer_subscription(user_id)
        await _demote_organizer_in_mandatory_group(user_id)
        try:
            await bot.send_message(
                chat_id=user_id,
                text=(
                    "⚠️ *توجه:* اشتراک لیدری شما به پایان رسیده است. برای ادامه فعالیت و ثبت دورهمی، "
                    "لطفاً از منوی اصلی اقدام به تمدید اشتراک کنید."
                ),
                parse_mode="Markdown",
            )
        except Exception:
            pass
        return False
    return True


async def handle_private_start_flow(
    message: Message,
    state: FSMContext,
) -> None:
    if not message.from_user:
        return

    campaign_code = None
    start_payload = parse_start_payload(message)
    if start_payload.startswith("cmp_"):
        campaign_code = start_payload.removeprefix("cmp_")
        await increment_campaign_click(campaign_code)

    referrer_id = parse_referral_id_from_start(message)

    user_data = await get_user(message.from_user.id)
    if user_data and user_data.get("is_registered"):
        await state.clear()
        await message.answer(
            "سلام! به پلتفرم دورهمی کوروشینگ در بله خوش آمدید ✌️",
            reply_markup=get_dashboard_menu(user_data),
        )
        return

    await state.clear()
    is_new_referral_user = False
    if (
        referrer_id is not None
        and message.from_user
        and referrer_id != message.from_user.id
        and await get_user(referrer_id)
    ):
        is_new_referral_user = True
        await add_user(
            user_id=message.from_user.id,
            username=message.from_user.username,
            invited_by=referrer_id,
            campaign_source=campaign_code,
        )
        await update_wallet_balance(message.from_user.id, 5000)
        await state.update_data(referrer_id=referrer_id, campaign_code=campaign_code)
        try:
            await bot.send_message(
                chat_id=referrer_id,
                text=(
                    "👤 *یک دوست جدید!*\n"
                    "یکی از دوستان شما با لینک شما به ربات پیوست. "
                    "به محض اینکه ایشان در اولین میتینگ شرکت کند، ۲۰,۰۰۰ تومان هدیه به شما تعلق می‌گیرد."
                ),
                parse_mode="Markdown",
            )
        except Exception:
            pass
        await message.answer(
            "👑 *به پایتخت دورهمی کوروشینگ خوش آمدی!*\n\n"
            "🎉 از اونجایی که توسط یکی از دوستانت به این پلتفرم دعوت شدی، **۵,۰۰۰ تومان هدیه** از سمت ما دریافت کردی "
            "که مستقیم به موجودی کیف پولت اضافه شد و همین الان می‌تونی برای خرید بلیت ازش استفاده کنی!\n\n"
            "💡 *یک خبر جذاب دیگه:* تو هم می‌تونی با دعوت از دوستات به دورهمی‌ها، بابت هر نفری که بلیت می‌خره "
            "**۲۰,۰۰۰ تومان** پولِ نقد مستقیم توی کیف پولت پاداش بگیری!\n\n"
            "👇 برای شروع پادشاهی و رزرو اولین دورهمی، از منوی زیر استفاده کن:",
            parse_mode="Markdown",
            reply_markup=get_dashboard_menu(await get_user(message.from_user.id)),
        )
    await state.set_state(Register.name)
    await state.update_data(campaign_code=campaign_code)
    if is_new_referral_user:
        await message.answer(
            "برای تکمیل ثبت‌نام، لطفاً *نام خود را وارد کنید*.",
            parse_mode="Markdown",
            reply_markup=back_only_keyboard,
        )
        return
    await message.answer(
        "خوش آمدید! لطفاً برای شروع، *نام خود را وارد کنید*.\n\n"
        "💡 *راهنمای سریع:* برای مشاهده دکمه‌ها و گزینه‌ها، از دکمه «چهار مربع» یا «کیبورد» "
        "در کنار آیکون ویس (پایین سمت راست) استفاده کنید.",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(CommandStart())
async def start_handler(message: Message, state: FSMContext) -> None:
    if message.chat.type != ChatType.PRIVATE:
        return
    start_payload = parse_start_payload(message)

    if start_payload.startswith("whisper_"):
        raw_tid = start_payload.removeprefix("whisper_").strip()
        if not raw_tid.isdigit():
            await message.answer("لینک نجوا نامعتبر است.")
            return
        target_id = int(raw_tid)
        if not message.from_user:
            return
        if target_id == message.from_user.id:
            await message.answer("نمی‌توانی به خودت نجوا بفرستی 😉")
            return
        user_data = await get_user(message.from_user.id)
        if not user_data or not user_data.get("is_registered"):
            await message.answer(
                "برای ارسال نجوا ابتدا ثبت‌نام خود را در ربات تکمیل کنید و سپس دوباره این لینک را باز کنید.",
            )
            return
        await state.clear()
        await state.set_state(WhisperStates.waiting_for_text)
        await state.update_data(whisper_target_id=target_id)
        await message.answer(
            "🤫 *نجوای محرمانه*\n\n"
            "متن نجوای خود را در همین چت بنویسید.\n"
            "⚠️ با ارسال متن، **۱ XP** از حساب شما کسر می‌شود.\n\n"
            "برای انصراف، از دکمهٔ بازگشت به منوی اصلی استفاده کنید.",
            parse_mode="Markdown",
            reply_markup=back_only_keyboard,
        )
        return

    await state.clear()
    if start_payload == "show_list" or "show_list" in (message.text or ""):
        await send_active_cities_ui(message)
        return
    if start_payload.startswith("meetup_"):
        raw_mid = start_payload.removeprefix("meetup_").strip()
        if not raw_mid.isdigit():
            await message.answer("لینک رزرو نامعتبر است. لطفاً دوباره از بنر گروه اقدام کنید.")
            return
        meetup_id = int(raw_mid)
        user_data = await get_user(message.from_user.id)
        if not user_data or not int(user_data.get("is_registered") or 0):
            await message.answer(
                "⚠️ شما هنوز احراز هویت نکرده‌اید. لطفا ابتدا از طریق پی‌وی ربات مشخصات خود را ثبت کنید."
            )
            return
        if not is_user_fully_registered(user_data):
            await message.answer(
                "⚠️ برای رزرو و پرداخت، ابتدا پروفایل خود را در همین ربات تکمیل کنید؛ سپس دوباره همین لینک را باز کنید."
            )
            return
        found = await send_deep_link_meetup_view(message, meetup_id)
        if not found:
            await message.answer(
                "این دورهمی در حال حاضر در دسترس نیست یا منتشر نشده است. می‌توانید از منوی «مشاهده دورهمی‌ها» گزینه‌های فعال را ببینید.",
                parse_mode="Markdown",
            )
        return
    if start_payload.startswith("view_m_") or "view_m_" in (message.text or ""):
        deep_meetup_id = parse_view_meetup_id_from_start(message)
        if deep_meetup_id is None:
            await message.answer("این دورهمی منقضی شده، اما بقیه لیست رو ببین:", parse_mode="Markdown")
            await send_active_cities_ui(message)
            return
        found = await send_deep_link_meetup_view(message, deep_meetup_id)
        if not found:
            await message.answer("این دورهمی منقضی شده، اما بقیه لیست رو ببین:", parse_mode="Markdown")
            await send_active_cities_ui(message)
        return
    await handle_private_start_flow(message, state)


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.reply_to_message,
    F.text,
    NotReservedGroupReplyCommandFilter(),
)
async def group_whisper_trigger_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    if not _is_whisper_group_trigger(message.text):
        return
    replied = message.reply_to_message
    if not replied or not replied.from_user or replied.from_user.is_bot:
        await message.reply("برای نجوا باید روی پیام یک کاربر واقعی ریپلای کنی.")
        return
    target_id = replied.from_user.id
    if target_id == message.from_user.id:
        await message.reply("نمی‌توانی به خودت نجوا بفرستی 😉")
        return
    me = await bot.get_me()
    uname = (me.username or BOT_USERNAME).lstrip("@")
    deep_link = f"https://ble.ir/{uname}?start=whisper_{target_id}"
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🤫 ادامهٔ نجوا در پی‌وی ربات", url=deep_link)],
        ]
    )
    await message.reply_to_message.reply(
        "🤫 برای نوشتن نجوای مخفی، روی دکمهٔ زیر بزن و در پی‌وی ربات متن را بفرست.\n"
        "⚠️ *۱ XP* از فرستنده هنگام ارسال متن کسر می‌شود.",
        parse_mode="Markdown",
        reply_markup=kb,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    StateFilter(WhisperStates.waiting_for_text),
    F.text,
)
async def whisper_waiting_text_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer(
            "ارسال نجوا لغو شد.",
            reply_markup=get_dashboard_menu(ud),
        )
        return

    body = (message.text or "").strip()
    if not body:
        await message.answer("لطفاً متن نجوای خود را بنویسید.")
        return
    if len(body) > 1000:
        body = body[:1000]

    data = await state.get_data()
    raw_tid = data.get("whisper_target_id")
    try:
        target_id = int(raw_tid)
    except (TypeError, ValueError):
        await state.clear()
        await message.answer("خطا: مقصد نجوا نامعتبر بود. لینک را دوباره از گروه باز کنید.")
        return

    user_data = await get_user(message.from_user.id)
    current_xp = int((user_data or {}).get("xp") or 0)
    if current_xp < 1:
        await message.answer(
            "❌ برای ارسال نجوا به حداقل **۱ XP** نیاز دارید.",
            parse_mode="Markdown",
        )
        return

    await add_user_xp(message.from_user.id, -1)
    whisper_id = await create_whisper(message.from_user.id, target_id, body)
    await state.clear()

    target_row = await get_user(target_id)
    target_data = target_row
    sender_label = _strip_md_special(
        await _whisper_announcement_display_name(message.from_user.id, user_data, message.from_user)
    )
    target_name = _strip_md_special(
        await _whisper_announcement_display_name(target_id, target_row, None)
    )
    sender_name = sender_label

    target_username = target_data.get("username") if target_data else None
    raw_target_username = str(target_username or "").strip().lstrip("@")
    target_tag = f"@{raw_target_username}" if raw_target_username else f"**{target_name}**"

    announcement_text = (
        f"🤫 **یک نجوای محرمانه!**\n\n"
        f"📬 از طرف: {sender_name}\n"
        f"🎯 برای: {target_tag}"
    )
    announce_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="👁 مشاهده نجوا (۱ XP)",
                    callback_data=f"read_whisper:{whisper_id}",
                )
            ]
        ]
    )
    try:
        await bot.send_message(
            chat_id=MANDATORY_GROUP_ID,
            text=announcement_text,
            parse_mode="Markdown",
            reply_markup=announce_kb,
        )
    except Exception as e:
        print(f"Whisper group announcement failed: {e}")

    ud_after = await get_user(message.from_user.id)
    await message.answer(
        "✅ نجوای شما ثبت شد و در گروه اعلام شد.\n💎 ۱ XP از حساب شما کسر شد.",
        reply_markup=get_dashboard_menu(ud_after),
    )


@dp.callback_query(F.data.startswith("read_whisper:"))
async def read_whisper_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.from_user:
        await callback.answer()
        return
    try:
        whisper_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return

    if callback.message and callback.message.chat.type not in {ChatType.GROUP, ChatType.SUPERGROUP}:
        await callback.answer("این دکمه فقط در گروه قابل استفاده است.", show_alert=True)
        return

    row = await get_whisper(whisper_id)
    if not row:
        await callback.answer("این نجوا یافت نشد.", show_alert=True)
        return

    receiver_id = int(row.get("receiver_id") or 0)
    if callback.from_user.id != receiver_id:
        await callback.answer("❌ فضولی موقوف! این پیام برای تو نیست.", show_alert=True)
        return

    secret = str(row.get("message_text") or "")
    is_read = int(row.get("is_read") or 0)

    if is_read == 0:
        rx_data = await get_user(receiver_id)
        rx_xp = int((rx_data or {}).get("xp") or 0)
        if rx_xp < 1:
            await callback.answer(
                "برای خواندن نجوا به حداقل ۱ XP نیاز دارید.",
                show_alert=True,
            )
            return
        await add_user_xp(receiver_id, -1)
        await mark_whisper_as_read(whisper_id)
        await callback.answer(_whisper_alert_text(secret), show_alert=True)
    else:
        await callback.answer(_whisper_alert_text(secret), show_alert=True)


@dp.message(Command("fix_dates"))
async def fix_dates_handler(message: Message) -> None:
    try:
        uid = message.from_user.id if message.from_user else "unknown"
        print(f"DEBUG: /fix_dates triggered by user {uid}")

        def _fix_dates() -> int:
            updated_count = 0
            now_iso = datetime.now().isoformat()
            with sqlite3.connect(DB_PATH) as db:
                columns = {row[1] for row in db.execute("PRAGMA table_info(users)").fetchall()}
                if "registered_at" not in columns:
                    db.execute("ALTER TABLE users ADD COLUMN registered_at TEXT")

                rows = db.execute(
                    """
                    SELECT user_id, full_name, gender, is_registered, registered_at
                    FROM users
                    """
                ).fetchall()
                for row in rows:
                    user_id = int(row[0])
                    full_name = str(row[1] or "").strip()
                    gender = str(row[2] or "").strip()
                    is_registered = bool(row[3])
                    registered_at = row[4]

                    is_authenticated = bool(is_registered and full_name and gender)
                    missing_date = registered_at is None or str(registered_at).strip() == ""
                    if is_authenticated and missing_date:
                        db.execute(
                            "UPDATE users SET registered_at = ? WHERE user_id = ?",
                            (now_iso, user_id),
                        )
                        updated_count += 1

                db.commit()
            return updated_count

        updated_count = await asyncio.to_thread(_fix_dates)

        await message.reply(
            f"✅ عملیات موفق! تاریخ ثبت‌نام برای {updated_count} کاربر قدیمی روی همین لحظه تنظیم شد."
        )
    except Exception as e:
        print(f"❌ Error in fix_dates: {e}")
        await message.reply(f"❌ یک خطای سروری رخ داد:\n{e}")


@dp.message(Command("godmode"))
async def godmode_diagnostic(message: Message) -> None:
    if not message.from_user:
        return
    if message.from_user.id != 1002489873:
        return

    user_data = await get_user(message.from_user.id)
    if not user_data:
        return

    current_xp = int((user_data.get("xp") or 0))
    await add_user_xp(message.from_user.id, 1_000_000 - current_xp)

    await message.reply(
        "👑 کد تقلب با موفقیت فعال شد!\n\n💰 مقدار ۱,۰۰۰,۰۰۰ امتیاز (XP) به حساب مدیرعامل واریز شد. الان می‌تونی کل گروه رو بخری! 😎"
    )


@dp.message(Command("ceo_mode"))
async def ceo_organizer_activation_handler(message: Message) -> None:
    if not message.from_user:
        return

    user_id = message.from_user.id

    # CRITICAL SECURITY: Only the CEO (Super-Admin) can run this
    if user_id != 1002489873:
        await message.reply("❌ شما دسترسی به این بخش را ندارید.")
        return

    user_data = await get_user(user_id)

    if not user_data or not user_data.get("is_registered"):
        await message.reply("❌ مدیرعامل عزیز، لطفاً ابتدا با /start در ربات ثبت‌نام اولیه را انجام دهید.")
        return

    # Set expiry date to 100 years from now (Permanent)
    expiry_date = (datetime.now() + timedelta(days=36500)).strftime("%Y-%m-%d")

    # 1. Update database to make him a Gold Organizer
    await approve_organizer(
        user_id=user_id,
        organizer_level="gold",
        subscription_expiry=expiry_date,
    )

    # 2. Update application status to approved
    await update_organizer_application(user_id, application_status="approved")

    # 3. Promote him in the main group
    await _promote_organizer_in_mandatory_group(user_id)

    # Refresh user data to get the new menu
    updated_user_data = await get_user(user_id)

    await message.answer(
        "👑 **CEO MODE ACTIVATED** 👑\n\n"
        "حساب کاربری شما با موفقیت به **برگزارکننده طلایی (VIP) دائمی** ارتقا یافت.\n"
        "اعتبار اشتراک: مادام‌العمر (۱۰۰ سال)! 😎\n\n"
        "منوی لیدری برای شما فعال شد. بریم برای ساخت اولین ایونت امپراتور!",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(updated_user_data),
    )


@dp.message(F.chat.type == ChatType.PRIVATE, Command("new_meetup"))
async def new_meetup_start_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if not await check_subscription_status(message.from_user.id):
        return
    user_data = await get_user(message.from_user.id)
    if not user_data or not user_data.get("is_organizer"):
        await message.answer(
            "❌ دسترسی غیرمجاز! این بخش فقط برای برگزارکنندگان (لیدرهای) تایید شده فعال است.",
            reply_markup=main_menu(user_data),
        )
        await state.clear()
        return
    await state.set_state(CreateMeetup.title)
    await message.answer(
        "*ایجاد دورهمی جدید*\nلطفاً عنوان دورهمی را وارد کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data.startswith("approve_m:"))
async def approve_meetup_callback(callback: CallbackQuery) -> None:
    if not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("شناسه درخواست نامعتبر است.", show_alert=True)
        return

    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("این درخواست پیدا نشد.", show_alert=True)
        return

    await update_meetup_status(meetup_id, "active")
    if callback.message:
        await callback.message.edit_text("این دورهمی تایید و منتشر شد ✅")

    organizer_id = meetup.get("organizer_id")
    title = meetup.get("title", "")
    organizer = await get_user(int(organizer_id or 0))
    organizer_profile = sanitize_user_profile(organizer, fallback_name="نامشخص")
    organizer_name = organizer_profile.get("full_name") or "نامشخص"
    caption = build_meetup_detail_caption(meetup, organizer_name=organizer_name)
    photo_id = meetup.get("photo_id")
    group_detail_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎫 رزرو و مشاهده جزئیات",
                    url=f"https://ble.ir/kouroshing_bot?start=view_m_{meetup_id}",
                )
            ]
        ]
    )

    try:
        if photo_id:
            group_msg = await bot.send_photo(
                chat_id=MANDATORY_GROUP_ID,
                photo=photo_id,
                caption=caption,
                parse_mode="Markdown",
                reply_markup=group_detail_keyboard,
            )
        else:
            group_msg = await bot.send_message(
                chat_id=MANDATORY_GROUP_ID,
                text=caption,
                parse_mode="Markdown",
                reply_markup=group_detail_keyboard,
            )
        await bot.pin_chat_message(
            chat_id=MANDATORY_GROUP_ID,
            message_id=group_msg.message_id,
        )
    except Exception:
        pass

    province_name = str(meetup.get("province") or "").strip()

    def _users_by_province() -> list[int]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                """
                SELECT user_id
                FROM users
                WHERE is_registered = 1 AND province = ?
                """,
                (province_name,),
            ).fetchall()
            return [int(row[0]) for row in rows]

    user_ids = await asyncio.to_thread(_users_by_province)
    datetime_str = str(meetup.get("datetime_str") or "").strip()
    start_time = _strip_md_special(datetime_str.split(" ", maxsplit=1)[-1] if datetime_str else "نامشخص")
    end_time = _strip_md_special(str(meetup.get("end_time") or "نامشخص"))
    start_date = _strip_md_special(str(meetup.get("start_date") or (datetime_str.split(" ", maxsplit=1)[0] if datetime_str else "")))
    end_date = _strip_md_special(str(meetup.get("end_date") or start_date))
    date_period_text = (
        f"تاریخ: {start_date}" if start_date == end_date else f"🗓 دوره: از {start_date} تا {end_date}"
    )
    broadcast_text = (
        "🔥 *دورهمی جدید در استان شما!*\n"
        f"🔖 نام دورهمی: {_strip_md_special(str(meetup.get('title') or ''))}\n"
        f"📍 *استان:* {_strip_md_special(str(meetup.get('province') or 'نامشخص'))}\n"
        f"📍 محل برگزاری: {_strip_md_special(str(meetup.get('area') or meetup.get('province') or ''))}\n"
        f"🔞 *رده سنی:* {_strip_md_special(str(meetup.get('age_limit') or 'بدون محدودیت (فقط بالای ۱۸)'))}\n"
        f"📅 {date_period_text}\n"
        f"🕒 زمان: از {start_time} تا {end_time}\n"
        "--------------------------------\n"
        "👇 همین حالا برای مشاهده جزئیات و رزرو کلیک کنید:"
    )
    broadcast_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="مشاهده دورهمی",
                    url=f"https://ble.ir/kouroshing_bot?start=view_m_{meetup_id}",
                )
            ]
        ]
    )
    for uid in user_ids:
        try:
            await bot.send_message(
                chat_id=uid,
                text=broadcast_text,
                parse_mode="Markdown",
                reply_markup=broadcast_kb,
            )
            await asyncio.sleep(0.05)
        except Exception:
            continue

    if organizer_id:
        try:
            await bot.send_message(
                chat_id=organizer_id,
                text="✅ تبریک! دورهمی شما تایید و به کاربران منطقه اطلاع‌رسانی شد.",
            )
        except Exception:
            pass

    await callback.answer("درخواست تایید شد ✅")


@dp.callback_query(F.data.startswith("reject_m:"))
async def reject_meetup_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("شناسه درخواست نامعتبر است.", show_alert=True)
        return

    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("این درخواست پیدا نشد.", show_alert=True)
        return

    await state.set_state(MeetupApprovalStates.waiting_for_rejection_reason)
    await state.update_data(
        meetup_id=meetup_id,
        admin_chat_id=callback.message.chat.id if callback.message else None,
        admin_message_id=callback.message.message_id if callback.message else None,
    )
    await callback.answer("علت رد را ارسال کنید.")
    if callback.message:
        await callback.message.answer("لطفا علت رد درخواست را بنویسید:")


async def _process_ticket_purchase(callback: CallbackQuery, meetup_id: int) -> None:
    if not callback.from_user:
        await callback.answer()
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("این دورهمی یافت نشد.", show_alert=True)
        return
    buyer_profile = await get_user(callback.from_user.id)
    if is_user_under_18(buyer_profile):
        await callback.answer("⚠️ این دورهمی برای سن شما مناسب نیست.", show_alert=True)
        return

    if int(meetup.get("gender_balance_required") or 0) == 1:
        user_data = await get_user(callback.from_user.id)
        user_gender = str((user_data or {}).get("gender") or "").strip()
        if not user_gender:
            await callback.answer(
                "❌ لطفاً ابتدا پروفایل خود را تکمیل کرده و جنسیت را ثبت کنید.",
                show_alert=True,
            )
            return

        capacity = int(meetup.get("capacity") or 0)
        allowed_limit = capacity // 2

        def _count_same_gender_registrations() -> int:
            with sqlite3.connect(DB_PATH) as db:
                row = db.execute(
                    """
                    SELECT COUNT(*)
                    FROM registrations r
                    INNER JOIN users u ON u.user_id = r.user_id
                    WHERE r.meetup_id = ? AND COALESCE(u.gender, '') = ?
                    """,
                    (meetup_id, user_gender),
                ).fetchone()
                return int(row[0]) if row and row[0] is not None else 0

        current_gender_count = await asyncio.to_thread(_count_same_gender_registrations)
        if current_gender_count >= allowed_limit:
            await callback.answer(
                "❌ ظرفیت مجاز برای جنسیت شما در این دورهمی تکمیل شده است.",
                show_alert=True,
            )
            return

    result = await book_meetup_ticket(
        user_id=callback.from_user.id,
        meetup_id=meetup_id,
        referrer_reward=20_000,
    )
    if not result.get("ok"):
        reason = result.get("reason")
        if reason == "insufficient":
            shortage = int(result.get("diff") or 0)
            payment_amount = max(shortage, 50_000)
            current_balance = await get_wallet_balance(callback.from_user.id)
            ticket_price = max(0, current_balance + shortage)
            if not zarinpal_provider:
                await callback.answer("درگاه پرداخت پیکربندی نشده است.", show_alert=True)
                return
            txn_id = await create_payment_transaction(
                user_id=callback.from_user.id,
                amount_toman=payment_amount,
                purpose="wallet_charge",
                meta={
                    "source": "ticket_purchase_insufficient",
                    "meetup_id": meetup_id,
                    "shortage": shortage,
                },
            )
            try:
                authority, pay_url = await zarinpal_provider.request_payment(
                    amount_toman=payment_amount,
                    user_id=callback.from_user.id,
                    description="Kouroshing wallet charge (ticket shortage)",
                    purpose="wallet_charge",
                    meta={"txn_id": txn_id, "meetup_id": meetup_id},
                )
                await attach_authority_to_payment(txn_id, authority)
            except Exception as e:
                await callback.answer("خطا در ایجاد لینک پرداخت. لطفاً مجدداً تلاش کنید.", show_alert=True)
                print(f"ZarinPal ticket shortage request error: {e}")
                return
            await bot.send_message(
                chat_id=callback.from_user.id,
                text=(
                    "⚠️ **موجودی کیف پول شما کافی نیست!**\n"
                    "--------------------------------\n"
                    f"💰 بهای بلیت: {ticket_price:,} تومان\n"
                    f"💳 موجودی فعلی: {current_balance:,} تومان\n"
                    f"🔻 کسری مورد نیاز: {shortage:,} تومان\n"
                    "--------------------------------\n"
                    "✨ برای راحتی شما، لینک پرداخت مستقیم ساخته شد.\n"
                    "**(نکته: طبق قوانین، حداقل مبلغ شارژ ۵۰,۰۰۰ تومان است)**\n\n"
                    "👇 همین حالا مابقی را شارژ کنید و بلیت خود را نهایی کنید:\n"
                    f"[لینک پرداخت زرین‌پال]({pay_url})"
                ),
                parse_mode="Markdown",
                disable_web_page_preview=True,
            )
            await callback.answer("لینک پرداخت مستقیم ارسال شد ✅", show_alert=True)
            return
        if reason == "already_joined":
            await callback.answer("شما قبلاً این بلیت را خریده‌اید.", show_alert=True)
            return
        if reason == "self_event":
            await callback.answer("❌ برگزارکننده نمی‌تواند برای دورهمی خودش بلیت بخرد.", show_alert=True)
            return
        if reason == "full":
            await callback.answer("ظرفیت این دورهمی تکمیل شده است.", show_alert=True)
            return
        if reason == "expired":
            await callback.answer("زمان رزرو این دورهمی به پایان رسیده است.", show_alert=True)
            return
        await callback.answer("این دورهمی در دسترس نیست.", show_alert=True)
        return
    charged = int(result.get("charged_price") or 0)
    title = _strip_md_special(str(result.get("title") or ""))
    await callback.answer(f"✅ خرید بلیت انجام شد.\nمبلغ پرداختی: {charged:,} تومان", show_alert=True)
    meetup = await get_meetup_by_id(meetup_id)
    exact_location = _strip_md_special(str((meetup or {}).get("exact_location") or "آدرس هنوز توسط برگزارکننده ثبت نشده است."))
    await bot.send_message(
        chat_id=callback.from_user.id,
        text=(
            "🎟 *بلیت شما صادر شد!*\n"
            f"✅ رزرو شما برای دورهمی '{title}' با موفقیت انجام شد.\n\n"
            "📍 *آدرس دقیق محل برگزاری:*\n"
            f"{exact_location}\n\n"
            "💡 شما می‌توانید از طریق بخش جزئیات دورهمی، با برگزارکننده در ارتباط باشید."
        ),
        parse_mode="Markdown",
    )
    invite_link = f"https://ble.ir/{BOT_USERNAME}?start=ref_{callback.from_user.id}"
    await bot.send_message(
        chat_id=callback.from_user.id,
        text=(
            "🎯 *با دوستانت پادشاهی کن!*\n"
            "دوست داری با رفیقت بیای این دورهمی؟ لینک زیر رو براش بفرست تا با هم بیاید:\n\n"
            "🎁 **هدیه دوستت:** ۵,۰۰۰ تومان تخفیف روی خرید بلیت.\n"
            "💰 **پاداش شما:** ۲۰,۰۰۰ تومان واریز مستقیم به کیف پولت (به محض ثبت‌نام دوستت).\n\n"
            "🔗 لینک اختصاصی شما برای دعوت:\n"
            f"`{invite_link}`"
        ),
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )
    organizer_id = int(result.get("organizer_id") or 0)
    if organizer_id:
        try:
            await bot.send_message(
                chat_id=organizer_id,
                text=f"✅ یک نفر بلیت دورهمی '{title}' را خرید!",
            )
        except Exception:
            pass
    try:
        buyer_data = await get_user(callback.from_user.id)
        buyer_profile = sanitize_user_profile(
            buyer_data,
            fallback_name=callback.from_user.full_name or "کاربر",
        )
        buyer_name = str(buyer_profile.get("full_name") or "کاربر")
        king_title = str(buyer_profile.get("king_title") or get_achaemenid_level(0))
        current_participants_count = await get_meetup_paid_registrations_count(meetup_id)
        total_capacity = int((meetup or {}).get("capacity") or 0)
        remaining_slots = max(0, total_capacity - current_participants_count)
        participants = await get_paid_registration_user_ids(meetup_id)

        def _fetch_participant_names(user_ids: list[int]) -> list[str]:
            if not user_ids:
                return []
            placeholders = ",".join(["?"] * len(user_ids))
            with sqlite3.connect(DB_PATH) as db:
                rows = db.execute(
                    f"""
                    SELECT COALESCE(full_name, username, 'کاربر') AS name
                    FROM users
                    WHERE user_id IN ({placeholders})
                    """,
                    tuple(user_ids),
                ).fetchall()
                return [_strip_md_special(str(row[0] or "کاربر")) for row in rows]

        participant_names = await asyncio.to_thread(_fetch_participant_names, participants)
        participant_lines = [f"{idx}. {name}" for idx, name in enumerate(participant_names, start=1)]
        participants_section = (
            "\n\n👥 **لیست شرکت‌کنندگان:**\n" + "\n".join(participant_lines)
            if participant_lines
            else "\n\n👥 **لیست شرکت‌کنندگان:**\nهنوز کسی ثبت‌نام نکرده است."
        )
        public_text = (
            "🚩 *رزرو جدید ثبت شد!*\n"
            "--------------------------------\n"
            f"👤 نام: {buyer_name}\n"
            f"👑 رتبه پادشاهی: {king_title}\n"
            f"🗓 ایونت: **{title}**\n"
            f"⚠️ *فقط {remaining_slots} جایگاه باقی‌مانده است!*"
            f"{participants_section}"
        )
        public_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🎫 مشاهده و رزرو بلیت",
                        url=f"https://ble.ir/{BOT_USERNAME}?start=meetup_{meetup_id}",
                    )
                ]
            ]
        )
        await bot.send_message(
            chat_id=MANDATORY_GROUP_ID,
            text=public_text,
            parse_mode="Markdown",
            reply_markup=public_kb,
        )
    except Exception as e:
        print(f"Error building public registration notification for user {callback.from_user.id}: {e}")
    referrer_id = int(result.get("referrer_id") or 0)
    buyer_data_for_admin: dict[str, Any] | None = None
    try:
        buyer_data_for_admin = await get_user(callback.from_user.id)
        buyer_profile_for_admin = sanitize_user_profile(
            buyer_data_for_admin,
            fallback_name=callback.from_user.full_name or "کاربر",
        )
        organizer_name = "نامشخص"
        organizer_id = _safe_int((meetup or {}).get("organizer_id"), 0)
        if organizer_id > 0:
            organizer_row = await get_user(organizer_id)
            organizer_name = _strip_md_special(str((organizer_row or {}).get("full_name") or "نامشخص"))
        current_time = datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d %H:%M")
        print(
            f"DEBUG: Processing meetup for user {callback.from_user.id}. "
            f"Data: {buyer_data_for_admin}"
        )
        buyer_tag = _admin_user_tag_from_telegram(callback.from_user)
        admin_text = (
            "👁‍🗨 *گزارش ثبت‌نام جدید*\n"
            f"👤 *کاربر:* {_strip_md_special(str(buyer_profile_for_admin.get('full_name') or 'کاربر'))} | {buyer_tag} (`{callback.from_user.id}`)\n"
            f"🎟 *دورهمی:* {_strip_md_special(title)} (ID: `{meetup_id}`)\n"
            f"👑 *برگزارکننده:* {_strip_md_special(organizer_name)}\n"
            f"💰 *مبلغ پرداختی:* {charged:,} تومان\n"
            f"⏰ *زمان ثبت‌نام:* {current_time}"
        )
    except Exception as e:
        print(
            f"Error constructing admin notification for user {callback.from_user.id}: {e}. "
            f"Raw user data: {buyer_data_for_admin}"
        )
        admin_text = ""
    if admin_text and MONITORING_GROUP_ID != 0:
        try:
            await bot.send_message(
                chat_id=MONITORING_GROUP_ID,
                text=admin_text,
                parse_mode="Markdown",
            )
        except Exception as e:
            print(f"Error sending monitoring registration notification for user {callback.from_user.id}: {e}")
    if referrer_id and bool(result.get("referral_reward_paid_now")):
        try:
            await bot.send_message(
                chat_id=referrer_id,
                text="🎉 تبریک! رفیقی که با لینک شما دعوت شده بود، بلیط میتینگ رو خرید.\n\n🎁 مبلغ ۲۰,۰۰۰ تومان به کیف پولت و ۲۰ امتیاز (XP) به حسابت اضافه شد! 🪙",
            )
        except Exception:
            pass


@dp.callback_query(F.data.startswith("join_meetup_"))
async def join_meetup_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    if callback.message and callback.message.chat.type != ChatType.PRIVATE:
        await callback.answer(
            "برای رزرو و پرداخت، لطفاً از لینک «رزرو و مشاهده جزئیات» در پی‌وی ربات استفاده کنید.",
            show_alert=True,
        )
        return
    suffix = callback.data.removeprefix("join_meetup_")
    try:
        meetup_id = int(suffix)
    except ValueError:
        await callback.answer()
        return
    await _process_ticket_purchase(callback, meetup_id)


@dp.callback_query(F.data.startswith("my_meetup_view:"))
async def my_meetup_view_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer()
        return
    if not await user_has_meetup_registration(callback.from_user.id, meetup_id):
        await callback.answer("دسترسی نامعتبر.", show_alert=True)
        return
    await callback.answer()
    await send_meetup_detail_to_chat(
        chat_id=callback.message.chat.id,
        user_id=callback.from_user.id,
        meetup_id=meetup_id,
        full_name_override=callback.from_user.full_name,
    )


@dp.callback_query(F.data.startswith("cancel_meetup:"))
async def cancel_meetup_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    if not await user_has_meetup_registration(callback.from_user.id, meetup_id):
        await callback.answer("رزرو فعالی برای این دورهمی ندارید.", show_alert=True)
        return
    confirm_text = (
        "⚠️ **قوانین لغو بلیت پلتفرم کوروشینگ**\n"
        "-----------------------------------------\n"
        "• لغو بلیت فقط تا **۴۸ ساعت** قبل از شروع رویداد امکان‌پذیر است.\n"
        "• مبلغ قابل بازگشت: **۵۰٪ از هزینه پرداختی**.\n"
        "• ۵۰٪ باقیمانده به عنوان جریمه کنسلی متعلق به پلتفرم است.\n\n"
        "آیا از لغو بلیت اطمینان دارید؟"
    )
    confirm_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید لغو بلیت", callback_data=f"confirm_cancel_meetup:{meetup_id}")],
            [InlineKeyboardButton(text="🔙 انصراف", callback_data="cancel_ticket_abort")],
        ]
    )
    await callback.answer()
    await callback.message.answer(confirm_text, parse_mode="Markdown", reply_markup=confirm_kb)


@dp.callback_query(F.data == "cancel_ticket_abort")
async def cancel_ticket_abort_callback(callback: CallbackQuery) -> None:
    await callback.answer("لغو عملیات انجام شد.", show_alert=True)


@dp.callback_query(F.data.startswith("confirm_cancel_meetup:"))
async def confirm_cancel_meetup_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    if not await user_has_meetup_registration(callback.from_user.id, meetup_id):
        await callback.answer("رزرو فعالی برای این دورهمی ندارید.", show_alert=True)
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return
    meetup_dt = parse_jalali_datetime(str(meetup.get("datetime_str", "")))
    if not meetup_dt:
        await callback.answer("زمان شروع دورهمی نامعتبر است.", show_alert=True)
        return
    start_at = meetup_dt.replace(tzinfo=TEHRAN_TZ)
    now_j = jdatetime.datetime.now()
    now_g = now_j.togregorian()
    now_tehran = datetime(
        now_g.year,
        now_g.month,
        now_g.day,
        now_g.hour,
        now_g.minute,
        now_g.second,
        tzinfo=TEHRAN_TZ,
    )
    if start_at - now_tehran < timedelta(hours=48):
        await callback.answer("🚫 زمان قانونی لغو بلیت به پایان رسیده است.", show_alert=True)
        return
    paid_price = 0
    try:
        with sqlite3.connect(DB_PATH) as db:
            row = db.execute(
                """
                SELECT paid_price
                FROM registrations
                WHERE user_id = ? AND meetup_id = ? AND COALESCE(status, 'active') = 'active'
                LIMIT 1
                """,
                (callback.from_user.id, meetup_id),
            ).fetchone()
            paid_price = int(row[0]) if row and row[0] is not None else 0
    except Exception:
        paid_price = 0
    refund_amount = await cancel_registration_with_refund(callback.from_user.id, meetup_id)
    if refund_amount is None:
        await callback.answer("رزرو فعالی برای لغو پیدا نشد.", show_alert=True)
        return
    platform_profit = max(0, paid_price - refund_amount)
    await callback.answer("✅ بلیت لغو شد. ۵۰٪ مبلغ تا ۲۴ ساعت آینده به حساب شما عودت داده می‌شود.", show_alert=True)
    if callback.message:
        await callback.message.answer(
            "✅ بلیت لغو شد. ۵۰٪ مبلغ تا ۲۴ ساعت آینده به حساب شما عودت داده می‌شود.",
            parse_mode="Markdown",
        )
    try:
        await bot.send_message(
            chat_id=1002489873,
            text=(
                "🔴 درخواست لغو بلیت تایید شد\n"
                f"مبلغ کل: {paid_price:,}\n"
                f"استرداد به کاربر (۵۰٪): {refund_amount:,}\n"
                f"سود خالص پلتفرم (۵۰٪): {platform_profit:,}\n"
                "سهم برنامه‌گذار: ۰ تومان (ظرفیت به او بازگشت)"
            ),
        )
    except Exception:
        pass
    title = _strip_md_special(str(meetup.get("title") or "این دورهمی"))
    waitlist_user_ids = await get_waitlist_user_ids(meetup_id)
    for wait_uid in waitlist_user_ids:
        try:
            await bot.send_message(
                chat_id=wait_uid,
                text=f"🔔 یک ظرفیت جدید در دورهمی '{title}' خالی شد! همین حالا می‌توانید برای رزرو اقدام کنید.",
                parse_mode="Markdown",
            )
            await asyncio.sleep(0.04)
        except Exception:
            continue


@dp.callback_query(F.data == "start_organizer_apply")
async def start_organizer_apply_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await state.clear()
        await callback.message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        await callback.answer()
        return
    await callback.answer()
    await state.clear()
    await update_organizer_application(callback.from_user.id, application_status="pending_payment")
    payment_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🥉 خرید اشتراک برنزی (۹۰۰ هزار تومان)", callback_data="buy_sub:bronze")],
            [InlineKeyboardButton(text="🥇 خرید اشتراک طلایی VIP (۱۰ میلیون تومان)", callback_data="buy_sub:gold")],
        ]
    )
    await callback.message.answer(
        ORGANIZER_CONTRACT_TEXT,
        parse_mode="Markdown",
        reply_markup=payment_keyboard,
    )


@dp.callback_query(F.data == "show_meetups")
async def show_meetups_callback(callback: CallbackQuery) -> None:
    await send_meetup_list_ui(callback, page=0)


@dp.callback_query(F.data.startswith("list_page:"))
async def meetup_list_page_callback(callback: CallbackQuery) -> None:
    if not callback.data:
        await callback.answer()
        return
    try:
        page = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("صفحه نامعتبر است.", show_alert=True)
        return
    await send_meetup_list_ui(callback, page=page)


@dp.callback_query(F.data == "deep_back_main")
async def deep_back_main_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    if not callback.from_user or not callback.message:
        return
    user_data = await get_user(callback.from_user.id)
    await callback.message.answer("به منوی اصلی برگشتید ✅", reply_markup=get_dashboard_menu(user_data))


@dp.callback_query(F.data == "deep_already_registered")
async def deep_already_registered_callback(callback: CallbackQuery) -> None:
    await callback.answer("✅ شما قبلاً در این دورهمی ثبت‌نام کرده‌اید.", show_alert=True)


@dp.callback_query(F.data == "age_restricted_info")
async def age_restricted_info_callback(callback: CallbackQuery) -> None:
    await callback.answer("⚠️ این دورهمی برای سن شما مناسب نیست.", show_alert=True)


@dp.message(F.chat.type == ChatType.PRIVATE, F.text == BACK_TO_MENU_TEXT)
async def back_to_main_menu_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    user_data = await get_user(message.from_user.id) if message.from_user else None
    await message.answer("به منوی اصلی برگشتید ✅", reply_markup=get_dashboard_menu(user_data))


@dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.new_chat_members)
async def delete_group_join_service_message(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


@dp.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.left_chat_member)
async def delete_group_leave_service_message(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        pass


# ثبت زودهنگام: رد برداشت در گروه CEO باید قبل از هندلرهای عمومی گروه (مثل group_moderation) باشد
# تا پیام دلیل رد توسط آن هندلرها مصرف نشود.


@dp.callback_query(F.data.startswith("reject_withdraw:"))
async def reject_withdraw_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.data or not callback.message or not callback.from_user:
        await callback.answer()
        return
    try:
        request_id = int(callback.data.split(":", maxsplit=1)[1])
    except (ValueError, IndexError):
        await callback.answer("داده نامعتبر است.", show_alert=True)
        return
    req = await get_withdrawal_request_by_id(request_id)
    if not req or str(req.get("status") or "") != "pending":
        await callback.answer("درخواست معتبر یا در انتظار برای رد پیدا نشد.", show_alert=True)
        return
    await state.set_state(AdminProcess.waiting_for_withdraw_reject_reason)
    await state.update_data(
        withdrawal_id=request_id,
        withdraw_admin_chat_id=callback.message.chat.id,
        withdraw_admin_message_id=callback.message.message_id,
    )
    await callback.answer()
    await callback.message.answer(
        "❌ لطفاً دلیل رد این درخواست برداشت را ارسال کنید:",
        parse_mode="Markdown",
    )


@dp.message(
    F.chat.id == ADMIN_GROUP_ID,
    AdminProcess.waiting_for_withdraw_reject_reason,
    F.text,
)
async def reject_withdraw_reason_handler(message: Message, state: FSMContext) -> None:
    if message.chat.id != ADMIN_GROUP_ID:
        return
    reason = (message.text or "").strip()
    print(f"Admin typed reason: {message.text}")
    if not reason:
        await message.answer("لطفاً توضیح رد را وارد کنید.")
        return
    data = await state.get_data()
    withdrawal_id = int(data.get("withdrawal_id") or 0)
    admin_chat_id = int(data.get("withdraw_admin_chat_id") or 0)
    admin_message_id = int(data.get("withdraw_admin_message_id") or 0)
    if not withdrawal_id:
        await state.clear()
        await message.answer("اطلاعات درخواست برداشت یافت نشد.")
        return
    req = await get_withdrawal_request_by_id(withdrawal_id)
    if not req:
        await state.clear()
        await message.answer("درخواست برداشت یافت نشد.")
        return
    user_id = int(req.get("user_id") or 0)
    amount = int(req.get("amount") or 0)
    if user_id <= 0 or amount <= 0:
        await state.clear()
        await message.answer("اطلاعات مالی درخواست ناقص است.")
        return
    ok = await mark_withdrawal_request_rejected_by_id(withdrawal_id)
    if not ok:
        await state.clear()
        await message.answer("درخواست معتبری برای رد پیدا نشد یا قبلاً پردازش شده است.")
        return
    balance = await get_wallet_balance(user_id)
    await update_wallet_balance(user_id, balance + amount)
    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                "❌ *درخواست برداشت شما رد شد.*\n"
                f"علت: {_strip_md_special(reason)}\n"
                f"مبلغ {amount:,} تومان به کیف پول شما بازگشت."
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass
    if admin_chat_id and admin_message_id:
        try:
            await bot.edit_message_text(
                chat_id=admin_chat_id,
                message_id=admin_message_id,
                text=(
                    "❌ این درخواست توسط ادمین رد شد.\n"
                    f"علت ثبت شده: {_strip_md_special(reason)}"
                ),
                parse_mode="Markdown",
            )
        except Exception:
            pass
    await state.clear()
    await message.answer("✅ درخواست برداشت رد شد و مبلغ به کیف پول کاربر بازگشت.")


async def _game_reply(
    message: Message | None,
    callback: CallbackQuery | None,
    text: str,
    **kwargs: Any,
) -> None:
    if message:
        await message.reply(text, **kwargs)
    elif callback and callback.message:
        await callback.message.reply(text, **kwargs)


async def send_xp_leaderboard(
    bot_instance: Bot,
    chat_id: int,
    user_id: int,
    message_to_reply: Message | None = None,
) -> None:
    user_data = await get_user(user_id)
    current_xp = int((user_data or {}).get("xp") or 0)
    if current_xp < 1:
        warning_text = _insufficient_xp_warning_text(message_to_reply, None, current_xp)
        await bot_instance.send_message(
            chat_id=chat_id,
            text=warning_text,
            reply_to_message_id=message_to_reply.message_id if message_to_reply else None,
        )
        return
    await add_user_xp(user_id, -1)

    def _fetch_leaderboard_data() -> tuple[list[tuple[str, int]], int]:
        with sqlite3.connect(DB_PATH) as db:
            top_rows = db.execute(
                """
                SELECT COALESCE(full_name, username, 'کاربر') AS name, COALESCE(xp, 0) AS xp
                FROM users
                ORDER BY xp DESC
                LIMIT 30
                """
            ).fetchall()
            rank_row = db.execute(
                "SELECT COUNT(*) + 1 FROM users WHERE xp > ?",
                (current_xp,),
            ).fetchone()
            user_rank = int(rank_row[0] if rank_row else 1)
            leaderboard = [(str(name or "کاربر"), int(xp or 0)) for name, xp in top_rows]
            return leaderboard, user_rank

    top_users, user_rank = await asyncio.to_thread(_fetch_leaderboard_data)

    lines = [
        "🏆 **برترین پادشاهان کوروشینگ (Top 30)** 🏆",
        "--------------------------------"
    ]
    
    # Assuming your db fetch returns a list of tuples like (name, xp)
    for idx, row in enumerate(top_users, start=1):
        # Adjust indices if you used sqlite3.Row
        name = row[0]
        xp_val = row[1]
        safe_name = _strip_md_special(str(name or "کاربر"))
        
        if idx == 1:
            rank_str = "🥇 ۱."
        elif idx == 2:
            rank_str = "🥈 ۲."
        elif idx == 3:
            rank_str = "🥉 ۳."
        else:
            rank_str = f"🏅 {idx}."
            
        lines.append(f"{rank_str} {safe_name} - {xp_val} 🪙")

    lines.extend(
        [
            "--------------------------------",
            f"🎯 **جایگاه شما:** نفر {user_rank}ام با {current_xp} امتیاز!",
            "",
            "💎 ۱ XP از حساب شما کسر شد.",
        ]
    )
    final_text = "\n".join(lines)
    await bot_instance.send_message(
        chat_id=chat_id,
        text=final_text,
        parse_mode="Markdown",
        reply_to_message_id=message_to_reply.message_id if message_to_reply else None,
    )


def _insufficient_xp_warning_text(
    message: Message | None,
    callback: CallbackQuery | None,
    current_xp: int,
) -> str:
    if message and message.from_user:
        user_tag = (
            f"@{message.from_user.username}"
            if message.from_user.username
            else (message.from_user.first_name or "کاربر")
        )
    elif callback and callback.from_user:
        user_tag = (
            f"@{callback.from_user.username}"
            if callback.from_user.username
            else (callback.from_user.first_name or "کاربر")
        )
    else:
        user_tag = "کاربر"
    return (
        f"❌ {user_tag} عزیز، موجودی XP شما برای این بازی کافی نیست! (موجودی فعلی: {current_xp} 🪙)\n\n"
        "💡 برای دریافت امتیاز (XP) می‌تونی کارهای زیر رو انجام بدی:\n"
        "- شرکت در میتینگ‌ها\n"
        "- آوردن دوستات به میتینگ با لینک دعوت خودت\n"
        "- فعالیت و چت کردن تو گروه"
    )


async def run_group_fal_logic(user_id: int, message: Message | None, callback: CallbackQuery | None) -> None:
    user_data = await get_user(user_id)
    current_xp = int((user_data or {}).get("xp") or 0)
    if not user_data or current_xp < 1:
        warning_text = _insufficient_xp_warning_text(message, callback, current_xp)
        await _game_reply(message, callback, warning_text)
        return

    await add_user_xp(user_id, -1)
    if not HAFEZ_POEMS:
        await _game_reply(message, callback, "دیتابیس فال حافظ موقتاً در دسترس نیست.")
        return

    selected_item = random.choice(HAFEZ_POEMS)

    title = selected_item.get("title", "فال حافظ")
    tafsir = selected_item.get("interpreter", "نیت شما پاک است، به ندای قلب خود گوش دهید.")

    final_text = (
        f"📜 **{title}**\n\n"
        f"✨ **تفسیر فال شما:**\n{tafsir}\n\n"
        "💎 ۱ XP از حساب شما کسر شد."
    )

    await _game_reply(message, callback, final_text, parse_mode="Markdown")


async def run_group_crush_logic(user_id: int, message: Message | None, callback: CallbackQuery | None) -> None:
    user_data = await get_user(user_id)
    current_xp = int((user_data or {}).get("xp") or 0)
    if not user_data or current_xp < 1:
        warning_text = _insufficient_xp_warning_text(message, callback, current_xp)
        await _game_reply(message, callback, warning_text)
        return

    await add_user_xp(user_id, -1)

    sender_data = user_data
    sender_gender = str((sender_data or {}).get("gender") or "").strip()
    sender_city = str((sender_data or {}).get("province") or "").strip()
    is_registered = bool(sender_data and sender_data.get("is_registered"))

    register_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔐 تکمیل ثبت‌نام",
                    url=f"https://ble.ir/{BOT_USERNAME}?start=auth",
                )
            ]
        ]
    )
    if not is_registered or not sender_gender or not sender_city:
        await add_user_xp(user_id, 1)
        await _game_reply(
            message,
            callback,
            "برای اینکه برات یه پایه میتینگ پیدا کنم، اول باید تو پی‌وی ربات ثبت‌نام کنی! 😉👇",
            reply_markup=register_keyboard,
        )
        return

    opposite_gender_map = {
        "مرد 👨": "زن 👩",
        "زن 👩": "مرد 👨",
        "مرد": "زن",
        "زن": "مرد",
        "male": "female",
        "female": "male",
    }
    opposite_gender = opposite_gender_map.get(sender_gender) or opposite_gender_map.get(sender_gender.lower())
    if not opposite_gender:
        await add_user_xp(user_id, 1)
        await _game_reply(
            message,
            callback,
            "برای اینکه برات یه پایه میتینگ پیدا کنم، اول باید تو پی‌وی ربات ثبت‌نام کنی! 😉👇",
            reply_markup=register_keyboard,
        )
        return

    try:
        def _find_matches() -> list[str]:
            with sqlite3.connect(DB_PATH) as db:
                rows = db.execute(
                    """
                    SELECT COALESCE(username, '')
                    FROM users
                    WHERE is_registered = 1
                      AND province = ?
                      AND gender = ?
                      AND user_id != ?
                      AND username IS NOT NULL
                      AND TRIM(username) != ''
                    """,
                    (sender_city, opposite_gender, user_id),
                ).fetchall()
                return [str(row[0] or "").strip().lstrip("@") for row in rows if str(row[0] or "").strip()]

        matches = await asyncio.to_thread(_find_matches)
        if not matches:
            await add_user_xp(user_id, 1)
            await _game_reply(message, callback, "ای بابا! 😅 فعلاً همشهریِ پایه با مشخصات شما پیدا نکردم. سینگل باش و پادشاهی کن 👑")
            return

        match_username = random.choice(matches)
        if message and message.from_user:
            user_tag = (
                f"@{message.from_user.username}"
                if message.from_user.username
                else (message.from_user.first_name or "کاربر")
            )
        elif callback and callback.from_user:
            user_tag = (
                f"@{callback.from_user.username}"
                if callback.from_user.username
                else (callback.from_user.first_name or "کاربر")
            )
        else:
            user_tag = "کاربر"
        target_name = f"@{match_username}"
        result_text = (
            f"🤝 **درخواست ایونت‌مچ ثبت شد!**\n\n"
            f"👤 از طرف: {user_tag}\n"
            f"🎯 برای: {target_name}\n\n"
            "✨ شما به هم خیلی میاید، با هم برید میتینگ! 😍"
        )
        bot_info = await bot.get_me()
        bot_url = f"https://ble.ir/{bot_info.username}"
        builder = InlineKeyboardBuilder()
        builder.button(text="📅 مشاهده لیست میتینگ‌ها", url=bot_url)
        reply_markup = builder.as_markup()
        await _game_reply(
            message,
            callback,
            result_text,
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )
    except Exception:
        await add_user_xp(user_id, 1)
        await _game_reply(message, callback, "ای بابا! 😅 فعلاً همشهریِ پایه با مشخصات شما پیدا نکردم. سینگل باش و پادشاهی کن 👑")


async def run_group_hotseat_logic(
    user_id: int, message: Message | None, callback: CallbackQuery | None
) -> None:
    user_data = await get_user(user_id)
    current_xp = int((user_data or {}).get("xp") or 0)
    if not user_data or current_xp < 1:
        warning_text = _insufficient_xp_warning_text(message, callback, current_xp)
        await _game_reply(message, callback, warning_text)
        return

    await add_user_xp(user_id, -1)

    if message and message.from_user:
        user_tag = (
            f"@{message.from_user.username}"
            if message.from_user.username
            else (message.from_user.first_name or "کاربر")
        )
    elif callback and callback.from_user:
        user_tag = (
            f"@{callback.from_user.username}"
            if callback.from_user.username
            else (callback.from_user.first_name or "کاربر")
        )
    else:
        user_tag = "کاربر"

    question = random.choice(HOTSEAT_QUESTIONS)
    final_text = (
        f"🔥 {user_tag} شجاعت کرد و نشست رو صندلی داغ!\n\n"
        f"❓ *سوال:*\n"
        f"{question}\n\n"
        "👇 زود باش جواب بده! (بقیه اعضا هم می‌تونن ریپلای کنن و گیر بدن 😈)"
    )
    await _game_reply(message, callback, final_text, parse_mode="Markdown")


def _normalize_gender_variants(raw_gender: str) -> set[str]:
    g = (raw_gender or "").strip().lower()
    if g in {"مرد", "مرد 👨", "male"}:
        return {"زن", "زن 👩", "female"}
    if g in {"زن", "زن 👩", "female"}:
        return {"مرد", "مرد 👨", "male"}
    return set()


def _sanitize_crush_name_for_image(crush_name: str) -> str:
    """Avoid rendering Unicode heart glyphs in the image (use geometric heart only)."""
    s = crush_name or ""
    for ch in ("\ufe0f",):
        s = s.replace(ch, "")
    for heart in ("❤", "❤️", "♥", "💕", "💖", "💗", "💘"):
        s = s.replace(heart, "")
    return s.strip() or "—"


def _build_crush_result_image(crush_name: str) -> bytes:
    crush_name = _sanitize_crush_name_for_image(crush_name)
    # 1. Create a dark blue background (500x500)
    img = Image.new("RGB", (500, 500), "#001f3f")
    draw = ImageDraw.Draw(img)

    # 2. Draw the heart shape geometrically (No dependence on character support)
    fill_color = "#e53935"  # Red
    # Draw two circles at the top
    draw.ellipse((100, 120, 300, 320), fill=fill_color)
    draw.ellipse((200, 120, 400, 320), fill=fill_color)
    # Draw the triangle bottom part
    draw.polygon([(100, 220), (400, 220), (250, 420)], fill=fill_color)

    # 3. Handle font for Persian name (absolute path: same directory as main.py)
    font_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Vazirmatn-Regular.ttf")
    try:
        if os.path.exists(font_path):
            name_font = ImageFont.truetype(font_path, 60)
        else:
            name_font = ImageFont.load_default()
    except Exception:
        name_font = ImageFont.load_default()

    # 4. Reshape Persian text correctly
    reshaped_text = arabic_reshaper.reshape(crush_name)
    bidi_text = get_display(reshaped_text)

    # 5. Draw the name centered on the geometric heart (~vertical centroid)
    draw.text((250, 270), bidi_text, fill="#ffffff", font=name_font, anchor="mm")

    # 6. Save image to buffer
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


async def run_group_who_is_my_crush_logic(
    user_id: int, message: Message | None, callback: CallbackQuery | None
) -> None:
    user_data = await get_user(user_id)
    current_xp = int((user_data or {}).get("xp") or 0)

    # 1. Economy Check
    if not user_data or current_xp < 1:
        warning_text = _insufficient_xp_warning_text(message, callback, current_xp)
        await _game_reply(message, callback, warning_text)
        return

    # 2. Deduct XP
    await add_user_xp(user_id, -1)

    # 3. Match Logic (Data Mining from Interactions)
    user_gender = str((user_data or {}).get("gender") or "").strip()
    opposite_genders = _normalize_gender_variants(user_gender)
    if not opposite_genders:
        await add_user_xp(user_id, 1)  # Refund XP
        await _game_reply(message, callback, "💔 تو هنوز تو گروه با هیچکس از جنس مخالفت چت نکردی! یکم فعال باش و ریپلای کن تا کراشت پیدا بشه.")
        return

    placeholders = ",".join(["?"] * len(opposite_genders))
    params: tuple[object, ...] = (user_id, *tuple(opposite_genders))

    def _top_interactions() -> list[tuple[str, int]]:
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                f"""
                SELECT COALESCE(u.full_name, u.username, 'کاربر') AS first_name, i.count
                FROM interactions i
                JOIN users u ON i.receiver_id = u.user_id
                WHERE i.sender_id = ?
                  AND u.gender IN ({placeholders})
                ORDER BY i.count DESC
                LIMIT 3
                """,
                params,
            ).fetchall()
            return [(str(r[0] or "کاربر"), int(r[1] or 0)) for r in rows]

    top_rows = await asyncio.to_thread(_top_interactions)
    if not top_rows:
        await add_user_xp(user_id, 1)  # Refund XP
        await _game_reply(message, callback, "💔 تو هنوز تو گروه با هیچکس از جنس مخالفت چت نکردی! یکم فعال باش و ریپلای کن تا کراشت پیدا بشه.")
        return

    # 4. Calculate Percentages
    total = sum(c for _, c in top_rows) or 1
    ranked: list[tuple[str, int]] = [
        (name, int(round((count / total) * 100)))
        for name, count in top_rows
    ]
    while len(ranked) < 3:
        ranked.append(("—", 0))

    # 5. Build Image and Send
    try:
        image_bytes = _build_crush_result_image(ranked[0][0])
        photo = BufferedInputFile(image_bytes, filename="my_crush.png")
        caption = (
            "💘 **لیست کراش‌های تو بر اساس چت‌های واقعی گروه:**\n"
            f"🥇 نفر اول: {ranked[0][0]} - {ranked[0][1]}%\n"
            f"🥈 نفر دوم: {ranked[1][0]} - {ranked[1][1]}%\n"
            f"🥉 نفر سوم: {ranked[2][0]} - {ranked[2][1]}%\n\n"
            "💎 ۱ XP از حساب شما کسر شد."
        )

        chat_id = message.chat.id if message else callback.message.chat.id
        reply_to = message.message_id if message else callback.message.message_id

        await bot.send_photo(
            chat_id=chat_id,
            photo=photo,
            caption=caption,
            parse_mode="Markdown",
            reply_to_message_id=reply_to,
        )
    except Exception as e:
        print(f"Error generating crush image: {e}")
        await add_user_xp(user_id, 1)  # Refund XP
        await _game_reply(message, callback, "❌ مشکلی در ساخت عکس پیش آمد. اکس‌پی شما برگشت داده شد.")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.lower().in_({"xp", "اکسپی", "اکس پی"}),
)
async def xp_leaderboard_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await send_xp_leaderboard(bot, message.chat.id, message.from_user.id, message)


GAMES_MENU_TEXT = (
    "🎮 به مینی‌گیم‌های کوروشینگ خوش اومدی!\n\nهر بازی ۱ امتیاز (XP) ازت کم می‌کنه. انتخاب کن:"
)

async def _games_dashboard_keyboard() -> InlineKeyboardMarkup:
    me = await bot.get_me()
    start_username = (me.username or BOT_USERNAME).lstrip("@")
    bot_entry_url = f"https://t.me/{start_username}?start=start"
    return InlineKeyboardMarkup(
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


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text == "بازی",
)
async def group_game_dashboard_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    user_id = message.from_user.id
    user_data = await get_user(user_id)
    if not is_user_fully_registered(user_data):
        await message.reply("⚠️ برای استفاده از بخش بازی‌ها، اول ثبت‌نام و احراز هویتت را کامل کن.")
        return
    if time.time() - game_cooldowns.get(user_id, 0) < 15:
        return
    game_cooldowns[user_id] = time.time()
    keyboard = await _games_dashboard_keyboard()
    await message.reply(
        GAMES_MENU_TEXT,
        reply_markup=keyboard,
    )


@dp.callback_query(
    F.data == "games_referral_earn",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def games_referral_earn_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    await callback.answer()
    stats = await get_user_referral_stats(callback.from_user.id)
    me = await bot.get_me()
    uname = (me.username or BOT_USERNAME).lstrip("@")
    link = f"https://ble.ir/{uname}?start=ref_{callback.from_user.id}"
    body = (
        "💎 *کسب درآمد با دعوت به امپراتوری کوروشینگ*\n\n"
        f"🔗 *لینک اختصاصی شما:*\n`{link}`\n\n"
        f"👥 *دعوت‌های تکمیل‌شده (ثبت‌نام):* {stats['invite_count']}\n"
        f"✅ *پاداش ۲۰٬۰۰۰ تومانی واریزشده:* {stats['paid_referrals']} نفر\n"
        f"💰 *مجموع درآمد از دعوت:* {stats['earnings_toman']:,} تومان\n"
    )
    await callback.message.reply(body, parse_mode="Markdown", disable_web_page_preview=True)


@dp.callback_query(F.data == "help_whisper")
async def help_whisper_callback(callback: CallbackQuery) -> None:
    help_text = (
        "🤫 **راهنمای نجوا (پیام محرمانه)**\n\n"
        "با این قابلیت می‌تونی جلوی چشم همه، یه پیام مخفی برای یک نفر بفرستی که فقط خودش بتونه بخونتش!\n\n"
        "👇 **آموزش استفاده:**\n"
        "۱. روی پیام کسی که می‌خوای بهش پیام مخفی بدی تو همین گروه **ریپلای** کن.\n"
        "۲. کلمه `نجوا` رو تایپ کن و بفرست.\n"
        "۳. ربات یه دکمه بهت میده، کلیک کن بیا پی‌وی ربات تا متن مخفیت رو بنویسی.\n\n"
        "💎 هزینه هر ارسال: ۱ XP\n"
        "💎 هزینه باز کردن (فقط برای گیرنده): ۱ XP\n"
    )
    # Send a new message instead of editing the games menu
    if callback.message:
        await callback.message.reply(help_text, parse_mode="Markdown")
    # Acknowledge the callback so the loading icon stops
    await callback.answer()


@dp.callback_query(
    F.data == "back_to_games_menu",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def back_to_games_menu_callback(callback: CallbackQuery) -> None:
    if not callback.message:
        await callback.answer()
        return
    await callback.answer()
    kb = await _games_dashboard_keyboard()
    try:
        await callback.message.edit_text(GAMES_MENU_TEXT, reply_markup=kb)
    except Exception:
        try:
            await callback.message.answer(GAMES_MENU_TEXT, reply_markup=kb)
        except Exception:
            pass


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.in_({"فال", "فال حافظ"}),
)
async def group_fal_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return

    await run_group_fal_logic(message.from_user.id, message, None)


@dp.callback_query(
    F.data == "play_fal",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def play_fal_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.from_user.is_bot:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await run_group_fal_logic(callback.from_user.id, None, callback)


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.in_({"ایونت‌مچ", "پایه"}),
)
async def group_matchmaking_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return

    await run_group_crush_logic(message.from_user.id, message, None)


@dp.callback_query(
    F.data == "play_crush",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def play_crush_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.from_user.is_bot:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await run_group_crush_logic(callback.from_user.id, None, callback)


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text == "صندلی داغ",
)
async def group_hotseat_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return

    await run_group_hotseat_logic(message.from_user.id, message, None)


@dp.callback_query(
    F.data == "play_hotseat",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def play_hotseat_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.from_user.is_bot:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await run_group_hotseat_logic(callback.from_user.id, None, callback)


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.in_(
        {
            "کراشم کیه ؟",
            "کراشم کیه؟",
            "کراشم کیه ؟ (واقعی) 💘",
        }
    ),
)
async def group_who_is_my_crush_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await run_group_who_is_my_crush_logic(message.from_user.id, message, None)


@dp.callback_query(
    F.data == "play_my_crush",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def play_my_crush_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or callback.from_user.is_bot or not callback.message:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await run_group_who_is_my_crush_logic(callback.from_user.id, None, callback)


@dp.callback_query(
    F.data == "show_leaderboard",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def show_leaderboard_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await send_xp_leaderboard(bot, callback.message.chat.id, callback.from_user.id, callback.message)


@dp.callback_query(
    F.data == "help_matchmaker",
    F.message.chat.type.in_({"group", "supergroup"}),
    ~F.message.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
)
async def matchmaker_help_handler(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_id = callback.from_user.id
    import time
    last_played = game_cooldowns.get(user_id, 0)
    if time.time() - last_played < 15:
        await callback.answer("⏳ برای جلوگیری از اسپم، لطفاً ۱۵ ثانیه صبر کنید!", show_alert=True)
        return
    game_cooldowns[user_id] = time.time()
    await callback.answer()
    await callback.message.reply(
        "🤝❤️ برای سنجش تفاهم، روی یکی از پیام‌های طرف مقابل در گروه *ریپلای* کن و بنویس:\n\n"
        "`تفاهم`",
        parse_mode="Markdown",
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    ~F.reply_to_message,
    F.text.regexp(r"^\s*س+(?:ل+)?(?:ا+)?م+\s*$"),
)
async def group_icebreaker_hello_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    if message.reply_to_message:
        return

    db_user = await get_user(message.from_user.id)

    real_name = str((db_user or {}).get("full_name") or "").strip()
    real_name = real_name or (message.from_user.first_name or "دوست عزیز")
    texts = [
        f"سلام به روی ماهت {real_name}! 😍 بچه‌ها تحویل بگیرین... راستی، امروز بهترین اتفاقی که برات افتاد چی بود؟",
        f"به‌به سلام! 🌟 آقا ما اینجا یه رسم داریم، هرکی میاد باید بگه الان دقیقاً تو چه فازی هست؟ (خسته، پرانرژی، گشنه، حوصله‌سررفته...)",
        f"سلام {real_name}! خوش اومدی ✌️ ببین تا تو اومدی گروه روشن شد. بچه‌ها بیاین بگین الان چی بیشتر از همه میچسبه؟ چای، قهوه یا یه میتینگ جدید؟",
        f"سلام! آقا من که رباتم ولی دلم پوسید از بس اینا ساکتن 😅 یه بحثی باز کن... مثلاً بگو آخرین فیلمی که دیدی و قشنگ وقتت تلف شد چی بود؟",
        f"سلاااام {real_name}! 💥 خوبی؟ بچه‌ها یه سوال، به نظرتون {real_name} الان داره آهنگ گوش میده یا نه؟ اگه آره چه سبکی؟",
        f"سلام {real_name} عزیز! 🌹 آقا یه سوال فلسفی: اگه قرار بود تا آخر عمرت فقط یه غذا بخوری، چی انتخاب می‌کردی؟ بچه‌ها شما هم بگین!",
        f"سلااام! 👋 {real_name} به موقع رسیدی. داشتیم فکر می‌کردیم اگه یه بلیط سفر رایگان به هرجای دنیا داشتیم کجا می‌رفتیم. تو کجا می‌رفتی؟",
        f"درود بر {real_name}! 👑 بچه‌ها مهمون داریم! {real_name} جان، الان دقیقا حس و حالت شبیه کدوم ایموجیه؟ بفرست برامون.",
        f"سلام و صد سلام! 🙋‍♂️ آقا یه اعتراف کن: امروز تا الان چند ساعت تو گوشی چرخیدی؟ 😂 بچه‌ها شما هم اعتراف کنید!",
        f"سلام {real_name}! 🌈 خوش اومدی. بگو ببینم، تو اوقات فراغتت بیشتر اهل فیلم دیدنی یا گیم زدن؟",
        f"به‌به، ببین کی اومده! سلام {real_name} 😎 بچه‌ها یه سوال، به نظرتون {real_name} بیشتر آدم شب‌زنده‌داریه یا سحرخیز؟",
        f"سلام علیکم! ✌️ {real_name} جان یه سوال چالشی: اگه قرار باشه همین الان یه قدرت ماورایی بهت بدن، دوست داشتی چی باشه؟ (مثلا نامرئی شدن، پرواز...)",
        f"سلاااام به {real_name} پرانرژی! ⚡️ ببینم، اهل پادکست گوش دادن هستی؟ اگه آره، چی پیشنهاد میدی به بچه‌های گروه؟",
        f"سلام سلام! 🎈 آقا من یه سوالی ذهنمو درگیر کرده: پیتزا با آناناس... آره یا نه؟! {real_name} تو نظرت چیه؟ دعوا آزاد 😂",
        f"سلام {real_name} عزیز! ☕️ یه نوشیدنی تو این هوا میچسبه. تو تیم چای هستی، قهوه یا نسکافه؟",
        f"درود! 🌺 {real_name} رسیدی به ایستگاه کوروشینگ! بگو ببینم آخرین باری که از ته دل خندیدی سر چی بود؟",
        f"سلاام! ✨ آقا یه بازی: {real_name}، با اولین حرف اسمت یه شهر و یه غذا بگو ببینیم سرعت عملت چطوره!",
        f"سلام {real_name}! 🌟 خوش اومدی. بچه‌ها شما بگید، به نظرتون {real_name} تو بازی مافیا بیشتر شهروند خوبی میشه یا مافیای خطرناک؟ 😎",
        f"سلام بر {real_name} عزیز! ✌️ آقا اگه قرار باشه یه قانون به دنیا اضافه کنی که همه مجبور باشن رعایتش کنن، اون چیه؟",
        f"سلاااام! 🎉 {real_name} یه سوال مهم: اگه زندگیت یه فیلم بود، اسمش رو چی می‌ذاشتی؟ بچه‌ها شما هم جواب بدین!",
    ]
    chosen_text = random.choice(texts)
    await message.reply(chosen_text)


# اصل / ASL: strictly keyword-based; registration checks are handled in-body.
@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    ~F.from_user.is_bot,
    F.text.contains("اصل"),
)
async def asl_handler(message: Message) -> None:
    if not message.from_user:
        return

    reply = message.reply_to_message
    if reply and reply.from_user and not reply.from_user.is_bot:
        target_id = reply.from_user.id
        is_reply = True
    else:
        target_id = message.from_user.id
        is_reply = False

    user_data = await get_user(target_id)

    if is_reply:
        if not user_data or not user_data.get("is_registered"):
            await message.reply("⚠️ این کاربر هنوز در امپراتوری کوروشینگ ثبت‌نام نکرده است.")
            return
    else:
        if not user_data or not user_data.get("is_registered"):
            await message.reply("⚠️ برای مشاهده شناسنامه، اول ثبت‌نام و احراز هویتت را کامل کن.")
            return

    full_name = user_data.get("full_name", "نامشخص")
    age = user_data.get("age", "نامشخص")
    province = user_data.get("province", "نامشخص")
    rel_status = user_data.get("relationship_status", "نامشخص")
    xp_int = _safe_int(user_data.get("xp"), 0)
    king_lv = king_level_from_xp(xp_int)
    king_name = king_rank_name_fa(king_lv)
    level_fa = king_level_label_persian(king_lv)
    rank_line = f"مقام: {king_name} - لول {level_fa}"

    auth_hist_display = _auth_history_label_from_created_at(user_data.get("created_at"))

    role_org = int(user_data.get("is_organizer") or 0) > 0

    text = (
        f"🆔 *شناسنامه کوروشینگ*\n"
        f"👤 *نام:* {full_name}\n"
        f"🎂 *سن:* {age}\n"
        f"📍 *استان:* {province}\n"
        f"💍 *وضعیت رابطه:* {rel_status}\n"
        f"🎖 *نقش در امپراتوری:* {'برگزارکننده' if role_org else 'شرکت کننده'}\n"
        f"👑 *{rank_line}*\n"
        f"💎 *XP:* {xp_int}\n"
        f"✅ *سابقه احراز هویت:* {auth_hist_display}"
    )
    await message.reply(text, parse_mode="Markdown")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.regexp(r"^\s*تفاهم\s*$"),
)
async def group_tafahom_handler(message: Message) -> None:
    """سنجش تفاهم — فقط با ریپلای؛ امتیاز ثابت برای هر جفت کاربر."""
    if not message.from_user or message.from_user.is_bot:
        return

    if not message.reply_to_message or not message.reply_to_message.from_user:
        await message.reply(
            "⚠️ برای سنجش تفاهم، باید این کلمه را روی پیام یک نفر ریپلای کنی!"
        )
        return

    replied_user = message.reply_to_message.from_user
    if replied_user.is_bot:
        await message.reply("⚠️ برای سنجش تفاهم، روی پیام یک کاربر واقعی ریپلای کن.")
        return

    sender_id = message.from_user.id
    replied_user_id = replied_user.id

    user1_display = (
        f"@{message.from_user.username}"
        if message.from_user.username
        else (message.from_user.first_name or "کاربر")
    )
    user2_display = (
        f"@{replied_user.username}" if replied_user.username else (replied_user.first_name or "کاربر")
    )

    seed = sender_id + replied_user_id
    score = random.Random(seed).randint(10, 100)

    if score <= 20:
        comment = "فاجعه! 🤦‍♂️ اصلاً تو دورهمی‌ها کنار هم نشینید که قطعا دعواتون میشه!"
    elif score <= 40:
        comment = "خطرناک! 😬 بهتره تو بازی‌ها هم‌تیمی نشید، سرِ اولین فرصت همو می‌فروشید!"
    elif score <= 60:
        comment = "متوسط! 🤷‍♂️ بدک نیستید، میشه تو کافه روبه‌روی هم بشینید و یه قهوه بخورید، البته با احتیاط!"
    elif score <= 80:
        comment = "خوبه! 😎 تفاهم بالایی دارید، تو بازی‌های گروهی و بحث‌ها می‌تونید یه تیم خفن بشید."
    else:
        comment = "عالی! 😻 یه روح تو دوتا بدن! شما دو تا تو میتینگ‌ها حتماً باید پیش هم بشینید!"

    text = (
        f"📊 *نتیجه سنجش تفاهم:*\n\n"
        f"👤 {user1_display}\n"
        f"❤️ با: {user2_display}\n\n"
        f"🔥 میزان تفاهم: *{score}٪*\n\n"
        f"📝 {comment}"
    )
    await message.reply(text, parse_mode="Markdown")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.reply_to_message,
    F.text.regexp(r"^(اخطار|/warn(?:@\w+)?)$"),
)
async def admin_warn_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user = message.reply_to_message.from_user
    target_id = target_user.id
    target_name = (
        f"@{target_user.username}"
        if target_user.username
        else _strip_md_special(target_user.first_name or "کاربر")
    )
    warns = await add_warn(target_id)
    if warns >= 3:
        try:
            await bot.ban_chat_member(
                chat_id=message.chat.id,
                user_id=target_id,
            )
        except Exception:
            pass
        await set_user_banned(target_id, True)
        await message.reply(f"🚫 کاربر {target_name} به دلیل دریافت ۳ اخطار از گروه اخراج شد.")
        return
    await message.reply(
        f"⚠️ کاربر {target_name} اخطار دریافت کرد ({warns}/3). در صورت دریافت ۳ اخطار، بن خواهید شد."
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.reply_to_message,
    F.text.func(lambda t: (t or "").strip() == "حذف اخطار"),
)
async def admin_persian_unwarn_one_handler(message: Message) -> None:
    """یک اخطار کم کن — فقط عبارت دقیق «حذف اخطار» + ریپلای (ادمین)."""
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user = message.reply_to_message.from_user
    target_name = (
        f"@{target_user.username}"
        if target_user.username
        else _strip_md_special(target_user.first_name or "کاربر")
    )
    count = await remove_warn(target_user.id)
    await message.reply(
        f"✅ یک اخطار از پرونده کاربر {target_name} پاک شد. وضعیت فعلی: {count}/3"
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.reply_to_message,
    F.text.regexp(r"^(حذف اخطار همه|بخشش)$"),
)
async def admin_unwarn_reset_handler(message: Message) -> None:
    """صفر کردن همه اخطارهای مدیریتی (بخشش / حذف اخطار همه) — فقط با ریپلای."""
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user = message.reply_to_message.from_user
    target_name = (
        f"@{target_user.username}"
        if target_user.username
        else _strip_md_special(target_user.first_name or "کاربر")
    )
    await reset_warns(target_user.id)
    await message.reply(f"✅ اخطارهای کاربر {target_name} بازنشانی شد.")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.reply_to_message,
    F.text.regexp(r"^/unwarn(?:@\w+)?\s*$"),
)
async def admin_slash_unwarn_one_handler(message: Message) -> None:
    """سازگاری با /unwarn — یک اخطار کم می‌کند."""
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user = message.reply_to_message.from_user
    target_name = (
        f"@{target_user.username}"
        if target_user.username
        else _strip_md_special(target_user.first_name or "کاربر")
    )
    count = await remove_warn(target_user.id)
    await message.reply(
        f"✅ یک اخطار از پرونده کاربر {target_name} پاک شد. وضعیت فعلی: {count}/3"
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    F.reply_to_message,
    F.text.regexp(r"^\s*(بن|/ban(?:@\w+)?)\s*$"),
)
async def admin_ban_handler(message: Message) -> None:
    """Ban via reply (بن or /ban). Needs bot admin in DB + Telegram rights: Ban users + Delete messages."""
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_id = message.reply_to_message.from_user.id
    try:
        await bot.ban_chat_member(
            chat_id=message.chat.id,
            user_id=target_id,
            until_date=datetime.now() + timedelta(days=365),
        )
    except Exception:
        pass
    await set_user_banned(target_id, True)
    await message.reply("کاربر برای همیشه (۱ سال) از سیستم و گروه اخراج شد 🚫")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.func(lambda t: bool(_PERSIAN_UNBAN_PATTERN.match((t or "").strip()))),
)
async def admin_persian_unban_handler(message: Message) -> None:
    """رفع بن فارسی: «حذف بن» با ریپلای یا «حذف بن 123456789»."""
    if not message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user_id = _persian_unban_resolve_target_user_id(message)
    if target_user_id is None:
        await message.reply(
            "برای «حذف بن» یا روی پیام کاربر ریپلای کنید، یا آیدی را در همان خط بنویسید:\nحذف بن 123456789"
        )
        return
    await set_user_banned(target_user_id, False)
    await reset_warns(target_user_id)
    try:
        await message.chat.unban(user_id=target_user_id, only_if_banned=True)
    except Exception:
        pass
    await message.reply(
        f"🕊️ کاربر {target_user_id} مورد عفو مدیریت قرار گرفت و از لیست سیاه گروه خارج شد. "
        "پرونده تخلفات او صفر شد."
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text.regexp(_UNBAN_CMD_PATTERN, flags=re.IGNORECASE),
)
async def admin_unban_handler(message: Message) -> None:
    if not message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    target_user_id = _unban_resolve_target_user_id(message)
    if target_user_id is None:
        await message.reply(
            "برای رفع بن، روی پیام کاربر ریپلای کنید (یا پیام فورواردشده از او) "
            "یا آیدی عددی را بفرستید، مثال:\n/unban 123456789"
        )
        return
    display = await _group_moderation_display_name(target_user_id)
    await set_user_banned(target_user_id, False)
    await reset_warns(target_user_id)
    try:
        await bot.unban_chat_member(
            chat_id=message.chat.id,
            user_id=target_user_id,
            only_if_banned=True,
        )
    except Exception:
        pass
    await message.reply(
        f"🕊️ کاربر {display} مورد عفو مدیریت قرار گرفت و از لیست سیاه گروه خارج شد. "
        "پرونده تخلفات او صفر شد."
    )


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.reply_to_message, F.text.regexp(r"^سکوت\s+"))
async def admin_mute_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    raw_text = (message.text or "").strip()
    time_str = raw_text.split(maxsplit=1)[1] if " " in raw_text else ""
    seconds = parse_mute_time(time_str)
    if seconds == 0:
        await message.reply(
            "❌ فرمت زمان اشتباه است. از s(ثانیه), m(دقیقه), h(ساعت), d(روز) استفاده کنید. مثال: سکوت 2h"
        )
        return
    until_date = datetime.now() + timedelta(seconds=seconds)
    target_user_id = message.reply_to_message.from_user.id
    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=target_user_id,
            permissions=ChatPermissions(can_send_messages=False),
            until_date=until_date,
        )
    except Exception:
        pass
    await message.reply(f"✅ کاربر برای {time_str} ثانیه/دقیقه/ساعت از ارسال پیام محروم شد.")


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.reply_to_message, F.text == "بازکردن سکوت")
async def admin_unmute_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    try:
        await bot.restrict_chat_member(
            chat_id=message.chat.id,
            user_id=message.reply_to_message.from_user.id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_audios=True,
                can_send_documents=True,
                can_send_photos=True,
                can_send_videos=True,
                can_send_video_notes=True,
                can_send_voice_notes=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
                can_invite_users=True,
            ),
        )
    except Exception:
        pass
    await message.reply("✅ سکوت کاربر لغو شد و اکنون می‌تواند پیام ارسال کند.")


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.reply_to_message, F.text == "افزودن ادمین")
async def admin_promote_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if message.from_user.id != 1002489873:
        return
    target_user = message.reply_to_message.from_user
    target_user_id = target_user.id
    target_name = _strip_md_special(target_user.full_name or "کاربر")
    try:
        with sqlite3.connect(DB_PATH) as db:
            db.execute(
                "INSERT OR IGNORE INTO bot_admins (user_id, promoted_by) VALUES (?, ?)",
                (target_user_id, message.from_user.id),
            )
            db.commit()
    except Exception:
        return
    await message.reply(
        f"✅ کاربر {target_name} با موفقیت به لیست مدیران ربات اضافه شد. اکنون دسترسی به دستورات پنل را دارد."
    )


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.reply_to_message, F.text == "حذف ادمین")
async def remove_bot_admin_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    if message.from_user.id != 1002489873:
        return
    target_user = message.reply_to_message.from_user
    target_user_id = target_user.id
    if target_user_id == 1002489873:
        return
    target_name = _strip_md_special(target_user.full_name or "کاربر")
    try:
        with sqlite3.connect(DB_PATH) as db:
            db.execute("DELETE FROM bot_admins WHERE user_id = ?", (target_user_id,))
            db.commit()
    except Exception:
        return
    await message.reply(f"❌ دسترسی مدیریت کاربر {target_name} لغو شد.")


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text == "لیست ادمین")
async def list_bot_admins_handler(message: Message) -> None:
    if not message.from_user:
        return
    if not await is_bot_admin(message.from_user.id):
        return

    def _rows() -> list[sqlite3.Row]:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            return db.execute(
                """
                SELECT b.user_id, COALESCE(u.full_name, 'نامشخص') AS full_name
                FROM bot_admins b
                LEFT JOIN users u ON u.user_id = b.user_id
                ORDER BY b.created_at ASC, b.user_id ASC
                """
            ).fetchall()

    rows = await asyncio.to_thread(_rows)
    if not rows:
        return
    lines = [
        "📋 **لیست مدیران رسمی پلتفرم کوروشینگ**",
        "--------------------------------",
    ]
    for idx, row in enumerate(rows, start=1):
        name = _strip_md_special(str(row["full_name"] or "نامشخص"))
        uid = int(row["user_id"])
        lines.append(f"{idx}. {name} (🆔 `{uid}`)")
    lines.extend(
        [
            "",
            "💡 **راهنما:**",
            "• برای افزودن مدیر جدید: روی پیام او ریپلای کرده و بنویسید `افزودن ادمین`",
            "• برای حذف مدیر: روی پیام او ریپلای کرده و بنویسید `حذف ادمین`",
        ]
    )
    await message.reply("\n".join(lines), parse_mode="Markdown")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    F.text.regexp(r".*پنل.*"),
)
async def moderation_panel_handler(message: Message) -> None:
    if not message.from_user:
        return
    chat_title = (getattr(message.chat, "title", None) or "").strip()
    if chat_title != "پشتیبانی ادمینی":
        return
    if not await _is_group_admin_user(message.chat.id, message.from_user.id):
        return

    campaigns = await get_all_campaigns()
    if campaigns:
        preview_rows = campaigns[:8]
        campaign_lines = [
            f"• {idx}. {_strip_md_special(str(c.get('name') or 'کمپین بدون نام'))} | کد: `{_strip_md_special(str(c.get('code') or '---'))}` | کلیک: {int(c.get('clicks') or 0)}"
            for idx, c in enumerate(preview_rows, start=1)
        ]
        if len(campaigns) > len(preview_rows):
            campaign_lines.append(f"• ... و {len(campaigns) - len(preview_rows)} کمپین دیگر")
        campaign_summary = "\n".join(campaign_lines)
    else:
        campaign_summary = "• هنوز هیچ کمپینی ثبت نشده است."

    panel_text = (
        "👑 *داشبورد متمرکز مدیریت (سطح CEO)*\n\n"
        "به مرکز فرماندهی «پشتیبانی ادمینی» خوش آمدید.\n"
        "در این پنل، آموزش کامل سیستم کمپین + وضعیت لحظه‌ای عملکرد کمپین‌ها ارائه می‌شود.\n\n"
        "━━━━━━━━━━━━━━\n"
        "📚 *آموزش کامل سیستم کمپین تبلیغاتی*\n"
        "━━━━━━━━━━━━━━\n\n"
        "1) *ایجاد کمپین جدید*\n"
        "• در همین گروه ادمینی دستور `ساخت کمپین` یا `/create_campaign` را ارسال کنید.\n"
        "• ربات ابتدا «نام کمپین» را می‌پرسد (مثلا: تبلیغ اینستاگرام اردیبهشت).\n"
        "• سپس «کد کمپین» را می‌پرسد (فقط انگلیسی/عدد، بدون فاصله؛ مثل `insta_ord`).\n"
        "• پس از ثبت موفق، لینک اختصاصی به شما داده می‌شود:\n"
        f"`https://ble.ir/{BOT_USERNAME}?start=cmp_<campaign_code>`\n\n"
        "2) *منطق Deep Link و رهگیری ورودی‌ها*\n"
        "• وقتی کاربر با لینک کمپین وارد ربات می‌شود، مقدار `start=cmp_...` از ابتدای ورود خوانده می‌شود.\n"
        "• سیستم همان لحظه با `increment_campaign_click` یک کلیک معتبر برای همان کد ثبت می‌کند.\n"
        "• کد کمپین در مسیر ثبت‌نام کاربر نگه‌داری شده و به عنوان `campaign_source` روی پروفایل کاربر ذخیره می‌شود.\n"
        "• نتیجه: از کلیک اولیه تا ثبت‌نام/خرید، کل مسیر انتساب به همان کمپین قابل گزارش‌گیری است.\n\n"
        "3) *گزارش‌گیری و تحلیل عملکرد کمپین‌ها*\n"
        "• برای گزارش کامل از دستور `آمار کمپین` یا `/campaign_stats` استفاده کنید.\n"
        "• این گزارش برای هر کمپین نشان می‌دهد:\n"
        "  - تعداد کلیک ورودی\n"
        "  - تعداد ثبت‌نام موفق\n"
        "  - تعداد خریداران بلیت\n"
        "  - مجموع درآمد منتسب به همان کمپین\n\n"
        "━━━━━━━━━━━━━━\n"
        "📈 *خلاصه لحظه‌ای عملکرد کمپین‌ها (کلیک ورودی)*\n"
        "━━━━━━━━━━━━━━\n"
        f"{campaign_summary}\n\n"
        "💼 *جمع‌بندی مدیریتی:* این داشبورد برای تصمیم‌گیری سریع روی کانال‌های تبلیغاتی، توقف کمپین‌های کم‌بازده و تقویت کمپین‌های پربازده طراحی شده است."
    )
    await message.reply(panel_text, parse_mode="Markdown")


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.regexp(r"^قفل\s+"))
async def group_lock_toggle_handler(message: Message) -> None:
    if not message.from_user or not await is_bot_admin(message.from_user.id):
        return
    name = (message.text or "").replace("قفل", "", 1).strip()
    if not name:
        return
    if name == "گروه":
        try:
            await bot.set_chat_permissions(message.chat.id, ChatPermissions(can_send_messages=False))
        except Exception:
            pass
        GROUP_LOCKS["گروه"] = True
    if name in GROUP_LOCKS:
        GROUP_LOCKS[name] = True
    await message.reply(f"✅ قفل {name} فعال شد.")


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.regexp(r"^(بازکردن|آزادکردن)\s+"))
async def group_unlock_toggle_handler(message: Message) -> None:
    if not message.from_user or not await is_bot_admin(message.from_user.id):
        return
    raw = (message.text or "").strip()
    name = raw.split(maxsplit=1)[1].strip() if len(raw.split(maxsplit=1)) > 1 else ""
    if not name:
        return
    if name == "گروه":
        try:
            await bot.set_chat_permissions(
                message.chat.id,
                ChatPermissions(
                    can_send_messages=True,
                    can_send_audios=True,
                    can_send_documents=True,
                    can_send_photos=True,
                    can_send_videos=True,
                    can_send_video_notes=True,
                    can_send_voice_notes=True,
                    can_send_polls=True,
                    can_send_other_messages=True,
                    can_add_web_page_previews=True,
                    can_change_info=True,
                    can_invite_users=True,
                    can_pin_messages=True,
                    can_manage_topics=True,
                ),
            )
        except Exception:
            pass
        GROUP_LOCKS["گروه"] = False
    if name in GROUP_LOCKS:
        GROUP_LOCKS[name] = False
    await message.reply(f"✅ قفل {name} باز شد.")


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text == "آمار",
    F.reply_to_message,
)
async def user_stats_card_handler(message: Message) -> None:
    if not message.from_user or not message.reply_to_message or not message.reply_to_message.from_user:
        return
    requester = await get_user(message.from_user.id)
    requester_xp = int((requester or {}).get("xp") or 0)
    if requester_xp < 1:
        await message.reply("⚠️ برای مشاهده آمار کاربر، حداقل ۱ XP نیاز دارید.")
        return
    await add_user_xp(message.from_user.id, -1)

    target_user = message.reply_to_message.from_user
    target_user_id = target_user.id
    target_row = await get_user(target_user_id)
    if not target_row:
        await message.reply("این کاربر هنوز در ربات ثبت‌نام نکرده است.")
        return

    total_messages = int((target_row or {}).get("total_messages") or 0)
    warns = int((target_row or {}).get("warns") or 0)
    raw_registered = str((target_row or {}).get("registered_at") or "").strip()
    days_in_group = 0
    if raw_registered:
        try:
            reg_dt = datetime.fromisoformat(raw_registered)
        except Exception:
            try:
                reg_dt = datetime.strptime(raw_registered, "%Y-%m-%d %H:%M:%S")
            except Exception:
                reg_dt = datetime.now()
        days_in_group = max(0, (datetime.now() - reg_dt).days)

    _, past = await get_user_meetups_upcoming_and_past(target_user_id)
    attended_meetups = len(past)
    user_name = _strip_md_special(str((target_row or {}).get("full_name") or target_user.full_name or "کاربر"))

    img_bytes = _build_user_stats_card_image(
        user_name=user_name,
        total_messages=total_messages,
        attended_meetups=attended_meetups,
        warns=warns,
        days_in_group=days_in_group,
    )
    await bot.send_photo(
        chat_id=message.chat.id,
        photo=BufferedInputFile(img_bytes, "stats.png"),
    )


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    F.text == "آمار",
    ~F.reply_to_message,
)
async def group_stats_summary_handler(message: Message) -> None:
    def _stats() -> tuple[int, int]:
        with sqlite3.connect(DB_PATH) as db:
            row_users = db.execute(
                "SELECT COUNT(*) FROM users WHERE COALESCE(is_registered, 0) = 1"
            ).fetchone()
            row_meetups = db.execute(
                "SELECT COUNT(*) FROM meetups WHERE status IN ('approved', 'confirmed', 'active')"
            ).fetchone()
            total_users = int(row_users[0]) if row_users else 0
            active_meetups = int(row_meetups[0]) if row_meetups else 0
            return total_users, active_meetups

    total_users, active_meetups = await asyncio.to_thread(_stats)
    await message.reply(
        _build_group_stats_text(total_users=total_users, active_meetups=active_meetups),
        parse_mode="Markdown",
    )


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text == "تگ")
async def tag_recent_active_users_handler(message: Message) -> None:
    if not message.from_user:
        return
    # CRITICAL SECURITY: only Super-Admin can run this command.
    if message.from_user.id != 1002489873:
        return
    if not message.reply_to_message:
        return

    if not RECENT_CHATTERS:
        warn_msg = await message.reply("کسی اخیراً چت نکرده!")

        async def _cleanup_empty_tag_warning() -> None:
            await asyncio.sleep(3)
            schedule_optional_message_delete(warn_msg)
            schedule_optional_message_delete(message)

        asyncio.create_task(_cleanup_empty_tag_warning())
        return

    chatters_list = list(RECENT_CHATTERS)
    chunks = [chatters_list[i:i + 5] for i in range(0, len(chatters_list), 5)]
    for chunk in chunks:
        mentions = " ".join([f"<a href='tg://user?id={u['id']}'>{u['name']}</a>" for u in chunk])
        await message.reply_to_message.reply(
            f"🔔 بیاین این پیام رو ببینین:\n{mentions}",
            parse_mode="HTML",
        )
        await asyncio.sleep(1.5)
    schedule_optional_message_delete(message)


# --- Group catch-all handlers: specific commands above, broad moderation/activity below. ---
@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    ~F.from_user.is_bot,
    F.from_user.id.in_(VERIFIED_CACHE),
)
async def group_verified_cache_activity_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    await _track_group_chatter_and_reply_interaction(message)
    if await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    text = (message.text or "").strip()
    await _apply_registered_group_activity(message, message.from_user.id, text)


@dp.message(
    F.chat.type.in_({"group", "supergroup"}),
    ~F.chat.id.in_({ADMIN_GROUP_ID, SUPPORT_GROUP_ID, MONITORING_GROUP_ID}),
    ~F.from_user.is_bot,
    ~F.from_user.id.in_(VERIFIED_CACHE),
    F.from_user.as_("user"),
)
async def group_moderation_handler(message: Message) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    user_id = message.from_user.id
    if user_id in VERIFIED_CACHE:
        return
    cmd_text = (message.text or "").strip()
    if cmd_text.startswith("/"):
        return
    if await _is_group_admin_user(message.chat.id, message.from_user.id):
        return
    if message.poll:
        try:
            await message.delete()
        except Exception:
            pass
        return

    text = (message.text or "").strip()
    lowered = text.lower()

    if GROUP_LOCKS.get("گروه"):
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return

    if GROUP_LOCKS.get("فحش") and message.text:
        if any(word in message.text for word in ALL_RESTRICTED_WORDS):
            await _group_immediate_delete(message)
            await _security_warn_pipeline(message, user_id)
            return

    if GROUP_LOCKS["لینک"] and text and re.search(r"(https?://|t\.me/|ble\.ir/)", lowered):
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["یوزرنیم"] and "@" in text:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["هشتگ"] and "#" in text:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["متن"] and bool(message.text):
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["فوروارد"] and (message.forward_from or message.forward_from_chat):
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["عکس"] and message.photo:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["ویدیو"] and message.video:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["ویس"] and (message.voice or message.audio):
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["گیف"] and message.animation:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["فایل"] and message.document:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["لوکیشن"] and message.location:
        await _group_immediate_delete(message)
        await _security_warn_pipeline(message, user_id)
        return
    if GROUP_LOCKS["اسپم"]:
        current_time = time.time()
        uid_spam = message.from_user.id
        user_spam_history = SPAM_CACHE.get(uid_spam, [])
        user_spam_history = [t for t in user_spam_history if current_time - t < 3]
        user_spam_history.append(current_time)
        SPAM_CACHE[uid_spam] = user_spam_history

        if len(user_spam_history) >= 5:
            await _group_immediate_delete(message)
            await _security_warn_pipeline(message, user_id)
            return

    is_registered = await get_user_registration_status(user_id)
    if is_registered:
        VERIFIED_CACHE.add(user_id)
        processed_users.pop(user_id, None)
        await _track_group_chatter_and_reply_interaction(message)
        await _apply_registered_group_activity(message, user_id, text)
        return

    # Administrative only (not registered / not in cache): delete only — no security_warns, no ban.
    await _group_immediate_delete(message)

    now = time.time()
    last_warned = unverified_last_warning_at.get(user_id, 0.0)
    if now - last_warned < 120.0:
        return

    unverified_last_warning_at[user_id] = now

    user_tag = (
        f"@{message.from_user.username}"
        if message.from_user.username
        else f"**{_strip_md_special(message.from_user.first_name or 'کاربر')}**"
    )
    warning_text = (
        f"👤 کاربر {user_tag} عزیز!\n"
        "ورود شما را به مجموعه «کوروشینگ» خوش‌آمد می‌گوییم.\n\n"
        "⚠️ برای چت کردن در این گروه، ابتدا باید در ربات زیر ثبت‌نام و احراز هویت کنید."
    )

    btn = InlineKeyboardBuilder()
    btn.button(
        text="✅ تکمیل احراز هویت در ربات",
        url=f"https://ble.ir/{BOT_USERNAME}?start=auth",
    )

    warn_msg = await bot.send_message(
        message.chat.id,
        warning_text,
        parse_mode="Markdown",
        reply_markup=btn.as_markup(),
    )

    async def _delete_warning_after_delay(msg: Message) -> None:
        await asyncio.sleep(10)
        schedule_optional_message_delete(msg)

    asyncio.create_task(_delete_warning_after_delay(warn_msg))


@dp.message(F.chat.type == ChatType.PRIVATE, F.text.in_({"👤 پروفایل من", "👤 پروفایل و کیف پول", "👤 پروفایل"}))
async def profile_wallet_handler(message: Message) -> None:
    if not message.from_user:
        return

    user_id = message.from_user.id
    user_data = await get_user(user_id)
    if not user_data or not user_data.get("is_registered"):
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return

    await answer_profile_with_edit_button(message, user_data)


@dp.callback_query(F.data == "edit_profile:menu")
async def edit_profile_menu_callback(callback: CallbackQuery) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await callback.message.answer(
        "کدام مورد را تغییر می‌دهید؟",
        reply_markup=EDIT_PROFILE_FIELD_INLINE,
    )


@dp.callback_query(F.data == "edit_profile:name")
async def edit_profile_start_name(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(EditProfile.full_name)
    await callback.message.answer(
        "نام جدید خود را وارد کنید:",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data == "edit_profile:age")
async def edit_profile_start_age(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(EditProfile.age)
    await callback.message.answer(
        "سن جدید خود را به عدد وارد کنید:",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data == "edit_profile:province")
async def edit_profile_start_province(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(EditProfile.province)
    await callback.message.answer(
        "استان جدید خود را از لیست انتخاب کنید:",
        reply_markup=register_province_keyboard,
    )


@dp.callback_query(F.data == "edit_profile:gender")
async def edit_profile_start_gender(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(EditProfile.gender)
    await callback.message.answer(
        "جنسیت خود را انتخاب کنید:",
        reply_markup=register_gender_keyboard,
    )


@dp.callback_query(F.data == "edit_profile:rel_status")
async def edit_profile_start_rel_status(callback: CallbackQuery, state: FSMContext) -> None:
    await safe_callback_answer(callback)
    if not callback.from_user or not callback.message:
        return
    if callback.message.chat.type != ChatType.PRIVATE:
        return
    ud = await get_user(callback.from_user.id)
    if not ud or not ud.get("is_registered"):
        await safe_callback_answer(callback, "ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(EditProfile.relationship_status)
    await callback.message.answer(
        "وضعیت تاهل/رابطه خود را انتخاب کنید:",
        reply_markup=rel_status_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, EditProfile.full_name, F.text)
async def edit_profile_save_name(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return
    if message.text.strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    name = message.text.strip()
    if len(name) < 2 or len(name) > 120:
        await message.answer("لطفاً نامی معتبر (۲ تا ۱۲۰ نویسه) وارد کنید.")
        return
    await update_user_profile_fields(message.from_user.id, full_name=name)
    invalidate_user_profile_cache(message.from_user.id)
    await state.clear()
    ud = await get_user(message.from_user.id)
    if not ud:
        return
    await message.answer("*نام شما به‌روز شد.*", parse_mode="Markdown")
    await answer_profile_with_edit_button(message, ud)


@dp.message(F.chat.type == ChatType.PRIVATE, EditProfile.age, F.text)
async def edit_profile_save_age(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return
    age_text = message.text.strip()
    if age_text == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    if not age_text.isdigit():
        await message.answer("سن باید عدد باشد. لطفاً دوباره وارد کنید:")
        return
    age = int(age_text)
    if age < 18:
        await message.answer(
            "⛔️ *محدودیت سنی*\n"
            "فقط افراد *بالای ۱۸ سال* مجازند.",
            parse_mode="Markdown",
        )
        return
    if age > 99:
        await message.answer("لطفاً سن معتبر وارد کنید.")
        return
    await update_user_profile_fields(message.from_user.id, age=age)
    invalidate_user_profile_cache(message.from_user.id)
    await state.clear()
    ud = await get_user(message.from_user.id)
    if not ud:
        return
    await message.answer("*سن شما به‌روز شد.*", parse_mode="Markdown")
    await answer_profile_with_edit_button(message, ud)


@dp.message(F.chat.type == ChatType.PRIVATE, EditProfile.province, F.text)
async def edit_profile_save_province(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return
    if message.text.strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    if message.text not in VALID_IRAN_PROVINCES:
        await message.answer("لطفاً یکی از استان‌های لیست‌شده را انتخاب کنید.")
        return
    await update_user_profile_fields(message.from_user.id, province=message.text)
    invalidate_user_profile_cache(message.from_user.id)
    await state.clear()
    ud = await get_user(message.from_user.id)
    if not ud:
        return
    await message.answer("*استان شما به‌روز شد.*", parse_mode="Markdown")
    await answer_profile_with_edit_button(message, ud)


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    EditProfile.gender,
    F.text.in_({"مرد 👨", "زن 👩"}),
)
async def edit_profile_save_gender(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return
    await update_user_profile_fields(message.from_user.id, gender=message.text)
    invalidate_user_profile_cache(message.from_user.id)
    await state.clear()
    ud = await get_user(message.from_user.id)
    if not ud:
        return
    await message.answer("*جنسیت شما به‌روز شد.*", parse_mode="Markdown")
    await answer_profile_with_edit_button(message, ud)


@dp.message(F.chat.type == ChatType.PRIVATE, EditProfile.gender, F.text)
async def edit_profile_gender_invalid(message: Message, state: FSMContext) -> None:
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id) if message.from_user else None
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    await message.answer("لطفاً یکی از گزینه‌های جنسیت را انتخاب کنید.")


@dp.message(F.chat.type == ChatType.PRIVATE, EditProfile.relationship_status, F.text)
async def edit_profile_save_relationship_status(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text:
        return
    selected = (message.text or "").strip()
    if selected == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    valid_statuses = ["سینگل 🕊", "در رابطه 💍", "نامشخص 🤐"]
    if selected not in valid_statuses:
        await message.answer("لطفاً وضعیت رابطه را فقط از دکمه‌های کیبورد انتخاب کنید.")
        return
    await update_user_profile_fields(message.from_user.id, relationship_status=selected)
    invalidate_user_profile_cache(message.from_user.id)
    await state.clear()
    ud = await get_user(message.from_user.id)
    if not ud:
        return
    await message.answer("*وضعیت رابطه شما به‌روز شد.*", parse_mode="Markdown")
    await answer_profile_with_edit_button(message, ud)


@dp.message(F.chat.type == ChatType.PRIVATE, F.text.in_({"🔗 لینک گروه", "🔗 لینک گروه کوروشینگ"}))
async def group_link_handler(message: Message) -> None:
    if not message.from_user:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return
    await message.answer(
        "برای پیوستن به جمع ما و دنبال کردن آخرین میتینگ‌ها، از لینک زیر استفاده کن: \n"
        f"{GROUP_LINK}"
        "\n\n🎮 یه خبر خفن!\n"
        "وقتی وارد گروه شدی، می‌تونی کلمه «بازی» رو بفرستی تا داشبورد مینی‌گیم‌ها (مثل فال حافظ 📜 و ایونت‌مچ 🤝) برات باز بشه.\n\n"
        "⚠️ فقط یادت باشه هر بازی ۱ امتیاز (XP) نیاز داره که می‌تونی با چت کردن تو گروه، شرکت در میتینگ‌ها یا دعوت دوستات به دستش بیاری!"
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    F.text.in_(
        {
            "👑 درخواست ارتقا به حساب برگزارکننده",
            "👑 درخواست برگزارکننده شدن",
            "👑 ارتقا به سطح طلایی (VIP)",
        }
    ),
)
async def organizer_apply_entry(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        await state.clear()
        return

    if user.get("is_organizer"):
        level = str(user.get("organizer_level") or "bronze").lower()
        if level == "gold":
            await message.answer("شما هم‌اکنون در سطح *طلایی* هستید. 🌟", parse_mode="Markdown")
            return
        progress = await get_organizer_upgrade_progress(message.from_user.id)
        completed_meetups = int(progress.get("completed_meetups", 0))
        avg_rating = float(progress.get("avg_rating", 0.0))
        upgrade_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="🥇 خرید اشتراک طلایی VIP (۱۰ میلیون تومان)", callback_data="buy_sub:gold")]
            ]
        )
        await message.answer(
            "👑 *به جمع نخبگان کوروشینگ بپیوندید (سطح طلایی)*\n\n"
            "با طلایی شدن، شما دیگر فقط یک برگزارکننده نیستید؛ شما شریک استراتژیک ما هستید.\n\n"
            "✨ *امتیازات ویژه لیدرهای طلایی:*\n"
            "💰 *حداکثر سود:* سهم شما به ۷۰٪ از کل فروش افزایش می‌یابد.\n"
            "🔝 *دیده شدن:* میتینگ‌های شما در صدر لیست ربات پین می‌شود (۳ برابر ورودی بیشتر).\n"
            "🎧 *پشتیبانی VIP:* دسترسی به خط اختصاصی پشتیبانی و اولویت در رسیدگی به درخواست‌ها.\n"
            "🥇 *نشان اعتماد:* تگ طلایی 🥇 کنار نام شما، اعتماد کاربران را برای رزرو فوری جلب می‌کند.\n"
            "🚀 *تبلیغات رایگان:* معرفی دورهمی‌های شما در استوری‌های گروه اصلی کوروشینگ.\n\n"
            "📈 *وضعیت پیشرفت شما برای ارتقای رایگان:*\n"
            f"- تعداد دورهمی‌های موفق: {completed_meetups:,} از ۵۰\n"
            f"- میانگین امتیاز شما: {avg_rating:.2f} از ۵\n\n"
            "💡 *نکته:* شما می‌توانید با برگزاری ۵۰ دورهمی موفق و امتیاز بالای ۴.۵، به صورت رایگان طلایی شوید یا همین حالا با خرید اشتراک VIP، این مسیر را میان‌بر بزنید.",
            parse_mode="Markdown",
            reply_markup=upgrade_kb,
        )
        return

    await state.clear()
    await update_organizer_application(message.from_user.id, application_status="pending_payment")
    payment_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🥉 خرید اشتراک برنزی (۹۰۰ هزار تومان)", callback_data="buy_sub:bronze")],
            [InlineKeyboardButton(text="🥇 خرید اشتراک طلایی VIP (۱۰ میلیون تومان)", callback_data="buy_sub:gold")],
        ]
    )
    await message.answer(
        ORGANIZER_CONTRACT_TEXT,
        parse_mode="Markdown",
        reply_markup=payment_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, F.text == "➕ ثبت دورهمی جدید")
async def organizer_create_meetup_entry(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if not await check_subscription_status(message.from_user.id):
        return
    user_data = await get_user(message.from_user.id)
    if not user_data or not user_data.get("is_organizer"):
        await message.answer(
            "❌ دسترسی غیرمجاز! این بخش فقط برای برگزارکنندگان (لیدرهای) تایید شده فعال است.",
            reply_markup=main_menu(user_data),
        )
        await state.clear()
        return
    await state.clear()
    await state.set_state(CreateMeetup.title)
    await message.answer(
        "*ایجاد دورهمی جدید*\nلطفاً عنوان دورهمی را وارد کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    F.text.in_(
        {
            "💰 کیف پول",
            "💰 کیف پول / درآمد",
            "💰 کیف پول برگزارکننده",
        }
    ),
)
async def wallet_dashboard_handler(message: Message) -> None:
    if not message.from_user:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return
    balance = await get_wallet_balance(message.from_user.id)
    pending_withdrawals = await get_pending_withdrawals_total(message.from_user.id)
    quick_amounts = [100_000, 200_000, 500_000, 900_000, 1_000_000, 5_000_000, 10_000_000]
    amount_rows = [
        [InlineKeyboardButton(text=f"{amt:,} تومان", callback_data=f"pay_charge:{amt}")]
        for amt in quick_amounts
    ]
    wallet_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            *amount_rows,
            [InlineKeyboardButton(text="💳 شارژ با مبلغ دلخواه", callback_data="pay_charge:custom")],
            [
                InlineKeyboardButton(
                    text="📥 درخواست برداشت وجه",
                    callback_data=("withdraw_wallet" if balance >= 50_000 else "withdraw_wallet_blocked"),
                )
            ],
        ]
    )
    await message.answer(
        "🏦 *خزانه‌داری مرکزی کوروشینگ*\n"
        "--------------------------------\n"
        f"💰 موجودی فعلی شما: {balance:,} تومان\n"
        f"⏳ مبالغ در انتظار تسویه: {pending_withdrawals:,} تومان\n"
        "--------------------------------\n"
        "✨ یکی از مبالغ شارژ را انتخاب کنید یا با مبلغ دلخواه حساب خود را تقویت کنید.",
        parse_mode="Markdown",
        reply_markup=wallet_kb,
    )


@dp.callback_query(F.data == "withdraw_wallet_blocked")
async def withdraw_wallet_blocked_callback(callback: CallbackQuery) -> None:
    await callback.answer("❌ حداقل موجودی برای درخواست برداشت ۵۰,۰۰۰ تومان است.", show_alert=True)


@dp.message(F.chat.type == ChatType.PRIVATE, F.text == "🤝 دعوت دوستان و درآمدزایی")
async def referral_dashboard_handler(message: Message) -> None:
    if not message.from_user:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return
    uid = message.from_user.id
    link = f"https://ble.ir/{BOT_USERNAME}?start=ref_{uid}"
    stats = await get_referrer_dashboard_stats(uid)
    total_referred = stats["total_referred"]
    successful_meetups = stats["successful_meetups"]
    total_earned = stats["total_earned"]
    await message.answer(
        "🚀 *سیستم درآمدزایی کوروشینگ*\n\n"
        "با دعوت از دوستانت به کوروشینگ، هم آن‌ها هدیه می‌گیرند و هم شما درآمد کسب می‌کنید!\n\n"
        "🎁 *پاداش ثبت‌نام:* دوست شما بلافاصله ۵,۰۰۰ تومان هدیه می‌گیرد.\n"
        "💰 *پاداش شرکت:* وقتی دوستتان در اولین دورهمی شرکت کند، *۲۰,۰۰۰ تومان* به کیف پول شما واریز می‌شود.\n\n"
        "📊 *آمار فعالیت شما:*\n"
        f"- تعداد کل دعوت‌شدگان: *{total_referred:,} نفر*\n"
        f"- تعداد دوستان شرکت‌کننده در میتینگ: *{successful_meetups:,} نفر*\n"
        f"- مجموع درآمد شما از دعوت: *{total_earned:,} تومان*\n\n"
        "👇 *پیام دوم همین‌جا* (متن تبلیغ و لینک) را برای دوستانت فوروارد کن؛ همان پیام برای دعوت مستقیم مناسب است. 👇",
        parse_mode="Markdown",
    )
    await message.answer(
        "دنبال یه دورهمی خفن و پیدا کردن دوستای جدید می‌گردی؟ 🤩🎉\n\n"
        "پلتفرم *کوروشینگ* پر از برنامه‌ها و ایونت‌های جذابه! با لینک اختصاصی من وارد شو تا همون اول *۵ هزار تومن* هدیه ثبت‌نام بگیری: 👇\n\n"
        f"{link}",
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )


@dp.callback_query(F.data == "charge_wallet")
async def charge_wallet_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    amounts = [100_000, 200_000, 500_000, 1_000_000, 5_000_000]
    rows: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for i, amt in enumerate(amounts, start=1):
        label = f"{amt:,}".replace(",", "٬") + " ت"
        row.append(InlineKeyboardButton(text=label, callback_data=f"pay_charge:{amt}"))
        if i % 2 == 0:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(
        [
            InlineKeyboardButton(
                text="✍️ مبلغ دلخواه (حداقل ۵۰ هزار تومان)",
                callback_data="pay_charge:custom",
            )
        ]
    )
    await state.clear()
    await callback.message.answer(
        "مبلغ شارژ را انتخاب کنید (تومان):",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("pay_charge:"))
async def pay_charge_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    token = callback.data.split(":", maxsplit=1)[1]
    if token == "custom":
        ctx = dp.fsm.get_context(
            bot=bot,
            chat_id=callback.from_user.id,
            user_id=callback.from_user.id,
        )
        await ctx.set_state(WalletStates.waiting_for_custom_amount)
        await callback.answer()
        if callback.message:
            await callback.message.answer(
                "💰 لطفاً مبلغ مورد نظر خود را به تومان وارد کنید (حداقل ۵۰,۰۰۰ تومان):",
                parse_mode="Markdown",
                reply_markup=back_only_keyboard,
            )
        return
    try:
        amount = int(token)
    except ValueError:
        await callback.answer("مبلغ نامعتبر است.", show_alert=True)
        return
    if not zarinpal_provider:
        await callback.answer("درگاه پرداخت پیکربندی نشده است.", show_alert=True)
        return
    txn_id = await create_payment_transaction(
        user_id=callback.from_user.id,
        amount_toman=amount,
        purpose="wallet_charge",
        meta={"source": "quick_button"},
    )
    try:
        authority, pay_url = await zarinpal_provider.request_payment(
            amount_toman=amount,
            user_id=callback.from_user.id,
            description="Kouroshing wallet charge",
            purpose="wallet_charge",
            meta={"txn_id": txn_id},
        )
        await attach_authority_to_payment(txn_id, authority)
    except Exception as e:
        await callback.answer("خطا در اتصال به درگاه. لطفاً بعداً تلاش کنید.", show_alert=True)
        print(f"ZarinPal wallet quick charge request error: {e}")
        return
    await callback.answer("لینک پرداخت آماده شد ✅", show_alert=True)
    if callback.message:
        await callback.message.answer(
            "🔗 *لینک پرداخت زرین‌پال*\n"
            f"مبلغ: *{amount:,} تومان*\n"
            f"{pay_url}",
            parse_mode="Markdown",
            disable_web_page_preview=True,
        )


@dp.message(F.chat.type == ChatType.PRIVATE, WalletStates.waiting_for_custom_amount, F.text)
async def custom_charge_amount_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    amount_raw = (message.text or "").translate(PERSIAN_TO_EN)
    amount_digits = "".join(ch for ch in amount_raw if ch.isdigit())
    if not amount_digits or int(amount_digits) < 50_000:
        await message.answer("❌ مبلغ وارد شده باید عدد و حداقل ۵۰,۰۰۰ تومان باشد.")
        return
    amount = int(amount_digits)
    uid = message.from_user.id
    if not zarinpal_provider:
        await message.answer("درگاه پرداخت پیکربندی نشده است.")
        return
    txn_id = await create_payment_transaction(
        user_id=uid,
        amount_toman=amount,
        purpose="wallet_charge",
        meta={"source": "custom_amount"},
    )
    try:
        authority, zarinpal_link = await zarinpal_provider.request_payment(
            amount_toman=amount,
            user_id=uid,
            description="Kouroshing wallet charge",
            purpose="wallet_charge",
            meta={"txn_id": txn_id},
        )
        await attach_authority_to_payment(txn_id, authority)
    except Exception as e:
        await message.answer("❌ خطا در ایجاد لینک پرداخت. لطفاً مجدداً تلاش کنید.")
        print(f"ZarinPal wallet custom charge request error: {e}")
        return
    await state.clear()
    await message.answer(
        "🔗 *لینک پرداخت زرین‌پال*\n"
        f"مبلغ: *{amount:,} تومان*\n"
        f"{zarinpal_link}",
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )


@dp.callback_query(F.data == "withdraw_wallet")
async def withdraw_wallet_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    balance = await get_wallet_balance(callback.from_user.id)
    if balance < 200_000:
        await callback.answer(
            "❌ حداقل موجودی برای برداشت ۲۰۰,۰۰۰ تومان است.",
            show_alert=True,
        )
        await callback.message.answer(
            "❌ حداقل موجودی برای برداشت ۲۰۰,۰۰۰ تومان است.",
            parse_mode="Markdown",
        )
        return
    await state.set_state(WithdrawStates.waiting_for_card)
    await state.update_data(withdraw_balance=balance)
    await callback.answer()
    await callback.message.answer(
        "💳 لطفاً *شماره کارت ۱۶ رقمی* را وارد کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, WithdrawStates.waiting_for_card, F.text)
async def withdraw_card_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return

    card_raw = (message.text or "").strip().translate(PERSIAN_TO_EN)
    card_number = "".join(ch for ch in card_raw if ch.isdigit())
    if len(card_number) != 16:
        await message.answer("❌ شماره کارت نامعتبر است. لطفاً شماره کارت ۱۶ رقمی وارد کنید.")
        return

    await state.update_data(withdraw_card_number=card_number)
    await state.set_state(WithdrawStates.waiting_for_sheba)
    await message.answer(
        "🏦 لطفاً *شماره شبا* خود را وارد کنید (IR + 24 رقم):",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, WithdrawStates.waiting_for_sheba, F.text)
async def withdraw_sheba_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return

    sheba_raw = (message.text or "").strip().translate(PERSIAN_TO_EN).upper().replace(" ", "")
    if sheba_raw.startswith("IR"):
        sheba_digits = "".join(ch for ch in sheba_raw[2:] if ch.isdigit())
    else:
        sheba_digits = "".join(ch for ch in sheba_raw if ch.isdigit())
    if len(sheba_digits) != 24:
        await message.answer(
            "❌ شماره شبا نامعتبر است. لطفاً شماره شبا را در قالب IR + 24 رقم وارد کنید.",
        )
        return

    data = await state.get_data()
    card_number = str(data.get("withdraw_card_number", "")).strip()
    if not card_number:
        await state.set_state(WithdrawStates.waiting_for_card)
        await message.answer("لطفاً دوباره شماره کارت را وارد کنید:")
        return

    await state.update_data(withdraw_sheba=f"IR{sheba_digits}")
    await state.set_state(WithdrawStates.waiting_for_account_name)
    await message.answer(
        "👤 لطفاً *نام و نام خانوادگی صاحب حساب* را وارد کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, WithdrawStates.waiting_for_account_name, F.text)
async def withdraw_account_name_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    account_name = (message.text or "").strip()
    if len(account_name) < 3:
        await message.answer("❌ نام و نام خانوادگی صاحب حساب نامعتبر است.")
        return
    data = await state.get_data()
    card_number = str(data.get("withdraw_card_number", "")).strip()
    sheba = str(data.get("withdraw_sheba", "")).strip()
    if not card_number or not sheba:
        await state.set_state(WithdrawStates.waiting_for_card)
        await message.answer("اطلاعات ناقص است. لطفاً دوباره شماره کارت را وارد کنید.")
        return
    await state.update_data(withdraw_account_name=account_name)
    await state.set_state(WithdrawStates.confirm_info)
    confirm_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ بله، درسته", callback_data="withdraw_confirm_yes")],
            [InlineKeyboardButton(text="❌ خیر، اصلاح می‌کنم", callback_data="withdraw_confirm_no")],
        ]
    )
    await message.answer(
        "⚠️ *تایید اطلاعات بانکی*\n"
        f"شماره کارت: `{card_number}`\n"
        f"شماره شبا: `{sheba}`\n"
        f"نام صاحب حساب: { _strip_md_special(account_name) }\n\n"
        "آیا از صحت اطلاعات اطمینان دارید؟",
        parse_mode="Markdown",
        reply_markup=confirm_kb,
    )


@dp.callback_query(F.data == "withdraw_confirm_no")
async def withdraw_confirm_no_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        await callback.answer()
        return
    await state.set_state(WithdrawStates.waiting_for_card)
    await callback.answer()
    await callback.message.answer(
        "لطفاً اطلاعات را اصلاح کنیم.\n💳 شماره کارت ۱۶ رقمی را دوباره وارد کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data == "withdraw_confirm_yes")
async def withdraw_confirm_yes_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message or not callback.from_user:
        await callback.answer()
        return
    data = await state.get_data()
    card_number = data.get("withdraw_card_number")
    sheba = data.get("withdraw_sheba")
    account_name = data.get("withdraw_account_name")
    if not card_number or not sheba or not account_name:
        await state.set_state(WithdrawStates.waiting_for_card)
        await callback.answer("اطلاعات کامل نیست. دوباره شروع کنید.", show_alert=True)
        await callback.message.answer("💳 لطفاً شماره کارت را وارد کنید:")
        return
    await state.set_state(WithdrawStates.waiting_for_amount)
    await callback.answer()
    await callback.message.answer(
        "💸 چه مبلغی را می‌خواهید برداشت کنید؟ (به تومان)",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, WithdrawStates.waiting_for_amount, F.text)
async def withdraw_amount_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return

    amount_raw = (message.text or "").translate(PERSIAN_TO_EN)
    amount_digits = "".join(ch for ch in amount_raw if ch.isdigit())
    if not amount_digits:
        await message.answer("❌ مبلغ باید عدد باشد.")
        return
    amount = int(amount_digits)
    if amount < 200_000:
        await message.answer(
            "❌ حداقل مبلغ برداشت ۲۰۰,۰۰۰ تومان است.",
            parse_mode="Markdown",
        )
        return

    uid = message.from_user.id
    user_data = await get_user(uid)
    if not user_data:
        await state.clear()
        return
    balance = await get_wallet_balance(uid)
    if amount > balance:
        await message.answer("❌ مبلغ درخواستی از موجودی فعلی بیشتر است.")
        return

    data = await state.get_data()
    card_number = str(data.get("withdraw_card_number", "")).strip()
    sheba = str(data.get("withdraw_sheba", ""))
    account_name = str(data.get("withdraw_account_name", "")).strip()
    if not card_number or not sheba or not account_name:
        await state.set_state(WithdrawStates.waiting_for_card)
        await message.answer("اطلاعات بانکی ناقص است. لطفاً دوباره از شماره کارت شروع کنید.")
        return

    await update_wallet_balance(uid, balance - amount)
    request_id = await create_withdrawal_request(uid, amount, card_number, sheba, account_name)

    fn = (user_data.get("full_name") or message.from_user.full_name or "کاربر").strip()
    uid = message.from_user.id
    safe_fn = _strip_md_special(fn) or "کاربر"
    user_tag = _admin_user_tag_from_telegram(message.from_user)
    role = "لیدر" if user_data.get("is_organizer") else "کاربر"
    admin_text = (
        "💰 *درخواست تسویه حساب (برداشت وجه)*\n"
        f"👤 کاربر: {safe_fn} | {user_tag} | ID: {uid}\n"
        f"💰 مبلغ درخواستی: {amount:,} تومان\n"
        f"💳 شماره کارت: `{card_number}`\n"
        f"🏦 شماره شبا: `{sheba}`\n"
        f"👤 صاحب حساب: {_strip_md_special(account_name)}"
    )
    admin_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ واریز شد (تایید)",
                    callback_data=f"approve_withdraw:{request_id}",
                ),
                InlineKeyboardButton(
                    text="❌ رد درخواست (توضیح)",
                    callback_data=f"reject_withdraw:{request_id}",
                ),
            ],
        ]
    )
    try:
        await bot.send_message(
            chat_id=ADMIN_GROUP_ID,
            text=admin_text,
            parse_mode="Markdown",
            reply_markup=admin_kb,
        )
    except Exception:
        await message.answer("ارسال درخواست ناموفق بود. بعداً تلاش کنید.")
        return

    await state.clear()
    await message.answer(
        "✅ درخواست برداشت شما ثبت و برای مدیریت ارسال شد.",
        reply_markup=get_dashboard_menu(await get_user(uid)),
    )


@dp.callback_query(F.data.startswith("approve_withdraw:"))
@dp.callback_query(F.data.startswith("admin_paid:"))
async def admin_paid_withdraw_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message:
        await callback.answer()
        return
    request_id: int | None = None
    user_id = 0
    amount = 0
    try:
        parts = callback.data.split(":")
        if len(parts) == 2:
            request_id = int(parts[1])
            req = await get_withdrawal_request_by_id(request_id)
            if not req:
                await callback.answer("درخواست یافت نشد.", show_alert=True)
                return
            user_id = int(req.get("user_id") or 0)
            amount = int(req.get("amount") or 0)
            ok = await mark_withdrawal_request_paid_by_id(request_id)
            if not ok:
                await callback.answer("این درخواست قبلاً پردازش شده یا معتبر نیست.", show_alert=True)
                return
        else:
            _, uid_s, amount_s = callback.data.split(":", maxsplit=2)
            user_id = int(uid_s)
            amount = int(amount_s)
            request_id = await mark_withdrawal_request_paid(user_id, amount)
            if request_id is None:
                await callback.answer("درخواست معتبری برای این مبلغ پیدا نشد.", show_alert=True)
                return
    except (ValueError, IndexError):
        await callback.answer("داده نامعتبر است.", show_alert=True)
        return

    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                "✅ *واریز با موفقیت انجام شد!*\n"
                f"مبلغ {amount:,} تومان به شماره کارت شما واریز گردید. با تشکر از همراهی شما با کوروشینگ."
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass

    if callback.message.text:
        done_text = callback.message.text + f"\n\n✅ *وضعیت:* پرداخت شد (`{amount:,}` تومان)"
        try:
            await callback.message.edit_text(done_text, parse_mode="Markdown")
        except Exception:
            pass
    await callback.answer("تسویه با موفقیت ثبت شد.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    F.text.in_(
        {
            "🛠 پشتیبانی/راهنما",
            "پشتیبانی/راهنما",
            "🛠 پشتیبانی",
            "🎧 پشتیبانی",
        }
    ),
)
async def support_handler(message: Message) -> None:
    if not message.from_user:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return
    await message.answer(
        "بخش پشتیبانی و راهنما — یکی از گزینه‌ها را انتخاب کنید:",
        reply_markup=support_root_keyboard(),
    )


@dp.callback_query(F.data == "sroot")
async def support_menu_root_callback(callback: CallbackQuery) -> None:
    if not callback.message:
        await callback.answer()
        return
    try:
        await callback.message.edit_text(
            "بخش پشتیبانی و راهنما — یکی از گزینه‌ها را انتخاب کنید:",
            reply_markup=support_root_keyboard(),
        )
    except Exception:
        await callback.message.answer(
            "بخش پشتیبانی و راهنما — یکی از گزینه‌ها را انتخاب کنید:",
            reply_markup=support_root_keyboard(),
        )
    await callback.answer()


@dp.callback_query(F.data == "sfaq")
async def support_faq_menu_callback(callback: CallbackQuery) -> None:
    if not callback.message:
        await callback.answer()
        return
    try:
        await callback.message.edit_text(
            "📚 *سوالات متداول کوروشینگ*\nدسته موردنظر را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=faq_questions_keyboard(),
        )
    except Exception:
        await callback.message.answer(
            "📚 *سوالات متداول کوروشینگ*\nدسته موردنظر را انتخاب کنید:",
            parse_mode="Markdown",
            reply_markup=faq_questions_keyboard(),
        )
    await callback.answer()


@dp.callback_query(F.data.startswith("sfq:"))
async def support_faq_answer_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message:
        await callback.answer()
        return
    key = callback.data.split(":", maxsplit=1)[1]
    answer = FAQ_ANSWERS.get(key)
    if not answer:
        await callback.answer("این مورد موجود نیست.", show_alert=True)
        return
    back_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔙 بازگشت به سوالات متداول", callback_data="sfaq")],
            [InlineKeyboardButton(text="🏠 منوی اصلی", callback_data="sfq_home")],
        ]
    )
    try:
        await callback.message.edit_text(answer, parse_mode="Markdown", reply_markup=back_kb)
    except Exception:
        await callback.message.answer(answer, parse_mode="Markdown", reply_markup=back_kb)
    await callback.answer()


@dp.callback_query(F.data == "sfq_home")
async def support_faq_home_callback(callback: CallbackQuery) -> None:
    if not callback.message or not callback.from_user:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    await callback.answer()
    await callback.message.answer(
        "🏠 به منوی اصلی بازگشتید.",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data),
    )


@dp.callback_query(F.data == "stkt")
async def support_ticket_start_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    last = await get_last_ticket_time(callback.from_user.id)
    if last is not None:
        elapsed = datetime.now() - last
        if elapsed < timedelta(hours=1):
            remaining = timedelta(hours=1) - elapsed
            mins = max(1, int(remaining.total_seconds() // 60))
            await callback.answer(
                f"حداکثر یک پیام پشتیبانی در هر ساعت مجاز است. {mins} دقیقه دیگر تلاش کنید.",
                show_alert=True,
            )
            return
    await state.set_state(SupportStates.waiting_for_ticket)
    await callback.answer()
    await callback.message.answer(
        "📞 *ارتباط با تیم پشتیبانی کوروشینگ*\n\n"
        "لطفاً سوال، مشکل یا پیشنهاد خود را به صورت کامل تایپ کرده و *فقط در قالب یک پیام* ارسال کنید.\n"
        "(از ارسال پیام‌های تکه‌تکه خودداری کنید تا سریع‌تر به درخواست شما رسیدگی شود.)",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.callback_query(F.data == "srpt")
async def support_report_start_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("ابتدا ثبت‌نام را کامل کنید.", show_alert=True)
        return
    await state.set_state(SupportStates.waiting_for_report)
    await callback.answer()
    await callback.message.answer(
        "*💰 شکارچی کوروشینگ شوید!* \n"
        "اگر لیدری را شناسایی کنید که سعی دارد دورهمی را خارج از پلتفرم برگزار کند، با ارسال مدارک "
        "(اسکرین‌شات، وویس، یا لینک) *۵۰۰ هزار تومان* جایزه نقدی بگیرید! مدارک خود را همینجا ارسال کنید:",
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_ticket, F.text)
async def support_ticket_text_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        user_data = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(user_data))
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await state.clear()
        return
    last = await get_last_ticket_time(message.from_user.id)
    if last is not None and datetime.now() - last < timedelta(hours=1):
        await state.clear()
        await message.answer(
            "ارسال پیام پشتیبانی در این بازه مجاز نیست. حداکثر یک درخواست در هر ساعت.",
            reply_markup=get_dashboard_menu(user_data),
        )
        return
    full_name = (user_data.get("full_name") or message.from_user.full_name or "کاربر").strip()
    role = "لیدر" if user_data.get("is_organizer") else "کاربر"
    user_tag = _admin_user_tag_from_telegram(message.from_user)
    header = ticket_header_block(full_name, message.from_user.id, role=role, user_tag=user_tag)
    body = _strip_md_special((message.text or "").strip())
    try:
        await bot.send_message(
            chat_id=SUPPORT_GROUP_ID,
            text=f"{header}\n\n💬 متن پیام:\n{body}",
            parse_mode="Markdown",
        )
    except Exception:
        await message.answer("ارسال پیام پشتیبانی ناموفق بود. لطفاً بعداً تلاش کنید.")
        return
    await set_last_ticket_time(message.from_user.id)
    await state.clear()
    await message.answer(
        "✅ *پیام شما با موفقیت به تیم پشتیبانی ارسال شد.*\n"
        "پشتیبان‌های ما در اسرع وقت درخواست شما را بررسی کرده و پاسخ را همینجا در ربات برای شما ارسال می‌کنند.",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data),
    )


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_ticket, F.photo)
async def support_ticket_photo_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.photo:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await state.clear()
        return
    last = await get_last_ticket_time(message.from_user.id)
    if last is not None and datetime.now() - last < timedelta(hours=1):
        await state.clear()
        await message.answer(
            "ارسال پیام پشتیبانی در این بازه مجاز نیست. حداکثر یک درخواست در هر ساعت.",
            reply_markup=get_dashboard_menu(user_data),
        )
        return
    full_name = (user_data.get("full_name") or message.from_user.full_name or "کاربر").strip()
    role = "لیدر" if user_data.get("is_organizer") else "کاربر"
    user_tag = _admin_user_tag_from_telegram(message.from_user)
    header = ticket_header_block(full_name, message.from_user.id, role=role, user_tag=user_tag)
    cap_tail = (message.caption or "").strip()
    try:
        await bot.send_message(
            chat_id=SUPPORT_GROUP_ID,
            text=header,
            parse_mode="Markdown",
        )
        await bot.send_photo(
            chat_id=SUPPORT_GROUP_ID,
            photo=message.photo[-1].file_id,
            caption=cap_tail if cap_tail else None,
        )
    except Exception:
        await message.answer("ارسال پیام پشتیبانی ناموفق بود. لطفاً بعداً تلاش کنید.")
        return
    await set_last_ticket_time(message.from_user.id)
    await state.clear()
    await message.answer(
        "✅ *پیام شما با موفقیت به تیم پشتیبانی ارسال شد.*\n"
        "پشتیبان‌های ما در اسرع وقت درخواست شما را بررسی کرده و پاسخ را همینجا در ربات برای شما ارسال می‌کنند.",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data),
    )


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_ticket, F.video)
async def support_ticket_video_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.video:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await state.clear()
        return
    last = await get_last_ticket_time(message.from_user.id)
    if last is not None and datetime.now() - last < timedelta(hours=1):
        await state.clear()
        await message.answer(
            "ارسال پیام پشتیبانی در این بازه مجاز نیست. حداکثر یک درخواست در هر ساعت.",
            reply_markup=get_dashboard_menu(user_data),
        )
        return
    full_name = (user_data.get("full_name") or message.from_user.full_name or "کاربر").strip()
    role = "لیدر" if user_data.get("is_organizer") else "کاربر"
    user_tag = _admin_user_tag_from_telegram(message.from_user)
    header = ticket_header_block(full_name, message.from_user.id, role=role, user_tag=user_tag)
    cap_tail = (message.caption or "").strip()
    try:
        await bot.send_message(
            chat_id=SUPPORT_GROUP_ID,
            text=header,
            parse_mode="Markdown",
        )
        await bot.send_video(
            chat_id=SUPPORT_GROUP_ID,
            video=message.video.file_id,
            caption=cap_tail if cap_tail else None,
        )
    except Exception:
        await message.answer("ارسال پیام پشتیبانی ناموفق بود. لطفاً بعداً تلاش کنید.")
        return
    await set_last_ticket_time(message.from_user.id)
    await state.clear()
    await message.answer(
        "✅ *پیام شما با موفقیت به تیم پشتیبانی ارسال شد.*\n"
        "پشتیبان‌های ما در اسرع وقت درخواست شما را بررسی کرده و پاسخ را همینجا در ربات برای شما ارسال می‌کنند.",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data),
    )


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_ticket)
async def support_ticket_invalid_handler(message: Message) -> None:
    await message.answer("لطفاً فقط متن، عکس یا ویدیو ارسال کنید.")


async def _forward_report_evidence(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        user_data = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(user_data))
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await state.clear()
        return
    full_name = (user_data.get("full_name") or message.from_user.full_name or "کاربر").strip()
    role = "لیدر" if user_data.get("is_organizer") else "کاربر"
    user_tag = _admin_user_tag_from_telegram(message.from_user)
    header = report_header_block(full_name, message.from_user.id, role=role, user_tag=user_tag)
    try:
        if message.text and (message.text or "").strip():
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=(message.text or "").strip(),
            )
        elif message.photo:
            cap = (message.caption or "").strip()
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_photo(
                chat_id=SUPPORT_GROUP_ID,
                photo=message.photo[-1].file_id,
                caption=cap if cap else None,
            )
        elif message.video:
            cap = (message.caption or "").strip()
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_video(
                chat_id=SUPPORT_GROUP_ID,
                video=message.video.file_id,
                caption=cap if cap else None,
            )
        elif message.voice:
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_voice(
                chat_id=SUPPORT_GROUP_ID,
                voice=message.voice.file_id,
            )
        elif message.audio:
            cap = (message.caption or "").strip()
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_audio(
                chat_id=SUPPORT_GROUP_ID,
                audio=message.audio.file_id,
                caption=cap if cap else None,
            )
        elif message.document:
            cap = (message.caption or "").strip()
            await bot.send_message(
                chat_id=SUPPORT_GROUP_ID,
                text=header,
                parse_mode="Markdown",
            )
            await bot.send_document(
                chat_id=SUPPORT_GROUP_ID,
                document=message.document.file_id,
                caption=cap if cap else None,
            )
        else:
            await message.answer("لطفاً متن، عکس، ویدیو، وویس یا فایل مرتبط ارسال کنید.")
            return
    except Exception:
        await message.answer("ارسال گزارش ناموفق بود. لطفاً بعداً تلاش کنید.")
        return
    await state.clear()
    await message.answer(
        "گزارش شما دریافت شد. در صورت تأیید، با شما از طریق ربات تماس گرفته می‌شود.",
        reply_markup=get_dashboard_menu(user_data),
    )


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.text)
async def support_report_text_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.photo)
async def support_report_photo_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.video)
async def support_report_video_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.voice)
async def support_report_voice_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.audio)
async def support_report_audio_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report, F.document)
async def support_report_document_handler(message: Message, state: FSMContext) -> None:
    await _forward_report_evidence(message, state)


@dp.message(F.chat.type == ChatType.PRIVATE, SupportStates.waiting_for_report)
async def support_report_invalid_handler(message: Message) -> None:
    await message.answer("لطفاً متن، عکس، ویدیو، وویس یا فایل مرتبط ارسال کنید.")


@dp.message(F.chat.id == SUPPORT_GROUP_ID, Command("broadcast"))
async def admin_broadcast_start_handler(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminBroadcastStates.waiting_for_content)
    await message.reply(
        "📣 پیام همگانی را ارسال کنید (متن، عکس یا ویدیو).",
        parse_mode="Markdown",
    )


@dp.message(F.chat.id == SUPPORT_GROUP_ID, F.text == "📣 ارسال پیام همگانی")
async def admin_broadcast_start_button_handler(message: Message, state: FSMContext) -> None:
    await state.set_state(AdminBroadcastStates.waiting_for_content)
    await message.reply(
        "📣 پیام همگانی را ارسال کنید (متن، عکس یا ویدیو).",
        parse_mode="Markdown",
    )


@dp.message(F.chat.id == SUPPORT_GROUP_ID, AdminBroadcastStates.waiting_for_content)
async def admin_broadcast_send_handler(message: Message, state: FSMContext) -> None:
    if message.reply_to_message:
        # Allow support reply handler to process admin replies.
        return
    users = await get_all_users()
    sent_count = 0
    for uid in users:
        try:
            if message.text:
                await bot.send_message(chat_id=uid, text=message.text, parse_mode="Markdown")
            elif message.photo:
                await bot.send_photo(
                    chat_id=uid,
                    photo=message.photo[-1].file_id,
                    caption=message.caption if message.caption else None,
                    parse_mode="Markdown" if message.caption else None,
                )
            elif message.video:
                await bot.send_video(
                    chat_id=uid,
                    video=message.video.file_id,
                    caption=message.caption if message.caption else None,
                    parse_mode="Markdown" if message.caption else None,
                )
            else:
                continue
            sent_count += 1
        except Exception:
            continue
    await state.clear()
    await message.reply(f"✅ پیام برای {sent_count:,} کاربر فعال ارسال شد.")


# --- Targeted broadcast (CEO-only, private /broadcast) ---

TARGETED_BROADCAST_AGE_OPTIONS: tuple[str, ...] = (
    "۱۸ تا ۲۵ سال",
    "۲۶ تا ۳۹ سال",
    "۴۰ سال به بالا",
)


def _tb_gender_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="پسر", callback_data="tb:g:p"),
                InlineKeyboardButton(text="دختر", callback_data="tb:g:d"),
            ],
            [InlineKeyboardButton(text="همه", callback_data="tb:g:a")],
        ]
    )


def _tb_status_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="سینگل", callback_data="tb:s:s"),
                InlineKeyboardButton(text="رل", callback_data="tb:s:r"),
            ],
            [
                InlineKeyboardButton(text="نامشخص", callback_data="tb:s:u"),
                InlineKeyboardButton(text="همه", callback_data="tb:s:a"),
            ],
        ]
    )


def _tb_age_keyboard() -> InlineKeyboardMarkup:
    row = [
        InlineKeyboardButton(text=label, callback_data=f"tb:a:{idx}")
        for idx, label in enumerate(TARGETED_BROADCAST_AGE_OPTIONS)
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[row, [InlineKeyboardButton(text="همه", callback_data="tb:a:a")]]
    )


def _tb_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="تایید و ارسال نهایی", callback_data="tb:yes")],
            [InlineKeyboardButton(text="❌ انصراف", callback_data="tb:no")],
        ]
    )


def _tb_label(val: str | None, all_label: str = "همه") -> str:
    return all_label if val is None else val


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Command("broadcast"),
    F.from_user.id == BROADCAST_CEO_USER_ID,
)
async def targeted_broadcast_entry(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    await state.set_state(TargetedBroadcastStates.choosing_gender)
    await state.update_data(tb_gender=None, tb_status=None, tb_age_range=None)
    await message.answer(
        "📣 *پیام همگانی هدفمند*\n\n"
        "۱ از ۵) لطفاً جنسیت مخاطب را انتخاب کنید:",
        parse_mode="Markdown",
        reply_markup=_tb_gender_keyboard(),
    )


@dp.callback_query(
    TargetedBroadcastStates.choosing_gender,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.data.regexp(r"^tb:g:[pda]$"),
)
async def targeted_broadcast_cb_gender(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    key = callback.data[-1]
    gender_map = {"p": "پسر", "d": "دختر", "a": None}
    await state.update_data(tb_gender=gender_map[key])
    await state.set_state(TargetedBroadcastStates.choosing_status)
    await callback.message.edit_text(
        "۲ از ۵) وضعیت رابطه مخاطب را انتخاب کنید:",
        reply_markup=_tb_status_keyboard(),
    )
    await callback.answer()


@dp.callback_query(
    TargetedBroadcastStates.choosing_status,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.data.regexp(r"^tb:s:[srua]$"),
)
async def targeted_broadcast_cb_status(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    key = callback.data[-1]
    status_map = {"s": "سینگل", "r": "رل", "u": "نامشخص", "a": None}
    await state.update_data(tb_status=status_map[key])
    await state.set_state(TargetedBroadcastStates.choosing_age)
    await callback.message.edit_text(
        "۳ از ۵) بازه سنی مخاطب را انتخاب کنید\n"
        "(همان دسته‌های سنی محدودیت دورهمی در ربات؛ سن کاربران از ثبت‌نام عددی است):",
        reply_markup=_tb_age_keyboard(),
    )
    await callback.answer()


@dp.callback_query(
    TargetedBroadcastStates.choosing_age,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.data.regexp(r"^tb:a:([012a])$"),
)
async def targeted_broadcast_cb_age(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    suffix = callback.data.rsplit(":", 1)[-1]
    if suffix == "a":
        age_range = None
    else:
        idx = int(suffix)
        age_range = TARGETED_BROADCAST_AGE_OPTIONS[idx]
    await state.update_data(tb_age_range=age_range)
    await state.set_state(TargetedBroadcastStates.waiting_content)
    await callback.message.edit_text(
        "۴ از ۵) متن یا عکس پیام را بفرستید (برای عکس می‌توانید کپشن هم بگذارید).",
        reply_markup=None,
    )
    await callback.answer()


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    TargetedBroadcastStates.waiting_content,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.content_type.in_({ContentType.TEXT, ContentType.PHOTO}),
)
async def targeted_broadcast_content(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    g = data.get("tb_gender")
    s = data.get("tb_status")
    a = data.get("tb_age_range")
    if message.photo:
        photo = message.photo[-1]
        await state.update_data(
            tb_photo_id=photo.file_id,
            tb_caption=(message.caption or "").strip() or None,
            tb_text=None,
        )
        preview = "📷 *عکس* با " + ("کپشن" if message.caption else "بدون کپشن")
    else:
        text_body = (message.text or "").strip()
        if not text_body:
            await message.answer("لطفاً یک متن غیرخالی بفرستید یا عکس ارسال کنید.")
            return
        await state.update_data(tb_text=text_body, tb_photo_id=None, tb_caption=None)
        preview = "📝 *متن* (نمونه در ارسال نهایی همان متن خواهد بود)"
    summary = (
        "۵ از ۵) *خلاصه فیلترها*\n"
        f"• جنسیت: {_tb_label(g)}\n"
        f"• وضعیت رابطه: {_tb_label(s)}\n"
        f"• بازه سنی: {_tb_label(a)}\n"
        f"• محتوا: {preview}\n\n"
        "در صورت تأیید، پیام به همه کاربران مطابق فیلتر ارسال می‌شود."
    )
    await state.set_state(TargetedBroadcastStates.confirming)
    await message.answer(summary, parse_mode="Markdown", reply_markup=_tb_confirm_keyboard())


@dp.callback_query(
    TargetedBroadcastStates.confirming,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.data == "tb:no",
)
async def targeted_broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        await callback.answer()
        return
    await state.clear()
    await callback.message.edit_text("❌ ارسال همگانی لغو شد.")
    await callback.answer()


@dp.callback_query(
    TargetedBroadcastStates.confirming,
    F.from_user.id == BROADCAST_CEO_USER_ID,
    F.data == "tb:yes",
)
async def targeted_broadcast_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.message:
        await callback.answer()
        return
    data = await state.get_data()
    g = data.get("tb_gender")
    s = data.get("tb_status")
    a = data.get("tb_age_range")
    photo_id = data.get("tb_photo_id")
    caption = data.get("tb_caption")
    text_body = data.get("tb_text")
    await callback.answer("در حال ارسال…")
    user_ids = await get_filtered_users(gender=g, status=s, age_range=a)
    success_count = 0
    for uid in user_ids:
        try:
            if photo_id:
                await bot.send_photo(
                    chat_id=uid,
                    photo=photo_id,
                    caption=caption,
                    parse_mode="Markdown" if caption else None,
                )
            elif text_body:
                await bot.send_message(chat_id=uid, text=text_body, parse_mode="Markdown")
            else:
                continue
            success_count += 1
        except Exception:
            pass
        await asyncio.sleep(0.03)
    await state.clear()
    await callback.message.edit_text(
        f"✅ پیام برای {success_count} نفر با موفقیت ارسال شد.",
        reply_markup=None,
    )


@dp.message(F.chat.id == ADMIN_GROUP_ID, Command("upcoming_list"))
async def upcoming_list_admin_handler(message: Message) -> None:
    today_g = datetime.now().date()
    today_j = jdatetime.date.fromgregorian(date=today_g).strftime("%Y/%m/%d")

    def _load_rows() -> list[dict]:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                """
                SELECT
                    m.*,
                    COALESCE(u.full_name, 'نامشخص') AS organizer_name,
                    (
                        SELECT COUNT(*)
                        FROM registrations r
                        WHERE r.meetup_id = m.id
                    ) AS current_participants_count,
                    (
                        SELECT AVG(mr.rating)
                        FROM meetup_ratings mr
                        INNER JOIN meetups mm ON mm.id = mr.meetup_id
                        WHERE mm.organizer_id = m.organizer_id
                    ) AS organizer_rating
                FROM meetups m
                LEFT JOIN users u ON u.user_id = m.organizer_id
                WHERE m.status = 'approved'
                  AND COALESCE(m.start_date, SUBSTR(m.datetime_str, 1, 10)) >= ?
                ORDER BY COALESCE(m.start_date, SUBSTR(m.datetime_str, 1, 10)) ASC,
                         SUBSTR(m.datetime_str, 12, 5) ASC
                """,
                (today_j,),
            ).fetchall()
            return [dict(r) for r in rows]

    rows = await asyncio.to_thread(_load_rows)
    if not rows:
        await message.answer("در لیست تمام دورهمی‌های فعال، موردی یافت نشد.")
        return

    for meetup in rows:
        title = _strip_md_special(str(meetup.get("title") or ""))
        category = _strip_md_special(str(meetup.get("category") or "عمومی"))
        description = _strip_md_special(str(meetup.get("description") or ""))
        organizer_name = _strip_md_special(str(meetup.get("organizer_name") or "نامشخص"))
        rating_val = meetup.get("organizer_rating")
        rating = f"{float(rating_val):.1f}" if rating_val is not None else "0.0"
        capacity = int(meetup.get("capacity") or 0)
        participants = int(meetup.get("current_participants_count") or 0)
        gender_text = "پسر و دختر (ظرفیت برابر)" if int(meetup.get("gender_balance_required") or 0) == 1 else "آزاد"
        age_limit = _strip_md_special(str(meetup.get("age_limit") or "بدون محدودیت"))
        location_area = _strip_md_special(str(meetup.get("area") or meetup.get("province") or "نامشخص"))
        start_date = _strip_md_special(str(meetup.get("start_date") or str(meetup.get("datetime_str") or "").split(" ", maxsplit=1)[0]))
        end_date = _strip_md_special(str(meetup.get("end_date") or start_date))

        text = (
            f"🔖 *نام میتینگ:* {title}\n"
            f"🗂 *دسته بندی:* {category}\n"
            f"📝 *توضیحات میتینگ:* {description}\n"
            f"👤 *نام و امتیاز برگزارکننده:* {organizer_name} | {rating} ستاره\n"
            f"👥 *ظرفیت:* {capacity} نفر\n"
            f"✅ *تعداد شرکت کنندگان تا الان:* {participants}\n"
            f"⚖️ *جنسیت:* {gender_text}\n"
            f"🔞 *محدودیت سنی:* {age_limit}\n"
            f"📍 *محدوده:* {location_area}\n"
            f"📅 *زمان:* از {start_date} تا {end_date}"
        )
        photo_id = str(meetup.get("photo_id") or "").strip()
        try:
            if photo_id:
                await bot.send_photo(
                    chat_id=message.chat.id,
                    photo=photo_id,
                    caption=text,
                    parse_mode="Markdown",
                )
            else:
                await bot.send_message(
                    chat_id=message.chat.id,
                    text=text,
                    parse_mode="Markdown",
                )
        except Exception:
            continue

@dp.message(F.chat.id == ADMIN_GROUP_ID, Command("test_survey"))
async def test_survey_admin_handler(message: Message) -> None:
    text = (message.text or "").strip()
    parts = text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        await message.answer("فرمت صحیح: `/test_survey {meetup_id}`", parse_mode="Markdown")
        return
    meetup_id = int(parts[1].strip())
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await message.answer("دورهمی موردنظر یافت نشد.", parse_mode="Markdown")
        return
    await send_survey_for_meetup(bot, meetup_id, str(meetup.get("title") or "بدون عنوان"))
    await message.answer(
        f"✅ ارسال تست Survey برای دورهمی `{meetup_id}` انجام شد.",
        parse_mode="Markdown",
    )


@dp.message(F.chat.id == ADMIN_GROUP_ID, F.text.in_({"ساخت کمپین", "/create_campaign"}))
@dp.message(F.chat.id == ADMIN_GROUP_ID, Command("create_campaign"))
async def create_campaign_entry_handler(message: Message, state: FSMContext) -> None:
    await state.set_state(CampaignStates.waiting_for_name)
    await message.reply("نام کمپین تبلیغاتی را وارد کنید (مثلا: تبلیغ آپارات ویدیو اول):")


@dp.message(F.chat.id == ADMIN_GROUP_ID, CampaignStates.waiting_for_name, F.text)
async def create_campaign_name_handler(message: Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not name:
        await message.reply("نام کمپین نمی‌تواند خالی باشد.")
        return
    await state.update_data(campaign_name=name)
    await state.set_state(CampaignStates.waiting_for_code)
    await message.reply("یک کد انگلیسی کوتاه و بدون فاصله برای لینک کمپین بنویسید (مثلا: aparat1):")


@dp.message(F.chat.id == ADMIN_GROUP_ID, CampaignStates.waiting_for_code, F.text)
async def create_campaign_code_handler(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    name = str(data.get("campaign_name") or "").strip()
    code = (message.text or "").strip().lower()
    if not name:
        await state.clear()
        await message.reply("اطلاعات کمپین ناقص بود. دوباره از ابتدا شروع کنید.")
        return
    if not code or " " in code or not re.fullmatch(r"[a-zA-Z0-9_-]+", code):
        await message.reply("کد کمپین باید انگلیسی، کوتاه و بدون فاصله باشد.")
        return
    created = await create_new_campaign(name=name, code=code)
    if not created:
        await message.reply("این کد قبلا ثبت شده است. یک کد دیگر انتخاب کنید.")
        return
    link = f"https://ble.ir/{BOT_USERNAME}?start=cmp_{code}"
    await state.clear()
    await message.reply(
        f"✅ کمپین '{name}' با موفقیت ساخته شد!\n\nلینک اختصاصی شما برای تبلیغات:\n{link}"
    )


@dp.message(F.chat.id == ADMIN_GROUP_ID, F.text.in_({"آمار کمپین", "/campaign_stats"}))
@dp.message(F.chat.id == ADMIN_GROUP_ID, Command("campaign_stats"))
async def campaign_stats_handler(message: Message) -> None:
    def _load_stats() -> list[sqlite3.Row]:
        with sqlite3.connect(DB_PATH) as db:
            db.row_factory = sqlite3.Row
            return db.execute(
                """
                SELECT
                    c.name, c.code, c.clicks,
                    (SELECT COUNT(*) FROM users WHERE campaign_source = c.code AND is_registered = 1) as registrations,
                    (SELECT COUNT(DISTINCT r.user_id) FROM registrations r JOIN users u ON u.user_id = r.user_id WHERE u.campaign_source = c.code) as buyers,
                    (SELECT COALESCE(SUM(r.paid_price), 0) FROM registrations r JOIN users u ON u.user_id = r.user_id WHERE u.campaign_source = c.code AND COALESCE(r.status, 'active') = 'active') as revenue
                FROM campaigns c
                ORDER BY c.id DESC
                """
            ).fetchall()

    rows = await asyncio.to_thread(_load_stats)
    if not rows:
        await message.reply("هیچ کمپینی یافت نشد.")
        return
    parts: list[str] = []
    for row in rows:
        name = _strip_md_special(str(row["name"] or ""))
        clicks = int(row["clicks"] or 0)
        registrations = int(row["registrations"] or 0)
        buyers = int(row["buyers"] or 0)
        revenue = int(row["revenue"] or 0)
        parts.append(
            f"📊 آمار کمپین: {name}\n"
            f"👁 کلیک ورودی: {clicks}\n"
            f"📝 ثبت‌نام موفق: {registrations}\n"
            f"💳 خریداران بلیت: {buyers}\n"
            f"💰 کل درآمد: {revenue:,} تومان\n"
            "---"
        )
    await message.reply("\n".join(parts))


@dp.message(F.chat.type == ChatType.PRIVATE, F.text == "💼 داشبورد لیدر")
async def organizer_dashboard_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await settle_due_meetups()
    if not await check_subscription_status(message.from_user.id):
        return
    user_data = await get_user(message.from_user.id)
    if not user_data or not user_data.get("is_organizer"):
        await message.answer(
            "❌ دسترسی غیرمجاز! این بخش فقط برای برگزارکنندگان (لیدرهای) تایید شده فعال است.",
            reply_markup=main_menu(user_data),
        )
        await state.clear()
        return
    level = str(user_data.get("organizer_level") or "bronze").lower()
    level_name_map = {
        "bronze": "برنزی 🥉",
        "silver": "نقره‌ای 🥈",
        "gold": "طلایی 🥇",
    }
    current_level_name = level_name_map.get(level, "برنزی 🥉")
    wallet_balance = await get_wallet_balance(message.from_user.id)
    metrics = await get_organizer_dashboard_metrics(message.from_user.id, level)
    total_revenue = int(metrics.get("total_revenue", 0))
    total_participants = int(metrics.get("total_participants", 0))
    avg_rating = float(metrics.get("avg_rating", 0.0))

    expiry_raw = str(user_data.get("subscription_expiry") or "").strip()
    expiry_days = 0
    if expiry_raw:
        try:
            expiry_dt = datetime.fromisoformat(expiry_raw)
            expiry_days = max(0, (expiry_dt.date() - datetime.now().date()).days)
        except ValueError:
            expiry_days = 0

    await message.answer(
        "💼 *داشبورد مدیریتی لیدر*\n"
        "--------------------------------\n"
        f"🏅 *سطح فعلی:* {current_level_name}\n"
        f"💰 *کل درآمد کسب شده:* {total_revenue:,} تومان\n"
        f"📊 *موجودی قابل برداشت:* {wallet_balance:,} تومان\n"
        f"👥 *کل شرکت‌کنندگان شما:* {total_participants:,} نفر\n"
        f"🌟 *رضایت کاربران:* {avg_rating:.2f} / ۵\n"
        "--------------------------------\n"
        f"📅 *انقضای اشتراک:* {expiry_days:,} روز باقی‌مانده",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data),
    )
    pin_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🔝 نمایش ویژه در صدر لیست", callback_data="pin_boost_menu")]
        ]
    )
    await message.answer(
        "برای افزایش بازدید دورهمی‌ها می‌توانید از سرویس نمایش ویژه استفاده کنید.",
        reply_markup=pin_kb,
    )


@dp.callback_query(F.data == "pin_boost_menu")
async def pin_boost_menu_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    if not await check_subscription_status(callback.from_user.id):
        await callback.answer("اشتراک لیدری شما فعال نیست.", show_alert=True)
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data or not user_data.get("is_organizer"):
        await callback.answer("دسترسی فقط برای لیدرها است.", show_alert=True)
        return
    meetups = await get_organizer_confirmed_meetups_for_pinning(callback.from_user.id)
    if not meetups:
        await callback.answer()
        await callback.message.answer("دورهمی فعال برای پین‌کردن پیدا نشد.")
        return
    kb_rows: list[list[InlineKeyboardButton]] = []
    for m in meetups[:8]:
        title = _strip_md_special(str(m.get("title", "")))[:36]
        is_featured = int(m.get("is_featured") or 0) == 1
        kb_rows.append(
            [
                InlineKeyboardButton(
                    text=(f"✅ در حال نمایش ویژه: {title}" if is_featured else f"🔝 نمایش ویژه: {title}"),
                    callback_data=(f"pin_boost_done:{int(m['id'])}" if is_featured else f"pin_boost:{int(m['id'])}"),
                )
            ]
        )
    await callback.answer()
    await callback.message.answer(
        "یکی از دورهمی‌های زیر را برای نمایش ویژه انتخاب کنید.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
    )


@dp.callback_query(F.data.startswith("pin_boost_done:"))
async def pin_boost_done_callback(callback: CallbackQuery) -> None:
    await callback.answer("✅ این دورهمی در حال نمایش ویژه است.", show_alert=True)


@dp.callback_query(F.data.startswith("pin_boost:"))
async def pin_boost_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    if not await check_subscription_status(callback.from_user.id):
        await callback.answer("اشتراک لیدری شما فعال نیست.", show_alert=True)
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data:
        await callback.answer("کاربر یافت نشد.", show_alert=True)
        return
    if str(user_data.get("organizer_level") or "").strip().lower() == "gold":
        ok = await feature_meetup_for_organizer(callback.from_user.id, meetup_id)
        if not ok:
            await callback.answer("این دورهمی برای شما نیست یا هنوز تایید/فعال نشده است.", show_alert=True)
            return
        await callback.answer("نمایش ویژه برای دورهمی شما فعال شد ✅", show_alert=True)
        if callback.message:
            await callback.message.answer(
                "✅ دورهمی انتخابی شما اکنون به‌صورت *نمایش ویژه* در صدر لیست قرار گرفت.",
                parse_mode="Markdown",
            )
        return
    await callback.answer()
    if callback.message:
        confirm_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ تایید پرداخت", callback_data=f"pin_boost_confirm:{meetup_id}"),
                    InlineKeyboardButton(text="❌ انصراف", callback_data="pin_boost_cancel"),
                ]
            ]
        )
        await callback.message.answer(
            "💰 هزینه نمایش در صدر لیست (ویژه) مبلغ ۵۰۰,۰۰۰ تومان می‌باشد. آیا تایید می‌کنید؟",
            parse_mode="Markdown",
            reply_markup=confirm_kb,
        )


@dp.callback_query(F.data == "pin_boost_cancel")
async def pin_boost_cancel_callback(callback: CallbackQuery) -> None:
    await callback.answer("درخواست لغو شد.")


@dp.callback_query(F.data.startswith("pin_boost_confirm:"))
async def pin_boost_confirm_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    if not await check_subscription_status(callback.from_user.id):
        await callback.answer("اشتراک لیدری شما فعال نیست.", show_alert=True)
        return
    cost = 500_000
    bal = await get_wallet_balance(callback.from_user.id)
    if bal < cost:
        await callback.answer("❌ موجودی شما کمتر از ۵۰۰,۰۰۰ تومان است. ابتدا کیف پول را شارژ کنید.", show_alert=True)
        return
    ok = await feature_meetup_for_organizer(callback.from_user.id, meetup_id)
    if not ok:
        await callback.answer("این دورهمی برای شما نیست یا هنوز تایید/فعال نشده است.", show_alert=True)
        return
    await update_wallet_balance(callback.from_user.id, bal - cost)
    await callback.answer("نمایش ویژه فعال شد ✅", show_alert=True)
    if callback.message:
        await callback.message.answer(
            "✅ دورهمی انتخابی شما اکنون به‌صورت *نمایش ویژه* در صدر لیست قرار گرفت.",
            parse_mode="Markdown",
        )


@dp.message(F.chat.type == ChatType.PRIVATE, F.text.contains("مشاهده دورهمی"))
async def meetup_list_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    user_data = await get_user(message.from_user.id)
    if not user_data:
        await message.answer(
            "⚠️ شما هنوز ثبت‌نام خود را کامل نکرده‌اید! لطفاً ابتدا برای ثبت‌نام روی /start کلیک کنید."
        )
        return
    await message.answer(
        MEETUP_HUB_INTRO_TEXT,
        parse_mode="Markdown",
        reply_markup=MEETUP_HUB_INLINE,
    )


@dp.callback_query(F.data == "view_future_meetups")
async def view_future_meetups_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    user_data = await get_user(callback.from_user.id)
    if not user_data or not user_data.get("is_registered"):
        await callback.answer(
            "ابتدا ثبت‌نام را از مسیر /start کامل کنید.",
            show_alert=True,
        )
        return
    await callback.answer()
    await send_active_cities_ui(callback, state=state)


@dp.callback_query(F.data == "view_my_meetups")
async def view_my_meetups_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.message:
        await callback.answer()
        return
    await callback.answer()
    await send_my_meetups_dashboard_for_user(callback.message, callback.from_user.id)


@dp.callback_query(F.data == "back_to_prov_list")
async def back_to_province_list_callback(callback: CallbackQuery) -> None:
    await send_active_cities_ui(callback)


@dp.callback_query(F.data.startswith("filter_prov:"))
async def filter_province_callback(callback: CallbackQuery) -> None:
    if not callback.message or not callback.data:
        await callback.answer()
        return
    token = callback.data.split(":", maxsplit=1)[1]
    province = None if token == "all" else token
    meetups = await get_active_meetups_by_province(province)
    province_name = "همه استان‌ها" if province is None else _strip_md_special(province)
    if not meetups:
        await callback.answer()
        await callback.message.answer(f"در حال حاضر دورهمی فعالی برای *{province_name}* وجود ندارد.", parse_mode="Markdown")
        return

    lines: list[str] = [
        f"🎟 *لیست دورهمی‌های {province_name}*",
        "--------------------------------",
    ]
    kb_rows: list[list[InlineKeyboardButton]] = []
    number_emojis = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣"]
    for i, meetup in enumerate(meetups, start=1):
        lines.append(f"{_build_meetup_storefront_line(i, meetup)}")
        label = number_emojis[i - 1] if i <= len(number_emojis) else f"{i}"
        kb_rows.append(
            [InlineKeyboardButton(text=f"{label} مشاهده دورهمی {i}", callback_data=f"view_meetup:{int(meetup['id'])}")]
        )
    lines.extend(
        [
            "--------------------------------",
            "⚠️ **قوانین لغو بلیت:** لغو بلیت فقط تا ۴۸ ساعت قبل از شروع امکان‌پذیر است (با ۵۰٪ استرداد وجه).",
            "--------------------------------",
            "👇 برای مشاهده جزئیات و رزرو هر دورهمی از دکمه‌های زیر استفاده کنید.",
        ]
    )
    kb_rows.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="back_to_prov_list")])
    await callback.answer()
    await callback.message.answer(
        "\n".join(lines),
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows),
    )


async def _render_meetup_detail_callback(callback: CallbackQuery, meetup_id: int) -> None:
    if not callback.message or not callback.from_user:
        await callback.answer()
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return
    requester = await get_user(callback.from_user.id)
    if is_user_under_18(requester):
        await callback.answer("⚠️ این دورهمی برای سن شما مناسب نیست.", show_alert=True)
        return
    paid_count = await get_meetup_paid_registrations_count(meetup_id)
    capacity = int(meetup.get("capacity") or 0)
    available = max(0, capacity - paid_count)
    early_limit = int(meetup.get("early_bird_limit") or 0)
    early_price = int(meetup.get("early_bird_price") or meetup.get("price") or 0)
    regular_price = int(meetup.get("regular_price") or meetup.get("price") or early_price)
    shown_price = early_price if paid_count < early_limit else regular_price
    title = _strip_md_special(str(meetup.get("title") or ""))
    province = _strip_md_special(str(meetup.get("province") or "نامشخص"))
    location = _strip_md_special(str(meetup.get("area") or province))
    desc = _strip_md_special(str(meetup.get("description") or ""))
    if len(desc) > 350:
        desc = desc[:347] + "..."
    datetime_str = str(meetup.get("datetime_str") or "").strip()
    start_date = _strip_md_special(str(meetup.get("start_date") or (datetime_str.split(" ", maxsplit=1)[0] if datetime_str else "نامشخص")))
    end_date = _strip_md_special(str(meetup.get("end_date") or start_date))
    start_time = _strip_md_special(datetime_str.split(" ", maxsplit=1)[-1] if datetime_str else "نامشخص")
    end_time = _strip_md_special(str(meetup.get("end_time") or "نامشخص"))
    date_period_text = (
        f"تاریخ: {start_date}" if start_date == end_date else f"🗓 دوره: از {start_date} تا {end_date}"
    )
    detail_text = (
        f"✨ *{title}*\n"
        f"📍 *مکان:* {province} - {location}\n"
        f"🔞 *رده سنی:* {_strip_md_special(str(meetup.get('age_limit') or 'بدون محدودیت (فقط بالای ۱۸)'))}\n"
        f"📅 *{date_period_text}*\n"
        f"🕒 *زمان:* از {start_time} تا {end_time}\n"
        f"👥 *ظرفیت باقی‌مانده:* {available:,} از {capacity:,}\n"
        f"💰 *قیمت بلیت:* {shown_price:,} تومان\n"
        f"📝 *توضیحات:* \n{desc}"
    )
    requester_profile = await get_user(callback.from_user.id)
    under_18 = is_user_under_18(requester_profile)
    is_full = available <= 0
    primary_action = (
        InlineKeyboardButton(text="⚠️ این دورهمی برای سن شما مناسب نیست", callback_data="age_restricted_info")
        if under_18
        else (
            InlineKeyboardButton(text="📝 عضویت در لیست انتظار", callback_data=f"join_waitlist:{meetup_id}")
            if is_full
            else InlineKeyboardButton(text="🎟 خرید بلیت (پرداخت از کیف پول)", callback_data=f"buy_ticket:{meetup_id}")
        )
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [primary_action],
            [InlineKeyboardButton(text="💬 ارتباط با برگزارکننده", callback_data=f"chat_org:{meetup_id}")],
            [InlineKeyboardButton(text="👥 مشاهده لیست شرکت‌کنندگان", callback_data=f"show_parts:{meetup_id}")],
            [InlineKeyboardButton(text="🔙 بازگشت به لیست", callback_data="back_to_prov_list")],
        ]
    )
    await callback.answer()
    pv_chat_id = int(callback.from_user.id)
    try:
        if meetup.get("photo_id"):
            await bot.send_photo(
                chat_id=pv_chat_id,
                photo=meetup["photo_id"],
                caption=detail_text,
                parse_mode="Markdown",
                reply_markup=kb,
            )
        else:
            await bot.send_message(
                chat_id=pv_chat_id,
                text=detail_text,
                parse_mode="Markdown",
                reply_markup=kb,
            )
    except Exception as e:
        print(f"Error sending meetup detail in view_meetup_callback: {e}")
        try:
            await bot.send_message(
                chat_id=pv_chat_id,
                text=detail_text.replace("*", ""),
                parse_mode=None,
                reply_markup=kb,
            )
        except Exception:
            await callback.answer("خطا در نمایش این دورهمی.", show_alert=True)


@dp.callback_query(F.data.startswith("view_meetup:"))
async def view_meetup_callback(callback: CallbackQuery) -> None:
    if not callback.message or not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    await _render_meetup_detail_callback(callback, meetup_id)


@dp.callback_query(F.data.startswith("buy_ticket:"))
async def buy_ticket_callback(callback: CallbackQuery) -> None:
    if not callback.data:
        await callback.answer()
        return
    if not callback.from_user:
        await callback.answer()
        return
    if callback.message and callback.message.chat.type != ChatType.PRIVATE:
        await callback.answer(
            "برای رزرو و پرداخت، لطفاً از لینک «رزرو و مشاهده جزئیات» در پی‌وی ربات استفاده کنید.",
            show_alert=True,
        )
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    await _process_ticket_purchase(callback, meetup_id)


@dp.callback_query(F.data.startswith("show_parts:"))
async def show_parts_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.from_user:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return

    participants = await get_paid_registration_user_ids(meetup_id)

    def _fetch_participant_names(user_ids: list[int]) -> list[str]:
        if not user_ids:
            return []
        placeholders = ",".join(["?"] * len(user_ids))
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                f"""
                SELECT COALESCE(full_name, username, 'کاربر') AS name
                FROM users
                WHERE user_id IN ({placeholders})
                """,
                tuple(user_ids),
            ).fetchall()
            return [_strip_md_special(str(row[0] or "کاربر")) for row in rows]

    participant_names = await asyncio.to_thread(_fetch_participant_names, participants)
    numbered_lines = [f"{idx}. {name}" for idx, name in enumerate(participant_names, start=1)]
    if not numbered_lines:
        numbered_lines = ["هنوز شرکت‌کننده‌ای ثبت نشده است."]

    meetup_title = _strip_md_special(str(meetup.get("title") or "بدون عنوان"))
    text = (
        f"👥 **لیست شرکت‌کنندگان دورهمی {meetup_title}**\n"
        "--------------------------------\n"
        f"{chr(10).join(numbered_lines)}\n"
        "--------------------------------\n"
        "⚠️ شما هم می‌توانید به جمع این پادشاهان بپیوندید!"
    )
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🎟 خرید بلیت", callback_data=f"buy_ticket:{meetup_id}")],
            [InlineKeyboardButton(text="💬 ارتباط با برگزارکننده", callback_data=f"chat_org:{meetup_id}")],
            [InlineKeyboardButton(text="🔙 بازگشت به لیست", callback_data="back_to_prov_list")],
        ]
    )
    await callback.answer()
    pv_chat_id = int(callback.from_user.id)
    try:
        await bot.send_message(
            chat_id=pv_chat_id,
            text=text,
            parse_mode="Markdown",
            reply_markup=kb,
        )
    except Exception:
        await bot.send_message(
            chat_id=pv_chat_id,
            text=text.replace("**", ""),
            parse_mode=None,
            reply_markup=kb,
        )


@dp.callback_query(F.data.startswith("join_waitlist:"))
async def join_waitlist_callback(callback: CallbackQuery) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return
    paid_count = await get_meetup_paid_registrations_count(meetup_id)
    capacity = int(meetup.get("capacity") or 0)
    if paid_count < capacity:
        await callback.answer("ظرفیت خالی شده است. اکنون می‌توانید بلیت بخرید.", show_alert=True)
        return
    joined = await join_waitlist(callback.from_user.id, meetup_id)
    if not joined:
        await callback.answer("شما قبلاً در لیست انتظار این دورهمی عضو شده‌اید.", show_alert=True)
        return
    await callback.answer("✅ به لیست انتظار اضافه شدید. به محض خالی شدن ظرفیت اطلاع می‌دهیم.", show_alert=True)


@dp.callback_query(F.data.startswith("rate:"))
async def rate_meetup_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    parts = callback.data.split(":")
    if len(parts) != 3:
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    try:
        meetup_id = int(parts[1])
        stars = int(parts[2])
    except ValueError:
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    if stars < 1 or stars > 5:
        await callback.answer("امتیاز نامعتبر است.", show_alert=True)
        return

    has_ticket = await user_has_paid_registration(callback.from_user.id, meetup_id)
    if not has_ticket:
        await callback.answer("فقط شرکت‌کنندگان این دورهمی می‌توانند امتیاز بدهند.", show_alert=True)
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return
    organizer_id = int(meetup.get("organizer_id") or 0)
    if not organizer_id:
        await callback.answer("برگزارکننده نامشخص است.", show_alert=True)
        return

    await upsert_review_rating(
        meetup_id=meetup_id,
        user_id=callback.from_user.id,
        organizer_id=organizer_id,
        rating=stars,
    )
    await state.set_state(ReviewStates.waiting_for_comment)
    await state.update_data(review_meetup_id=meetup_id, review_organizer_id=organizer_id)
    await callback.answer("امتیاز ثبت شد.")
    await callback.message.answer(
        f"✅ امتیاز {stars} ستاره شما ثبت شد.\n"
        "✍️ اگر نظر، پیشنهاد یا انتقادی درباره این دورهمی دارید، برای ما بنویسید (در غیر این صورت کلمه /skip را ارسال کنید):"
    )


@dp.message(F.chat.type == ChatType.PRIVATE, ReviewStates.waiting_for_comment, Command("skip"))
async def review_skip_comment_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    organizer_id = int(data.get("review_organizer_id") or 0)
    avg_rating = 0.0
    if organizer_id:
        avg_rating = await get_organizer_average_rating(organizer_id)
    await state.clear()
    await message.answer(
        "🙏 از بازخورد ارزشمند شما سپاسگزاریم!"
        + (f"\n⭐ میانگین امتیاز برگزارکننده اکنون: {avg_rating:.2f} از 5" if organizer_id else "")
    )


@dp.message(F.chat.type == ChatType.PRIVATE, ReviewStates.waiting_for_comment, F.text)
async def review_comment_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    comment = (message.text or "").strip()
    data = await state.get_data()
    meetup_id = int(data.get("review_meetup_id") or 0)
    organizer_id = int(data.get("review_organizer_id") or 0)
    if meetup_id and comment:
        await update_review_comment(meetup_id, message.from_user.id, comment)
    avg_rating = 0.0
    if organizer_id:
        avg_rating = await get_organizer_average_rating(organizer_id)
    await state.clear()
    await message.answer(
        "🙏 از بازخورد ارزشمند شما سپاسگزاریم!"
        + (f"\n⭐ میانگین امتیاز برگزارکننده اکنون: {avg_rating:.2f} از 5" if organizer_id else "")
    )


@dp.callback_query(F.data.startswith("report_meetup:"))
async def report_meetup_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return

    has_ticket = await user_has_paid_registration(callback.from_user.id, meetup_id)
    if not has_ticket:
        await callback.answer("فقط شرکت‌کنندگان این دورهمی می‌توانند گزارش ثبت کنند.", show_alert=True)
        return
    await state.set_state(ReportStates.waiting_for_report)
    await state.update_data(report_meetup_id=meetup_id)
    await callback.answer()
    await callback.message.answer(
        "🚨 *گزارش تخلف*\n"
        "لطفاً مشکل یا تخلف صورت گرفته در این دورهمی را به صورت کامل شرح دهید. این گزارش مستقیماً توسط مدیریت بررسی می‌شود.",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, ReportStates.waiting_for_report, F.text)
async def report_meetup_message_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    meetup_id = int(data.get("report_meetup_id") or 0)
    if not meetup_id:
        await state.clear()
        await message.answer("اطلاعات دورهمی یافت نشد. لطفاً دوباره تلاش کنید.")
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await state.clear()
        await message.answer("دورهمی یافت نشد.")
        return
    organizer_id = int(meetup.get("organizer_id") or 0)
    organizer_data = await get_user(organizer_id) if organizer_id else None
    reporter_data = await get_user(message.from_user.id)
    meetup_title = _strip_md_special(str(meetup.get("title") or "نامشخص"))
    organizer_name = _strip_md_special(
        str((organizer_data or {}).get("full_name") or "برگزارکننده")
    )
    user_full_name = _strip_md_special(
        str((reporter_data or {}).get("full_name") or message.from_user.full_name or "کاربر")
    )
    report_text = _strip_md_special((message.text or "").strip())
    reporter_tag = _admin_user_tag_from_telegram(message.from_user)
    organizer_tag = _admin_user_tag_from_row(organizer_data)
    admin_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="⚠️ اخطار به برگزارکننده", callback_data=f"warn_org:{organizer_id}")],
            [InlineKeyboardButton(text="⛔️ بن برگزارکننده", callback_data=f"ban_org:{organizer_id}")],
        ]
    )
    try:
        await bot.send_message(
            chat_id=MONITORING_GROUP_ID,
            text=(
                "🚨 *گزارش تخلف دورهمی*\n"
                f"🔖 دورهمی: {meetup_title}\n"
                f"👤 شاکی: {user_full_name} | {reporter_tag} | 🆔 `{message.from_user.id}`\n"
                f"👤 برگزارکننده: {organizer_name} | {organizer_tag} | 🆔 `{organizer_id}`\n"
                "--------------------------------\n"
                "📝 متن شکایت:\n"
                f"{report_text}"
            ),
            parse_mode="Markdown",
            reply_markup=admin_kb,
        )
    except Exception:
        await message.answer("ارسال گزارش به مدیریت با خطا مواجه شد. لطفاً دوباره تلاش کنید.")
        return
    await state.clear()
    await message.answer("✅ گزارش شما ثبت شد و در اسرع وقت توسط مدیریت پیگیری خواهد شد.")


@dp.callback_query(F.data.startswith("chat_org:"))
async def chat_organizer_start_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data:
        await callback.answer()
        return
    try:
        meetup_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    meetup = await get_meetup_by_id(meetup_id)
    if not meetup:
        await callback.answer("دورهمی یافت نشد.", show_alert=True)
        return
    organizer_id = int(meetup.get("organizer_id") or 0)
    if not organizer_id:
        await callback.answer("برگزارکننده نامشخص است.", show_alert=True)
        return
    await state.set_state(UserChatStates.waiting_for_message)
    await state.update_data(chat_meetup_id=meetup_id, chat_organizer_id=organizer_id)
    await callback.answer()
    chat_hint = (
        "\n\nاین گفتگو فقط در پی‌وی ربات انجام می‌شود؛ اگر اینجا گروه است، متن را در همین چت خصوصی با ربات بفرستید."
        if (callback.message and callback.message.chat.type != ChatType.PRIVATE)
        else ""
    )
    await bot.send_message(
        chat_id=callback.from_user.id,
        text=(
            "⚠️ *هشدار امنیتی:* تبادل شماره تماس، آیدی یا شماره کارت ممنوع است. در صورت مشاهده، حساب شما و برگزارکننده *دائمی مسدود (بَن)* خواهد شد.\n\n"
            "متن پیام خود را برای برگزارکننده بنویسید:"
            f"{chat_hint}"
        ),
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, UserChatStates.waiting_for_message, F.text)
async def user_chat_to_organizer_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    data = await state.get_data()
    meetup_id = int(data.get("chat_meetup_id") or 0)
    organizer_id = int(data.get("chat_organizer_id") or 0)
    if not meetup_id or not organizer_id:
        await state.clear()
        await message.answer("اطلاعات گفتگو یافت نشد. دوباره تلاش کنید.")
        return
    meetup = await get_meetup_by_id(meetup_id)
    title = _strip_md_special(str((meetup or {}).get("title") or "نامشخص"))
    user_data = await get_user(message.from_user.id)
    user_full_name = _strip_md_special(str((user_data or {}).get("full_name") or message.from_user.full_name or "کاربر"))
    text_body = _strip_md_special((message.text or "").strip())
    sender_tag = _admin_user_tag_from_telegram(message.from_user)
    reply_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="پاسخ به کاربر", callback_data=f"reply_user:{message.from_user.id}")]
        ]
    )
    try:
        await bot.send_message(
            chat_id=organizer_id,
            text=(
                "📩 *پیام جدید از طرف متقاضی دورهمی*\n"
                f"🔖 دورهمی: {title}\n"
                f"👤 کاربر: {user_full_name} | {sender_tag}\n"
                "متن پیام:\n"
                f"{text_body}"
            ),
            parse_mode="Markdown",
            reply_markup=reply_kb,
        )
        monitor_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="⚠️ اخطار به برگزارکننده", callback_data=f"warn_org:{organizer_id}")],
                [InlineKeyboardButton(text="🚫 مسدودسازی (Ban) کاربر", callback_data=f"ban_user:{message.from_user.id}")],
                [InlineKeyboardButton(text="⛔️ مسدودسازی (Ban) برگزارکننده", callback_data=f"ban_org:{organizer_id}")],
            ]
        )
        recv_row_uc = await get_user(organizer_id)
        recv_name_uc = _strip_md_special(str((recv_row_uc or {}).get("full_name") or "برگزارکننده"))
        recv_tag_uc = _admin_user_tag_from_row(recv_row_uc)
        await bot.send_message(
            chat_id=MONITORING_GROUP_ID,
            text=(
                "👁‍🗨 *گزارش نظارتی چت*\n"
                f"👤 فرستنده: {user_full_name} | {sender_tag} | گیرنده: {recv_name_uc} | {recv_tag_uc}\n"
                f"🆔 فرستنده: `{message.from_user.id}` | گیرنده: `{organizer_id}`\n"
                f"🔖 دورهمی: {title}\n"
                f"💬 متن: {text_body}"
            ),
            parse_mode="Markdown",
            reply_markup=monitor_kb,
        )
    except Exception:
        await message.answer("ارسال پیام ناموفق بود. بعداً تلاش کنید.")
        return
    await state.clear()
    await message.answer(
        "✅ پیام شما برای برگزارکننده ارسال شد.",
        reply_markup=get_dashboard_menu(await get_user(message.from_user.id)),
    )


@dp.callback_query(F.data.startswith("reply_user:"))
async def organizer_reply_user_callback(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user or not callback.data or not callback.message:
        await callback.answer()
        return
    try:
        target_user_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    organizer = await get_user(callback.from_user.id)
    if not organizer or not organizer.get("is_organizer"):
        await callback.answer("فقط برگزارکننده مجاز است.", show_alert=True)
        return
    await state.set_state(OrganizerReplyStates.waiting_for_reply_message)
    await state.update_data(reply_target_user_id=target_user_id)
    await callback.answer()
    await callback.message.answer(
        "متن پاسخ خود را برای کاربر بنویسید:",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, OrganizerReplyStates.waiting_for_reply_message, F.text)
async def organizer_reply_user_message_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    if (message.text or "").strip() == BACK_TO_MENU_TEXT:
        await state.clear()
        ud = await get_user(message.from_user.id)
        await message.answer("به منوی اصلی برگشتید.", reply_markup=get_dashboard_menu(ud))
        return
    data = await state.get_data()
    target_user_id = int(data.get("reply_target_user_id") or 0)
    if not target_user_id:
        await state.clear()
        await message.answer("شناسه کاربر مقصد یافت نشد.")
        return
    organizer = await get_user(message.from_user.id)
    organizer_name = _strip_md_special(str((organizer or {}).get("full_name") or message.from_user.full_name or "برگزارکننده"))
    body = _strip_md_special((message.text or "").strip())
    try:
        await bot.send_message(
            chat_id=target_user_id,
            text=(
                "📩 *پاسخ برگزارکننده*\n"
                f"👑 برگزارکننده: {organizer_name}\n"
                "متن پیام:\n"
                f"{body}"
            ),
            parse_mode="Markdown",
        )
        meetup_title = "نامشخص"
        sd = await state.get_data()
        meetup_id = int(sd.get("chat_meetup_id") or 0)
        if meetup_id:
            mm = await get_meetup_by_id(meetup_id)
            meetup_title = _strip_md_special(str((mm or {}).get("title") or "نامشخص"))
        receiver_row_or = await get_user(target_user_id)
        receiver_name = _strip_md_special(str((receiver_row_or or {}).get("full_name") or "کاربر"))
        org_reply_tag = _admin_user_tag_from_telegram(message.from_user)
        recv_reply_tag = _admin_user_tag_from_row(receiver_row_or)
        monitor_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="⚠️ اخطار به برگزارکننده", callback_data=f"warn_org:{message.from_user.id}")],
                [InlineKeyboardButton(text="🚫 مسدودسازی (Ban) کاربر", callback_data=f"ban_user:{target_user_id}")],
                [InlineKeyboardButton(text="⛔️ مسدودسازی (Ban) برگزارکننده", callback_data=f"ban_org:{message.from_user.id}")],
            ]
        )
        await bot.send_message(
            chat_id=MONITORING_GROUP_ID,
            text=(
                "👁‍🗨 *گزارش نظارتی چت*\n"
                f"👤 فرستنده: {organizer_name} | {org_reply_tag} | گیرنده: {receiver_name} | {recv_reply_tag}\n"
                f"🆔 فرستنده: `{message.from_user.id}` | گیرنده: `{target_user_id}`\n"
                f"🔖 دورهمی: {meetup_title}\n"
                f"💬 متن: {body}"
            ),
            parse_mode="Markdown",
            reply_markup=monitor_kb,
        )
    except Exception:
        await message.answer("ارسال پاسخ ناموفق بود.")
        return
    await state.clear()
    await message.answer("✅ پاسخ شما برای کاربر ارسال شد.", reply_markup=get_dashboard_menu(organizer))


@dp.callback_query(F.data.startswith("warn_org:"))
async def warn_organizer_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message or callback.message.chat.id != MONITORING_GROUP_ID:
        await callback.answer()
        return
    try:
        organizer_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    try:
        await bot.send_message(
            chat_id=organizer_id,
            text=(
                "⚠️ *اخطار رسمی پلتفرم*\n"
                "گزارشی از گفتگوی شما ثبت شده است. هرگونه تبادل شماره تماس/آیدی/شماره کارت "
                "خلاف قوانین کوروشینگ است و در صورت تکرار منجر به مسدودسازی دائمی خواهد شد."
            ),
            parse_mode="Markdown",
        )
    except Exception:
        pass
    await callback.answer("اخطار برای برگزارکننده ارسال شد.", show_alert=True)


@dp.callback_query(F.data.startswith("ban_user:"))
async def ban_user_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message or callback.message.chat.id != MONITORING_GROUP_ID:
        await callback.answer()
        return
    try:
        user_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    await set_user_banned(user_id, True)
    try:
        await bot.send_message(
            chat_id=user_id,
            text="❌ حساب شما به دلیل نقض قوانین برای همیشه مسدود شد.",
        )
    except Exception:
        pass
    await callback.answer("کاربر مسدود شد.", show_alert=True)


@dp.callback_query(F.data.startswith("ban_org:"))
async def ban_organizer_callback(callback: CallbackQuery) -> None:
    if not callback.data or not callback.message or callback.message.chat.id != MONITORING_GROUP_ID:
        await callback.answer()
        return
    try:
        organizer_id = int(callback.data.split(":", maxsplit=1)[1])
    except (IndexError, ValueError):
        await callback.answer("درخواست نامعتبر است.", show_alert=True)
        return
    await set_user_banned(organizer_id, True)
    try:
        await bot.send_message(
            chat_id=organizer_id,
            text="❌ حساب شما به دلیل نقض قوانین برای همیشه مسدود شد.",
        )
    except Exception:
        pass
    await callback.answer("برگزارکننده مسدود شد.", show_alert=True)


@dp.message(F.chat.type == ChatType.PRIVATE, F.text == "🎟 دورهمی‌های من")
async def my_meetups_handler(message: Message) -> None:
    if not message.from_user:
        return
    await send_my_meetups_dashboard_for_user(message, message.from_user.id)


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    F.text.regexp(r"^/view_(\d+)$"),
)
async def view_meetup_handler(message: Message) -> None:
    text = (message.text or "").strip()
    meetup_id_str = text.split("_", maxsplit=1)[1]
    await send_meetup_detail_to_user(message, int(meetup_id_str))


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.name,
    F.text,
)
async def register_name_handler(
    message: Message,
    state: FSMContext,
) -> None:
    full_name = (message.text or "").strip()
    if not full_name:
        await message.answer("لطفا نام معتبر وارد کنید:")
        return

    await state.update_data(full_name=full_name)
    await state.set_state(Register.phone)
    await message.answer(
        "📱 *تایید شماره تماس*\n"
        "لطفاً روی دکمه *ارسال شماره تماس 📱* در پایین صفحه کلیک کنید.\n\n"
        "⚠️ اگر دکمه را نمی‌بینید، آیکون کیبورد/مربع کنار دکمه ویس را بزنید.\n\n"
        "تایپ دستی شماره پذیرفته نمی‌شود.",
        parse_mode="Markdown",
        reply_markup=register_phone_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.phone,
    F.contact,
)
async def register_phone_handler(
    message: Message,
    state: FSMContext,
) -> None:
    if not message.from_user or not message.contact:
        await message.answer(
            "لطفاً روی دکمه *ارسال شماره تماس 📱* در پایین صفحه کلیک کنید.",
            parse_mode="Markdown",
        )
        return
    if message.contact.user_id != message.from_user.id:
        await message.answer(
            "لطفاً *شماره تماس خودتان* را با همان دکمه ارسال کنید.",
            parse_mode="Markdown",
        )
        return

    await state.update_data(phone=message.contact.phone_number)
    await state.set_state(Register.age)
    await message.answer(
        "لطفا سن خود را به عدد وارد کنید:",
        reply_markup=back_only_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.phone,
)
async def register_phone_invalid_handler(message: Message) -> None:
    await message.answer(
        "📱 *تایید شماره تماس*\n"
        "لطفاً روی دکمه *ارسال شماره تماس 📱* در پایین صفحه کلیک کنید.\n\n"
        "⚠️ اگر دکمه را نمی‌بینید، آیکون کیبورد/مربع کنار دکمه ویس را بزنید.",
        parse_mode="Markdown",
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.age,
    F.text,
)
async def register_age_handler(
    message: Message,
    state: FSMContext,
) -> None:
    age_text = (message.text or "").strip()
    if not age_text.isdigit():
        await message.answer("سن باید عدد باشد. لطفا دوباره وارد کنید:")
        return
    age = int(age_text)
    if age < 18:
        await message.answer(
            "⛔️ *محدودیت سنی*\n"
            "متاسفانه پلتفرم کوروشینگ فقط برای افراد *بالای ۱۸ سال* مجاز است.\n\n"
            "اگر سن خود را اشتباه وارد کرده‌اید، می‌توانید با ارسال مجدد /start ثبت‌نام را از ابتدا شروع کنید.",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove(),
        )
        await state.clear()
        return
    if age > 99:
        await message.answer(
            "❌ لطفاً سن واقعی و معتبر خود را به عدد وارد کنید:",
            parse_mode="Markdown",
        )
        return
    await state.update_data(age=age)
    await state.set_state(Register.gender)
    await message.answer(
        "لطفا جنسیت خود را انتخاب کنید:",
        reply_markup=register_gender_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.gender,
    F.text.in_({"مرد 👨", "زن 👩"}),
)
async def register_gender_handler(
    message: Message,
    state: FSMContext,
) -> None:
    await state.update_data(gender=message.text)
    await state.set_state(Register.province)
    await message.answer(
        "لطفا استان خود را انتخاب کنید:",
        reply_markup=register_province_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.gender,
)
async def register_gender_invalid_handler(message: Message) -> None:
    await message.answer("لطفا یکی از گزینه‌های جنسیت را انتخاب کنید.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    Register.province,
)
async def register_province_handler(
    message: Message,
    state: FSMContext,
) -> None:
    if not message.from_user or not message.text:
        return

    if message.text not in VALID_IRAN_PROVINCES:
        await message.answer("لطفا یکی از استان‌های لیست‌شده را انتخاب کنید.")
        return

    data = await state.get_data()
    full_name = _strip_md_special(str(data.get("full_name") or message.from_user.full_name or "کاربر"))
    phone = str(data.get("phone") or "").strip()
    age = _safe_int(data.get("age"), 0)
    gender = str(data.get("gender") or "نامشخص").strip() or "نامشخص"
    province = message.text
    raw_ref = data.get("referrer_id")
    campaign_source = str(data.get("campaign_code") or "").strip() or None
    referrer_id: int | None = None
    if isinstance(raw_ref, int) and raw_ref != message.from_user.id:
        if await get_user(raw_ref):
            referrer_id = raw_ref

    await add_user(
        user_id=message.from_user.id,
        username=message.from_user.username,
        invited_by=referrer_id,
        age=age,
        gender=gender,
        province=province,
        campaign_source=campaign_source,
    )
    await update_user_registration(
        user_id=message.from_user.id,
        full_name=full_name,
        phone=phone,
        age=age,
        gender=gender,
        province=province,
        referred_by=referrer_id,
    )
    uid = message.from_user.id
    VERIFIED_CACHE.add(uid)
    processed_users.pop(uid, None)
    invalidate_user_profile_cache(uid)
    # TODO: Reward referrer with 20,000 Toman when the new user pays for a meetup.
    await state.clear()
    safe_fn = _strip_md_special(str(full_name)) or "کاربر عزیز"
    onboarding_text = (
        "✅ *ثبت‌نام شما با موفقیت تکمیل شد!*\n\n"
        "حالا منوی اصلی برای شما فعال شده است. از دکمه‌های زیر برای مشاهده دورهمی‌ها یا ارتقای حساب استفاده کنید.\n"
        "👇 (دکمه‌ها در پایین صفحه قرار دارند)\n\n"
        f"*تبریک {safe_fn}!*\n\n"
        "پلتفرم کوروشینگ فضایی برای پیدا کردن دوستان جدید و تجربه دورهمی‌های متفاوت "
        "(ورزشی، بازی، کافه‌گردی و...) در کنار هم‌فکران شماست.\n\n"
        "حالا می‌توانید عضو گروه بزرگ ما شوید و با سایر اعضا گپ بزنید:\n"
        f"{GROUP_LINK}\n\n"
        "*راهنمای کار با ربات:*\n"
        "🎟 *مشاهده دورهمی‌ها:* مشاهده لیست تمام دورهمی‌های فعال و رزرو بلیت.\n"
        "👤 *پروفایل من:* مشاهده و ویرایش اطلاعات کاربری.\n"
        "🔗 *لینک گروه:* دسترسی سریع به جامعه کوروشینگ.\n"
        "➕ *ثبت دورهمی جدید:* اگر می‌خواهید خودتان برگزارکننده باشید (مختص لیدرها).\n"
        "🛠 *پشتیبانی/راهنما:* سوالات متداول، پیام پشتیبانی و گزارش تخلف."
    )
    onboarding_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="ورود به گروه کوروشینگ 👥", url=GROUP_LINK)],
            [InlineKeyboardButton(text="مشاهده اولین دورهمی 🎟", callback_data="show_meetups")],
        ]
    )
    await message.answer(
        onboarding_text,
        parse_mode="Markdown",
        reply_markup=onboarding_keyboard,
    )
    user_data_raw = await get_user(message.from_user.id) if message.from_user else None
    await message.answer(
        "*منوی اصلی*\nاز دکمه‌های پایین صفحه استفاده کنید.",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(user_data_raw),
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    OrganizerVerification.waiting_for_id,
    F.photo,
)
async def organizer_verification_id_handler(message: Message, state: FSMContext) -> None:
    if not message.photo:
        await message.answer("لطفاً تصویر واضح کارت ملی را ارسال کنید.")
        return
    id_photo = message.photo[-1].file_id
    await state.update_data(id_card_combined_photo_id=id_photo)
    await state.set_state(OrganizerVerification.waiting_for_video)
    await message.reply(contract_text, parse_mode="Markdown")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    OrganizerVerification.waiting_for_id,
    F.document,
)
async def organizer_verification_id_document_invalid(message: Message) -> None:
    await message.answer("❌ لطفا عکس را به صورت Photo (تصویر مستقیم) ارسال کنید، نه فایل.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    OrganizerVerification.waiting_for_id,
)
async def organizer_verification_id_invalid(message: Message) -> None:
    await message.answer("لطفاً تصویر واضح *پشت و روی کارت ملی* را در یک عکس ارسال کنید.", parse_mode="Markdown")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    OrganizerVerification.waiting_for_video,
    F.video,
)
async def organizer_verification_video_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.video:
        await message.answer("لطفا ویدیو را ارسال کنید.")
        return
    data = await state.get_data()
    plan = str(data.get("paid_plan") or "bronze")
    cost = int(data.get("paid_cost") or 0)
    id_photo = str(data.get("id_card_combined_photo_id") or "")
    user_row = await get_user(message.from_user.id)
    full_name = (user_row or {}).get("full_name") or message.from_user.full_name or "کاربر"
    await update_organizer_application(
        message.from_user.id,
        application_status="pending_verification",
        id_card_front_id=id_photo or None,
        id_card_back_id=id_photo or None,
        contract_video_id=message.video.file_id,
    )
    plan_fa = "برنزی" if plan == "bronze" else "طلایی VIP"
    admin_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید لیدر (فعال‌سازی)", callback_data=f"approve_org:{message.from_user.id}:{plan}")],
            [InlineKeyboardButton(text="❌ رد درخواست (عودت وجه)", callback_data=f"reject_org:{message.from_user.id}:{cost}")],
        ]
    )
    org_req_user_tag = _admin_user_tag_from_telegram(message.from_user)
    report_text = (
        "🆕 *درخواست فعال‌سازی لیدر (پس از پرداخت)*\n\n"
        f"{format_admin_user_footer(str(full_name), message.from_user.id, org_req_user_tag)}\n"
        f"پلن پرداخت‌شده: *{plan_fa}*\n"
        f"مبلغ پرداختی: *{cost:,} تومان*"
    )
    try:
        if id_photo:
            await bot.send_photo(
                chat_id=ADMIN_GROUP_ID,
                photo=id_photo,
                caption=report_text + "\n\n📸 تصویر کارت ملی (پشت و رو)",
                parse_mode="Markdown",
            )
        await bot.send_video(
            chat_id=ADMIN_GROUP_ID,
            video=message.video.file_id,
            caption=report_text + "\n\n🎥 ویدیوی احراز هویت",
            parse_mode="Markdown",
            reply_markup=admin_keyboard,
        )
    except Exception:
        await message.answer("ارسال مدارک به تیم پشتیبانی با خطا مواجه شد. لطفاً بعداً دوباره تلاش کنید.")
        return
    await state.clear()
    await update_organizer_application(
        message.from_user.id,
        application_status="pending_verification",
    )
    await message.answer("⏳ مدارک شما دریافت شد و پس از بررسی تیم مدیریت، حساب شما فعال خواهد شد.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    OrganizerVerification.waiting_for_video,
)
async def organizer_verification_video_invalid(message: Message) -> None:
    await message.answer("لطفا ویدیو را ارسال کنید.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_photo,
    F.photo,
)
async def meetup_photo_handler(message: Message, state: FSMContext) -> None:
    if not message.photo:
        await message.answer("لطفا تصویر معتبر ارسال کنید.")
        return
    photo_id = message.photo[-1].file_id
    await state.update_data(photo_id=photo_id)
    await state.set_state(MeetupCreate.waiting_for_title)
    await message.answer("نام دورهمی را وارد کنید:")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_photo,
)
async def meetup_photo_invalid_handler(message: Message) -> None:
    await message.answer("لطفا پوستر دورهمی را به صورت عکس ارسال کنید.")


@dp.message(
    F.chat.id == ADMIN_GROUP_ID,
    MeetupApprovalStates.waiting_for_rejection_reason,
    F.text,
)
async def admin_rejection_reason_handler(
    message: Message,
    state: FSMContext,
) -> None:
    if message.reply_to_message and extract_support_target_user_id(message.reply_to_message) is not None:
        return
    reason = (message.text or "").strip()
    if not reason:
        await message.answer("لطفا علت رد را وارد کنید.")
        return

    data = await state.get_data()
    meetup_id = data.get("meetup_id")
    if not meetup_id:
        await state.clear()
        await message.answer("اطلاعات درخواست یافت نشد.")
        return

    meetup = await get_meetup_by_id(int(meetup_id))
    if not meetup:
        await state.clear()
        await message.answer("درخواست موردنظر یافت نشد.")
        return

    await update_meetup_status(int(meetup_id), "rejected")

    organizer_id = meetup.get("organizer_id")
    if organizer_id:
        try:
            await bot.send_message(
                chat_id=organizer_id,
                text=(
                    "❌ متاسفانه دورهمی شما تایید نشد.\n"
                    f"علت: {reason}\n"
                    "شما می‌توانید پس از اصلاح، دوباره اقدام کنید."
                ),
            )
        except Exception:
            pass

    admin_chat_id = data.get("admin_chat_id")
    admin_message_id = data.get("admin_message_id")
    if admin_chat_id and admin_message_id:
        try:
            await bot.edit_message_text(
                chat_id=int(admin_chat_id),
                message_id=int(admin_message_id),
                text=f"این درخواست رد شد ❌\nوضعیت: رد شده\nعلت رد: {reason}",
            )
        except Exception:
            pass

    await state.clear()
    await message.answer("درخواست با دلیل رد شد ❌")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.title, F.text)
async def create_meetup_title_handler(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if len(title) < 3:
        await message.answer("عنوان دورهمی باید حداقل ۳ کاراکتر باشد.")
        return
    await state.update_data(title=title)
    await state.set_state(CreateMeetup.photo)
    await message.answer("پوستر دورهمی را ارسال کنید:")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.photo, F.photo)
async def create_meetup_photo_handler(message: Message, state: FSMContext) -> None:
    if not message.photo:
        return
    await state.update_data(photo_id=message.photo[-1].file_id)
    await state.set_state(CreateMeetup.waiting_for_start_date)
    await message.answer(
        "📅 *تاریخ شروع دورهمی*\n"
        "مثال: 1403/02/15",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.photo)
async def create_meetup_photo_invalid_handler(message: Message) -> None:
    await message.answer("لطفاً تصویر پوستر را به‌صورت عکس ارسال کنید.")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_start_date, F.text)
async def create_meetup_start_date_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip())
    if not re.match(r"^\d{4}/\d{2}/\d{2}$", raw):
        await message.answer(
            "❌ فرمت تاریخ اشتباه است. لطفاً دقیقاً مانند مثال وارد کنید: 1403/02/15",
            parse_mode="Markdown",
        )
        return
    meet_g = parse_jalali_date_string_to_gregorian(raw)
    if meet_g is None:
        await message.answer(
            "❌ تاریخ نامعتبر است. لطفاً تاریخ شمسی معتبر وارد کنید.",
            parse_mode="Markdown",
        )
        return
    today_tehran = datetime.now(TEHRAN_TZ).date()
    min_allowed = today_tehran + timedelta(days=2)
    if meet_g < min_allowed:
        await message.answer(MEETUP_DATE_TOO_SOON, parse_mode="Markdown")
        return
    if message.from_user:
        user_row = await get_user(message.from_user.id)
        sub_end = _subscription_expiry_date(user_row)
        if sub_end is not None:
            latest_allowed = sub_end - timedelta(days=7)
            if meet_g > latest_allowed:
                await message.answer(MEETUP_DATE_SUBSCRIPTION_LIMIT, parse_mode="Markdown")
                return
    await state.update_data(start_date=raw)
    await state.set_state(CreateMeetup.waiting_for_end_date)
    await message.answer(
        "📅 *تاریخ پایان دورهمی*\n"
        "(اگر یک روزه است همان تاریخ شروع را وارد کنید)\n"
        "مثال: 1403/02/17",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_end_date, F.text)
async def create_meetup_end_date_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip())
    if not re.match(r"^\d{4}/\d{2}/\d{2}$", raw):
        await message.answer(
            "❌ فرمت تاریخ پایان اشتباه است. لطفاً دقیقاً مانند مثال وارد کنید: 1403/02/17",
            parse_mode="Markdown",
        )
        return
    end_g = parse_jalali_date_string_to_gregorian(raw)
    if end_g is None:
        await message.answer(
            "❌ تاریخ پایان نامعتبر است.",
            parse_mode="Markdown",
        )
        return
    data = await state.get_data()
    start_date = str(data.get("start_date") or "")
    if start_date and raw < start_date:
        await message.answer("❌ تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد.")
        return
    if message.from_user:
        user_row = await get_user(message.from_user.id)
        sub_end = _subscription_expiry_date(user_row)
        if sub_end is not None:
            latest_allowed = sub_end - timedelta(days=7)
            if end_g > latest_allowed:
                await message.answer(MEETUP_DATE_SUBSCRIPTION_LIMIT, parse_mode="Markdown")
                return
    await state.update_data(end_date=raw)
    await state.set_state(CreateMeetup.time)
    await message.answer(
        "🕒 *ساعت شروع*\n"
        "مثال: 18:00",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.time, F.text)
async def create_meetup_time_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip())
    if not re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", raw):
        await message.answer(
            "❌ فرمت ساعت اشتباه است. لطفاً مانند مثال وارد کنید: 18:00",
            parse_mode="Markdown",
        )
        return
    await state.update_data(time=raw)
    await state.set_state(CreateMeetup.waiting_for_end_time)
    await message.answer(
        "🕒 *ساعت پایان*\n"
        "مثال: 22:00",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_end_time, F.text)
async def create_meetup_end_time_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip())
    if not re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", raw):
        await message.answer(
            "❌ فرمت ساعت پایان اشتباه است. لطفاً مانند مثال وارد کنید: 22:00",
            parse_mode="Markdown",
        )
        return
    await state.update_data(end_time=raw)
    await state.set_state(CreateMeetup.category)
    await message.answer("🗂 *دسته‌بندی* را وارد کنید:", parse_mode="Markdown")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.category, F.text)
async def create_meetup_category_handler(message: Message, state: FSMContext) -> None:
    category = (message.text or "").strip()
    if len(category) < 2:
        await message.answer("❌ دسته‌بندی معتبر وارد کنید.")
        return
    await state.update_data(category=category)
    await state.set_state(CreateMeetup.area)
    await message.answer("📍 *محدوده برگزاری* را وارد کنید:", parse_mode="Markdown")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.area, F.text)
async def create_meetup_area_handler(message: Message, state: FSMContext) -> None:
    area = (message.text or "").strip()
    if len(area) < 2:
        await message.answer("❌ محدوده برگزاری معتبر وارد کنید.")
        return
    await state.update_data(area=area)
    await state.set_state(CreateMeetup.capacity)
    await message.answer(
        "👥 *ظرفیت دورهمی را وارد کنید (حداقل ۴ و حداکثر ۲۴ نفر):*",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.exact_location, F.text)
async def create_meetup_exact_location_handler(message: Message, state: FSMContext) -> None:
    exact_location = (message.text or "").strip()
    if len(exact_location) < 8:
        await message.answer("آدرس دقیق باید کامل‌تر باشد (حداقل ۸ کاراکتر).")
        return
    await state.update_data(exact_location=exact_location)
    await state.set_state(CreateMeetup.description)
    await message.answer(
        "📝 **توضیحات ایونت:**\n\n"
        "لطفاً توضیحات جذاب و کاملی درباره برنامه‌های این دورهمی بنویسید.\n"
        "⚠️ نکته مهم: با توجه به محدودیت کپشن پیام‌رسان، توضیحات شما باید **حداکثر ۴۰۰ کاراکتر** باشد.",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.capacity, F.text)
async def create_meetup_capacity_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit():
        await message.answer("❌ ظرفیت باید عدد باشد.")
        return
    capacity = int(raw)
    if capacity < 4 or capacity > 24:
        await message.answer("❌ ظرفیت باید بین ۴ تا ۲۴ نفر باشد.")
        return
    await state.update_data(capacity=capacity)
    await state.set_state(CreateMeetup.waiting_for_gender_filter)
    gender_filter_kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="آزاد (همه)")],
            [KeyboardButton(text="فقط دختران"), KeyboardButton(text="فقط پسران")],
            [KeyboardButton(text="پسر و دختر (ظرفیت برابر)")],
            [KeyboardButton(text=BACK_TO_MENU_TEXT)],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
    await message.answer(
        "🚻 *محدودیت جنسیت شرکت‌کنندگان را مشخص کنید:*",
        parse_mode="Markdown",
        reply_markup=gender_filter_kb,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    CreateMeetup.waiting_for_gender_filter,
    F.text.in_({"آزاد (همه)", "فقط دختران", "فقط پسران", "پسر و دختر (ظرفیت برابر)"}),
)
async def create_meetup_gender_filter_handler(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    capacity = int(data.get("capacity") or 0)
    selected = (message.text or "").strip()
    mapping = {
        "آزاد (همه)": "all",
        "فقط دختران": "girls_only",
        "فقط پسران": "boys_only",
        "پسر و دختر (ظرفیت برابر)": "equal",
    }
    gender_filter = mapping.get(selected, "all")
    if gender_filter == "equal" and capacity % 2 != 0:
        await message.answer(
            "❌ *خطا در ظرفیت!* برای فعال‌سازی برابری جنسیتی، ظرفیت کل باید یک عدد زوج باشد "
            f"(مثل ۲۲ یا ۲۴). ظرفیت فعلی شما {capacity} است. لطفاً ظرفیت جدیدی وارد کنید:",
            parse_mode="Markdown",
        )
        await state.set_state(CreateMeetup.capacity)
        await message.answer(
            "👥 *ظرفیت دورهمی را وارد کنید (حداقل ۴ و حداکثر ۲۴ نفر):*",
            parse_mode="Markdown",
            reply_markup=back_only_keyboard,
        )
        return
    await state.update_data(
        gender_filter=gender_filter,
        gender_balance_required=1 if gender_filter == "equal" else 0,
    )
    if gender_filter in {"all", "equal"}:
        price_mode_kb = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="بله"), KeyboardButton(text="خیر")],
                [KeyboardButton(text=BACK_TO_MENU_TEXT)],
            ],
            resize_keyboard=True,
            one_time_keyboard=True,
        )
        await state.set_state(CreateMeetup.waiting_for_price_mode)
        await message.answer(
            "💰 *آیا قیمت بلیت برای دختر و پسر متفاوت است؟*",
            parse_mode="Markdown",
            reply_markup=price_mode_kb,
        )
        return
    await state.update_data(price_male=0, price_female=0)
    await state.set_state(CreateMeetup.early_bird_price)
    await message.answer(
        EARLY_BIRD_PRICE_PROMPT,
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_gender_filter)
async def create_meetup_gender_filter_invalid_handler(message: Message) -> None:
    await message.answer("لطفاً یکی از گزینه‌های تعیین‌شده را انتخاب کنید.")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_price_mode, F.text.in_({"بله", "خیر"}))
async def create_meetup_price_mode_handler(message: Message, state: FSMContext) -> None:
    choice = (message.text or "").strip()
    if choice == "بله":
        await state.set_state(CreateMeetup.waiting_for_price_male)
        await message.answer("💰 *قیمت آقایان* را به تومان وارد کنید:", parse_mode="Markdown", reply_markup=back_only_keyboard)
        return
    await state.update_data(price_mode_same=1)
    await state.set_state(CreateMeetup.early_bird_price)
    await message.answer(
        EARLY_BIRD_PRICE_PROMPT,
        parse_mode="Markdown",
        reply_markup=back_only_keyboard,
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_price_mode)
async def create_meetup_price_mode_invalid_handler(message: Message) -> None:
    await message.answer("لطفاً «بله» یا «خیر» را انتخاب کنید.")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_price_male, F.text)
async def create_meetup_price_male_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit() or int(raw) < MIN_TICKET_PRICE:
        await message.answer(MIN_TICKET_PRICE_ERROR, parse_mode="Markdown")
        return
    await state.update_data(price_male=int(raw))
    await state.set_state(CreateMeetup.waiting_for_price_female)
    await message.answer("💰 *قیمت بانوان* را به تومان وارد کنید:", parse_mode="Markdown")


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.waiting_for_price_female, F.text)
async def create_meetup_price_female_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit() or int(raw) < MIN_TICKET_PRICE:
        await message.answer(MIN_TICKET_PRICE_ERROR, parse_mode="Markdown")
        return
    await state.update_data(price_female=int(raw))
    await state.set_state(CreateMeetup.early_bird_price)
    await message.answer(
        EARLY_BIRD_PRICE_PROMPT,
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.early_bird_price, F.text)
async def create_meetup_eb_price_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit():
        await message.answer("❌ مبلغ بلیت زودهنگام باید عدد باشد.")
        return
    early_price = int(raw)
    if early_price != 0 and early_price < MIN_TICKET_PRICE:
        await message.answer(MIN_TICKET_PRICE_ERROR, parse_mode="Markdown")
        return
    data = await state.get_data()
    price_male = int(data.get("price_male") or 0)
    price_female = int(data.get("price_female") or 0)
    if (
        early_price > 0
        and price_male > 0
        and price_female > 0
        and (early_price >= price_male or early_price >= price_female)
    ):
        await message.answer(
            "❌ *خطای قیمت!* مبلغ زودهنگام حتماً باید از قیمت اصلی (آقایان و بانوان) کمتر باشد. لطفاً مبلغ کمتری وارد کنید:",
            parse_mode="Markdown",
        )
        return
    await state.update_data(early_bird_price=early_price)
    await state.set_state(CreateMeetup.early_bird_limit)
    await message.answer(
        "👥 *ظرفیت زودهنگام*\n"
        "ظرفیت زودهنگام: مشخص می‌کند که چند نفر اول می‌توانند با قیمت تخفیفی ثبت‌نام کنند.\n"
        "پس از تکمیل این ظرفیت، قیمت به حالت عادی برمی‌گردد.",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.early_bird_limit, F.text)
async def create_meetup_eb_limit_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit() or int(raw) < 0:
        await message.answer("تعداد بلیت زودهنگام باید عدد صفر یا بیشتر باشد.")
        return
    data = await state.get_data()
    if int(raw) > int(data.get("capacity", 0)):
        await message.reply("❌ تعداد بلیت زودهنگام نمی‌تواند بیشتر از ظرفیت کل دورهمی باشد! عدد کمتری وارد کنید:")
        return
    await state.update_data(early_bird_limit=int(raw))
    await state.set_state(CreateMeetup.regular_price)
    await message.answer(
        "💳 *قیمت عادی*\n"
        "لطفاً قیمت اصلی بلیت را به تومان وارد کنید.",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.regular_price, F.text)
async def create_meetup_regular_price_handler(message: Message, state: FSMContext) -> None:
    raw = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw.isdigit() or int(raw) < MIN_TICKET_PRICE:
        await message.answer(MIN_TICKET_PRICE_ERROR, parse_mode="Markdown")
        return
    regular_price = int(raw)
    data = await state.get_data()
    price_male = int(data.get("price_male") or 0)
    price_female = int(data.get("price_female") or 0)
    if price_male == 0 and price_female == 0:
        price_male = regular_price
        price_female = regular_price
    await state.update_data(
        regular_price=regular_price,
        price_male=price_male,
        price_female=price_female,
    )
    await state.set_state(CreateMeetup.exact_location)
    await message.answer(
        "📍 *ثبت آدرس دقیق محل تجمع*\n"
        "لطفاً آدرس را به شکلی وارد کنید که کاربران برای پیدا کردن شما دچار مشکل نشوند. "
        "حتماً نام دقیق کافه، پارک یا مجتمع را ذکر کنید.\n\n"
        "📝 *مثال:* تهران، نیاوران، خیابان فیضیه، پارک جمشیدیه، کنار تندیس فردوسی\n"
        "یا: تهران، اتوبان حقانی، باغ کتاب، ورودی اصلی، کنار کافه ویونا\n\n"
        "👇 آدرس دقیق را همین‌جا تایپ و ارسال کنید:",
        parse_mode="Markdown",
    )


@dp.message(F.chat.type == ChatType.PRIVATE, CreateMeetup.description, F.text)
async def create_meetup_description_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    desc = (message.text or "").strip()
    if len(message.text or "") > 400:
        await message.reply(
            "❌ طول توضیحات شما بیش از حد مجاز است! لطفاً متن خود را خلاصه کرده و دوباره ارسال کنید (حداکثر 400 کاراکتر)."
        )
        return
    if len(desc) < 10:
        await message.answer("توضیحات را کامل‌تر بنویسید (حداقل ۱۰ کاراکتر).")
        return
    await state.update_data(description=desc)
    await state.set_state(CreateMeetup.waiting_for_age_limit)
    await message.answer(
        "🔞 *محدودیت سنی دورهمی را انتخاب کنید:*",
        parse_mode="Markdown",
        reply_markup=meetup_age_limit_reply_keyboard(),
    )


async def _finalize_create_meetup_flow_from_state(
    *,
    user_id: int,
    state: FSMContext,
    respond: Message,
) -> None:
    data = await state.get_data()
    desc = str(data.get("description") or "").strip()
    if len(desc) < 10:
        await respond.answer("⚠️ توضیحات دورهمی ناقص است. لطفاً دوباره تلاش کنید.")
        return
    start_date = str(data.get("start_date") or "").strip()
    end_date = str(data.get("end_date") or "").strip()
    start_time = str(data.get("time") or "").strip()
    final_datetime = f"{start_date} {start_time}".strip()
    end_time = str(data.get("end_time") or "").strip()
    category = str(data.get("category") or "عمومی").strip()
    area = str(data.get("area") or "").strip()
    gender_filter = str(data.get("gender_filter") or "all").strip()
    age_limit = str(data.get("age_limit") or "بدون محدودیت").strip()
    province_name = str(data.get("province_name") or data.get("province") or "").strip()
    if province_name not in VALID_IRAN_PROVINCES:
        await respond.answer("⚠️ استان انتخاب‌شده معتبر نیست. لطفاً دوباره انتخاب کنید.")
        return
    price_male = int(data.get("price_male") or data.get("regular_price") or 0)
    price_female = int(data.get("price_female") or data.get("regular_price") or 0)
    date_period_text = (
        f"تاریخ: {start_date}" if start_date == end_date else f"🗓 دوره: از {start_date} تا {end_date}"
    )
    meetup_id = await create_meetup_engine(
        organizer_id=user_id,
        title=str(data.get("title") or ""),
        photo_id=str(data.get("photo_id") or ""),
        start_date=start_date,
        end_date=end_date,
        datetime_str=final_datetime,
        end_time=end_time,
        category=category,
        area=area,
        gender_filter=gender_filter,
        age_limit=age_limit,
        province_name=province_name,
        capacity=int(data.get("capacity") or 0),
        early_bird_price=int(data.get("early_bird_price") or 0),
        early_bird_limit=int(data.get("early_bird_limit") or 0),
        regular_price=int(data.get("regular_price") or 0),
        price_male=price_male,
        price_female=price_female,
        description=desc,
        exact_location=str(data.get("exact_location") or ""),
        gender_balance_required=int(data.get("gender_balance_required") or 0),
    )
    await state.clear()
    await respond.answer(
        "✅ دورهمی شما با موفقیت ثبت شد و برای بررسی مدیریت ارسال گردید.\n"
        f"📅 {date_period_text}\n"
        f"🕒 ساعت شروع: `{start_time}`\n"
        f"🕕 ساعت پایان: `{end_time}`\n"
        f"شناسه دورهمی: `{meetup_id}`",
        parse_mode="Markdown",
        reply_markup=get_dashboard_menu(await get_user(user_id)),
    )
    gender_label_map = {
        "all": "آزاد (همه)",
        "girls_only": "فقط دختران",
        "boys_only": "فقط پسران",
        "equal": "پسر و دختر (ظرفیت برابر)",
    }
    gender_text = gender_label_map.get(gender_filter, "آزاد (همه)")
    try:
        organizer_row_fm = await get_user(user_id)
        user_tag = (
            _admin_user_tag_from_telegram(respond.from_user)
            if respond.from_user
            else _admin_user_tag_from_row(organizer_row_fm)
        )
        event_name = _strip_md_special(str(data.get("title") or "نامشخص"))
        event_date = (
            _strip_md_special(start_date)
            if start_date == end_date
            else _strip_md_special(f"{start_date} تا {end_date}")
        )
        event_time = _strip_md_special(start_time or "نامشخص")
        event_address = _strip_md_special(str(data.get("exact_location") or "نامشخص"))
        event_description = _strip_md_special(desc or "ندارد")
        regular_price_text = f"{_safe_int(data.get('regular_price'), 0):,}"
        early_bird_price_text = f"{_safe_int(data.get('early_bird_price'), 0):,}"
        admin_text = (
            f"🛎 **درخواست جدید برگزاری ایونت**\n\n"
            f"👤 برگزارکننده: {user_tag}\n\n"
            f"📌 نام ایونت: {event_name}\n"
            f"📅 تاریخ: {event_date}\n"
            f"⏰ ساعت: {event_time}\n"
            f"📍 آدرس کامل: {event_address}\n"
            f"📝 توضیحات:\n{event_description}\n\n"
            f"💰 قیمت اصلی: {regular_price_text} تومان\n"
            f"🎟 بلیت زودهنگام: {early_bird_price_text} تومان\n"
        )
    except Exception as e:
        print(f"Error constructing meetup admin notification for organizer {user_id}: {e}. Raw data: {data}")
        admin_text = "⚠️ ساخت متن نوتیف ادمین با خطا مواجه شد. لطفاً دیتای این دورهمی را دستی بررسی کنید."
    admin_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید و انتشار", callback_data=f"approve_m:{meetup_id}")],
            [InlineKeyboardButton(text="❌ رد دورهمی", callback_data=f"reject_m:{meetup_id}")],
        ]
    )
    organizer_user_data = await get_user(user_id)
    print(f"DEBUG: Processing meetup for user {user_id}. Data: {organizer_user_data}")
    try:
        if ADMIN_GROUP_ID == 0:
            print("Error sending to admin group: ADMIN_GROUP_ID is not configured.")
            return
        photo_file_id = str(data.get("photo_id") or "").strip()
        if photo_file_id:
            await bot.send_photo(
                chat_id=ADMIN_GROUP_ID,
                photo=photo_file_id,
                caption=admin_text,
                parse_mode="Markdown",
                reply_markup=admin_kb,
            )
        else:
            await bot.send_message(
                chat_id=ADMIN_GROUP_ID,
                text=admin_text,
                parse_mode="Markdown",
                reply_markup=admin_kb,
            )
    except Exception as e:
        print(f"Error sending to admin group: {e}")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    StateFilter(CreateMeetup.waiting_for_age_limit),
    F.text,
)
async def create_meetup_age_limit_message_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    selected = str(message.text or "").strip()
    if selected == "🔙 انصراف و بازگشت":
        await state.clear()
        await message.answer("به منوی اصلی برگشتید ✅", reply_markup=get_dashboard_menu(await get_user(message.from_user.id)))
        return
    normalized = MEETUP_AGE_LIMIT_OPTIONS.get(selected)
    if not normalized:
        await message.answer(
            "لطفاً یکی از گزینه‌های محدودیت سنی را از دکمه‌های پایین انتخاب کنید.",
            reply_markup=meetup_age_limit_reply_keyboard(),
        )
        return
    await state.update_data(age_limit=normalized)
    await state.set_state(CreateMeetup.waiting_for_province)
    await message.answer(
        "📍 *انتخاب استان*\n"
        "لطفاً استانی که دورهمی در آن برگزار می‌شود را از لیست زیر انتخاب کنید:",
        parse_mode="Markdown",
        reply_markup=meetup_province_reply_keyboard(),
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    StateFilter(CreateMeetup.waiting_for_province),
    F.text,
)
async def create_meetup_province_message_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    selected = str(message.text or "").strip()
    if selected == "🔙 انصراف و بازگشت":
        await state.clear()
        await message.answer("به منوی اصلی برگشتید ✅", reply_markup=get_dashboard_menu(await get_user(message.from_user.id)))
        return
    if selected not in VALID_IRAN_PROVINCES:
        await message.answer(
            "لطفاً یکی از استان‌های لیست‌شده را انتخاب کنید.",
            reply_markup=meetup_province_reply_keyboard(),
        )
        return
    await state.update_data(province_name=selected, province=selected)
    await message.answer("در حال ثبت نهایی دورهمی ...", reply_markup=ReplyKeyboardRemove())
    await _finalize_create_meetup_flow_from_state(
        user_id=message.from_user.id,
        state=state,
        respond=message,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_title,
    F.text,
)
async def meetup_title_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(title=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_category)
    await message.answer(
        "دسته بندی را وارد کنید (مثلا: مافیا، بردگیم، کافه گردی):"
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_category,
    F.text,
)
async def meetup_category_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(category=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_description)
    await message.answer("توضیحات و قوانین دورهمی:")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_description,
    F.text,
)
async def meetup_description_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(description=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_capacity)
    await message.answer("ظرفیت را به عدد وارد کنید (مثلا 20):")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_capacity,
    F.text,
)
async def meetup_capacity_handler(message: Message, state: FSMContext) -> None:
    raw_capacity = (message.text or "").strip()
    if not raw_capacity.isdigit():
        await message.answer("ظرفیت باید عدد صحیح باشد. مثلا 20")
        return

    capacity = int(raw_capacity)
    if capacity <= 0:
        await message.answer("ظرفیت باید بیشتر از صفر باشد.")
        return

    await state.update_data(capacity=capacity)
    await state.set_state(MeetupCreate.waiting_for_gender_pref)
    await message.answer(
        "جنسیت مجاز:",
        reply_markup=meetup_gender_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_gender_pref,
    F.text.in_({"هر دو", "فقط آقایان", "فقط بانوان"}),
)
async def meetup_gender_pref_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(gender_pref=message.text)
    await state.set_state(MeetupCreate.waiting_for_age_limit)
    await message.answer(
        "محدودیت سنی این دورهمی را مشخص کنید:",
        reply_markup=meetup_age_limit_keyboard,
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_gender_pref,
)
async def meetup_gender_pref_invalid_handler(message: Message) -> None:
    await message.answer("لطفا یکی از گزینه‌های جنسیت مجاز را انتخاب کنید.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_age_limit,
    F.text.in_({"بدون محدودیت", "+18 (فقط بزرگسال)", "+21 (جوانان)", "+25", "+30"}),
)
async def meetup_age_limit_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(age_limit=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_area)
    await message.answer(
        "محدوده برگزاری (مثلا غرب تهران):",
        reply_markup=ReplyKeyboardRemove(),
    )


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_age_limit,
)
async def meetup_age_limit_invalid_handler(message: Message) -> None:
    await message.answer("لطفا یکی از گزینه‌های محدودیت سنی را انتخاب کنید.")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_area,
    F.text,
)
async def meetup_area_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(area=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_datetime)
    await message.answer("تاریخ و ساعت شروع (مثلا 1403/05/12 ساعت 17:00):")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_datetime,
    F.text,
)
async def meetup_datetime_handler(message: Message, state: FSMContext) -> None:
    await state.update_data(datetime_str=(message.text or "").strip())
    await state.set_state(MeetupCreate.waiting_for_price)
    await message.answer("قیمت بلیت به تومان (حداقل 100000):")


@dp.message(
    F.chat.type == ChatType.PRIVATE,
    MeetupCreate.waiting_for_price,
    F.text,
)
async def meetup_price_handler(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return

    raw_price = convert_persian_numbers((message.text or "").strip()).replace(",", "").replace("٬", "")
    if not raw_price.isdigit():
        await message.answer("قیمت باید عدد صحیح باشد.")
        return

    price = int(raw_price)
    if price < MIN_TICKET_PRICE:
        await message.answer(MIN_TICKET_PRICE_ERROR, parse_mode="Markdown")
        return

    data = await state.get_data()
    meetup_id = await add_meetup(
        organizer_id=message.from_user.id,
        photo_id=data.get("photo_id", ""),
        title=data.get("title", ""),
        category=data.get("category", ""),
        description=data.get("description", ""),
        capacity=int(data.get("capacity", 0)),
        gender_pref=data.get("gender_pref", ""),
        age_limit=data.get("age_limit", ""),
        area=data.get("area", ""),
        datetime_str=data.get("datetime_str", ""),
        price=price,
    )
    await state.clear()
    await message.answer(
        "درخواست ثبت دورهمی شما با موفقیت ثبت شد و پس از تایید مدیریت در لیست قرار می‌گیرد. ⏳",
        reply_markup=get_dashboard_menu(await get_user(message.from_user.id)),
    )

    org_row = await get_user(message.from_user.id)
    org_fn = (org_row or {}).get("full_name") or message.from_user.full_name or "کاربر"
    org_uid = message.from_user.id
    org_uid_tag = _admin_user_tag_from_telegram(message.from_user)
    admin_text = (
        "درخواست دورهمی جدید 🆕\n\n"
        f"{format_admin_user_footer(str(org_fn), org_uid, org_uid_tag)}\n\n"
        f"نام دورهمی: {_strip_md_special(data.get('title', '') or '')}\n"
        f"ظرفیت: {int(data.get('capacity', 0))}\n"
        f"قیمت: {price} تومان"
    )
    admin_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="تایید و انتشار ✅",
                    callback_data=f"approve_m:{meetup_id}",
                ),
                InlineKeyboardButton(
                    text="رد درخواست ❌",
                    callback_data=f"reject_m:{meetup_id}",
                ),
            ]
        ]
    )
    try:
        await bot.send_message(
            chat_id=ADMIN_GROUP_ID,
            text=admin_text,
            parse_mode="Markdown",
            reply_markup=admin_keyboard,
        )
    except Exception:
        # Prevent user flow from breaking if admin group is misconfigured.
        pass


async def zarinpal_verify_handler(request: web.Request) -> web.Response:
    authority = str(request.query.get("Authority") or "").strip()
    status = str(request.query.get("Status") or "").strip().upper()
    user_id_q = str(request.query.get("user_id") or "").strip()
    if not authority:
        return web.Response(
            text="<html><body><h3>درخواست نامعتبر است.</h3></body></html>",
            content_type="text/html",
        )
    txn = await get_payment_transaction_by_authority(authority)
    if not txn:
        return web.Response(
            text="<html><body><h3>تراکنش یافت نشد.</h3></body></html>",
            content_type="text/html",
        )
    user_id = int(txn.get("user_id") or 0)
    amount_toman = int(txn.get("amount_toman") or 0)
    purpose = str(txn.get("purpose") or "")
    try:
        user_id_from_query = int(user_id_q)
    except ValueError:
        user_id_from_query = 0
    if user_id <= 0 or amount_toman <= 0 or user_id_from_query != user_id:
        return web.Response(
            text="<html><body><h3>پارامترهای پرداخت معتبر نیست.</h3></body></html>",
            content_type="text/html",
        )
    if status != "OK":
        await mark_payment_transaction_failed(authority)
        try:
            await bot.send_message(
                chat_id=user_id,
                text="❌ پرداخت ناموفق بود یا توسط شما لغو شد.",
            )
        except Exception:
            pass
        return web.Response(
            text="<html><body><h3>پرداخت ناموفق بود یا توسط شما لغو شد.</h3></body></html>",
            content_type="text/html",
        )
    if not zarinpal_provider:
        return web.Response(
            text="<html><body><h3>درگاه پرداخت پیکربندی نشده است.</h3></body></html>",
            content_type="text/html",
        )
    ok, ref_id = await zarinpal_provider.verify_payment(authority, amount_toman)
    if not ok:
        await mark_payment_transaction_failed(authority)
        try:
            await bot.send_message(
                chat_id=user_id,
                text="❌ پرداخت ناموفق بود یا توسط شما لغو شد.",
            )
        except Exception:
            pass
        return web.Response(
            text="<html><body><h3>پرداخت تایید نشد.</h3></body></html>",
            content_type="text/html",
        )

    first_verify = await mark_payment_transaction_success(authority, ref_id)
    if first_verify:
        try:
            if purpose == "wallet_charge":
                bal = await get_wallet_balance(user_id)
                await update_wallet_balance(user_id, bal + amount_toman)
                try:
                    await bot.send_message(
                        chat_id=user_id,
                        text=f"✅ پرداخت موفق! مبلغ {amount_toman:,} به کیف پول شما اضافه شد.",
                    )
                except Exception:
                    pass
            elif purpose == "subscription_purchase":
                meta_raw = str(txn.get("meta") or "").strip()
                meta_obj: dict[str, Any] = {}
                if meta_raw:
                    try:
                        meta_obj = json.loads(meta_raw)
                    except json.JSONDecodeError:
                        meta_obj = {}
                plan = str(meta_obj.get("plan") or "bronze")
                is_upgrade_flow = bool(meta_obj.get("is_upgrade_flow"))
                await _finalize_subscription_after_gateway(user_id, plan, is_upgrade_flow)
        except Exception as e:
            print(f"ZarinPal verify post-processing error: {e}")
            return web.Response(
                text="<html><body><h3>پرداخت تایید شد اما ثبت داخلی با خطا مواجه شد. لطفاً با پشتیبانی تماس بگیرید.</h3></body></html>",
                content_type="text/html",
            )

    return web.Response(
        text=(
            "<html><body style='font-family:sans-serif;text-align:center;padding-top:40px'>"
            "<h2>پرداخت با موفقیت انجام شد.</h2>"
            "<p>می‌توانید به ربات برگردید.</p>"
            "</body></html>"
        ),
        content_type="text/html",
    )


async def start_payment_web_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/verify", zarinpal_verify_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=WEB_SERVER_PORT)
    await site.start()
    print(f"Payment web server started on :{WEB_SERVER_PORT}")
    return runner


async def send_weekly_backup() -> None:
    try:
        current_date = datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d %H:%M")
        db_backup_path = "meetups.db"
        if not os.path.exists(db_backup_path) and os.path.exists(DB_PATH):
            db_backup_path = DB_PATH
        if os.path.exists(db_backup_path):
            await bot.send_document(
                chat_id=1002489873,
                document=FSInputFile(db_backup_path),
                caption=f"📊 بک‌آپ هفتگی خودکار پلتفرم کوروشینگ\n📅 تاریخ: {current_date}",
            )
        bad_words_path = "bad_words.txt"
        if os.path.exists(bad_words_path):
            await bot.send_document(
                chat_id=1002489873,
                document=FSInputFile(bad_words_path),
                caption=f"📊 بک‌آپ هفتگی خودکار پلتفرم کوروشینگ\n📅 تاریخ: {current_date}",
            )
    except Exception as e:
        print(f"Weekly backup failed: {e}")


async def send_daily_inviter_report(bot: Bot) -> None:
    """Daily/month-to-date top-inviter spotlight in the main group (never pinned)."""
    try:
        top = await get_top_inviter_of_month()
        if top:
            hero_name = _strip_md_special(str(top["full_name"]))
            amount = int(top["total_earnings_toman"])
        else:
            hero_name = "—"
            amount = 0
        text = (
            "🏆 *قهرمان دعوت این ماه تا این لحظه:* "
            f"{hero_name}\n"
            f"💰 *درآمد کسب شده:* {amount:,} تومان\n\n"
            "شما هم می‌تونید با دعوت دوستاتون به امپراتوری کوروشینگ، همین الان درآمد نقد کسب کنید! 👇"
        )
        invite_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="🔗 دریافت لینک دعوت من",
                        url=f"https://ble.ir/{BOT_USERNAME}?start=start",
                    )
                ]
            ]
        )
        await bot.send_message(
            chat_id=MANDATORY_GROUP_ID,
            text=text,
            parse_mode="Markdown",
            reply_markup=invite_kb,
            disable_web_page_preview=True,
        )
    except Exception as e:
        print(f"send_daily_inviter_report failed: {e}")


async def send_daily_group_stats_job() -> None:
    global DAILY_GROUP_MESSAGES
    try:
        def _stats() -> tuple[int, int]:
            with sqlite3.connect(DB_PATH) as db:
                row_users = db.execute(
                    "SELECT COUNT(*) FROM users WHERE COALESCE(is_registered, 0) = 1"
                ).fetchone()
                row_meetups = db.execute(
                    "SELECT COUNT(*) FROM meetups WHERE status IN ('approved', 'confirmed', 'active')"
                ).fetchone()
                total_users = int(row_users[0]) if row_users else 0
                active_meetups = int(row_meetups[0]) if row_meetups else 0
                return total_users, active_meetups

        total_users, active_meetups = await asyncio.to_thread(_stats)
        text = _build_group_stats_text(total_users=total_users, active_meetups=active_meetups)
        await bot.send_message(chat_id=MANDATORY_GROUP_ID, text=text, parse_mode="Markdown")
    except Exception as e:
        print(f"Daily group stats job failed: {e}")
    finally:
        DAILY_GROUP_MESSAGES = 0


async def main() -> None:
    await init_db()
    await ensure_meetups_schema_updates()
    try:
        verified_ids = await get_all_registered_user_ids()
        VERIFIED_CACHE.clear()
        for uid in verified_ids:
            VERIFIED_CACHE.add(uid)
        print(f"VERIFIED_CACHE warmed with {len(VERIFIED_CACHE)} registered user(s).")
    except Exception as e:
        print(f"VERIFIED_CACHE warmup failed: {e}")
    global zarinpal_provider
    if ZARINPAL_MERCHANT_ID and ZARINPAL_CALLBACK_URL:
        zarinpal_provider = ZarinPalProvider(
            merchant_id=ZARINPAL_MERCHANT_ID,
            callback_url=ZARINPAL_CALLBACK_URL,
        )
    else:
        print("⚠️ ZarinPal provider is disabled: set ZARINPAL_MERCHANT_ID and ZARINPAL_CALLBACK_URL in .env")
    web_runner = await start_payment_web_server()
    scheduler = AsyncIOScheduler(timezone="Asia/Tehran")
    scheduler.add_job(check_and_send_reminders, "interval", hours=1, args=(bot,))
    scheduler.add_job(check_and_send_surveys, "interval", hours=1, args=(bot,))
    scheduler.add_job(send_weekly_backup, "cron", day_of_week="fri", hour=10, minute=0)
    scheduler.add_job(send_daily_inviter_report, "cron", hour=9, minute=0, args=(bot,))
    scheduler.add_job(send_daily_inviter_report, "cron", hour=21, minute=0, args=(bot,))
    scheduler.add_job(send_daily_group_stats_job, "cron", hour=23, minute=59)
    scheduler.start()
    try:
        polling_task = asyncio.create_task(dp.start_polling(bot))
        await polling_task
    finally:
        scheduler.shutdown(wait=False)
        await web_runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
