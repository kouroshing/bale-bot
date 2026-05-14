import aiohttp


async def check_bale_membership(bot_token: str, chat_id: int, user_id: int) -> bool:
    url = (
        f"https://tapi.bale.ai/bot{bot_token}/getChatMember"
        f"?chat_id={chat_id}&user_id={user_id}"
    )
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                data = await response.json()
    except Exception:
        return False

    if not data.get("ok"):
        return False

    result = data.get("result", {}) or {}
    if result.get("is_member") is True:
        return True

    return result.get("status") in [
        "member",
        "creator",
        "administrator",
        "restricted",
    ]
