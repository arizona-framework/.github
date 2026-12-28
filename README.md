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
  hash. GitHub holds CI for the commit it pushes until a maintainer clicks "Approve workflows to run".

- `CODE_OF_CONDUCT.md`, `SECURITY.md`, `.github/FUNDING.yml`, `.github/pull_request_template.md` and
  `.github/ISSUE_TEMPLATE`: GitHub shows them for every repository that has none of its own. A repository with one issue
  template of its own gets none of these.
- `CONTRIBUTING.md`: what holds for every repository. Each one has a short `CONTRIBUTING.md` with its setup and commands,
  which links here.

A change to the Renovate rules reaches every repository with Renovate's next run. A change to the workflow reaches a
repository when it takes the new commit hash.

To contribute, open a pull request here. To report a vulnerability, see [SECURITY.md](SECURITY.md).
