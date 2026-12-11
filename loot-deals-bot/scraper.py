import hashlib
import re
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

DEAL_FEEDS = [
    "https://www.desidime.com/deals.rss",
    "https://www.freekaamaal.com/feed",
]


def extract_discount_percent(text: str) -> int:
    matches = re.findall(r'(\d{1,2})\s*%\s*(?:off|discount)?', text, re.IGNORECASE)
    if matches:
        return max(int(m) for m in matches)
    return 0


def extract_prices(text: str):
    # Matches patterns like ₹499, Rs. 499, Rs 1,299
    prices = re.findall(r'(?:₹|Rs\.?\s*)([\d,]+)', text, re.IGNORECASE)
    numeric = []
    for p in prices:
        try:
            val = int(p.replace(",", ""))
            if val > 0:
                numeric.append(val)
        except ValueError:
            pass
    if len(numeric) >= 2:
        deal_price = min(numeric)
        mrp = max(numeric)
        return deal_price, mrp
    elif len(numeric) == 1:
        return numeric[0], None
    return None, None


def resolve_final_product_url(post_url: str) -> tuple[str, str]:
    """
    Visits the deal page to extract the direct merchant link (Amazon/Flipkart/Myntra/etc.)
    and product image if available.
    """
    product_url = post_url
    image_url = ""
    try:
        resp = requests.get(post_url, headers=HEADERS, timeout=12)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                image_url = og_img["content"]

            # Look for outbound merchant links
            merchants = ["amazon.in", "flipkart.com", "myntra.com", "ajio.com", "tatacliq.com", "meesho.com"]
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if any(m in href.lower() for m in merchants):
                    # Strip existing affiliate query params
                    product_url = href.split("?")[0] if "flipkart.com" in href else href
                    break
    except Exception as e:
        print(f"[Scraper Info] Could not resolve deep link for {post_url}: {e}")

    return product_url, image_url


def fetch_latest_deals(min_discount: int = 50) -> list[dict]:
    deals = []
    for feed_url in DEAL_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:15]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", "")

                combined_text = f"{title} {summary}"
                discount = extract_discount_percent(combined_text)
                deal_price, mrp = extract_prices(combined_text)

                # Calculate discount if prices exist but % wasn't explicitly written
                if discount == 0 and deal_price and mrp and mrp > deal_price:
                    discount = round(((mrp - deal_price) / mrp) * 100)

                if discount >= min_discount or "loot" in title.lower() or "price drop" in title.lower():
                    deal_id = hashlib.sha256(title.lower().encode("utf-8")).hexdigest()[:16]
                    merchant_url, image_url = resolve_final_product_url(link)
                    deals.append({
                        "deal_id": deal_id,
                        "title": title,
                        "raw_url": merchant_url,
                        "image_url": image_url,
                        "discount": discount,
                        "deal_price": deal_price,
                        "mrp": mrp,
                    })
        except Exception as e:
            print(f"[Feed Error] Failed parsing {feed_url}: {e}")

    return deals
