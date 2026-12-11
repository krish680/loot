import os
import time
from dotenv import load_dotenv
from database import init_db, is_deal_posted, mark_deal_posted
from scraper import fetch_latest_deals
from affiliate import convert_to_affiliate_link
from telegram_poster import send_deal_to_telegram

load_dotenv()


def run():
    print("🚀 Starting 24/7 Loot Deals Bot...")
    init_db()

    min_discount = int(os.getenv("MIN_DISCOUNT_PERCENT", "50"))
    max_posts = int(os.getenv("MAX_POSTS_PER_RUN", "5"))

    deals = fetch_latest_deals(min_discount=min_discount)
    print(f"🔎 Found {len(deals)} candidate deals matching >= {min_discount}% off.")

    posted_count = 0
    for deal in deals:
        if posted_count >= max_posts:
            break

        if is_deal_posted(deal["deal_id"]):
            continue

        affiliate_url = convert_to_affiliate_link(deal["raw_url"])
        success = send_deal_to_telegram(deal, affiliate_url)

        if success:
            mark_deal_posted(deal["deal_id"], deal["title"], affiliate_url)
            posted_count += 1
            print(f"✅ Posted: {deal['title']}")
            time.sleep(3)  # Avoid Telegram rate limits

    print(f"🏁 Run complete. New deals posted: {posted_count}")


if __name__ == "__main__":
    run()
