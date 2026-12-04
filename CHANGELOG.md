# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

## [1.2.0] - 2026-12-04

### Fixed
- `install.sh --uninstall` accepts `--dest DIR`, so a copy installed with
  `--dest` can be removed. Previously it only looked in the default location.
- `--uninstall` exits with an error when `md2p` is not in the directory,
  instead of reporting a removal that did not happen.
- `install.sh` rejects unknown options. The post-install message shows the
  matching uninstall command for custom installs.

## [1.1.0] - 2026-11-19

### Added
- `-h`/`--help` prints usage and the available options. Previously it was
  treated as a filename and failed with "File not found".

### Fixed
- A lone carriage return in a file given by name is now flagged as `<0D>`.
  The file was read with universal newlines, which turned the CR into a line
  break, so text it hid stayed hidden. Stdin was not affected.
- Fenced code blocks keep their color on every line in `less -R`. The style
  was opened once for the whole block, and `less` resets it at each line.

### Changed
- Development and CI dependencies were updated: GitHub Actions in the workflows
  (including the PyPI publish workflow) and `pytest` 9.2.0.

## [1.0.4] - 2026-10-24

### Changed
- The PyPI classifier is now "Development Status :: 4 - Beta" instead of "5 - Production/Stable".

### Fixed
- The link regex matched the `[` inside the red hidden-character warning marker
  (e.g. `x<hidden>](url)`), corrupting the marker and emitting a stray raw
  escape byte. Markers are now protected from inline formatting.

## [1.0.3] - 2026-10-12

### Added
- CI now runs the test suite on Python 3.10-3.14 and macOS. Automated
  CodeQL and Scorecard analysis, Dependabot updates, and a hidden-Unicode
  scan are also enabled.
- Added a security policy with instructions for privately reporting
  vulnerabilities.

### Fixed
- A lone carriage return (`\r`) in the input was passed through to the
  terminal unescaped, so piped input such as `printf 'safe\rEVIL'` could
  return the cursor to column 0 and overwrite already-displayed text
  (file input was only accidentally protected by Python's universal
  newlines). `CRLF` line endings are now normalised to `LF`, and any
  remaining lone `\r` is flagged with the red-background `<0D>` marker
  like other control characters — including inside code blocks, tables
  and inline code.
- The "File not found" error echoed the filename argument to stderr
  unescaped, so `md2p $'\e]0;pwned\a'` emitted a raw OSC escape sequence
  to the terminal. Control characters in the filename are now replaced
  with the same visible hex markers used for document content.

### Security
- OSC, DCS, SOS, PM and APC terminal sequences are removed with their payload; before, the payload stayed as visible text.

## [1.0.2] - 2026-08-16

### Fixed
- README screenshots (`img/*.{gif,svg}`) used repo-relative paths, which
  render fine on GitHub but are broken links on the PyPI project page
  (PyPI has no notion of "relative to the repo"). Rewritten as absolute
  `raw.githubusercontent.com` URLs pinned to this release tag.

## [1.0.1] - 2026-08-16

### Added
- PyPI packaging (`pyproject.toml`, hatchling build) and a Trusted
  Publishing GitHub Actions workflow (`.github/workflows/publish.yml`),
  triggered by pushing a `vX.Y` tag. `md2p` is now installable with
  `pip install md2p` / `uvx md2p` in addition to the existing
  `install.sh` method.

## [1.0] - 2026-08-13

### Added
- First stable release. Documented every supported Markdown construct
  with illustrative terminal-mockup screenshots in the README (headers,
  inline formatting, lists/blockquotes/code blocks, tables, and the
  non-printable/hidden-watermark highlighting), generated directly from
  `render_markdown()`'s actual output.

## [0.2] - 2026-08-13

### Changed
- Renamed the project from `mtp` to `md2p` (`mtp.py` → `md2p.py`,
  `test_mtp.py` → `test_md2p.py`, installed binary name, CLI usage text).
  `mtp` collided with the well-known Media Transfer Protocol tooling
  (`mtp-tools`, `libmtp-runtime`) already packaged on most Linux
  distributions; `md2p` is unambiguous and free of naming collisions.

### Fixed
- `_replace_nonprintable` now also flags Unicode variation selectors
  (`U+FE00`–`FE0F`, `U+E0100`–`E01EF`) with the same red-background hex
  marker used for other non-printable characters. Python's
  `str.isprintable()` reports these as printable even though they render
  with zero visible width, so they previously passed through silently —
  this is the block most commonly used to smuggle hidden watermarks or
  payloads onto an otherwise ordinary-looking character.

## [0.1] - 2025

### Added
- Initial release: Markdown-to-terminal renderer (`mtp.py`) supporting
  ATX/setext headers, horizontal rules, blockquotes, fenced code blocks,
  ordered/unordered lists, tables, and inline formatting (bold, italic,
  bold+italic, inline code, links, images).
- `--nroff` output mode emitting nroff overstrike sequences for Midnight
  Commander's internal viewer, alongside the default ANSI/VT220 mode.
- `-v`/`--version` flag.
- stdin pipe support (`cat file.md | mtp`) in addition to a file-path
  argument.
- Non-printable byte handling: any non-printable character in the input
  is replaced with a visible red-background hex marker instead of being
  passed through to the terminal.
- Raw ANSI escape stripping and a 50 MB input size cap, so a malicious
  Markdown file can't inject terminal escape sequences or exhaust memory.
- `install.sh` user-local installer (`~/.local/bin` or `$XDG_BIN_HOME`),
  with `--dest` and `--uninstall` options.
- MIT license.
