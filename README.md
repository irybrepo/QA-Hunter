# QA Hunter tool

<img align="left" width="160" height="160" alt="QA-Hunter Logo" src="https://github.com/user-attachments/assets/118afbd2-5576-4276-afaf-71101c80a341" />

**Automated QA job aggregator**  
Telegram alert service for remote QA positions across 18 platforms, powered by GitHub Actions.

**Telegram:** [@qahunterapi](https://t.me/qahunterapi) <br>
**Documentation:** [Wiki ›](https://github.com/irybrepo/QA-Hunter/wiki/) <br>
**Status:** Active development. Check [Issues ›](../../issues) , [Roadmap ›](https://github.com/users/irybrepo/projects/1) for known bugs.<br>


<br clear="left"/>

## Architecture

| Stage | Module | Action |
| :--- | :--- | :--- |
| **Collect** | sources/ | Parse 18 platforms including Djinni and DOU |
| **Filter** | filters/ | Remove duplicates and keep Manual or Mobile QA roles (≤14 days) |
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

1. Add your `TG_BOT_TOKEN` and `TG_CHAT_ID` in **Settings > Secrets and variables > Actions**.
2. Enable **Read and write permissions** in **Settings > Actions > General**.

## Changelog

### v1.3.0 (Dec 2026)
* **Autotest Module:** Added offline pytest regression tests for job filters with RemoteOK parser checks. See [Autotest Module ›](https://github.com/irybrepo/QA-Hunter/wiki/Autotest-Module).
* **CI Checks:** Run tests in GitHub Actions on every pull request to "main" and after merge.
* **Task Report:** See [Issue #39 ›](https://github.com/irybrepo/QA-Hunter/issues/39) for scope with test results.

### v1.2.0
* **Health Alerts:** Send instant Telegram notifications when any parser encounters runtime errors.

### v1.1.0
* **Concurrent Scraping:** Execute all 18 source parsers in parallel to cut run time.
* **Deduplication:** Track sent job IDs in local JSON storage to prevent repeat alerts.

### v1.0.0
* **Initial Release:** Build core scraping pipeline with role filters and Telegram alert delivery.

## Support

Check [Issues ›](../../issues) for existing bug reports.<br/>
Create a new issue with a detailed description of any problem.

## License

Distributed under MIT License. See [LICENSE ›](LICENSE) for details.
