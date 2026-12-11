import os
import re
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
import requests


def append_amazon_tag(url: str, amazon_tag: str) -> str:
    """Strips any third-party affiliate tag and injects your Amazon Associates tag."""
    if not amazon_tag:
        return url
    parsed = urlparse(url)
    if "amazon.in" not in parsed.netloc.lower():
        return url
    query = parse_qs(parsed.query)
    query["tag"] = [amazon_tag]
    # Remove any old referral parameters
    for bad_key in ["ascsubtag", "ref", "ref_", "linkCode", "creative", "creativeASIN"]:
        query.pop(bad_key, None)
    clean_query = urlencode(query, doseq=True)
    return urlunparse(parsed._replace(query=clean_query))


def convert_to_affiliate_link(raw_url: str) -> str:
    """
    Converts a merchant product URL into an EarnKaro affiliate link.
    Falls back cleanly to Amazon Associates tag or the clean merchant URL
    if EarnKaro returns an error message or unsupported seller notice.
    """
    earnkaro_token = os.getenv("EARNKARO_API_TOKEN", "").strip()
    amazon_tag = os.getenv("AMAZON_ASSOCIATE_TAG", "").strip()

    # Clean existing third-party tags first
    clean_url = append_amazon_tag(raw_url, amazon_tag) if "amazon.in" in raw_url.lower() else raw_url

    if not earnkaro_token:
        return clean_url

    try:
        resp = requests.post(
            "https://ekaro-api.affiliaters.in/api/converter/public",
            headers={
                "Authorization": f"Bearer {earnkaro_token}",
                "Content-Type": "application/json",
            },
            json={"deal": clean_url, "convert_option": "convert_only"},
            timeout=12,
        )
        data = resp.json()

        # EarnKaro returns converted URL in 'data' when successful
        converted = str(data.get("data", "")).strip()

        # Strictly verify it is a valid http/https URL and not an error sentence
        if converted.startswith(("http://", "https://")) and " " not in converted:
            return converted

        # Check if an error message contains a fallback URL inside it
        url_match = re.search(r'(https?://[^\s"\'<>]+)', converted)
        if url_match:
            return url_match.group(1)

        print(f"[Affiliate Info] EarnKaro skipped URL ({converted[:60]}), using fallback.")
    except Exception as e:
        print(f"[Affiliate Info] EarnKaro request failed ({e}), using fallback.")

    return clean_url
