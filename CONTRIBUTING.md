# Contributing to Git Roast

Thanks for helping. This file sets the rules for branches and changes.

## Branching rules

- `main` is protected. Nobody pushes to it directly. Every change arrives through a pull request.
- Create one branch per change, from the latest `main`:
  - `feature/<short-name>` for new behaviour
  - `fix/<short-name>` for bug fixes
  - `docs/<short-name>` for documentation only
  - `theme/<short-name>` for visual changes
- Keep a branch focused on one change. Delete it after it merges.
- Rebase or merge `main` into your branch before asking for review. Do not force-push a branch someone else is reviewing.
- A pull request needs at least one approving review before it merges.

## Commit messages

- Use an imperative subject line under 72 characters, for example `Add provider detection to the key field`.
- Explain the why in the body when it is not obvious.

## Before opening a pull request

Run the tests and the client check:

```powershell
cd server
.venv\Scripts\python.exe -m unittest test_checks test_webscan test_pagecheck
cd ..\client
npx astro check
```

## Documentation

Reference docs for contributors live in [docs/contributors/](docs/contributors/). Keep them in step with the code they describe.

## License

By contributing you agree that your contribution is released under the [MIT License](LICENSE).
