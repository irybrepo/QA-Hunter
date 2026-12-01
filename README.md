# QA-Hunter

[![Hunt Workflow](https://github.com)](https://github.com)

Automated Python job aggregator and Telegram alert service for remote QA positions across 10 job boards, running via GitHub Actions.

**Live feed:** [@qahunterapi](https://t.me)

## Architecture & Pipeline

- **Data Ingestion (`sources/`):** Scrapers for 10 platforms (Djinni, DOU, Lobby X, Remotive, RemoteOK, Jobicy, Arbeitnow, Himalayas, We Work Remotely, Working Nomads).
- **Filtering & Deduplication (`filters/`):** Cross-source deduplication and filtering for remote Manual, Mobile, and Web QA roles (14-day freshness).
- **State & Delivery (`storage/`, `notifiers/`):** Tracks sent URLs in `storage/sent_jobs.json` and pushes alerts via Telegram Bot API.
- **Scheduling (`.github/workflows/hunt.yml`):** Serverless cron execution every 30 minutes (`*/30 * * * *`).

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

1. Add `TG_BOT_TOKEN` and `TG_CHAT_ID` under **Settings → Secrets and variables → Actions**.
2. Grant **Read and write** permissions under **Settings → Actions → General** for state commits.
