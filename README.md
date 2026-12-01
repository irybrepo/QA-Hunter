# QA-Hunter

Automated Python job aggregator and Telegram alert service for remote QA positions across 16 platforms, powered by GitHub Actions. Live feed: [@qahunterapi](https://t.me).

## Architecture & Pipeline

- **Ingestion (`sources/`):** Modular scrapers parsing 16 remote and tech job boards (including Djinni, DOU, Lobby X, RemoteOK, Remotive, We Work Remotely, Himalayas, and others).
- **Processing (`filters/`):** Cross-source deduplication and filtering for remote Manual, Mobile, and Web QA roles (14-day freshness).
- **Delivery (`storage/`, `notifiers/`):** Tracks sent offers in `storage/sent_jobs.json` and posts alerts via Telegram Bot API.
- **Automation (`.github/workflows/hunt.yml`):** Cron execution every 2 hours (`0 */2 * * *`).

```text
QA-Hunter/
├── .github/workflows/hunt.yml   # Cron workflow (every 2 hours)
├── filters/                     # Deduplication and QA filters
├── notifiers/                   # Telegram delivery
├── sources/                     # 16 job board scrapers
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
