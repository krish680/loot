import hashlib
import re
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

DEAL_FEEDS = [
    "https://www.desidime.com/posts.atom",
    "https://www.desidime.com/topics.atom",
]

REDDIT_FEEDS = [
    "https://www.reddit.com/r/dealsforindia/new.json?limit=25",
    "https://www.reddit.com/r/IndianGaming/search.json?q=deal+OR+discount&restrict_sr=1&sort=new&limit=15",
]

MERCHANTS = ["amazon.in", "amzn.to", "flipkart.com", "fkrt.it", "myntra.com", "ajio.com", "tatacliq.com", "meesho.com"]


def extract_discount_percent(text: str) -> int:
    matches = re.findall(r'(\d{1,2})\s*%\s*(?:off|discount)?', text, re.IGNORECASE)
    if matches:
        return max(int(m) for m in matches)
    return 0


def extract_prices(text: str):
    prices = re.findall(r'(?:₹|Rs\.?\s*|INR\s*)([\d,]+)', text, re.IGNORECASE)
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
    Follows deal aggregator pages and /go redirects to extract the direct
    Amazon/Flipkart/Myntra merchant URL and product image.
    """
    product_url = post_url
    image_url = ""
    try:
        resp = requests.get(post_url, headers=HEADERS, timeout=12, allow_redirects=True)
        if any(m in resp.url.lower() for m in MERCHANTS):
            return resp.url, image_url

        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            og_img = soup.find("meta", property="og:image")
            if og_img and og_img.get("content"):
                image_url = og_img["content"]

            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if any(m in href.lower() for m in MERCHANTS):
                    product_url = href.split("?")[0] if "flipkart.com" in href else href
                    return product_url, image_url

                # Follow DesiDime /go outbound redirect links
                if "/go" in href and href.startswith("/"):
                    try:
                        redir = requests.head(
                            f"https://www.desidime.com{href}",
                            headers=HEADERS,
                            timeout=8,
                            allow_redirects=True,
                        )
                        if any(m in redir.url.lower() for m in MERCHANTS):
                            return redir.url, image_url
                    except Exception:
                        pass
    except Exception as e:
        print(f"[Scraper Info] Could not resolve deep link for {post_url}: {e}")

    return product_url, image_url


def fetch_from_atom_feeds(min_discount: int) -> list[dict]:
    found = []
    for feed_url in DEAL_FEEDS:
        try:
            resp = requests.get(feed_url, headers=HEADERS, timeout=12)
            feed = feedparser.parse(resp.content)
            for entry in feed.entries[:20]:
                title = entry.get("title", "").strip()
                link = entry.get("link", "").strip()
                summary = entry.get("summary", "") or entry.get("content", [{}])[0].get("value", "")

                combined_text = f"{title} {summary}"
                discount = extract_discount_percent(combined_text)
                deal_price, mrp = extract_prices(combined_text)

                if discount == 0 and deal_price and mrp and mrp > deal_price:
                    discount = round(((mrp - deal_price) / mrp) * 100)

                is_hot = any(k in title.lower() for k in ["loot", "price drop", "steal", "deal", "off"])
                if discount >= min_discount or (is_hot and deal_price is not None):
                    deal_id = hashlib.sha256(title.lower().encode("utf-8")).hexdigest()[:16]
                    merchant_url, image_url = resolve_final_product_url(link)
                    found.append({
                        "deal_id": deal_id,
                        "title": title,
                        "raw_url": merchant_url,
                        "image_url": image_url,
                        "discount": max(discount, min_discount),
                        "deal_price": deal_price,
                        "mrp": mrp,
                    })
        except Exception as e:
            print(f"[Feed Error] Failed parsing {feed_url}: {e}")
    return found


def fetch_from_reddit(min_discount: int) -> list[dict]:
    found = []
    reddit_headers = {"User-Agent": "python:kkmegaloot-deal-bot:v1.0 (by /u/krish680)"}
    for api_url in REDDIT_FEEDS:
        try:
            resp = requests.get(api_url, headers=reddit_headers, timeout=12)
            if resp.status_code != 200:
                continue
            posts = resp.json().get("data", {}).get("children", [])
            for item in posts:
                post = item.get("data", {})
                title = post.get("title", "").strip()
                url = post.get("url", "").strip()
                selftext = post.get("selftext", "")

                if not any(m in url.lower() for m in MERCHANTS):
                    continue

                combined_text = f"{title} {selftext}"
                discount = extract_discount_percent(combined_text)
                deal_price, mrp = extract_prices(combined_text)

                if discount == 0 and deal_price and mrp and mrp > deal_price:
                    discount = round(((mrp - deal_price) / mrp) * 100)

                if discount >= min_discount or deal_price is not None:
                    deal_id = hashlib.sha256(url.split("?")[0].encode("utf-8")).hexdigest()[:16]
                    thumb = post.get("thumbnail", "")
                    image_url = thumb if thumb.startswith("http") else ""
                    found.append({
                        "deal_id": deal_id,
                        "title": title,
                        "raw_url": url,
                        "image_url": image_url,
                        "discount": max(discount, min_discount),
                        "deal_price": deal_price,
                        "mrp": mrp,
                    })
        except Exception as e:
            print(f"[Reddit Feed Info] Skipped {api_url}: {e}")
    return found


def fetch_latest_deals(min_discount: int = 50) -> list[dict]:
    deals = fetch_from_atom_feeds(min_discount)
    if len(deals) < 5:
        deals.extend(fetch_from_reddit(min_discount))
    return deals
