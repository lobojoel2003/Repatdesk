# Contributing to Repatdesk

Thank you for helping. Repatdesk exists to serve tribal offices, so the most valuable contributions
often come from people who do NAGPRA work: tell us what is hard, what is missing and what is wrong.

## Ground rules

- **Never share culturally sensitive information** in issues, pull requests, code, tests, fixtures or
  screenshots. Use invented examples like those in `manage.py seed_demo`.
- Respect tribal sovereignty and data protocols. Features must never send office data off the
  server without the office explicitly choosing it, and must respect access protocols
  (`.visible_to(user)`) everywhere.
- Be kind and assume good faith.

## Making a change

1. Open an issue first for anything larger than a small fix, so we can agree on the approach.
2. Set up a development environment: [docs/development.md](docs/development.md).
3. Add or update tests. `make check` must pass.
4. Update `CHANGELOG.md` under **Unreleased**, and the docs if behaviour or settings change.
5. Open a pull request using the template.

## Deadline rules and legal text

Changes to default deadline rules, citations or letter templates need a source (the regulation,
the National NAGPRA Program, or a tribal practitioner's guidance) in the pull request description.

## License

By contributing you agree that your contributions are licensed under the
[GNU AGPL v3.0](LICENSE).
