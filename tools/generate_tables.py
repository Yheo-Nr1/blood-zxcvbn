#!/usr/bin/env python3
"""Regenerate src/tables.blood from the Rust zxcvbn 3.1.2 crate.

The frequency dictionaries and keyboard adjacency graphs in this
package are derived from the Rust `zxcvbn` crate 3.1.2 (MIT,
Copyright (c) 2016 Joshua Holmer), which itself ports Dropbox's
zxcvbn (MIT, Copyright (c) 2012-2016 Dan Wheeler and Dropbox,
Inc.) — see ../NOTICE. This script:

1. Downloads the zxcvbn 3.1.2 .crate file from crates.io
   (or uses --crate-dir for an already-extracted copy).
2. Parses src/frequency_lists.rs (six ranked dictionaries:
   passwords, English Wikipedia, female names, male names,
   surnames, US TV and film) and src/adjacency_graphs.rs
   (qwerty, dvorak, keypad and mac_keypad keyboard graphs).
3. Writes src/tables.blood with the dictionaries as chunked
   comma-joined strings (rank = position, 1-based) and each
   graph as one length-prefixed packed string, plus the
   keyboard starting-position / average-degree constants the
   spatial estimator needs.

No Rust code is compiled or run; the crate sources are parsed as
text. Requires python3 and network access unless --crate-dir is
given. Run from the package root:

    python3 tools/generate_tables.py
    python3 tools/generate_tables.py --crate-dir /path/to/zxcvbn-3.1.2
"""

import argparse
import io
import pathlib
import re
import sys
import tarfile
import tempfile
import urllib.request

CRATE_VERSION = "3.1.2"
CRATE_URL = (
    "https://crates.io/api/v1/crates/zxcvbn/"
    f"{CRATE_VERSION}/download"
)

# (Rust const name, Blood const prefix) in DictionaryType order
# used by the matcher, excluding UserInputs.
DICTIONARIES = [
    ("PASSWORDS", "PASSWORDS"),
    ("ENGLISH_WIKI", "ENGLISH"),
    ("FEMALE_NAMES", "FEMALE_NAMES"),
    ("MALE_NAMES", "MALE_NAMES"),
    ("SURNAMES", "SURNAMES"),
    ("US_TV_AND_FILM", "US_TV_AND_FILM"),
]

GRAPHS = ["QWERTY", "DVORAK", "KEYPAD", "MAC_KEYPAD"]

CHUNK_LIMIT = 6000


def blood_str(s: str) -> str:
    """Quote a string as a Blood string literal."""
    out = (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "$$")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
    )
    return f'"{out}"'


def rust_unescape(s: str) -> str:
    """Undo Rust string/char literal escapes in captured text."""
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            mapping = {
                "n": "\n",
                "t": "\t",
                "r": "\r",
                "0": "\0",
                "\\": "\\",
                '"': '"',
                "'": "'",
            }
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            if nxt == "u" and i + 2 < len(s) and s[i + 2] == "{":
                end = s.index("}", i)
                out.append(chr(int(s[i + 3 : end], 16)))
                i = end + 1
                continue
            out.append(nxt)
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def parse_dictionaries(source: str) -> dict:
    found = {}
    for name, body in re.findall(
        r'const (\w+): &str = "((?:[^"\\]|\\.)*)";', source
    ):
        found[name] = rust_unescape(body).split(",")
    result = {}
    for rust_name, blood_name in DICTIONARIES:
        if rust_name not in found:
            sys.exit(f"dictionary {rust_name} not found in frequency_lists.rs")
        words = found[rust_name]
        if len(words) != len(set(words)):
            sys.exit(f"dictionary {rust_name} has duplicate words")
        result[blood_name] = words
    return result


def parse_graphs(source: str) -> dict:
    """Parse `table.insert('c', vec![Some("ab"), None, ...]);` blocks
    grouped under each `pub static ref NAME` graph."""
    graphs = {}
    # Split the file at each graph definition.
    parts = re.split(r"pub static ref (\w+):", source)
    # parts[0] is the preamble; then name, body, name, body, ...
    for idx in range(1, len(parts), 2):
        name = parts[idx]
        body = parts[idx + 1]
        entries = []
        for key_raw, vec_body in re.findall(
            r"table\.insert\(\s*'((?:[^'\\]|\\.)*)',\s*vec!\[(.*?)\],?\s*\);",
            body,
            re.S,
        ):
            key = rust_unescape(key_raw)
            if len(key) != 1:
                sys.exit(f"graph {name}: bad key {key_raw!r}")
            slots = []
            for slot in re.findall(r'Some\("((?:[^"\\]|\\.)*)"\)|(None)', vec_body):
                if slot[1] == "None":
                    slots.append(None)
                else:
                    slots.append(rust_unescape(slot[0]))
            entries.append((key, slots))
        if name in GRAPHS:
            if not entries:
                sys.exit(f"graph {name}: no entries parsed")
            graphs[name] = entries
    for name in GRAPHS:
        if name not in graphs:
            sys.exit(f"graph {name} not found in adjacency_graphs.rs")
    return graphs


def pack_graph(entries) -> str:
    """Length-prefixed packing: for each entry,
    `key_codepoint,slot_count,` then per slot `-1:` for None or
    `len:chars`. Entries are concatenated; the parser in
    zxcvbn.blood walks the string by counts and lengths, so
    adjacency text may contain any punctuation."""
    out = []
    for key, slots in entries:
        out.append(f"{ord(key)},{len(slots)},")
        for slot in slots:
            if slot is None:
                out.append("-1:")
            else:
                out.append(f"{len(slot)}:{slot}")
    return "".join(out)


def average_degree(entries) -> int:
    total = sum(
        1 for _key, slots in entries for slot in slots if slot is not None
    )
    return total // len(entries)


def chunk_words(words) -> list:
    """Join words with commas into chunks under CHUNK_LIMIT chars,
    splitting only at word boundaries. Each chunk keeps its
    trailing comma except the last, so joining the chunks
    reproduces the original comma-joined dictionary."""
    chunks = []
    current = ""
    for word in words:
        piece = word + ","
        if current and len(current) + len(piece) > CHUNK_LIMIT:
            chunks.append(current)
            current = piece
        else:
            current += piece
    if current:
        chunks.append(current)
    # Drop the final trailing comma of the whole dictionary.
    chunks[-1] = chunks[-1][:-1]
    return chunks


def emit(dictionaries: dict, graphs: dict) -> str:
    lines = []
    lines.append("namespace zxcvbn")
    lines.append("")
    lines.append("// GENERATED by tools/generate_tables.py — do not edit by hand.")
    lines.append("//")
    lines.append("// Frequency dictionaries and keyboard adjacency graphs")
    lines.append("// derived from the Rust zxcvbn crate 3.1.2 (MIT, Copyright")
    lines.append("// (c) 2016 Joshua Holmer), a port of Dropbox's zxcvbn")
    lines.append("// (MIT, Copyright (c) 2012-2016 Dan Wheeler and Dropbox,")
    lines.append("// Inc.). See NOTICE. The generator parses the crate")
    lines.append("// sources as text; no Rust code is run.")
    lines.append("//")
    lines.append("// Each dictionary is a comma-joined word list in rank")
    lines.append("// order (first word = rank 1), split into chunks. Join")
    lines.append("// the chunks and split on commas to recover the words.")
    lines.append("// Each graph is one length-prefixed packed string:")
    lines.append("// per key, `codepoint,slot_count,` then per slot `-1:`")
    lines.append("// for no neighbour or `len:chars` for the neighbour")
    lines.append("// key's unshifted/shifted characters.")
    lines.append("")

    total_words = 0
    for _rust_name, blood_name in DICTIONARIES:
        words = dictionaries[blood_name]
        total_words += len(words)
        chunks = chunk_words(words)
        lines.append(f"priv const DICT_{blood_name}_COUNT: u64 = {len(words)}")
        lines.append(
            f"priv const DICT_{blood_name}: [str; {len(chunks)}] = ["
        )
        for chunk in chunks:
            lines.append(f"    {blood_str(chunk)},")
        lines.append("]")
        lines.append("")

    for name in GRAPHS:
        entries = graphs[name]
        packed = pack_graph(entries)
        lines.append(f"priv const GRAPH_{name}_KEYS: u64 = {len(entries)}")
        lines.append(f"priv const GRAPH_{name}: str = {blood_str(packed)}")
        lines.append("")

    keyboard_starts = len(graphs["QWERTY"])
    keyboard_degree = average_degree(graphs["QWERTY"])
    keypad_starts = len(graphs["KEYPAD"])
    keypad_degree = average_degree(graphs["KEYPAD"])
    lines.append("// Spatial estimator constants, computed exactly as")
    lines.append("// Rust scoring.rs: starting positions = number of")
    lines.append("// keys in the graph; average degree = mean number")
    lines.append("// of present neighbours per key, integer division.")
    lines.append("// Keyboard values come from qwerty, keypad values")
    lines.append("// from keypad, as upstream (dvorak/mac_keypad reuse")
    lines.append("// them).")
    lines.append(
        f"priv const KEYBOARD_STARTING_POSITIONS: u64 = {keyboard_starts}"
    )
    lines.append(
        f"priv const KEYBOARD_AVERAGE_DEGREE: u64 = {keyboard_degree}"
    )
    lines.append(f"priv const KEYPAD_STARTING_POSITIONS: u64 = {keypad_starts}")
    lines.append(f"priv const KEYPAD_AVERAGE_DEGREE: u64 = {keypad_degree}")
    lines.append("")
    print(
        f"dictionaries: {total_words} words; "
        + ", ".join(
            f"{name}={len(graphs[name])} keys" for name in GRAPHS
        )
        + f"; keyboard starts={keyboard_starts} degree={keyboard_degree}"
        + f"; keypad starts={keypad_starts} degree={keypad_degree}"
    )
    return "\n".join(lines)


def load_crate_sources(crate_dir: pathlib.Path):
    freq = (crate_dir / "src" / "frequency_lists.rs").read_text(
        encoding="utf-8"
    )
    graphs = (crate_dir / "src" / "adjacency_graphs.rs").read_text(
        encoding="utf-8"
    )
    return freq, graphs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--crate-dir",
        type=pathlib.Path,
        help="already-extracted zxcvbn crate directory",
    )
    parser.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path("src/tables.blood"),
        help="output file (default src/tables.blood)",
    )
    args = parser.parse_args()

    if args.crate_dir:
        freq_source, graph_source = load_crate_sources(args.crate_dir)
    else:
        request = urllib.request.Request(
            CRATE_URL, headers={"User-Agent": "blood-zxcvbn-table-generator"}
        )
        with urllib.request.urlopen(request) as response:
            payload = response.read()
        with tempfile.TemporaryDirectory() as tmp:
            with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as tar:
                tar.extractall(tmp, filter="data")
            crate_dir = pathlib.Path(tmp) / f"zxcvbn-{CRATE_VERSION}"
            freq_source, graph_source = load_crate_sources(crate_dir)

    dictionaries = parse_dictionaries(freq_source)
    graphs = parse_graphs(graph_source)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(emit(dictionaries, graphs), encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
