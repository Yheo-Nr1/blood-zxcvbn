# Contributing to zxcvbn for Blood

Thanks for helping grow the Blood ecosystem. This package is
part of the Rust to Blood series: faithful Blood ports of
well-known Rust crates, one at a time.

## Star first

Please **star this repository before opening a pull
request**. The star gate blocks merging PRs from accounts
that have not starred — your PR will sit unmergeable until
you do. Starring is also how this series measures which
ports the community actually wants.

## Ground rules

- **Match the Rust crate.** Behaviour, edge cases and quirks
  follow zxcvbn 3.1.2 (and Dropbox zxcvbn behind it). If you
  change scores or guess counts, say in the PR which Rust
  vectors or corpus passwords you ran and how agreement
  moved. A deliberate divergence needs a documented reason
  in the README's honest-limits section.
- **English only** in code, comments, docs, tests and
  examples. Sample passwords in other scripts are welcome
  as test data.
- **Fake passwords only.** Every example, test and doc
  password must be clearly invented. Never commit a real
  credential, token or personal detail.
- **Generated tables stay generated.** `src/tables.blood`
  comes from `tools/generate_tables.py`; change the
  generator, regenerate, and commit both.
- **Keep the pin.** Blood `0.0.26`, `caps: []`. A toolchain
  bump is its own PR with the full suite green. Do not add
  capabilities to read the clock or anything else; the
  reference year is a parameter on purpose.
- **Attribution stays.** Rust zxcvbn (Joshua Holmer) and
  Dropbox zxcvbn (Dan Wheeler and Dropbox, Inc.) are
  credited in NOTICE and the README; keep it that way.

## Before you push

```sh
blood check
blood lint     # must be 0 findings
blood test     # all tests pass
blood run zxcvbn.examples.score_passwords.main
```

Add a test for every behaviour change, and a CHANGELOG entry
under an Unreleased heading.

## Scope

One package, one crate. New dictionaries, a different
scoring model, or a password generator are interesting
ideas but change what this package is; open an issue first
so we can decide together instead of surprising reviewers.
