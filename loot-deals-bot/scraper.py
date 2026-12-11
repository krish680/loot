import hashlib
import re
from urllib.parse import unquote
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

RSS_SOURCES = [
    "https://www.indiafreestuff.in/feed",
    "https://www.lootdealsapp.in/feed",
    "https://www.reddit.com/r/dealsforindia/new/.rss",
]

MERCHANTS = [
    "amazon.in",
    "amzn.to",
    "flipkart.com",
    "fkrt.it",
    "myntra.com",
    "ajio.com",
    "tatacliq.com",
    "meesho.com",
]


def extract_discount_percent(text: str) -> int:
    matches = re.findall(r'(\d{1,2})\s*%\s*(?:off|discount)?', text, re.IGNORECASE)
    if matches:
        return max(int(m) for m in matches)
    return 0


def extract_prices(text: str):
    clean = BeautifulSoup(text, "html.parser").get_text(" ")
    prices = re.findall(r'(?:₹|Rs\.?\s*|INR\s*)([\d,]+)', clean, re.IGNORECASE)
    numeric = []
    for p in prices:
        try:
            val = int(p.replace(",", ""))
            if 10 <= val <= 200000:
                numeric.append(val)
        except ValueError:
            pass
    if len(numeric) >= 2:
        return min(numeric), max(numeric)
    elif len(numeric) == 1:
        return numeric[0], None
    return None, None


def extract_merchant_from_html(html_text: str) -> tuple[str | None, str]:
    soup = BeautifulSoup(html_text, "html.parser")
    image_url = ""
    img_tag = soup.find("img", src=True)
    if img_tag and img_tag["src"].startswith("http"):
        image_url = img_tag["src"]

    for a in soup.find_all("a", href=True):
        href = unquote(a["href"].strip())
        if any(m in href.lower() for m in MERCHANTS):
            # Extract direct merchant URL if wrapped in a redirect param
            url_match = re.search(r'(https?://(?:www\.)?(?:' + '|'.join(re.escape(m) for m in MERCHANTS) + r')[^\s"\'&<>]+)', href, re.IGNORECASE)
            if url_match:
                clean_url = url_match.group(1)
                if "flipkart.com" in clean_url.lower():
                    clean_url = clean_url.split("?")[0]
                return clean_url, image_url
    return None, image_url


def resolve_product_link(post_url: str, summary_html: str) -> tuple[str | None, str]:
    # 1. First check if the RSS summary itself already contains the direct Amazon/Flipkart link
    direct_url, image_url = extract_merchant_from_html(summary_html)
    if direct_url:
        return direct_url, image_url

    # 2. Otherwise fetch the deal post page and extract the outbound merchant link
    try:
        resp = requests.get(post_url, headers=HEADERS, timeout=12, allow_redirects=True)
        if any(m in resp.url.lower() for m in MERCHANTS):
            return resp.url, image_url

        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                image_url = og_img["content"]

            page_url, found_img = extract_merchant_from_html(resp.text)
            if page_url:
                return page_url, image_url or found_img
    except Exception as e:
        print(f"[Info] Could not fetch {post_url}: {e}")

    return None, image_url


def fetch_latest_deals(min_discount: int = 50) -> list[dict]:
    deals = []
    for feed_url in RSS_SOURCES:
        try:
            resp = requests.get(feed_url, headers=HEADERS, timeout=15)
            print(f"[Feed] {feed_url} -> HTTP {resp.status_code}")
            if resp.status_code != 200:
                continue

            feed = feedparser.parse(resp.content)
            print(f"[Feed] Parsed {len(feed.entries)} entries from {feed_url}")

            for entry in feed.entries[:20]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", "") or (
                    entry.get("content", [{}])[0].get("value", "") if entry.get("content") else ""
                )

                combined_text = f"{title} {summary}"
                discount = extract_discount_percent(combined_text)
                deal_price, mrp = extract_prices(combined_text)

                if discount == 0 and deal_price and mrp and mrp > deal_price:
                    discount = round(((mrp - deal_price) / mrp) * 100)

                # Accept deals meeting min_discount OR any active deal from loot feeds when discount isn't explicitly written
                if discount >= min_discount or (discount == 0 and deal_price is not None):
                    merchant_url, image_url = resolve_product_link(link, summary)
                    if not merchant_url:
                        continue

                    deal_id = hashlib.sha256(merchant_url.split("?")[0].encode("utf-8")).hexdigest()[:16]
                    deals.append({
                        "deal_id": deal_id,
                        "title": title,
                        "raw_url": merchant_url,
                        "image_url": image_url,
                        "discount": discount if discount > 0 else min_discount,
                        "deal_price": deal_price,
                        "mrp": mrp,
                    })
        except Exception as e:
            print(f"[Feed Error] {feed_url}: {e}")

    return deals
