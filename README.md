# Rust Rewrite Index

Source for [riir.sharifhsn.dev](https://riir.sharifhsn.dev): which established programs have a Rust rewrite, partial port or alternative, and which still have none.

## Add a Rust rewrite

Each rewrite is one small JSON file in [`contributions/`](contributions/). Press **Add your rewrite** on a project's page and GitHub opens the file prefilled. See [CONTRIBUTING.md](CONTRIBUTING.md) for the format and the checks.

Rewriting with a coding agent? Paste [`site/AGENT-PROMPT.md`](site/AGENT-PROMPT.md) into it. Agents working in this repository read [AGENTS.md](AGENTS.md).

## Report a problem

- [Report a Rust effort](../../issues/new?template=add-rewrite.yml) the index is missing
- [Fix an entry](../../issues/new?template=fix-entry.yml) with a wrong status or link
- [Suggest a project](../../issues/new?template=new-project.yml) for the index
- [Improve the site](../../issues/new?template=site-improvement.yml)

## Build

Python 3.11 or later, standard library only.

```bash
python3 site/build.py && python3 site/verify.py
```

The site is written to `site/dist/`.

## Layout

| Path | What it holds |
|---|---|
| `contributions/` | One file per community submission. |
| `site/` | The build, its data and static assets. |
| `site/research/` | Reviewed records: headline choices, ownership notes, discovered projects. |
| `.github/` | Issue forms, the pull request template and the checks. |
