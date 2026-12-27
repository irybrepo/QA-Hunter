# QA Hunter tool

<img align="left" width="160" height="160" alt="QA-Hunter Logo" src="https://github.com/user-attachments/assets/118afbd2-5576-4276-afaf-71101c80a341" />

**Automated QA job aggregator**<br>
Telegram alert service for remote QA positions across 18 platforms, powered by GitHub Actions.

**Telegram:** [@qahunterapi](https://t.me/qahunterapi)<br>
**Documentation:** [Wiki ›](https://github.com/irybrepo/QA-Hunter/wiki/)<br>
**Status:** Active development. See [Issues ›](../../issues) and [Roadmap ›](https://github.com/users/irybrepo/projects/1)

<br clear="left"/>

### Architecture

| Stage | Module | Action |
| :--- | :--- | :--- |
| **Collect** | `sources/` | Parse 18 platforms including Djinni and DOU |
| **Filter** | `filters/` | Keep fresh (≤14 days) QA roles, Manual and Mobile first |
| **Deliver** | `notifiers/`, `storage/` | Send new offers to Telegram and remember sent ones |
| **Automate** | `.github/workflows/hunt.yml` | Run every 2 hours |

### Quick Start

```bash
git clone https://github.com/irybrepo/QA-Hunter.git
cd QA-Hunter
pip install -r requirements.txt
playwright install chromium

export TG_BOT_TOKEN="your_bot_token"
export TG_CHAT_ID="your_chat_id"
python main.py
```

Use `python main.py --dry-run` to test without sending messages.

### Automation

1. Add `TG_BOT_TOKEN`, `TG_CHAT_ID` and optional `ADMIN_CHAT_ID` (health alerts) to the repository Actions secrets.
2. Allow **Read and write permissions** for workflows.
3. Trigger `hunt.yml` every 2 hours via [cron-job.org](https://cron-job.org). GitHub's own schedule is a 12-hour fallback.

### Changelog

* **v1.3.1**: wider regression tests, DOU date fix, external scheduler.
* **v1.3.0**: autotests and CI checks.
* **v1.2.0**: health alerts.
* **v1.1.0**: deduplication of sent jobs.
* **v1.0.0**: initial release.

### Support

Check [Issues ›](../../issues) for existing bug reports.<br>
Create a new issue with a detailed description of any problem.

### License

Distributed under MIT License. See [LICENSE ›](LICENSE) for details.
