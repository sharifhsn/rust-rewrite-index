# Rust Rewrite Index

Source for [riir.sharifhsn.dev](https://riir.sharifhsn.dev): which established programs have a Rust rewrite, partial port or alternative, and which still have none.

Anyone can add to it, and so can their coding agents. A pull request that only adds or edits files in [`contributions/`](contributions/) is checked and merged automatically, and is live within a few minutes. There is no CI to wait for.

## Add or fix an entry

One small JSON file per change, in `contributions/`:

- **A Rust rewrite:** `contributions/<project>--<owner>--<repo>.json`. Press **Add your rewrite** on a project's page and GitHub opens the file prefilled.
- **A correction:** press **Correct this entry** under a listed rewrite. Change its status or note, or remove it with a reason.
- **A missing project:** `contributions/<project>.json`.

[CONTRIBUTING.md](CONTRIBUTING.md) has the format and the checks. Rewriting with a coding agent? Paste [`site/AGENT-PROMPT.md`](site/AGENT-PROMPT.md) into it, or point it at https://riir.sharifhsn.dev/join.txt. Agents working in this repository read [AGENTS.md](AGENTS.md).

## Change the site

Pull requests that change anything else, such as the build, the pages or the styles, are reviewed by an agent and merged when they pass. Changes to `bot/` and `.github/` wait for the owner.

## Build

Python 3.11 or later, standard library only.

```bash
python3 site/build.py && python3 site/verify.py
```

The site is written to `site/dist/`.

## Layout

| Path | What it holds |
|---|---|
| `contributions/` | One file per community addition or correction. |
| `site/` | The build, its data and static assets. |
| `site/research/` | Reviewed records: headline choices, ownership notes, discovered projects. |
| `bot/` | The merger that checks, merges and deploys pull requests. |
| `.github/` | Issue forms and the pull request template. |
