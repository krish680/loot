# 24/7 Automated Telegram Loot & Deal Affiliate Bot

Fully automated deal scraper, affiliate link converter (EarnKaro + Amazon Associates), and Telegram channel auto-poster running 24/7 for free on GitHub Actions.

## Quick Setup (5 Minutes)

### 1. Telegram Setup
1. Open Telegram and message `@BotFather` -> `/newbot` -> copy your **Bot Token**.
2. Create a **Public Channel** (e.g., `Loot Deals India | Amazon & Flipkart Price Drops`) with a searchable username like `@lootdealsindia_live`.
3. Add your new bot as an **Administrator** of the channel with permission to post messages.

### 2. Affiliate Setup
- **EarnKaro:** Sign up at [earnkaro.com](https://earnkaro.com) and grab your API token (under Profile -> API / Profit Link settings).
- **Amazon Associates (Optional):** Add your `AMAZON_AFFILIATE_TAG` (e.g. `yourname-21`) so Amazon links automatically get your tracking tag.

### 3. Deploy 24/7 on GitHub Actions (Zero Server Cost)
1. Create a new GitHub repository (e.g., `loot-deals-bot`) and push this folder.
2. Go to **Settings -> Secrets and variables -> Actions -> New repository secret** and add:
   - `TELEGRAM_BOT_TOKEN` (Required)
   - `TELEGRAM_CHANNEL_ID` (Required, e.g., `@lootdealsindia_live`)
   - `EARNKARO_API_TOKEN` (Optional/Recommended)
   - `AMAZON_AFFILIATE_TAG` (Optional)
3. Go to **Actions -> 24/7 Telegram Loot Deals Bot -> Run workflow** to test immediately! After that, it runs automatically every 20 minutes 24/7.
