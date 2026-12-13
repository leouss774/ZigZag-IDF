# Contributing

## Git workflow

1. Create a branch from the main branch.
2. Keep changes focused and add tests for new behavior.
3. Run `make test` and `make lint` before opening a pull request.
4. Describe the change, validation performed, and any required migrations in the pull request.

## Conventions

- Use English for code, comments, API descriptions and messages, questionnaire content, and user-facing frontend copy.
- Keep user-facing copy in English; add translations through `frontend/src/i18n/` only if localization is introduced.
- Python: use type annotations, Black formatting, and Ruff linting.
- Coordinate changes to shared contracts in `shared/` with all affected contributors.
- Store versioned prompts in `agents/prompts/`.
- Never commit secrets, personal data, or real user data used for testing.
- Document significant design changes in `docs/adr/`.
