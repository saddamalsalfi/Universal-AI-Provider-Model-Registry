# Contributing to UAIREG

Thank you for helping improve the registry. Read the [code of conduct](CODE_OF_CONDUCT.md) and use [private reporting](SECURITY.md) for vulnerabilities.

## Set up a checkout

Fork the repository, clone your fork and create a branch for one change. Use Python 3.11+ with uv and Node.js 20+ with npm.

~~~sh
uv sync --locked --extra server --no-install-project
npm ci --ignore-scripts
npm run check:sdk
uv run --no-sync python -m uaireg demo
~~~

## Make a change

1. Start with a reproducer using mock connections. Exercise both storage engines for persistence changes. Never use customer data, actual tokens or live requests in CI.
2. Keep authorization, pricing checks and activation decisions in `Registry`. Do not move trust decisions into a language SDK or browser. Keep destinations pinned and secrets out of arguments, URLs, exceptions and logs.
3. Update typed contracts before generated artifacts. Regenerate affected outputs with `python -m tools.contracts`, `python -m tools.models` and `python -m tools.kits` using the project environment. Build the TypeScript client first. Check generated diffs and include the matching archive index.
4. Update both panel locales and check RTL, keyboard navigation and narrow layouts. Describe any data migration and rollback requirements. Update the [change log](CHANGELOG.md) and appropriate documentation.

## Verify

~~~sh
uv run --no-sync ruff check uaireg tools tests examples/python
uv run --no-sync python -m tools.verify
uv run --no-sync python -m tools.scan
npm run check:sdk
~~~

For integration changes run the [full test profile](docs/verification.md) with the native toolchains installed. Include the commands, results and untested environments in your pull request. Screenshots should show synthetic profiles only. Do not check in local stores, credentials or release archives.

Unless stated otherwise, contributions are submitted under the project's [MIT license](LICENSE). Keep third-party notices and identify new dependencies or data sources.
