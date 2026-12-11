import hashlib
import re
from urllib.parse import unquote
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

PUBLIC_DEAL_STREAMS = [
    "https://t.me/s/desidime",
    "https://t.me/s/idoffers",
    "https://t.me/s/IndianShoppingDeals",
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
    return max(int(m) for m in matches) if matches else 0


def extract_prices(text: str):
    prices = re.findall(r'(?:₹|Rs\.?\s*|INR\s*|@)\s*([\d,]+)', text, re.IGNORECASE)
    numeric = [int(p.replace(",", "")) for p in prices if 10 <= int(p.replace(",", "")) <= 200000]
    if len(numeric) >= 2:
        return min(numeric), max(numeric)
    elif len(numeric) == 1:
        return numeric[0], None
    return None, None


def resolve_merchant_url(raw_url: str) -> str | None:
    decoded = unquote(raw_url.strip())
    if not decoded.startswith("http") or "t.me/" in decoded.lower():
        return None
    try:
        resp = requests.head(decoded, headers=HEADERS, timeout=10, allow_redirects=True)
        final_url = resp.url
    except Exception:
        final_url = decoded

    if any(m in final_url.lower() for m in MERCHANTS):
        return final_url.split("?")[0] if "flipkart.com" in final_url.lower() else final_url
    return None


def fetch_latest_deals(min_discount: int = 50) -> list[dict]:
    deals = []
    for stream_url in PUBLIC_DEAL_STREAMS:
        try:
            resp = requests.get(stream_url, headers=HEADERS, timeout=15)
            print(f"[Feed] {stream_url} -> HTTP {resp.status_code}")
            if resp.status_code != 200:
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            messages = soup.find_all("div", class_="tgme_widget_message_wrap")
            print(f"[Feed] Parsed {len(messages)} posts from {stream_url}")

            for msg in messages[-12:]:
                text_div = msg.find("div", class_="tgme_widget_message_text")
                if not text_div:
                    continue

                raw_text = text_div.get_text("\n", strip=True)
                lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
                if not lines:
                    continue

                title = lines[0][:120]
                discount = extract_discount_percent(raw_text)
                deal_price, mrp = extract_prices(raw_text)

                if discount == 0 and deal_price and mrp and mrp > deal_price:
                    discount = round(((mrp - deal_price) / mrp) * 100)

                merchant_url = None
                for a in text_div.find_all("a", href=True):
                    merchant_url = resolve_merchant_url(a["href"])
                    if merchant_url:
                        break

                if not merchant_url:
                    continue

                image_url = ""
                photo_wrap = msg.find("a", class_="tgme_widget_message_photo_wrap")
                if photo_wrap and photo_wrap.get("style"):
                    img_match = re.search(r"url\(['\"]?(https?://[^'\")]+)['\"]?\)", photo_wrap["style"])
                    if img_match:
                        image_url = img_match.group(1)

                if discount >= min_discount or (discount == 0 and deal_price is not None):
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
            print(f"[Feed Error] {stream_url}: {e}")

    return list({d["deal_id"]: d for d in deals}.values())
