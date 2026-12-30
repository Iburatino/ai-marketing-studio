# Contributing

Use `main` for reviewed releases and `develop` for integration. Create a short-lived `feature/<name>` or `fix/<name>` branch from `develop`. Open a pull request to `develop`; promote tested changes to `main` through a separate PR.

Before submitting a PR:

```sh
python3 studio.py doctor
python3 -m unittest discover -s tests -v
```

Update relevant skill instructions, documentation and tests. Include sources for factual marketing claims. Label unverified examples as drafts. Do not commit client media, secrets, personal information or generated work. Paid API calls, external uploads and publication require explicit user authorization. No third-party code may be added without reviewing its license. Do not add or change private brand or creative profiles without approval.

The repository owner decides licensing and publication visibility. No open-source license is granted by this starter package.
