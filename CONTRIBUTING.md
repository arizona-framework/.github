# Contributing to arizona-framework

This guide holds for every repository of arizona-framework. How to set a project up, which commands to run and what is
special about it is in the `CONTRIBUTING.md` of its own repository.

1. [License](#license)
1. [Reporting a bug](#reporting-a-bug)
1. [Requesting or implementing a feature](#requesting-or-implementing-a-feature)
1. [Submitting your changes](#submitting-your-changes)
   1. [Code Style](#code-style)
   1. [Committing your changes](#committing-your-changes)
   1. [Pull requests and branching](#pull-requests-and-branching)
   1. [Breaking changes](#breaking-changes)

## License

The `LICENSE.md` of each repository holds for all of its code.

## Reporting a bug

No software is perfect, and ours has bugs.

Report a bug in the issues of the repository it is in, with the "Bug report" template. Please report a security problem
in private instead, as the repository's security policy says.

Some contributors and maintainers may be unpaid developers working on these projects in their own time, with limited
resources. We ask for respect and understanding, and will provide the same back.

If your contribution is a bug fix, we ask you to include tests that not only show the issue is solved, but also help
prevent future regressions related to it.

## Requesting or implementing a feature

Before requesting or implementing a new feature, do the following:

- search the existing issues of the repository, open or closed, for whether the feature might already be in the works, or
  has already been rejected,
- make sure you're using the latest release, or even the latest code.

If this is done, open an issue with the "Feature request" template.

We may discuss details with you regarding the implementation, and its inclusion within the project.

We try to have as many features tested as possible. Everything that a user can do, and is repeatable in any way, should
be tested.

## Submitting your changes

### Code Style

- format the code before you commit: `rebar3 fmt` for Erlang, `mix format` for Elixir, `gleam format` for Gleam
- elsewhere, such as in Kotlin, Swift and Rust, indent with 4 spaces, not tabs, and leave no trailing whitespace
- write small functions whenever possible, and use descriptive names for functions and variables
- comment tricky or non-obvious decisions made to explain their rationale

In Erlang code:

- `erlfmt` enforces 4-space indentation and a 100-character soft line limit
- prefer modern OTP idioms: sigils for binary literals (`~"..."`), triple-quoted multi-line strings (`"""..."""`),
  `maybe` expressions for nested case chains, body recursion (cons on the way out) over `lists:reverse(Acc)`, binary keys
  for wire-derived data (no `binary_to_atom` on parsed names)

### Committing your changes

Pull requests are squash-merged into `main`.

Commit messages use a plain imperative subject line, with no `feat:`/`fix:`/`chore:` semantic prefixes. Subject only, no
body unless the change genuinely needs explanation (a one-line subject beats a paragraph of preamble).

While it's OK (and expected) for your commit messages to relate the *why* of a given change, be aware that the final
commit (the merge one) will be the PR title, so make it specific. This also helps automated changelog generation.

### Pull requests and branching

Work on a branch of your fork, and open the pull request against `main`.

All fixes end up requiring a +1 from one or more of the project's maintainers.

During the review process, you may be asked to correct or edit a few things before it is merged. Do send edits as
individual commits to allow for gradual and partial reviews to be done by reviewers.

### Breaking changes

A change is breaking if code, options or answers that worked before now behave differently: a function that returns
something else, an option that is gone, a request that is refused now or gets another status. A fix can be breaking too.

Say so in the pull request, and describe who is affected and what they have to change. Maintainers add the label
"breaking change". Such a change goes into the next minor version (`0.18.0`), not into a patch release (`0.17.x`), as
many applications take patch releases without reading the notes. A security fix may be an exception.
