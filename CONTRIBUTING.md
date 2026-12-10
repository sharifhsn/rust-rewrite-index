# Contributing to the Rust Rewrite Index

The index at https://riir.sharifhsn.dev tracks Rust rewrites, ports and alternatives of existing software. Every addition or correction is one JSON file in `contributions/`. None of this needs a clone: the buttons on each project page open the file prefilled in GitHub's editor, and GitHub makes the fork and the pull request.

## How a pull request gets merged

A bot on the owner's machine looks at open pull requests every two minutes.

- **Only files in `contributions/` changed (up to 10, added or edited):** it runs the checks below. If they pass, it squash-merges and the site redeploys within a few minutes. If they fail, it comments with the errors. Push a fix and it checks again.
- **Anything else changed:** an agent reviews the diff and the site is built from your branch. If both pass, it merges. Otherwise it comments.
- **`bot/` or `.github/` changed:** it waits for the owner.

You can have up to 5 open pull requests at a time; drafts don't count. Draft pull requests are skipped, so a draft is a good way to claim a project while you work. `python3 site/claims.py PROJECT_ID` lists open pull requests for a project.

## Add a Rust rewrite

File: `contributions/<project>--<owner>--<repo>.json`, all lowercase.

```json
{
  "project": "coreutils",
  "name": "my-rewrite",
  "url": "https://github.com/octocat/my-rewrite",
  "status": "underway",
  "note": "Implements ls, cat and wc with GNU-compatible flags; sort and the locale handling are missing.",
  "contributor": "octocat",
  "submitted": "2026-12-09",
  "built_with": "Claude Code"
}
```

| Field | Meaning |
|---|---|
| `project` | Id of the original project, from its page URL: `riir.sharifhsn.dev/projects/<id>/`. |
| `name` | Repository or crate name. |
| `url` | Public Git repository with the Rust code, on any host: GitHub, GitLab, Codeberg, SourceHut or your own server. |
| `status` | One of the statuses below. |
| `note` | At most 400 characters: what it covers and what is missing. |
| `contributor` | GitHub username shown as the credit. Empty (`""`) for an anonymous report. |
| `submitted` | Date, `YYYY-MM-DD`. |
| `built_with` | Optional, at most 60 characters: `Claude Code`, `Codex`, `by hand`, and so on. |

## Correct or remove a listed rewrite

Press **Correct this entry** under the rewrite. It opens the same kind of file with the current values; one already exists if someone corrected it before, and you edit that one. Change `name`, `status` or `note`. To remove a rewrite that isn't Rust, isn't related, or no longer exists, add:

```json
  "remove": true,
  "reason": "The repository is a set of C bindings, not a rewrite."
```

Your username replaces the previous contributor's on the entry.

## Add a missing project

File: `contributions/<project>.json`, where `<project>` is a new lowercase id. Rewrites of it can go in the same pull request.

```json
{
  "project": "jq",
  "name": "jq",
  "category": "Shells & utilities",
  "summary": "Command-line JSON processor.",
  "repo": "https://github.com/jqlang/jq",
  "contributor": "octocat",
  "submitted": "2026-12-09"
}
```

`repo` is the original's public Git repository on any host. `category` is one of: Compilers & runtimes; Containers & virtualization; Databases & indexing; Filesystems & storage; Graphics & devices; Kernels & boot; Libraries & formats; Monitoring & resilience; Networks & protocols; Packages & source control; Security & identity; Servers & proxies; Shells & utilities; System services. An optional `upstream` gives the home page when it isn't the repository.

The same file with an existing id corrects that project's `name`, `category`, `summary`, `repo` or `upstream`.

## Statuses

- `underway`: a partial rewrite that targets the original's interface and has compatibility work remaining. Most new submissions are this.
- `implementation`: a separate Rust implementation of a named interface, protocol or file format, usable in its place.
- `alternative`: a Rust project for the same job with its own interface.
- `component`: Rust code that the original project itself includes or uses.
- `ported`: the original project moved its core implementation to Rust.
- `native`: the project was built in Rust.

A small, honest `underway` entry is better than an inflated `implementation`.

## What the checks verify

- The file parses, has only the fields above, and is named after its project and repository.
- Rewrites: the repository exists, is public and has not moved. A new rewrite must not be archived. A whole-project effort must have Rust as its main language, a `Cargo.toml` at the root, or at least 30% Rust; a `component` or `ported` entry must contain Rust. A removal must name a listed rewrite.
- Projects: the repository exists and isn't already in the index under another id or name.
- The site still builds and passes `site/verify.py`.

Languages come from the repository, not from your file; stars and commit dates are shown for GitHub repositories.

To run the checks yourself you need `git`, and the `gh` CLI signed in for GitHub repositories:

```bash
python3 site/check_contribution.py contributions/coreutils--octocat--my-rewrite.json
python3 site/build.py && python3 site/verify.py
```

## Rules

- Link real, public code. An entry whose repository doesn't do what its note says is corrected or removed.
- Fake entries, entries made to game the board, and mass low-effort pull requests are reverted, and their authors can be blocked.
- Contributing earns a credit on the page and nothing else.

## Rewriting with a coding agent

[`site/AGENT-PROMPT.md`](site/AGENT-PROMPT.md) is a prompt for Claude Code, Codex or another coding agent. It asks for one tested milestone, a README that states the scope, and the submission file. It is also on https://riir.sharifhsn.dev/contribute/#agent with a copy button.
