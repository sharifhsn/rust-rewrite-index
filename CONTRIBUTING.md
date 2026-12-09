# Contributing to the Rust Rewrite Index

The index at https://riir.sharifhsn.dev tracks Rust rewrites, ports and alternatives of existing software. You can add your own Rust effort, report one the index is missing, or fix an entry. None of these needs a clone.

## Add your Rust rewrite (pull request, in the browser)

1. Find the original project on the site. The project id is in its URL: `riir.sharifhsn.dev/projects/<id>/`.
2. Press **Add your rewrite** on that page. GitHub opens a new file in `contributions/` with the project id filled in.
3. Fill in your repository and a one-sentence note, rename the file to match your repository, and press **Propose changes**. GitHub forks the repository and opens the pull request for you.
4. An automated check runs (see below). A maintainer reads the note against the repository and merges it. Your GitHub name appears on the project page and on https://riir.sharifhsn.dev/contribute/#contributors.

Working on something bigger? Open the pull request as a draft as soon as your repository exists, titled `PROJECT_ID: REPO`. It tells others the project is taken. `python3 site/claims.py PROJECT_ID` lists open pull requests for a project.

If the original project is not in the index, open a **Suggest a project** issue instead. Submissions can only attach to indexed projects.

### The file

One JSON object per file, named `contributions/<project>--<owner>--<repo>.json` in lowercase:

```json
{
  "project": "coreutils",
  "name": "my-rewrite",
  "url": "https://github.com/octocat/my-rewrite",
  "status": "underway",
  "note": "Implements ls, cat and wc with GNU-compatible flags; sort and the locale handling are missing.",
  "contributor": "octocat",
  "submitted": "2026-12-08",
  "built_with": "Claude Code"
}
```

| Field | Meaning |
|---|---|
| `project` | Catalog id of the original project. It must already exist. |
| `name` | Repository or crate name. |
| `url` | Public GitHub repository with the Rust code. |
| `status` | One of the relationships below. |
| `note` | At most 400 characters: what it covers and what is missing. |
| `contributor` | GitHub username shown as the credit. |
| `submitted` | Date, `YYYY-MM-DD`. |
| `built_with` | Optional, at most 60 characters: `Claude Code`, `Codex`, `by hand`, and so on. |

### Statuses

- `underway`: a partial rewrite that targets the original's interface and has compatibility work remaining. Most new submissions are this.
- `implementation`: a separate Rust implementation of a named interface, protocol or file format, usable in its place.
- `alternative`: a Rust project for the same job with its own interface.
- `component`: Rust code that the original project itself includes or uses.
- `ported`: the original project moved its core implementation to Rust.
- `native`: the project was built in Rust.

A small, honest `underway` entry is better than an inflated `implementation`. Maintainers change the status when the note or the repository doesn't support it.

### What the check verifies

`site/check_contribution.py` runs on every pull request that touches `contributions/`:

- the file parses, has only the fields above, and names an indexed project;
- the file name matches the project and repository;
- the GitHub repository exists, is public, is not archived, has not moved, and is not already listed for that project;
- the repository is Rust. A whole-project effort must have Rust as its main language, a `Cargo.toml` at the root, or at least 30% Rust. A `component` or `ported` entry must contain Rust;
- the site still builds and passes `site/verify.py`.

To run it locally you need the `gh` CLI, signed in:

```bash
python3 site/check_contribution.py contributions/coreutils--octocat--my-rewrite.json
```

## Report an effort or fix an entry (issue, no pull request)

- **Report a Rust effort** for a Rust project the index is missing, whether or not you wrote it.
- **Fix an entry** for a wrong status, a dead or moved link, an effort that isn't Rust, or a better headline effort. Include sources.
- **Suggest a project** for an original project that belongs in the index.

Each project page has these buttons prefilled for that project.

## Rewriting with a coding agent

[`site/AGENT-PROMPT.md`](site/AGENT-PROMPT.md) is a prompt for Claude Code, Codex or another coding agent. It asks for one tested milestone, a README that states the scope, and the submission file. It is also on https://riir.sharifhsn.dev/contribute/#agent with a copy button.

## How submissions reach the site

`site/build.py` reads every file in `contributions/`, adds it to its project as a Rust effort with a credit line, and lists it under Contributors. A submission whose repository is already listed for that project is skipped.
