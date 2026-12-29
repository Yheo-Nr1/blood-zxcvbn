# Changelog

All notable changes to this package are documented here.
The format follows Keep a Changelog, and versions follow
semantic versioning.

## [0.1.0] - 2026-12-29

### Added

- Initial Blood port of Rust `zxcvbn` 3.1.2 (itself a port
  of Dropbox's zxcvbn): `zxcvbn(password, user_inputs)`
  returning guesses, guesses log10, score 0–4, crack times
  for four attacker scenarios, feedback warning and
  suggestions, and the optimal match sequence.
- All upstream matchers: dictionary (30,000 common
  passwords, 30,000 English Wikipedia words, female/male
  names, surnames, US TV and film terms, plus caller user
  inputs), reversed words, l33t substitutions, spatial
  keyboard patterns (qwerty, dvorak, keypad, mac keypad),
  repeats, sequences, recent years, dates and brute force.
- Generated data tables (`src/tables.blood`, about 800 KB:
  93,855 dictionary words and 4 keyboard graphs) with a
  reproducible generator in `tools/generate_tables.py`.
- `zxcvbn_with_reference_year` for callers who need the
  date/recent-year reference year pinned differently; the
  default `REFERENCE_YEAR` is 2026 because the package
  declares `caps: []` and cannot read the clock.
- Runnable example scoring fake passwords, and a test suite
  built from Rust/Dropbox vectors.
