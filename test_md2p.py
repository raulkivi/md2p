"""Tests for md2p - Markdown to Print."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import pytest

from md2p import (
    BG_RED,
    BOLD, DIM, FG_CYAN, FG_GREEN, FG_MAGENTA, FG_YELLOW,
    ITALIC, RESET, REVERSE, UNDERLINE,
    _replace_nonprintable,
    _strip_ansi_escapes,
    ansi_to_nroff,
    format_header,
    format_inline,
    format_table,
    is_separator_row,
    is_table_row,
    parse_table_row,
    render_markdown,
)


def rendered_hosts(text):
    """Hostnames of the http(s) URLs in rendered output, compared exactly."""
    plain = re.sub(r'\x1b\[[0-9;]*m', '', text)
    return {urlparse(u).hostname for u in re.findall(r'https?://[^\s)\]]+', plain)}


# ---------------------------------------------------------------------------
# _replace_nonprintable
# ---------------------------------------------------------------------------

class TestReplaceNonprintable:
    def test_printable_text_unchanged(self):
        assert _replace_nonprintable('Hello, World!') == 'Hello, World!'

    def test_lf_allowed(self):
        assert _replace_nonprintable('line1\nline2') == 'line1\nline2'

    def test_crlf_normalised_to_lf(self):
        # Windows line endings render the same as Unix ones.
        assert _replace_nonprintable('line1\r\nline2\r\n') == 'line1\nline2\n'

    def test_lone_cr_replaced(self):
        # A bare CR returns the cursor to column 0, letting later text
        # overwrite what was already displayed, so it must be flagged.
        assert _replace_nonprintable('safe\rEVIL') == f'safe{BG_RED}<0D>{RESET}EVIL'

    def test_cr_before_crlf_replaced(self):
        assert _replace_nonprintable('a\r\r\nb') == f'a{BG_RED}<0D>{RESET}\nb'

    def test_tab_allowed(self):
        assert _replace_nonprintable('col1\tcol2') == 'col1\tcol2'

    def test_space_allowed(self):
        assert _replace_nonprintable('a b') == 'a b'

    def test_null_byte_replaced(self):
        assert _replace_nonprintable('\x00') == f'{BG_RED}<00>{RESET}'

    def test_bell_replaced(self):
        assert _replace_nonprintable('\x07') == f'{BG_RED}<07>{RESET}'

    def test_esc_replaced(self):
        assert _replace_nonprintable('\x1b') == f'{BG_RED}<1B>{RESET}'

    def test_del_replaced(self):
        assert _replace_nonprintable('\x7f') == f'{BG_RED}<7F>{RESET}'

    def test_vertical_tab_replaced(self):
        assert _replace_nonprintable('\x0b') == f'{BG_RED}<0B>{RESET}'

    def test_form_feed_replaced(self):
        assert _replace_nonprintable('\x0c') == f'{BG_RED}<0C>{RESET}'

    def test_multibyte_nonprintable_unicode(self):
        # U+0080 encodes as 0xC2 0x80 in UTF-8
        assert _replace_nonprintable('\x80') == f'{BG_RED}<C2,80>{RESET}'

    def test_mixed_text(self):
        assert _replace_nonprintable('hello\x00world') == f'hello{BG_RED}<00>{RESET}world'

    def test_multiple_adjacent_nonprintable(self):
        assert _replace_nonprintable('\x01\x02') == f'{BG_RED}<01>{RESET}{BG_RED}<02>{RESET}'

    def test_only_allowed_whitespace_unchanged(self):
        assert _replace_nonprintable('\t\n ') == '\t\n '

    def test_variation_selector_1_replaced(self):
        # U+FE00 encodes as 0xEF 0xB8 0x80 in UTF-8; reports isprintable()
        # True in Python despite being zero-width, so needs an explicit check.
        assert _replace_nonprintable('\ufe00') == f'{BG_RED}<EF,B8,80>{RESET}'

    def test_variation_selector_16_replaced(self):
        assert _replace_nonprintable('\ufe0f') == f'{BG_RED}<EF,B8,8F>{RESET}'

    def test_variation_selector_17_replaced(self):
        # U+E0100, start of the VS17-256 supplement used for byte-smuggling
        assert _replace_nonprintable('\U000E0100') == f'{BG_RED}<F3,A0,84,80>{RESET}'

    def test_variation_selector_256_replaced(self):
        assert _replace_nonprintable('\U000E01EF') == f'{BG_RED}<F3,A0,87,AF>{RESET}'

    def test_variation_selector_hidden_payload_in_text(self):
        # A visible base character followed by hidden VS-encoded bytes, the
        # shape actual watermarking/steganography payloads take in the wild.
        hidden = 'A' + '\U000E0061\U000E0062\U000E0063'
        result = _replace_nonprintable(hidden)
        assert result.startswith('A')
        assert result.count(BG_RED) == 3


# ---------------------------------------------------------------------------
# format_inline
# ---------------------------------------------------------------------------

class TestFormatInline:
    def test_no_formatting(self):
        assert format_inline('plain text') == 'plain text'

    def test_bold_asterisk(self):
        result = format_inline('**bold**')
        assert BOLD in result
        assert 'bold' in result
        assert RESET in result

    def test_bold_underscore(self):
        result = format_inline('__bold__')
        assert BOLD in result
        assert 'bold' in result

    def test_italic_asterisk(self):
        result = format_inline('*italic*')
        assert ITALIC in result
        assert 'italic' in result

    def test_italic_underscore(self):
        result = format_inline('_italic_')
        assert ITALIC in result
        assert 'italic' in result

    def test_bold_italic_asterisk(self):
        result = format_inline('***both***')
        assert BOLD in result
        assert ITALIC in result
        assert 'both' in result

    def test_bold_italic_underscore(self):
        result = format_inline('___both___')
        assert BOLD in result
        assert ITALIC in result

    def test_inline_code(self):
        result = format_inline('`code`')
        assert REVERSE in result
        assert 'code' in result

    def test_link(self):
        result = format_inline('[example](http://example.com)')
        assert 'example' in result
        assert rendered_hosts(result) == {'example.com'}
        assert UNDERLINE in result

    def test_image(self):
        result = format_inline('![alt text](image.png)')
        assert 'Image:' in result
        assert 'alt text' in result
        assert FG_MAGENTA in result

    def test_mixed_inline(self):
        result = format_inline('Hello **world** and _italic_')
        assert 'Hello' in result
        assert 'world' in result
        assert 'italic' in result
        assert BOLD in result
        assert ITALIC in result

    def test_inline_code_takes_priority_over_bold(self):
        # The ** inside backticks must not trigger bold
        result = format_inline('`**not bold**`')
        # The literal ** characters should appear inside the reversed region
        assert '**not bold**' in result

    def test_link_after_emphasis_not_corrupted(self):
        # Regression: emphasis substitutions insert escape codes containing a
        # literal '[' (e.g. "\033[1m"). The link regex must not match that '['
        # and swallow the whole span. The visible text must be intact.
        result = format_inline('**bold** and a [link](http://x)')
        assert _strip_ansi_escapes(result) == 'bold and a link (http://x)'
        # No double-escape artefact from a mis-matched link replacement.
        assert '\033\033' not in result

    def test_link_url_with_underscores_not_italicised(self):
        # Regression: a URL containing underscores must not be mangled by the
        # underscore-italic pattern (the link is stashed before emphasis runs).
        result = format_inline('see [docs](http://x/a_b_c)')
        assert 'http://x/a_b_c' in _strip_ansi_escapes(result)


# ---------------------------------------------------------------------------
# format_header
# ---------------------------------------------------------------------------

class TestFormatHeader:
    def test_h1_contains_bold_underline_and_text(self):
        result = format_header(1, 'Title')
        assert BOLD in result
        assert UNDERLINE in result
        assert 'Title' in result

    def test_h1_is_centred(self):
        result = format_header(1, 'Title')
        # Centred H1 has leading spaces
        assert result.lstrip() != result

    def test_h2_has_underline_rule(self):
        result = format_header(2, 'Section')
        assert BOLD in result
        assert 'Section' in result
        # H2 adds a rule on the next line
        assert '\n' in result

    def test_h3_is_bold(self):
        result = format_header(3, 'Sub')
        assert BOLD in result
        assert 'Sub' in result

    def test_h4_is_bold_dim(self):
        result = format_header(4, 'Minor')
        assert BOLD in result
        assert DIM in result
        assert 'Minor' in result

    def test_h5_is_italic(self):
        result = format_header(5, 'Tiny')
        assert ITALIC in result
        assert 'Tiny' in result

    def test_h6_is_dim(self):
        result = format_header(6, 'Smallest')
        assert DIM in result
        assert 'Smallest' in result


# ---------------------------------------------------------------------------
# parse_table_row
# ---------------------------------------------------------------------------

class TestParseTableRow:
    def test_standard_row(self):
        result = parse_table_row('| a | b | c |')
        assert [c.strip() for c in result] == ['a', 'b', 'c']

    def test_single_cell(self):
        result = parse_table_row('| single |')
        assert len(result) == 1
        assert result[0].strip() == 'single'

    def test_row_without_leading_pipe(self):
        result = parse_table_row('a | b | c')
        assert len(result) == 3


# ---------------------------------------------------------------------------
# is_table_row / is_separator_row
# ---------------------------------------------------------------------------

class TestIsTableRow:
    def test_valid_row(self):
        assert is_table_row('| a | b | c |')

    def test_separator_row(self):
        assert is_table_row('|---|---|---|')

    def test_plain_text(self):
        assert not is_table_row('not a table row')

    def test_missing_closing_pipe(self):
        assert not is_table_row('| a | b')


class TestIsSeparatorRow:
    def test_basic_separator(self):
        assert is_separator_row('|---|---|---|')

    def test_separator_with_spaces(self):
        assert is_separator_row('| --- | --- | --- |')

    def test_left_aligned(self):
        assert is_separator_row('| :--- | :--- |')

    def test_right_aligned(self):
        assert is_separator_row('| ---: | ---: |')

    def test_centre_aligned(self):
        assert is_separator_row('| :---: | :---: |')

    def test_mixed_alignment(self):
        assert is_separator_row('| :--- | ---: | :---: |')

    def test_data_row_is_not_separator(self):
        assert not is_separator_row('| a | b | c |')


# ---------------------------------------------------------------------------
# format_table
# ---------------------------------------------------------------------------

class TestFormatTable:
    def test_empty_returns_empty_string(self):
        assert format_table([]) == ''

    def test_basic_table_contains_borders(self):
        rows = [
            [' Header 1 ', ' Header 2 '],
            [' ---', '--- '],
            [' Cell 1 ', ' Cell 2 '],
        ]
        result = format_table(rows)
        assert '┌' in result
        assert '│' in result
        assert 'Header 1' in result
        assert 'Cell 1' in result

    def test_separator_row_not_in_output(self):
        rows = [
            [' A ', ' B '],
            [' ---', '---'],
            [' 1 ', ' 2 '],
        ]
        result = format_table(rows)
        # The raw dashes from the separator row must not appear as a data row
        for line in result.split('\n'):
            if '│' in line:
                assert not all(
                    re.match(r'^:?-+:?$', c.strip()) for c in line.strip('|').split('|')
                )

    def test_first_and_last_lines_are_border(self):
        rows = [
            [' Col1 ', ' Col2 '],
            [' ---- ', ' ---- '],
            [' val1 ', ' val2 '],
        ]
        result = format_table(rows)
        table_lines = result.split('\n')
        assert table_lines[0].startswith('┌')
        assert table_lines[-1].startswith('└')

    def test_column_widths_align(self):
        rows = [
            [' Short ', ' A very long header '],
            [' --- ', ' --- '],
            [' X ', ' Y '],
        ]
        result = format_table(rows)
        # Every row in the rendered table should have the same length
        table_lines = result.split('\n')
        lengths = [len(line) for line in table_lines]
        assert len(set(lengths)) == 1


# ---------------------------------------------------------------------------
# render_markdown  (integration)
# ---------------------------------------------------------------------------

class TestRenderMarkdown:
    def test_empty_content(self):
        assert render_markdown('') == ''

    def test_h1(self):
        result = render_markdown('# Hello World')
        assert 'Hello World' in result
        assert BOLD in result
        assert UNDERLINE in result

    def test_h2(self):
        result = render_markdown('## Section')
        assert 'Section' in result
        assert BOLD in result
        assert '\n' in result   # underline rule

    def test_h3(self):
        result = render_markdown('### Sub')
        assert BOLD in result
        assert 'Sub' in result

    def test_setext_h1(self):
        result = render_markdown('Title\n=====')
        assert 'Title' in result
        assert BOLD in result

    def test_setext_h2(self):
        result = render_markdown('Section\n-------')
        assert 'Section' in result
        assert BOLD in result

    def test_horizontal_rule_asterisk(self):
        result = render_markdown('***')
        assert '─' in result

    def test_horizontal_rule_dash(self):
        result = render_markdown('---')
        assert '─' in result

    def test_horizontal_rule_underscore(self):
        result = render_markdown('___')
        assert '─' in result

    def test_bold(self):
        result = render_markdown('Hello **world**')
        assert BOLD in result
        assert 'world' in result

    def test_italic(self):
        result = render_markdown('Hello *world*')
        assert ITALIC in result
        assert 'world' in result

    def test_inline_code(self):
        result = render_markdown('Use `cmd` here')
        assert REVERSE in result
        assert 'cmd' in result

    def test_fenced_code_block(self):
        result = render_markdown('```\nprint("hi")\n```')
        assert 'print("hi")' in result
        assert DIM in result

    def test_fenced_code_block_styles_every_line(self):
        """Each line opens and closes its own style: less -R resets attributes per line."""
        result = render_markdown('```\nfirst\nsecond\n```')

        for line in ('first', 'second'):
            assert f'{DIM}{FG_GREEN}{line}{RESET}' in result

    def test_fenced_code_block_with_language(self):
        result = render_markdown('```python\nx = 1\n```')
        assert 'x = 1' in result

    def test_blockquote(self):
        result = render_markdown('> A quote')
        assert 'A quote' in result
        assert '│' in result

    def test_unordered_list(self):
        result = render_markdown('- Item 1\n- Item 2')
        assert '•' in result
        assert 'Item 1' in result
        assert 'Item 2' in result

    def test_ordered_list(self):
        result = render_markdown('1. First\n2. Second')
        assert 'First' in result
        assert 'Second' in result
        assert FG_YELLOW in result

    def test_link(self):
        result = render_markdown('[example](http://example.com)')
        assert 'example' in result
        assert rendered_hosts(result) == {'example.com'}
        assert UNDERLINE in result

    def test_image(self):
        result = render_markdown('![logo](logo.png)')
        assert 'Image:' in result
        assert 'logo' in result

    def test_table(self):
        md = '| H1 | H2 |\n|---|---|\n| A | B |'
        result = render_markdown(md)
        assert 'H1' in result
        assert 'H2' in result
        assert 'A' in result
        assert 'B' in result
        assert '┌' in result

    def test_blank_lines_preserved(self):
        result = render_markdown('para1\n\npara2')
        lines = result.split('\n')
        # There should be an empty line between the two paragraphs
        assert '' in lines

    def test_paragraph_plain_text(self):
        result = render_markdown('Just plain text.')
        assert 'Just plain text.' in result


# ---------------------------------------------------------------------------
# main() – CLI entry point (both usage modes)
# ---------------------------------------------------------------------------

def _run_main_stdin(text, argv=()):
    """Run main() with *text* piped on stdin and return captured stdout."""
    import io
    import sys
    from md2p import main

    captured = io.StringIO()
    fake_stdin = io.StringIO(text, newline='')   # no newline translation
    fake_stdin.isatty = lambda: False

    old_argv, old_stdout, old_stdin = sys.argv, sys.stdout, sys.stdin
    try:
        sys.argv = ['md2p', *argv]
        sys.stdout = captured
        sys.stdin = fake_stdin
        main()
    finally:
        sys.argv = old_argv
        sys.stdout = old_stdout
        sys.stdin = old_stdin
    return captured.getvalue()


class TestMain:
    """Integration tests for the two supported invocation modes."""

    def test_stdin_lone_cr_neutralised(self):
        """printf 'safe\\rEVIL' | md2p must not emit a raw carriage return."""
        out = _run_main_stdin('safe\rEVIL\n')
        assert '\r' not in out
        assert f'safe{BG_RED}<0D>{RESET}EVIL' in out

    @pytest.mark.parametrize('md', [
        '```\nsafe\rEVIL\n```\n',          # fenced code block
        '| a | b |\n|---|---|\n| safe\rEVIL | x |\n',  # table cell
        'text `safe\rEVIL` more\n',          # inline code
    ], ids=['code-block', 'table', 'inline-code'])
    def test_stdin_lone_cr_neutralised_in_blocks(self, md):
        out = _run_main_stdin(md)
        assert '\r' not in out
        assert '<0D>' in out

    def test_stdin_crlf_renders_like_lf(self):
        md = ('# Title\n\nSome **bold** text.\n\n'
              '| a | b |\n|---|---|\n| 1 | 2 |\n\n'
              '```\ncode\n```\n- item\n')
        assert _run_main_stdin(md.replace('\n', '\r\n')) == _run_main_stdin(md)

    def test_mode_file_argument(self, tmp_path):
        """md2p example.md  reads the file and prints rendered output."""
        import io
        import sys
        from md2p import main

        md_file = tmp_path / 'sample.md'
        md_file.write_text('# Hello\n\nWorld', encoding='utf-8')

        captured = io.StringIO()
        old_argv, old_stdout = sys.argv, sys.stdout
        try:
            sys.argv = ['md2p', str(md_file)]
            sys.stdout = captured
            main()
        finally:
            sys.argv = old_argv
            sys.stdout = old_stdout

        out = captured.getvalue()
        assert 'Hello' in out
        assert 'World' in out

    def test_mode_file_flags_lone_carriage_return(self, tmp_path, capsys, monkeypatch):
        """A lone CR in a file is flagged, not turned into a line break by universal newlines."""
        from md2p import main

        md_file = tmp_path / 'cr.md'
        md_file.write_bytes(b'Total: 9950 EUR\rTotal: 95 EUR\r\nnext line\n')
        monkeypatch.setattr('sys.argv', ['md2p', str(md_file)])

        main()

        out = capsys.readouterr().out
        assert 'Total: 9950 EUR' in out and '<0D>' in out
        assert out.count('<0D>') == 1  # the CRLF is still a plain line ending

    def test_mode_stdin_pipe(self, tmp_path):
        """cat example.md | md2p  reads from stdin and prints rendered output."""
        import io
        import sys
        from md2p import main

        captured = io.StringIO()
        fake_stdin = io.StringIO('# Piped\n\nContent')
        fake_stdin.isatty = lambda: False   # simulate a pipe, not a terminal

        old_argv, old_stdout, old_stdin = sys.argv, sys.stdout, sys.stdin
        try:
            sys.argv = ['md2p']
            sys.stdout = captured
            sys.stdin = fake_stdin
            main()
        finally:
            sys.argv = old_argv
            sys.stdout = old_stdout
            sys.stdin = old_stdin

        out = captured.getvalue()
        assert 'Piped' in out
        assert 'Content' in out

    def test_mode_no_args_tty_prints_usage(self, capsys):
        """Running md2p with no args and no pipe prints a usage message."""
        import io
        import sys
        from md2p import main

        fake_stdin = io.StringIO('')
        fake_stdin.isatty = lambda: True    # simulate interactive terminal

        old_argv, old_stdin = sys.argv, sys.stdin
        try:
            sys.argv = ['md2p']
            sys.stdin = fake_stdin
            with pytest.raises(SystemExit) as exc_info:
                main()
        finally:
            sys.argv = old_argv
            sys.stdin = old_stdin

        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert 'Usage' in err

    @pytest.mark.parametrize('flag', ['-h', '--help'])
    def test_help_flag_prints_usage_and_options(self, flag, capsys, monkeypatch):
        """-h/--help prints usage and every option to stdout, then exits 0."""
        from md2p import main

        monkeypatch.setattr('sys.argv', ['md2p', flag])
        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 0
        captured = capsys.readouterr()
        assert 'Usage' in captured.out
        for option in ('--help', '--version', '--nroff'):
            assert option in captured.out
        assert captured.err == ''

    def test_help_flag_wins_over_filename(self, capsys, monkeypatch):
        """--help after a filename still prints help instead of rendering."""
        from md2p import main

        monkeypatch.setattr('sys.argv', ['md2p', 'missing.md', '--help'])
        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 0
        assert 'Usage' in capsys.readouterr().out

    def test_mode_file_not_found(self, capsys):
        """md2p missing.md prints an error and exits with code 1."""
        import sys
        from md2p import main

        old_argv = sys.argv
        try:
            sys.argv = ['md2p', '/nonexistent/path/missing.md']
            with pytest.raises(SystemExit) as exc_info:
                main()
        finally:
            sys.argv = old_argv

        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert 'Error' in err

    def test_file_not_found_sanitises_filename(self, capsys):
        """md2p $'\\e]0;pwned\\a' must not echo a raw OSC sequence to stderr."""
        import sys
        from md2p import main

        old_argv = sys.argv
        try:
            sys.argv = ['md2p', '\x1b]0;pwned\x07']
            with pytest.raises(SystemExit) as exc_info:
                main()
        finally:
            sys.argv = old_argv

        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert '\x1b]' not in err
        assert '\x07' not in err
        assert f'{BG_RED}<1B>{RESET}]0;pwned{BG_RED}<07>{RESET}' in err

    def test_read_error_does_not_echo_raw_filename(self, tmp_path, capsys):
        """An unreadable path with control chars in its name stays escaped."""
        import sys
        from md2p import main

        bad_dir = tmp_path / 'x\x1b]0;pwned\x07'
        bad_dir.mkdir()          # exists, but reading a directory fails
        old_argv = sys.argv
        try:
            sys.argv = ['md2p', str(bad_dir)]
            with pytest.raises(SystemExit) as exc_info:
                main()
        finally:
            sys.argv = old_argv

        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert 'Cannot read file' in err
        assert '\x1b]' not in err
        assert '\x07' not in err

    def test_nroff_flag_produces_overstrike(self, tmp_path):
        """md2p --nroff file.md emits nroff overstrike, not ANSI escapes."""
        import io
        import sys
        from md2p import main

        md_file = tmp_path / 'sample.md'
        md_file.write_text('**bold**', encoding='utf-8')

        captured = io.StringIO()
        old_argv, old_stdout = sys.argv, sys.stdout
        try:
            sys.argv = ['md2p', '--nroff', str(md_file)]
            sys.stdout = captured
            main()
        finally:
            sys.argv = old_argv
            sys.stdout = old_stdout

        out = captured.getvalue()
        assert '\b' in out          # overstrike sequences present
        assert '\033' not in out    # no raw ANSI escapes remain
        # "bold" rendered as nroff overstrike bold (each char doubled via BS).
        assert 'b\bbo\bol\bld\bd' in out
        # Recovering the first char of each overstrike pair yields the text.
        assert re.sub(r'(.)\x08\1', r'\1', out).strip() == 'bold'


# ---------------------------------------------------------------------------
# ansi_to_nroff  (Midnight Commander internal-viewer overstrike conversion)
# ---------------------------------------------------------------------------

class TestAnsiToNroff:
    def test_plain_text_unchanged(self):
        assert ansi_to_nroff('plain text') == 'plain text'

    def test_bold_becomes_overstrike_bold(self):
        assert ansi_to_nroff(f'{BOLD}x{RESET}') == 'x\bx'

    def test_underline_becomes_overstrike_underline(self):
        assert ansi_to_nroff(f'{UNDERLINE}x{RESET}') == '_\bx'

    def test_italic_maps_to_underline(self):
        assert ansi_to_nroff(f'{ITALIC}x{RESET}') == '_\bx'

    def test_reverse_maps_to_bold(self):
        assert ansi_to_nroff(f'{REVERSE}x{RESET}') == 'x\bx'

    def test_colour_alone_is_plain(self):
        assert ansi_to_nroff(f'{FG_CYAN}x{RESET}') == 'x'

    def test_dim_alone_is_plain(self):
        assert ansi_to_nroff(f'{DIM}x{RESET}') == 'x'

    def test_bold_and_underline_prefers_bold(self):
        assert ansi_to_nroff(f'{BOLD}{UNDERLINE}x{RESET}') == 'x\bx'

    def test_reset_clears_attributes(self):
        assert ansi_to_nroff(f'{BOLD}a{RESET}b') == 'a\bab'

    def test_whitespace_not_overstruck(self):
        assert ansi_to_nroff(f'{BOLD}a b{RESET}') == 'a\ba b\bb'

    def test_multi_char_bold_run(self):
        assert ansi_to_nroff(f'{BOLD}hi{RESET}') == 'h\bhi\bi'

    def test_no_residual_escape_chars(self):
        assert '\033' not in ansi_to_nroff(f'{FG_YELLOW}{BOLD}Title{RESET}')


class TestHostileTerminalInput:
    def test_osc_title_sequence_is_removed_with_payload(self):
        from md2p import _strip_ansi_escapes
        assert _strip_ansi_escapes('a\x1b]0;owned\x07b') == 'ab'

    def test_osc_hyperlink_with_st_terminator_is_removed(self):
        from md2p import _strip_ansi_escapes
        assert _strip_ansi_escapes('a\x1b]8;;http://x\x1b\\link\x1b]8;;\x1b\\b') == 'alinkb'

    def test_dcs_string_is_removed(self):
        from md2p import _strip_ansi_escapes
        assert _strip_ansi_escapes('a\x1bPpayload\x1b\\b') == 'ab'

    def test_lone_carriage_return_is_flagged_not_passed_through(self):
        from md2p import _normalize_newlines, _replace_nonprintable
        out = _replace_nonprintable(_normalize_newlines('safe\rrm -rf'))
        assert '\r' not in out and '<0D>' in out

    def test_crlf_is_treated_as_newline(self):
        from md2p import _normalize_newlines
        assert _normalize_newlines('a\r\nb') == 'a\nb'


# ---------------------------------------------------------------------------
# Warning markers must survive inline formatting
# ---------------------------------------------------------------------------

class TestWarningMarkerSurvivesInlineFormatting:
    MARKER = f'{BG_RED}<E2,80,8B>{RESET}'

    def test_marker_before_link_syntax_stays_intact(self):
        # The marker's own "ESC[" must not be matched as the "[" of a link.
        out = render_markdown(_replace_nonprintable('a\u200b](http://x.io)'))
        assert self.MARKER in out
        assert out.count('\x1b') == out.count('\x1b[')

    def test_marker_in_link_text_stays_intact(self):
        out = render_markdown(_replace_nonprintable('[t\u200b](http://x.io)'))
        assert self.MARKER in out

    def test_marker_in_link_url_stays_intact(self):
        out = render_markdown(_replace_nonprintable('[t](http://x\u200b.io)'))
        assert self.MARKER in out

    def test_marker_in_image_alt_and_code_stays_intact(self):
        assert self.MARKER in render_markdown(_replace_nonprintable('![a\u200b](u)'))
        assert self.MARKER in render_markdown(_replace_nonprintable('`a\u200b`'))

    def test_no_stray_escape_from_marker(self):
        out = render_markdown(_replace_nonprintable('x\u200b](u)'))
        assert not re.search(r'\x1b(?!\[)', out)


# ---------------------------------------------------------------------------
# install.sh
# ---------------------------------------------------------------------------

INSTALLER = Path(__file__).parent / 'install.sh'


def run_installer(home, *args, **env):
    full_env = {k: v for k, v in os.environ.items() if k != 'XDG_BIN_HOME'}
    full_env.update(HOME=str(home), **env)
    return subprocess.run(
        ['bash', str(INSTALLER), *args],
        env=full_env, capture_output=True, text=True,
    )


@pytest.mark.skipif(shutil.which('bash') is None, reason='bash required')
class TestInstaller:
    def test_uninstall_with_dest_removes_custom_copy(self, tmp_path):
        custom = tmp_path / 'bin'
        assert run_installer(tmp_path, '--dest', str(custom)).returncode == 0
        assert (custom / 'md2p').exists()
        result = run_installer(tmp_path, '--uninstall', '--dest', str(custom))
        assert result.returncode == 0
        assert not (custom / 'md2p').exists()

    def test_dest_after_uninstall_or_before_both_work(self, tmp_path):
        custom = tmp_path / 'bin'
        run_installer(tmp_path, '--dest', str(custom))
        run_installer(tmp_path, '--dest', str(custom), '--uninstall')
        assert not (custom / 'md2p').exists()

    def test_uninstall_reports_missing_file(self, tmp_path):
        result = run_installer(tmp_path, '--uninstall')
        assert result.returncode == 1
        assert 'not found' in result.stderr

    def test_install_message_shows_dest_in_uninstall_command(self, tmp_path):
        custom = tmp_path / 'bin'
        result = run_installer(tmp_path, '--dest', str(custom))
        assert f'--uninstall --dest "{custom}"' in result.stdout

    def test_dest_requires_argument(self, tmp_path):
        assert run_installer(tmp_path, '--dest').returncode == 2

    def test_unknown_option_fails(self, tmp_path):
        assert run_installer(tmp_path, '--bogus').returncode == 2
