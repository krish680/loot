import os
import urllib.parse
import requests


def convert_to_affiliate_link(raw_url: str) -> str:
    """
    Converts a raw e-commerce URL (Amazon, Flipkart, Myntra, Ajio, etc.)
    into an affiliate link using EarnKaro API or Amazon Associates tag.
    """
    clean_url = raw_url.strip()
    earnkaro_token = os.getenv("EARNKARO_API_TOKEN", "").strip()
    amazon_tag = os.getenv("AMAZON_AFFILIATE_TAG", "").strip()

    # 1. If Amazon URL and Amazon tag is provided, append/replace tag directly
    if ("amazon.in" in clean_url or "amzn.to" in clean_url) and amazon_tag:
        parsed = urllib.parse.urlparse(clean_url)
        if "amazon.in" in parsed.netloc:
            query_params = urllib.parse.parse_qs(parsed.query)
            query_params["tag"] = [amazon_tag]
            new_query = urllib.parse.urlencode(query_params, doseq=True)
            return urllib.parse.urlunparse(parsed._replace(query=new_query))

    # 2. If EarnKaro API token is configured, convert via EarnKaro Profit Link API
    if earnkaro_token:
        try:
            api_url = "https://ekaro-api.affiliaters.in/api/converter/public"
            headers = {
                "Authorization": f"Bearer {earnkaro_token}",
                "Content-Type": "application/json"
            }
            payload = {
                "deal": clean_url,
                "convert_option": "convert_only"
            }
            resp = requests.post(api_url, json=payload, headers=headers, timeout=12)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("success") == 1 and data.get("data"):
                    return data["data"]
        except Exception as e:
            print(f"[Affiliate Warning] EarnKaro API conversion failed: {e}")

    # Fallback: return clean URL if no affiliate credential is set yet
    return clean_url
