# QA-Hunter

<img align="left" width="136" height="132" alt="QA-Hunter Logo" src="https://github.com/user-attachments/assets/cd6d450c-8016-4d17-b936-1994e4a41d81" />

**Automated QA job aggregator**  
Telegram alert service for remote QA positions across 18 platforms, powered by GitHub Actions.

**Telegram:** [@qahunterapi](https://t.me/qahunterapi)  
**Status:** Active development - see [Issues](../../issues) for known bugs.

<br clear="left"/>

## Pipeline

| Stage | Module | Action |
| :--- | :--- | :--- |
| **Collect** | sources/ | Parse 18 platforms (Djinni, DOU, Lobby X, etc.) |
| **Filter** | filters/ | Remove duplicates and keep Manual, Mobile, Web QA roles (≤14 days) |
| **Deliver** | notifiers/, storage/ | Send new offers via Telegram API and log sent IDs |
| **Automate** | .github/workflows/hunt.yml | Run automatically every 2 hours |

## Quick Start

```bash
git clone https://github.com/irybrepo/qa-hunter
cd QA-Hunter
pip install -r requirements.txt

export TG_BOT_TOKEN="your_bot_token"
export TG_CHAT_ID="@qahunterapi"
python main.py
```

## GitHub Actions

1. Add `TG_BOT_TOKEN` and `TG_CHAT_ID` in **Settings > Secrets and variables > Actions**.
2. Enable **Read and write permissions** in **Settings > Actions > General**.
