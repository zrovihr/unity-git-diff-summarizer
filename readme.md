# Unity C# Git Diff Summarizer

A small CLI tool that compacts `git diff` output into an LLM-friendly summary for Unity projects.

It focuses on:
- C# scripts (`.cs`): new types and functions that received added code
- Unity assets (`.unity`, `.prefab`, `.asset`): `m_Name` changes (basic signal for renamed or changed objects)

## What it outputs

A compact text report with sections such as:

- `## NEW FILES` – files newly added to the repository
- `## NEW TYPES` – classes, structs, interfaces, or enums found in added lines
- `## FUNCTIONS` – grouped by file, showing parameter type lists and extracted keywords
- `## ASSETS` – `+ / - m_Name:` changes grouped per asset file

Keywords are extracted from added lines, with common noise words filtered out.

## Requirements

- Python 3.9 or newer
- `git` available in PATH (only required when the script runs `git diff`)

No third-party Python dependencies.

## Installation

Clone the repository and run the script directly:

    python unity_diff_summarizer.py --help

## Usage

### Summarize working tree changes (default: `git diff`)
    python unity_diff_summarizer.py

### Summarize staged changes
    python unity_diff_summarizer.py --staged
    python unity_diff_summarizer.py -s

### Pipe a diff (CI / custom diffs)
    git diff | python unity_diff_summarizer.py -

### Use a saved diff file
    python unity_diff_summarizer.py path/to/diff.txt

### Write output to a file

From staged changes:
    python unity_diff_summarizer.py --staged --output summary.txt

From a piped diff:
    git diff | python unity_diff_summarizer.py - --output summary.txt

From an input diff file:
    python unity_diff_summarizer.py path/to/diff.txt --output summary.txt

## Heuristics

- For `.cs` files, the script ignores:
  - empty lines
  - `#region` / `#endregion`
  - simple field declarations (heuristic)
- Functions are only reported when added lines exist in the hunk
- Function parameters are reduced to type names only
- Generic parameters are simplified (for example `<T>`)

## Asset Handling

- Unity assets are parsed lightly
- Only `m_Name:` additions and removals are reported
- Other serialized changes are intentionally ignored

## Limitations

- Not a full C# parser; uses regex and heuristics
- Complex refactors may be misidentified

- Asset summaries are name-change only
