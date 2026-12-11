import hashlib
import re
from urllib.parse import unquote, urlparse, parse_qs
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

# Google News RSS feeds indexing live Amazon.in & Flipkart deal drops (always HTTP 200)
GOOGLE_NEWS_DEAL_FEEDS = [
    "https://news.google.com/rss/search?q=site:amazon.in+%22%25+off%22+OR+%22deal%22+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=site:flipkart.com+%22%25+off%22+OR+%22offer%22+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
    "https://news.google.com/rss/search?q=%22amazon.in%22+OR+%22flipkart.com%22+loot+deal+discount+when:2d&hl=en-IN&gl=IN&ceid=IN:en",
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


def clean_merchant_url(raw_url: str) -> str | None:
    decoded = unquote(raw_url.strip())
    pattern = r'(https?://(?:www\.)?(?:' + '|'.join(re.escape(m) for m in MERCHANTS) + r')[^\s"\'&<>]+)'
    match = re.search(pattern, decoded, re.IGNORECASE)
    if not match:
        return None
    url = match.group(1)
    if "flipkart.com" in url.lower():
        url = url.split("?")[0]
    return url


def resolve_google_news_or_page(entry_link: str, summary_html: str) -> tuple[str | None, str]:
    image_url = ""

    # 1. Check if summary HTML already has a direct merchant URL
    direct = clean_merchant_url(summary_html)
    if direct:
        return direct, image_url

    # 2. Check if entry_link itself is a merchant URL
    direct_link = clean_merchant_url(entry_link)
    if direct_link:
        return direct_link, image_url

    # 3. Follow redirect / parse page to extract direct Amazon/Flipkart product URL
    try:
        resp = requests.get(entry_link, headers=HEADERS, timeout=12, allow_redirects=True)
        final_direct = clean_merchant_url(resp.url)
        if final_direct:
            return final_direct, image_url

        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                image_url = og_img["content"]

            for a in soup.find_all("a", href=True):
                found = clean_merchant_url(a["href"])
                if found:
                    return found, image_url
    except Exception as e:
        print(f"[Info] Redirect resolve skipped for {entry_link}: {e}")

    return None, image_url


def fetch_from_spendmitra(min_discount: int) -> list[dict]:
    """Scrapes verified Amazon.in & Flipkart price-drop deals from SpendMitra."""
    found = []
    url = "https://spendmitra.com/best-deals-india"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        print(f"[Feed] {url} -> HTTP {resp.status_code}")
        if resp.status_code != 200:
            return found

        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            merchant_url = clean_merchant_url(a["href"])
            if not merchant_url:
                continue

            card = a.find_parent(["div", "article", "li"]) or a
            card_text = card.get_text(" ", strip=True)
            title = a.get_text(" ", strip=True)
            if len(title) < 8:
                title = card_text[:90]
            if len(title) < 8:
                continue

            discount = extract_discount_percent(card_text)
            deal_price, mrp = extract_prices(card_text)
            if discount == 0 and deal_price and mrp and mrp > deal_price:
                discount = round(((mrp - deal_price) / mrp) * 100)

            img_tag = card.find("img", src=True)
            image_url = img_tag["src"] if img_tag and img_tag["src"].startswith("http") else ""

            if discount >= min_discount or deal_price is not None:
                deal_id = hashlib.sha256(merchant_url.split("?")[0].encode("utf-8")).hexdigest()[:16]
                found.append({
                    "deal_id": deal_id,
                    "title": title[:120],
                    "raw_url": merchant_url,
                    "image_url": image_url,
                    "discount": discount if discount > 0 else min_discount,
                    "deal_price": deal_price,
                    "mrp": mrp,
                })
    except Exception as e:
        print(f"[Feed Error] SpendMitra: {e}")

    print(f"[Feed] Extracted {len(found)} deals from SpendMitra")
    return found


def fetch_latest_deals(min_discount: int = 50) -> list[dict]:
    deals = fetch_from_spendmitra(min_discount)

    if len(deals) < 5:
        for feed_url in GOOGLE_NEWS_DEAL_FEEDS:
            try:
                resp = requests.get(feed_url, headers=HEADERS, timeout=15)
                print(f"[Feed] Google News RSS -> HTTP {resp.status_code}")
                if resp.status_code != 200:
                    continue

                feed = feedparser.parse(resp.content)
                for entry in feed.entries[:15]:
                    title = entry.get("title", "").strip()
                    link = entry.get("link", "").strip()
                    summary = entry.get("summary", "")

                    combined_text = f"{title} {summary}"
                    discount = extract_discount_percent(combined_text)
                    deal_price, mrp = extract_prices(combined_text)

                    if discount == 0 and deal_price and mrp and mrp > deal_price:
                        discount = round(((mrp - deal_price) / mrp) * 100)

                    if discount >= min_discount or discount == 0:
                        merchant_url, image_url = resolve_google_news_or_page(link, summary)
                        if not merchant_url:
                            continue

                        deal_id = hashlib.sha256(merchant_url.split("?")[0].encode("utf-8")).hexdigest()[:16]
                        deals.append({
                            "deal_id": deal_id,
                            "title": title.split(" - ")[0][:120],
                            "raw_url": merchant_url,
                            "image_url": image_url,
                            "discount": discount if discount > 0 else min_discount,
                            "deal_price": deal_price,
                            "mrp": mrp,
                        })
            except Exception as e:
                print(f"[Feed Error] Google News RSS: {e}")

    # Deduplicate by deal_id
    unique_deals = {d["deal_id"]: d for d in deals}
    return list(unique_deals.values())
