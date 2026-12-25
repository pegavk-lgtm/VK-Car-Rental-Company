# Working with the VK rental project

## Get the application

The application is on the branch for [pull request 1](https://github.com/pegavk-lgtm/VK-Car-Rental-Company/pull/1). While the pull request is open, clone the feature branch directly.

```sh
git clone --branch feature/vk-rental-assistant https://github.com/pegavk-lgtm/VK-Car-Rental-Company.git
cd VK-Car-Rental-Company
git status --short --branch
```

Follow the [local setup guide](../README.md#start-locally). Each computer needs its own private configuration.

## Keep changes in sync

A normal clone uses manual Git commands. For an existing checkout on the feature branch, inspect local edits first. When the working tree is clean, run `git pull --ff-only`. To share edits, stage the intended files by name, inspect `git diff --cached`, commit and run `git push`. Both the local branch and its upstream should show the same commit after a fetch.

The optional Windows sync task is local to the machine where it was registered. Cloning the repository does not install background software. On a machine with that task enabled, pause it before a manual merge or branch change. Resume it once the working tree and branch are ready.

## Protect private files

- Keep real source documents under `private/`, hosted evaluation data under `evaluation/hosted/` and local credentials in `.env` or `.streamlit/secrets.toml`.
- Use only synthetic data and reviewed examples in public directories. Never add secrets to code, images, test fixtures or commit messages.
- Verify exclusions with `git check-ignore .env .streamlit/secrets.toml private/manifest.json`.
- If both sides changed, inspect `git status` and `git log --oneline --left-right HEAD...@{upstream}` before resolving the differences. Preserve both versions. Avoid force pushes.
