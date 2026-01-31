#!/usr/bin/env python3
"""
Unity C# Git Diff Summarizer
Compacts git diffs into LLM-friendly summaries for Unity projects.

Usage:
    python unity_diff_summarizer.py [diff_file] [--output output.txt]
    git diff | python unity_diff_summarizer.py - [--output output.txt]
    python unity_diff_summarizer.py --staged [--output output.txt]
"""

import re
import sys
import argparse
import subprocess
from pathlib import Path
from collections import Counter
from typing import Optional

# Common words to exclude from keyword extraction
STOP_WORDS = {
    # Articles & conjunctions
    'the', 'a', 'an', 'and', 'or', 'but', 'if', 'then', 'else', 'when',
    'at', 'by', 'for', 'with', 'about', 'against', 'between', 'into',
    'through', 'during', 'before', 'after', 'above', 'below', 'to', 'from',
    'up', 'down', 'in', 'out', 'on', 'off', 'over', 'under', 'again',
    'further', 'once', 'here', 'there', 'where', 'why', 'how', 'all',
    'each', 'few', 'more', 'most', 'other', 'some', 'such', 'no', 'nor',
    'not', 'only', 'own', 'same', 'so', 'than', 'too', 'very', 'just',
    'can', 'will', 'should', 'now', 'of', 'is', 'are', 'was', 'were',
    'be', 'been', 'being', 'have', 'has', 'had', 'having', 'do', 'does',
    'did', 'doing', 'would', 'could', 'might', 'must', 'shall',
    # Profanity filter
    'fuck', 'fucking', 'shit', 'damn', 'dammit', 'crap', 'hell',
    # Programming noise
    'todo', 'fixme', 'hack', 'note', 'bug', 'xxx', 'temp', 'tmp',
    'var', 'get', 'set', 'new', 'null', 'true', 'false', 'this',
    'return', 'void', 'int', 'float', 'bool', 'string', 'public',
    'private', 'protected', 'static', 'readonly', 'const', 'class',
    'struct', 'enum', 'interface', 'using', 'namespace', 'override',
    'virtual', 'abstract', 'sealed', 'partial', 'async', 'await',
}

# Minimum word length for keywords
MIN_KEYWORD_LEN = 3


class DiffSummarizer:
    def __init__(self):
        self.new_files: list[str] = []
        self.new_classes: list[str] = []
        self.changed_functions: list[dict] = []
        self.scene_prefab_changes: list[dict] = []

    def parse_diff(self, diff_text: str) -> None:
        """Parse git diff and extract relevant information."""
        current_file = None
        current_hunk_lines = []
        in_hunk = False
        is_new_file = False

        lines = diff_text.split('\n')
        i = 0

        while i < len(lines):
            line = lines[i]

            # Detect file header
            if line.startswith('diff --git'):
                # Process previous hunk if exists
                if current_file and current_hunk_lines:
                    self._process_hunk(current_file, current_hunk_lines, is_new_file)

                # Extract filename
                match = re.search(r'b/(.+)$', line)
                if match:
                    current_file = match.group(1)
                current_hunk_lines = []
                is_new_file = False
                in_hunk = False

            # Detect new file
            elif line.startswith('new file mode'):
                is_new_file = True
                if current_file:
                    self.new_files.append(current_file)

            # Detect hunk header
            elif line.startswith('@@'):
                if current_file and current_hunk_lines:
                    self._process_hunk(current_file, current_hunk_lines, is_new_file)
                current_hunk_lines = [line]
                in_hunk = True

            # Collect hunk lines
            elif in_hunk and (line.startswith('+') or line.startswith('-') or line.startswith(' ')):
                current_hunk_lines.append(line)

            i += 1

        # Process last hunk
        if current_file and current_hunk_lines:
            self._process_hunk(current_file, current_hunk_lines, is_new_file)

    def _process_hunk(self, filepath: str, hunk_lines: list[str], is_new_file: bool) -> None:
        """Process a single diff hunk."""
        ext = Path(filepath).suffix.lower()

        # Handle C# files
        if ext == '.cs':
            self._process_cs_hunk(filepath, hunk_lines, is_new_file)
        # Handle Unity assets (scenes, prefabs)
        elif ext in ('.unity', '.prefab', '.asset'):
            self._process_unity_asset(filepath, hunk_lines)

    def _process_cs_hunk(self, filepath: str, hunk_lines: list[str], is_new_file: bool) -> None:
        """Process C# code changes."""
        # Join all lines for analysis
        added_lines = []
        removed_lines = []
        context_lines = []

        for line in hunk_lines:
            if line.startswith('@@'):
                continue
            elif line.startswith('+') and not line.startswith('+++'):
                content = line[1:]
                # Skip #region and member variables
                if self._should_skip_line(content):
                    continue
                added_lines.append(content)
            elif line.startswith('-') and not line.startswith('---'):
                content = line[1:]
                if self._should_skip_line(content):
                    continue
                removed_lines.append(content)
            else:
                context_lines.append(line[1:] if line.startswith(' ') else line)

        # Extract function context from hunk header
        func_context = None
        if hunk_lines and hunk_lines[0].startswith('@@'):
            match = re.search(r'@@.*@@\s*(.+)$', hunk_lines[0])
            if match:
                func_context = match.group(1).strip()

        # Find new/modified classes
        self._extract_classes(added_lines, is_new_file)

        # Find function changes (only if there are additions - skip pure removals/refactor cleanups)
        if added_lines:
            self._extract_functions(filepath, added_lines, func_context)

    def _should_skip_line(self, line: str) -> bool:
        """Check if line should be skipped."""
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            return True

        # Skip #region/#endregion
        if stripped.startswith('#region') or stripped.startswith('#endregion'):
            return True

        # Skip pure member variable declarations (but not if it's part of a property/method)
        # Simple heuristic: line ends with semicolon, has no parentheses, and matches field pattern
        if (stripped.endswith(';') and
            '(' not in stripped and
            ')' not in stripped and
            '=>' not in stripped and
            not stripped.startswith('//')):
            # Check if it looks like a field declaration
            field_pattern = r'^(public|private|protected|internal)?\s*(static|readonly|const)?\s*\w+\s+\w+\s*(=.*)?;$'
            if re.match(field_pattern, stripped):
                return True

        return False

    def _extract_classes(self, lines: list[str], is_new_file: bool) -> None:
        """Extract new class/struct/interface definitions."""
        combined = '\n'.join(lines)

        # Match class, struct, interface, enum definitions
        pattern = r'\b(class|struct|interface|enum)\s+(\w+)'
        matches = re.findall(pattern, combined)

        for type_kind, name in matches:
            entry = f"{type_kind} {name}"
            if entry not in self.new_classes:
                self.new_classes.append(entry)

    def _extract_functions(self, filepath: str, added_lines: list[str],
                          func_context: Optional[str]) -> None:
        """Extract function signatures and keywords.

        Only includes functions that have actual additions (modifications or new code).
        Pure removals (refactor cleanups) are skipped.
        """
        added_combined = '\n'.join(added_lines)

        # Pattern to match function signatures (including multi-line)
        # Matches: [modifiers] returnType FunctionName(params) [: base()] [where T : constraint]
        func_pattern = r'''
            (?:public|private|protected|internal|static|virtual|override|abstract|async|sealed|\s)*
            [\w<>\[\],\s]+?\s+           # Return type
            (\w+)\s*                       # Function name
            \(([^)]*)\)                    # Parameters
        '''

        # Only look for functions in ADDED lines - this ensures we skip pure removals
        matches = list(re.finditer(func_pattern, added_combined, re.VERBOSE | re.MULTILINE))

        found_functions = set()

        for match in matches:
            func_name = match.group(1)
            params = match.group(2).strip()

            # Skip control flow keywords that look like functions
            if func_name in ('if', 'for', 'while', 'switch', 'catch', 'using', 'lock', 'fixed'):
                continue

            if func_name in found_functions:
                continue
            found_functions.add(func_name)

            # Extract keywords from the added lines
            body_keywords = self._extract_keywords(added_lines, is_comment=False)
            comment_keywords = self._extract_keywords(
                [l for l in added_lines if '//' in l or l.strip().startswith('*') or l.strip().startswith('///')],
                is_comment=True
            )

            self.changed_functions.append({
                'file': Path(filepath).name,
                'name': func_name,
                'params': self._compact_params(params),
                'body_keywords': body_keywords[:3],
                'comment_keywords': comment_keywords[:3],
            })

        # If no function found but we have context from hunk header
        if not matches and func_context:
            # Try to extract function name from context
            ctx_match = re.search(r'(\w+)\s*\(', func_context)
            if ctx_match:
                func_name = ctx_match.group(1)
                if func_name not in ('if', 'for', 'while', 'switch', 'catch', 'using'):
                    body_keywords = self._extract_keywords(added_lines, is_comment=False)
                    comment_keywords = self._extract_keywords(
                        [l for l in added_lines if '//' in l],
                        is_comment=True
                    )

                    self.changed_functions.append({
                        'file': Path(filepath).name,
                        'name': func_name,
                        'params': '...',  # Unknown from context
                        'body_keywords': body_keywords[:3],
                        'comment_keywords': comment_keywords[:3],
                    })

    def _extract_keywords(self, lines: list[str], is_comment: bool) -> list[str]:
        """Extract meaningful keywords from lines."""
        text = ' '.join(lines)

        if is_comment:
            # Extract only comment content
            comment_parts = re.findall(r'//+\s*(.+?)$|/\*(.+?)\*/|\*\s*(.+?)$', text, re.MULTILINE)
            text = ' '.join([p for parts in comment_parts for p in parts if p])

        # Split into words, keeping CamelCase as single words
        words = re.findall(r'\b([A-Z][a-z]+(?:[A-Z][a-z]+)*|\b[a-z]{3,}\b)', text)

        # Filter and count
        filtered = []
        for word in words:
            lower = word.lower()
            if (len(lower) >= MIN_KEYWORD_LEN and
                lower not in STOP_WORDS and
                not lower.isdigit()):
                filtered.append(lower)

        # Return most common
        counter = Counter(filtered)
        return [word for word, _ in counter.most_common(5)]

    def _compact_params(self, params: str) -> str:
        """Compact parameter list to just types."""
        if not params.strip():
            return ''

        # Extract just type names
        param_list = params.split(',')
        types = []
        for p in param_list:
            p = p.strip()
            if not p:
                continue
            # Get last word before = (if default value) or last word
            p = p.split('=')[0].strip()
            parts = p.split()
            if len(parts) >= 2:
                # Type is everything except last word (variable name)
                type_name = ' '.join(parts[:-1])
                # Simplify generics
                type_name = re.sub(r'<[^>]+>', '<T>', type_name)
                types.append(type_name)
            elif parts:
                types.append(parts[0])

        return ', '.join(types)

    def _process_unity_asset(self, filepath: str, hunk_lines: list[str]) -> None:
        """Process Unity scene/prefab/asset changes."""
        filename = Path(filepath).name

        # Find m_Name changes
        for line in hunk_lines:
            if 'm_Name:' in line and (line.startswith('+') or line.startswith('-')):
                match = re.search(r'm_Name:\s*(.+)$', line)
                if match:
                    name = match.group(1).strip()
                    prefix = '+' if line.startswith('+') else '-'
                    self.scene_prefab_changes.append({
                        'file': filename,
                        'name': name,
                        'change': prefix,
                    })

    def generate_summary(self) -> str:
        """Generate compact summary output."""
        lines = []
        lines.append("=== UNITY DIFF SUMMARY ===\n")

        # New files
        if self.new_files:
            lines.append("## NEW FILES")
            for f in self.new_files:
                lines.append(f"  + {f}")
            lines.append("")

        # New classes/types
        if self.new_classes:
            lines.append("## NEW TYPES")
            for c in self.new_classes:
                lines.append(f"  + {c}")
            lines.append("")

        # Changed functions (grouped by file)
        if self.changed_functions:
            lines.append("## FUNCTIONS")

            # Group by file
            by_file: dict[str, list] = {}
            for func in self.changed_functions:
                fname = func['file']
                if fname not in by_file:
                    by_file[fname] = []
                by_file[fname].append(func)

            for fname, funcs in by_file.items():
                lines.append(f"  [{fname}]")
                seen = set()
                for func in funcs:
                    key = f"{func['name']}({func['params']})"
                    if key in seen:
                        continue
                    seen.add(key)

                    # Build compact function line
                    func_line = f"    {func['name']}({func['params']})"

                    # Add keywords if present
                    keywords = []
                    if func['body_keywords']:
                        keywords.extend(func['body_keywords'])
                    if func['comment_keywords']:
                        keywords.extend([f"#{k}" for k in func['comment_keywords']])

                    if keywords:
                        func_line += f" -> {', '.join(keywords[:5])}"

                    lines.append(func_line)
            lines.append("")

        # Scene/Prefab changes
        if self.scene_prefab_changes:
            lines.append("## ASSETS")

            # Group by file
            by_file: dict[str, list] = {}
            for change in self.scene_prefab_changes:
                fname = change['file']
                if fname not in by_file:
                    by_file[fname] = []
                by_file[fname].append(change)

            for fname, changes in by_file.items():
                lines.append(f"  [{fname}]")
                seen = set()
                for c in changes:
                    entry = f"{c['change']} {c['name']}"
                    if entry not in seen:
                        lines.append(f"    {entry}")
                        seen.add(entry)
            lines.append("")

        if not any([self.new_files, self.new_classes,
                    self.changed_functions, self.scene_prefab_changes]):
            lines.append("No relevant Unity C# changes detected.")

        return '\n'.join(lines)


def get_git_diff(staged: bool = False) -> str:
    """Get git diff from the repository."""
    cmd = ['git', 'diff']
    if staged:
        cmd.append('--staged')

    result = subprocess.run(cmd, capture_output=True, text=True)
    return result.stdout


def main():
    parser = argparse.ArgumentParser(
        description='Summarize Unity C# git diffs into compact LLM-friendly format'
    )
    parser.add_argument(
        'input',
        nargs='?',
        default=None,
        help='Input diff file (use - for stdin, omit for git diff)'
    )
    parser.add_argument(
        '--staged', '-s',
        action='store_true',
        help='Use staged changes (git diff --staged)'
    )
    parser.add_argument(
        '--output', '-o',
        type=str,
        default=None,
        help='Output file (default: stdout)'
    )

    args = parser.parse_args()

    # Get diff content
    if args.input == '-':
        diff_text = sys.stdin.read()
    elif args.input:
        with open(args.input, 'r', encoding='utf-8') as f:
            diff_text = f.read()
    else:
        diff_text = get_git_diff(staged=args.staged)

    if not diff_text.strip():
        print("No diff content to process.")
        return

    # Process
    summarizer = DiffSummarizer()
    summarizer.parse_diff(diff_text)
    summary = summarizer.generate_summary()

    # Output
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(summary)
        print(f"Summary written to {args.output}")
    else:
        print(summary)


if __name__ == '__main__':
    main()
