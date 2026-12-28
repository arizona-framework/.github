# arizona-framework/.github

What the repositories of this organization share.

- `renovate-config.json`: the rules for [Renovate](https://docs.renovatebot.com/), which updates dependencies by pull
  request. A repository extends it in its own `.github/renovate.json`:

  ```json
  {
    "$schema": "https://docs.renovatebot.com/renovate-schema.json",
    "extends": ["github>arizona-framework/.github:renovate-config"]
  }
  ```

- `.github/workflows/rebar-lock.yml`: updates `rebar.lock` on Renovate's pull requests. A repository calls it by commit
  hash. The commit is arizona-bot's, so CI starts by itself. The repository needs access to the arizona-bot app, to the
  secret `ARIZONA_BOT_PRIVATE_KEY` and to the variable `ARIZONA_BOT_APP_ID`, and passes the key by name:

  ```yaml
  jobs:
    rebar-lock:
      name: Update rebar.lock
      uses: arizona-framework/.github/.github/workflows/rebar-lock.yml@<commit> # main
      secrets:
        bot-private-key: ${{ secrets.ARIZONA_BOT_PRIVATE_KEY }}
  ```

- `.github/actions/check-package`: builds the Hex package in CI, without a login and without publishing. It fails if the
  README, the license or a source file is missing, or if the package holds something else. A repository uses it after
  its docs step. That one fails on a warning by itself: `{warnings_as_errors, true}` in the `ex_doc` settings of
  `rebar.config`, or `mix docs --warnings-as-errors`.

- `.github/actions/check-doc-links`: fails if a link between built HTML pages leads nowhere. For Gleam, whose
  `gleam docs build` doesn't check it.
- `.github/actions/check-coverage`: runs the tests and the coverage gate of a repository that uses rebar3, by default with
  `rebar3 precommit`. If the coverage is too low, it marks each line that no test reached on its file and lists them on
  the page of the run. If anything fails, it keeps the test logs and the coverage report for 14 days. The minimum stays
  in `rebar.config`:

  ```yaml
  - uses: arizona-framework/.github/.github/actions/check-coverage@<commit> # main
    with:
      command: make eunit ct cover
  ```

- `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.github/FUNDING.yml`, `.github/pull_request_template.md` and
  `.github/ISSUE_TEMPLATE`: GitHub shows them for every repository that has none of its own. A repository with one issue
  template of its own gets none of these.
- `CONTRIBUTING.md`: what holds for every repository. Each one has a short `CONTRIBUTING.md` with its setup and commands,
  which links here.

A change to the Renovate rules reaches every repository with Renovate's next run. A change to the workflow reaches a
repository when it takes the new commit hash.

To contribute, open a pull request here. To report a vulnerability, see [SECURITY.md](SECURITY.md).
