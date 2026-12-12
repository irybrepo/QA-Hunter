# QA-Hunter

<img align="left" width="150" height="150" alt="QA-Hunter Logo" src="https://github.com/user-attachments/assets/cfb6d2e3-5cea-480b-aeec-82dc35ba3f6e" />

**Automated Python job aggregator**  
Telegram alert service for remote QA positions across 18 platforms, powered by GitHub Actions.  

**Telegram:** [@qahunterapi](https://t.me/qahunterapi)

<br clear="left"/>

## How it works

1. **Ingestion (`sources/`):** Modular scrapers parsing 18 remote and tech job boards (including Djinni, DOU, Lobby X, and others)
2. **Processing (`filters/`):** Cross-source deduplication and filtering for remote Manual, Mobile, and Web QA roles (14-day freshness)
3. **Delivery (`storage/`, `notifiers/`):** Tracks sent offers in `storage/sent_jobs.json` and posts alerts via Telegram Bot API
4. **Automation (`.github/workflows/hunt.yml`):** Cron execution every 2 hours for actual positions

## Architecture

```text
QA-Hunter/
├── .github/workflows/hunt.yml   # Cron workflow (every 2 hours)
├── filters/                     # Deduplication and QA filters
├── notifiers/                   # Telegram delivery
├── sources/                     # 18 job board scrapers
├── storage/sent_jobs.json       # History tracker
└── config.py, main.py, requirements.txt
```

## Quick Start

```bash
git clone https://github.com
cd QA-Hunter
pip install -r requirements.txt

export TG_BOT_TOKEN="your_bot_token"
export TG_CHAT_ID="@qahunterapi"

python main.py
```

## GitHub Actions Setup

Configure `TG_BOT_TOKEN` and `TG_CHAT_ID` in **Settings → Secrets and variables → Actions**, and enable Read/Write workflow permissions under **Settings → Actions → General**.
