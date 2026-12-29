## What changed

<!-- One package, one crate: behaviour should match Rust zxcvbn 3.1.2. -->

## Upstream parity

- Rust/Dropbox vectors or corpus passwords run (fake passwords only):
- Score / guesses / sequence / feedback agreement before and after:
- Deliberate divergence, if any (document it in README honest limits):

## Verification

- [ ] `blood pkg lock && blood pkg fetch`
- [ ] `blood check`
- [ ] `blood lint` (0 findings)
- [ ] `blood test`
- [ ] `blood run zxcvbn.examples.score_passwords.main`
- [ ] Test added for every behaviour change
- [ ] CHANGELOG entry under Unreleased
- [ ] No real passwords, tokens, or personal details anywhere
