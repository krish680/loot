import os
import html
import requests


def send_deal_to_telegram(deal: dict, affiliate_url: str) -> bool:
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    channel_id = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()

    if not bot_token or not channel_id:
        raise ValueError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID must be set in environment variables.")

    safe_title = html.escape(deal["title"])
    discount = deal.get("discount", 0)
    deal_price = deal.get("deal_price")
    mrp = deal.get("mrp")

    badge = f"🔥 <b>LOOT DEAL ({discount}% OFF)</b> 🔥" if discount >= 65 else f"⚡ <b>PRICE DROP ({discount}% OFF)</b> ⚡"

    price_block = ""
    if deal_price and mrp and mrp > deal_price:
        price_block = f"\n💰 <b>Deal Price: ₹{deal_price:,}</b>  <s>₹{mrp:,}</s>"
    elif deal_price:
        price_block = f"\n💰 <b>Deal Price: ₹{deal_price:,}</b>"

    caption = (
        f"{badge}\n\n"
        f"🛍️ <b>{safe_title}</b>"
        f"{price_block}\n\n"
        f"👉 <a href='{affiliate_url}'><b>GRAB DEAL NOW</b></a>\n\n"
        f"<i>⚡ Hurry! Prices & stock change fast.</i>"
    )

    reply_markup = {
        "inline_keyboard": [[
            {"text": "🛒 Buy Now on Store", "url": affiliate_url}
        ]]
    }

    image_url = deal.get("image_url", "").strip()

    try:
        if image_url:
            url = f"https://api.telegram.org/bot{bot_token}/sendPhoto"
            payload = {
                "chat_id": channel_id,
                "photo": image_url,
                "caption": caption,
                "parse_mode": "HTML",
                "reply_markup": reply_markup
            }
            resp = requests.post(url, json=payload, timeout=15)
            if resp.status_code == 200:
                return True

        # Fallback to text message if image fails or is missing
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": channel_id,
            "text": caption,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
            "reply_markup": reply_markup
        }
        resp = requests.post(url, json=payload, timeout=15)
        if resp.status_code == 200:
            return True
        else:
            print(f"[Telegram API Error] {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        print(f"[Telegram Exception] {e}")
        return False
