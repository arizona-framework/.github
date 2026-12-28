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

A change to the Renovate rules reaches every repository with Renovate's next run. A change to the workflow reaches a
repository when it takes the new commit hash.

To contribute, open a pull request here. To report a vulnerability, please use the "Security" tab of the repository it is
in, or write to <contact@arizona-framework.org>.
