"""Local executable verification for H2: sandboxed timing (V1) and bounded Tier-2 differential checks (V2).

Everything here is deployable at run time: it reads only the public statement text, candidate bytes and
live telemetry. No task IDs, difficulty labels, hidden verdicts or archive signals are used.

* ``parse_constraints`` reads numeric bounds from the *Constraints* section only (never from samples).
* ``infer_grammar`` recognizes AtCoder-style deterministic input grammars and abstains, with a reason, when
  anything about the statement is uncertain. Every generated input is re-validated against the parsed
  constraint model and re-parsed with the grammar before it is used.
* ``run_timing_verification`` (V1) times a candidate on synthesized high-work inputs inside a network-less
  container, excluding container start-up, against a 2 s cap.
* ``run_tier2_diff_verification`` (V2) compares the first candidate with an independent second local sample
  on eight deterministic small/boundary inputs and also requires V1 to accept the first candidate.
"""
from __future__ import annotations

import ast
import base64
import hashlib
import json
import math
import random
import re
import subprocess
import time
import zlib
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Callable

SCHEMA = 'csc2108-h2-verify-local-v1'
SANDBOX_IMAGE = 'python:3.11-slim-bookworm'
SANDBOX_MEMORY = '1g'
TIMING_CAP_SECONDS = 2.0
TIER2_TOKEN_RANGE = (513, 1024)
TIER2_DIFF_CAP_SECONDS = 5.0
DIFF_INPUT_COUNT = 8
ATTEMPT2_SEED_OFFSET = 10007
# `max_seconds` is the local *coding clock* (agent-session time from the first model query to the last turn; it
# excludes runtime verification, judge container start/stop and sandbox startup). `outer_wall_seconds` is a separate,
# looser safety cap on the whole attempt (setup and teardown included) so Docker latency can never kill a fast attempt.
ATTEMPT2_LIMITS = {'max_actions': 3, 'max_seconds': 15.0, 'max_first_tokens': 1024, 'repairs': 0,
                   'outer_wall_seconds': 45.0}
TRIGGER_MIN_CONSTRAINT = 10 ** 4
TRIGGER_MIN_PRODUCT = 10 ** 6
SINGLE_LOOP_MIN_BOUND = 10 ** 6
OUTPUT_CAP_BYTES = 4_000_000
INT_DIGIT_LIMIT = 100_000


# --------------------------------------------------------------------------------------------------
# Statement sections
# --------------------------------------------------------------------------------------------------

_HEADER = re.compile(r'^\s*(?:#{1,6}\s*)?(Problem Statement|Input|Output|Constraints|Sample Input \d+|'
                     r'Sample Output \d+|Submission|Notes?|Scoring|Subtasks?|Partial Score)\s*$')


def split_sections(statement: str) -> dict:
    """Split an AtCoder-style public statement into labelled blocks."""
    text = statement.replace('\r\n', '\n').replace('\r', '\n')
    sections: dict[str, str] = {}
    samples_in: list[str] = []
    samples_out: list[str] = []
    label, buffer = 'statement', []

    def flush():
        body = '\n'.join(buffer)
        if label.startswith('Sample Input'):
            samples_in.append(body.strip('\n') + '\n')
        elif label.startswith('Sample Output'):
            samples_out.append(body.strip('\n') + '\n')
        else:
            sections[label.lower()] = sections.get(label.lower(), '') + body

    for line in text.split('\n'):
        match = _HEADER.match(line)
        if match:
            flush()
            label, buffer = match.group(1), []
        else:
            buffer.append(line)
    flush()
    return {'statement': sections.get('statement', ''), 'input': sections.get('input', ''),
            'output': sections.get('output', ''), 'constraints': sections.get('constraints', ''),
            'samples_in': samples_in, 'samples_out': samples_out}


_UNSUPPORTED_PHRASES = (
    (r'\binteractive\b', 'interactive'), (r'\bflush\b', 'interactive'), (r'\bspecial judge\b', 'special_judge'),
    (r'\bchecker\b', 'special_judge'),
    (r'\brelative error\b', 'float_tolerance'), (r'\babsolute error\b', 'float_tolerance'),
    (r'\babsolute or relative\b', 'float_tolerance'), (r'\bdecimal places?\b', 'float_output'),
    (r'\bfloating[- ]point\b', 'float_output'), (r'\breal number\b', 'float_output'),
    (r'\bprint any\b', 'multi_answer'), (r'\boutput any\b', 'multi_answer'), (r'\bany valid\b', 'multi_answer'),
    (r'\bany of them\b', 'multi_answer'), (r'\bany one of\b', 'multi_answer'), (r'\bany such\b', 'multi_answer'),
    (r'\bif there are multiple\b', 'multi_answer'), (r'\bmultiple (?:solutions|answers|possible)\b', 'multi_answer'),
    (r'\bin any order\b', 'multi_answer'), (r'\bmay be printed in any\b', 'multi_answer'),
    (r'\bwill be (?:accepted|judged correct)\b', 'multi_answer'), (r'\bare accepted\b', 'multi_answer'),
    (r'\bany (?:order|permutation|sequence|string|solution)\b', 'multi_answer'),
)


def detect_unsupported_statement(statement: str, *, allow_multi_answer: bool = False) -> str | None:
    """Fail-closed: return a reason if the statement may accept several outputs or needs a special judge."""
    sections = split_sections(statement)
    narrative = ' '.join((sections['statement'], sections['output'])).lower()
    narrative = re.sub(r'\s+', ' ', narrative)
    for pattern, reason in _UNSUPPORTED_PHRASES:
        if allow_multi_answer and reason != 'interactive':
            continue
        found = re.search(pattern, narrative)
        if found:
            return f'{reason}: "{found.group(0)}"'
    return None


# --------------------------------------------------------------------------------------------------
# LaTeX-ish arithmetic: tokenizer, parser, safe evaluator
# --------------------------------------------------------------------------------------------------

_NAME = re.compile(r'[A-Za-z]+(?:\s*_\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?')
_NUMBER = re.compile(r'\d+')
_FUNCS = {'min': min, 'max': max}


class ExprError(ValueError):
    pass


@dataclass(frozen=True)
class Ref:
    """A reference to a statement variable, with an optional raw subscript."""
    base: str
    sub: str | None = None


def _clean_expr(src: str) -> str:
    text = src
    for _ in range(6):
        new = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'((\1)//(\2))', text)
        if new == text:
            break
        text = new
    text = re.sub(r'\\(?:left|right)\s*', '', text)
    text = re.sub(r'\\(?:times|cdot)', '*', text)
    text = text.replace('×', '*').replace('−', '-')
    text = re.sub(r'\\[ ,;!:]', ' ', text)
    text = re.sub(r'\\(min|max)\b', r'\1', text)
    text = re.sub(r'\^\s*\{([^{}]*)\}', r'**(\1)', text)
    text = re.sub(r'\^\s*([0-9A-Za-z])', r'**\1', text)
    return text.strip()


def _tokenize_expr(src: str) -> list:
    text = _clean_expr(src)
    tokens, pos = [], 0
    while pos < len(text):
        char = text[pos]
        if char.isspace():
            pos += 1
            continue
        match = _NUMBER.match(text, pos)
        if match:
            tokens.append(('num', int(match.group(0))))
            pos = match.end()
            continue
        match = _NAME.match(text, pos)
        if match:
            raw = re.sub(r'\s+', '', match.group(0))
            base, _, sub = raw.partition('_')
            sub = sub[1:-1] if sub.startswith('{') else (sub or None)
            if base in _FUNCS:
                tokens.append(('func', base))
            else:
                tokens.append(('ref', Ref(base, sub.replace(' ', '') if sub else None)))
            pos = match.end()
            continue
        if text.startswith('**', pos):
            tokens.append(('op', '**'))
            pos += 2
            continue
        if text.startswith('//', pos):
            tokens.append(('op', '//'))
            pos += 2
            continue
        if char in '+-*(),/':
            tokens.append(('op', char))
            pos += 1
            continue
        raise ExprError(f'unsupported character {char!r} in {src!r}')
    return tokens


class _ExprParser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.pos += 1
        return token

    def parse(self):
        node = self.add()
        if self.pos != len(self.tokens):
            raise ExprError('trailing tokens')
        return node

    def add(self):
        node = self.mul()
        while self.peek() in (('op', '+'), ('op', '-')):
            op = self.take()[1]
            node = ('bin', op, node, self.mul())
        return node

    def _starts_operand(self):
        kind, value = self.peek()
        return kind in ('num', 'ref', 'func') or (kind == 'op' and value == '(')

    def mul(self):
        node = self.unary()
        while True:
            kind, value = self.peek()
            if kind == 'op' and value in ('*', '//', '/'):
                self.take()
                node = ('bin', '//' if value == '/' else value, node, self.unary())
            elif self._starts_operand():
                node = ('bin', '*', node, self.unary())   # implicit multiplication: 2N, N(N-1)
            else:
                return node

    def unary(self):
        if self.peek() in (('op', '-'), ('op', '+')):
            op = self.take()[1]
            operand = self.unary()
            return ('neg', operand) if op == '-' else operand
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek() == ('op', '**'):
            self.take()
            return ('bin', '**', base, self.unary())
        return base

    def atom(self):
        kind, value = self.take()
        if kind == 'num':
            return ('num', value)
        if kind == 'ref':
            return ('ref', value)
        if kind == 'func':
            if self.take() != ('op', '('):
                raise ExprError('function call expected')
            args = [self.add()]
            while self.peek() == ('op', ','):
                self.take()
                args.append(self.add())
            if self.take() != ('op', ')'):
                raise ExprError('missing )')
            return ('call', value, args)
        if (kind, value) == ('op', '('):
            node = self.add()
            if self.take() != ('op', ')'):
                raise ExprError('missing )')
            return node
        raise ExprError('unexpected token')


def parse_expr(src: str):
    """Parse a LaTeX-style arithmetic expression into a small tree, or raise ExprError."""
    tokens = _tokenize_expr(src)
    if not tokens:
        raise ExprError('empty expression')
    return _ExprParser(tokens).parse()


def expr_refs(node) -> list[Ref]:
    kind = node[0]
    if kind == 'ref':
        return [node[1]]
    if kind == 'bin':
        return expr_refs(node[2]) + expr_refs(node[3])
    if kind == 'neg':
        return expr_refs(node[1])
    if kind == 'call':
        return [ref for arg in node[2] for ref in expr_refs(arg)]
    return []


def eval_expr(node, resolve: Callable[[Ref], int]) -> int:
    """Evaluate an expression tree. ``resolve`` maps a Ref to an int or raises KeyError/ExprError."""
    kind = node[0]
    if kind == 'num':
        return node[1]
    if kind == 'ref':
        return resolve(node[1])
    if kind == 'neg':
        return -eval_expr(node[1], resolve)
    if kind == 'call':
        return _FUNCS[node[1]](*(eval_expr(arg, resolve) for arg in node[2]))
    op, left, right = node[1], eval_expr(node[2], resolve), eval_expr(node[3], resolve)
    if op == '+':
        return left + right
    if op == '-':
        return left - right
    if op == '*':
        return left * right
    if op == '//':
        if right == 0:
            raise ExprError('division by zero')
        return left // right
    if op == '**':
        if right < 0 or right > 256 or abs(left) > 10 ** 6:
            raise ExprError('exponent out of range')
        return left ** right
    raise ExprError(f'unsupported operator {op}')


def const_value(src: str) -> int | None:
    """Evaluate a variable-free expression such as ``2 \\times 10^{5}``."""
    try:
        tree = parse_expr(src)
        if expr_refs(tree):
            return None
        return eval_expr(tree, lambda ref: (_ for _ in ()).throw(KeyError(ref)))
    except (ExprError, KeyError, ZeroDivisionError, RecursionError):
        return None


# --------------------------------------------------------------------------------------------------
# Constraints-only numeric bounds (no sample output contamination)
# --------------------------------------------------------------------------------------------------

_REL = re.compile(r'\\leqslant|\\leq|\\le(?![a-zA-Z])|\\geqslant|\\geq|\\ge(?![a-zA-Z])|\\neq|\\ne(?![a-zA-Z])|'
                  r'\\lt(?![a-zA-Z])|\\gt(?![a-zA-Z])|≤|≥|≠|<|>|=')
_REL_NORM = {'\\leqslant': '<=', '\\leq': '<=', '\\le': '<=', '≤': '<=', '\\geqslant': '>=', '\\geq': '>=',
             '\\ge': '>=', '≥': '>=', '\\neq': '!=', '\\ne': '!=', '≠': '!=', '\\lt': '<', '<': '<',
             '\\gt': '>', '>': '>', '=': '='}
_INDEX_RANGE = re.compile(r'\\?\s*\(\s*1\s*(?:\\leqslant|\\leq|\\le(?![a-zA-Z])|≤|<|\\lt)\s*[ijkl]\b[^()]*\)\s*\.?\s*$')
_POWER_TIMES = re.compile(r'(\d+)\s*(?:\\times|\\cdot|\*|×)\s*10\s*\^\s*\{?\s*(\d+)\s*\}?')
_POWER = re.compile(r'(\d+)\s*\^\s*\{?\s*(\d+)\s*\}?')
_PLAIN = re.compile(r'(?<![\w.])\d+(?![\w.])')
_ELLIPSIS = re.compile(r'\\(?:ldots|cdots|dots[a-z]?|ldotp)|\.\.\.|…')
SIZE_NAMES = ('N', 'M', 'H', 'W', 'Q', 'L', 'K', 'T', 'D')


def constraint_lines(constraints_text: str) -> list[str]:
    lines = []
    for raw in constraints_text.replace('\r', '').split('\n'):
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r'^[-*•]\s*', '', line).strip()
        if line:
            lines.append(line)
    return lines


def _numbers_in(text: str) -> list[int]:
    values, spans = [], []
    for pattern, builder in ((_POWER_TIMES, lambda m: int(m.group(1)) * 10 ** int(m.group(2))),
                             (_POWER, lambda m: int(m.group(1)) ** int(m.group(2)) if int(m.group(2)) <= 200 else 0)):
        for match in pattern.finditer(text):
            if any(s <= match.start() < e for s, e in spans):
                continue
            spans.append(match.span())
            values.append(builder(match))
    for match in _PLAIN.finditer(text):
        if not any(s <= match.start() < e for s, e in spans) and len(match.group(0)) <= 40:
            values.append(int(match.group(0)))
    return values


@dataclass
class ConstraintInfo:
    max_constraint: int = 0
    max_constraint_log10: float = 0.0
    var_upper: dict = field(default_factory=dict)
    max_n: int = 0
    max_m: int = 0
    lines: int = 0


def parse_constraints(statement: str) -> ConstraintInfo:
    """Numeric bounds from the Constraints section only. Sample inputs and outputs are never read."""
    sections = split_sections(statement)
    info = ConstraintInfo()
    lines = constraint_lines(sections['constraints'])
    info.lines = len(lines)
    for line in lines:
        body = _INDEX_RANGE.sub('', line)
        info.max_constraint = max([info.max_constraint, *_numbers_in(body)])
        for lhs, op, rhs in _atomic_bounds(body):
            value = const_value(rhs)
            if value is not None and op in ('<=', '<'):
                info.var_upper[lhs] = max(info.var_upper.get(lhs, 0), value)
            value = const_value(lhs)
            if value is not None and op in ('>=', '>'):
                info.var_upper[rhs] = max(info.var_upper.get(rhs, 0), value)
    info.max_constraint_log10 = round(math.log10(info.max_constraint), 2) if info.max_constraint > 0 else 0.0
    sizes = sorted((info.var_upper.get(name, 0) for name in SIZE_NAMES), reverse=True)
    info.max_n = sizes[0] if sizes else 0
    info.max_m = sizes[1] if len(sizes) > 1 and sizes[1] else 1
    return info


def _atomic_bounds(line: str):
    """Yield (variable-base, op, constant-source) triples with a bare variable on the left or right."""
    for clause in _split_clauses(line):
        pieces = _REL.split(clause)
        ops = [_REL_NORM[m.group(0)] for m in _REL.finditer(clause)]
        for index, op in enumerate(ops):
            for left in _subjects(pieces[index]):
                for right in _subjects(pieces[index + 1]):
                    lbase, rbase = _bare_base(left), _bare_base(right)
                    if lbase and not rbase:
                        yield lbase, op, right
                    elif rbase and not lbase:
                        yield left, op, rbase


def _bare_base(piece: str) -> str | None:
    match = re.fullmatch(r'\s*([A-Za-z]+)(?:\s*_\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?\s*', piece)
    return match.group(1) if match else None


def _split_clauses(line: str) -> list[str]:
    """Split ``1 \\le a \\le N,1 \\le b \\le N`` into clauses at commas followed by a number."""
    clauses, depth, start, seen_rel = [], 0, 0, False
    index = 0
    while index < len(line):
        char = line[index]
        if char in '({[':
            depth += 1
        elif char in ')}]':
            depth -= 1
        elif depth == 0 and _REL.match(line, index):
            seen_rel = True
        elif char == ',' and depth == 0 and seen_rel and re.match(r'\s*-?\s*\d', line[index + 1:]):
            clauses.append(line[start:index])
            start, seen_rel = index + 1, False
        index += 1
    clauses.append(line[start:])
    return [clause for clause in clauses if clause.strip()]


def _subjects(piece: str) -> list[str]:
    """Split a comma-separated subject list at depth zero."""
    parts, depth, start = [], 0, 0
    for index, char in enumerate(piece):
        if char in '({[':
            depth += 1
        elif char in ')}]':
            depth -= 1
        elif char == ',' and depth == 0:
            parts.append(piece[start:index])
            start = index + 1
    parts.append(piece[start:])
    return [part.strip() for part in parts if part.strip()]


# --------------------------------------------------------------------------------------------------
# Grammar and constraint model
# --------------------------------------------------------------------------------------------------

class GrammarError(ValueError):
    pass


@dataclass
class ScalarsLine:
    names: list


@dataclass
class ArrayLine:
    name: str
    length: str


@dataclass
class RowsBlock:
    fields: list
    count: str


@dataclass
class GridBlock:
    name: str
    rows: str
    cols: str


@dataclass
class CasesBlock:
    count: str
    body: list = field(default_factory=list)


@dataclass
class StrSpec:
    alphabet: str | None = None
    length_min: str | None = None
    length_max: str | None = None   # equal to length_min for fixed lengths


@dataclass
class Rel:
    lhs: Any
    op: str
    rhs: Any
    src: str


@dataclass
class Model:
    nodes: list
    kinds: dict                 # name -> 'int' | 'str'
    arrays: dict                # name -> (node kind, owner)  (array lines and row fields)
    scalars: list
    rels: list = field(default_factory=list)
    distinct: set = field(default_factory=set)
    distinct_rows: list = field(default_factory=list)
    str_specs: dict = field(default_factory=dict)
    choices: dict = field(default_factory=dict)
    sum_caps: list = field(default_factory=list)
    flags: set = field(default_factory=set)
    unrecognized: list = field(default_factory=list)
    size_vars: set = field(default_factory=set)
    cases: bool = False


_IDENT = re.compile(r'^([A-Za-z]+)(?:_(\{[^{}]*\}|[A-Za-z0-9]+))?$')


def _norm_format_line(line: str) -> str:
    text = line.strip()
    text = re.sub(r'\\(?:text|mathrm|mathit|textrm)\{([^{}]*)\}', r'\1', text)
    text = re.sub(r'\s*_\s*', '_', text)
    text = re.sub(r'_\{([^{}]*)\}', lambda m: '_{' + re.sub(r'\s+', '', m.group(1)) + '}', text)
    text = _ELLIPSIS.sub(' … ', text)
    return text.strip()


def _is_prose(line: str) -> bool:
    stripped = re.sub(r'\\[A-Za-z]+', '', line)
    return bool(re.search(r'[A-Za-z]{3,}\s+[A-Za-z]{2,}', stripped))


def _tokens(line: str) -> list:
    """Return [('var', base, sub)] / [('ell',)] / [('vdots',)] tokens, or raise GrammarError."""
    out = []
    for token in line.split():
        if token == '…':
            out.append(('ell',))
        elif token == '\\vdots':
            out.append(('vdots',))
        else:
            match = _IDENT.match(token)
            if not match:
                raise GrammarError(f'unsupported format token {token!r}')
            sub = match.group(2)
            if sub and sub.startswith('{'):
                sub = sub[1:-1]
            out.append(('var', match.group(1), sub))
    return out


def _is_number(sub) -> bool:
    return sub is not None and sub.isdigit()


def _split_blocks(section: str):
    """Return [(prose_lines, format_lines)] blocks from the Input section."""
    blocks, prose, fmt = [], [], []
    for raw in section.replace('\r', '').split('\n'):
        line = raw.strip()
        if not line:
            if fmt:
                blocks.append((prose, fmt))
                prose, fmt = [], []
            continue
        if _is_prose(line):
            if fmt:
                blocks.append((prose, fmt))
                prose, fmt = [], []
            prose.append(line)
        else:
            fmt.append(_norm_format_line(line))
    if fmt or prose:
        blocks.append((prose, fmt))
    return blocks


_GRID_FIRST = re.compile(r'^([A-Za-z]+)_\{1,1\}')
_GRID_LAST = re.compile(r'([A-Za-z]+)_\{([A-Za-z0-9]+),([A-Za-z0-9]+)\}\s*$')


def _parse_format_lines(lines: list) -> list:
    nodes, index = [], 0
    while index < len(lines):
        line = lines[index]
        grid = _GRID_FIRST.match(line)
        if grid:
            name, end = grid.group(1), index
            while end < len(lines):
                current = lines[end]
                if current != '\\vdots' and not current.startswith(name + '_{'):
                    break
                end += 1
                found = _GRID_LAST.search(current)
                if current != '\\vdots' and found and not _is_number(found.group(2)):
                    break
            last = _GRID_LAST.search(lines[end - 1])
            if not last or last.group(1) != name or _is_number(last.group(2)):
                raise GrammarError('unrecognized grid block')
            nodes.append(GridBlock(name, last.group(2), last.group(3)))
            index = end
            continue
        tokens = _tokens(line)
        if not tokens:
            index += 1
            continue
        kinds = {token[0] for token in tokens}
        if kinds == {'vdots'}:
            raise GrammarError('dangling vertical ellipsis')
        if 'ell' in kinds:
            variables = [t for t in tokens if t[0] == 'var']
            if (len(variables) < 2 or tokens[0][0] != 'var' or tokens[-1][0] != 'var'
                    or len({t[1] for t in variables}) != 1 or tokens[0][2] != '1' or _is_number(tokens[-1][2])
                    or tokens[-1][2] is None):
                raise GrammarError('unrecognized array line')
            nodes.append(ArrayLine(tokens[0][1], tokens[-1][2]))
            index += 1
            continue
        if not all(t[0] == 'var' for t in tokens):
            raise GrammarError('mixed format line')
        subs = [t[2] for t in tokens]
        if all(sub is None for sub in subs):
            nodes.append(ScalarsLine([t[1] for t in tokens]))
            index += 1
            continue
        bases = [t[1] for t in tokens]
        if len(set(bases)) == 1 and all(_is_number(s) for s in subs) and subs == [str(k + 1) for k in range(len(subs))]:
            if index + 1 < len(lines) and lines[index + 1] == '\\vdots':
                pass   # a one-field row block that starts like an array; handled below
            elif len(tokens) >= 2:
                nodes.append(ArrayLine(bases[0], str(len(tokens))))
                index += 1
                continue
        if all(s == '1' for s in subs):
            end, count = index + 1, None
            while end < len(lines):
                current = lines[end]
                if current == '\\vdots':
                    end += 1
                    continue
                row = _tokens(current)
                if [t[1] for t in row if t[0] == 'var'] != bases or any(t[0] != 'var' for t in row):
                    raise GrammarError('rows block fields differ')
                row_sub = {t[2] for t in row}
                if len(row_sub) != 1:
                    raise GrammarError('rows block subscripts differ')
                sub = next(iter(row_sub))
                end += 1
                if sub is None or _is_number(sub):
                    continue
                count = sub
                break
            if count is None:
                raise GrammarError('rows block count not found')
            nodes.append(RowsBlock(bases, count))
            index = end
            continue
        raise GrammarError(f'unrecognized format line {line!r}')
    return nodes


# --------------------------------------------------------------------------------------------------
# Constraint model
# --------------------------------------------------------------------------------------------------

_INDEX_LETTERS = ('i', 'j', 'k', 'l')
_BOILERPLATE = re.compile(
    r'^(?:all (?:the )?(?:input )?(?:values|numbers)(?: in (?:the )?input)? (?:are|is) integers?|'
    r'[\w{},\\() ]+?(?: and [\w{},\\() ]+?)? (?:is|are) (?:an )?integers?|'
    r'all input values are integers?)\.?$', re.I)
_STRING_WORDS = re.compile(r'string|consist|letter|character|digit', re.I)
_STR_FORBIDDEN = re.compile(r'\b(?:first|second|last|at least|at most|exactly|valid|contains?|does not|different|'
                            r'distinct|sorted|increasing|palindrome|subsequent|equal|same)\b', re.I)


def _model_from_nodes(nodes: list) -> Model:
    kinds, arrays, scalars = {}, {}, []

    def walk(items, scope):
        for node in items:
            if isinstance(node, ScalarsLine):
                for name in node.names:
                    kinds.setdefault(name, 'int')
                    scalars.append(name)
            elif isinstance(node, ArrayLine):
                kinds.setdefault(node.name, 'int')
                arrays[node.name] = ('array', scope)
            elif isinstance(node, RowsBlock):
                for name in node.fields:
                    kinds.setdefault(name, 'int')
                    arrays[name] = ('row', scope)
            elif isinstance(node, GridBlock):
                kinds[node.name] = 'str'
                arrays[node.name] = ('grid', scope)
            elif isinstance(node, CasesBlock):
                walk(node.body, 'case')

    walk(nodes, 'outer')
    model = Model(nodes=nodes, kinds=kinds, arrays=arrays, scalars=scalars)
    model.cases = any(isinstance(node, CasesBlock) for node in nodes)
    return model


def _all_nodes(nodes):
    for node in nodes:
        yield node
        if isinstance(node, CasesBlock):
            yield from _all_nodes(node.body)


def _find_names(text: str, declared) -> list:
    found = []
    for match in re.finditer(r'(?<![A-Za-z\\])([A-Za-z]+)(?:_\{?[A-Za-z0-9,\s]*\}?)?', text):
        base = match.group(1)
        if base in declared and base not in found:
            found.append(base)
    return found


def _alphabet_from(text: str) -> str | None:
    text = text.strip()
    text = re.sub(r'^(?:either|only)\s+', '', text, flags=re.I)
    chars = []
    for piece in re.split(r'\s*,\s*(?:or\s+|and\s+)?|\s+or\s+|\s+and\s+', text):
        piece = piece.strip().strip('`\'"')
        if not piece:
            continue
        low = piece.lower()
        if 'lowercase english' in low:
            chars.extend('abcdefghijklmnopqrstuvwxyz')
        elif 'uppercase english' in low:
            chars.extend('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
        elif low in ('digits', 'a digit', 'digit'):
            chars.extend('0123456789')
        elif len(piece) == 1:
            chars.append(piece)
        else:
            return None
    return ''.join(dict.fromkeys(chars)) or None


def _parse_string_line(line: str, model: Model) -> bool:
    declared = set(model.kinds)
    if _STR_FORBIDDEN.search(line):
        return False
    body = re.sub(r'(?<=[A-Za-z0-9)\]}])\.$', '', _INDEX_RANGE.sub('', line).strip()).strip()
    split = re.search(r'\s(?:is|are|consists|consist)\s', ' ' + body + ' ')
    if not split:
        return False
    subject = (' ' + body + ' ')[:split.start()].strip()
    predicate = (' ' + body + ' ')[split.end():].strip()
    verb = split.group(0).strip()
    names = _find_names(subject, declared)
    if not names:
        return False
    alphabet, length_min, length_max = None, None, None
    pred = predicate
    match = re.search(r'(?:with )?length between\s+(.+?)\s+and\s+(.+?)(?:,?\s*inclusive)?(?=$|\s+consisting|,)', pred)
    if match:
        length_min, length_max = match.group(1).strip(), match.group(2).strip()
        pred = pred[:match.start()] + pred[match.end():]
    else:
        match = re.search(r'(?:of )?length\s+((?:\\?[A-Za-z0-9_{}\\^ ]|\\times)+?)(?=\s+consisting|,|$)', pred)
        if match and match.group(1).strip() not in ('between',):
            length_min = length_max = match.group(1).strip()
            pred = pred[:match.start()] + pred[match.end():]
        else:
            match = re.search(r'(\d+)-character', pred)
            if match:
                length_min = length_max = match.group(1)
                pred = pred[:match.start()] + pred[match.end():]
    pred = re.sub(r'(?<=[A-Za-z0-9)\]}])\.$', '', pred.strip(' ,')).strip()
    pred = re.sub(r'^(?:an?|the)\s+', '', pred)
    consisting = re.search(r'consist(?:s|ing)? of\s+(.+)$', pred)
    if consisting:
        alphabet = _alphabet_from(consisting.group(1))
    elif verb in ('consists', 'consist'):
        return False
    elif re.search(r'(?:uppercase|lowercase) English', pred) or pred.startswith('digits'):
        alphabet = _alphabet_from(re.sub(r'\s*(?:strings?|letters?)$', '', pred).strip() + ' letters')
        if alphabet is None:
            alphabet = _alphabet_from(pred)
    elif re.search(r'^(?:either\s+)?(?:\S.*)$', pred) and 'string' not in pred:
        alphabet = _alphabet_from(pred)
    if alphabet is None and length_min is None:
        return False
    for name in names:
        spec = model.str_specs.setdefault(name, StrSpec())
        spec.alphabet = alphabet or spec.alphabet
        spec.length_min = length_min or spec.length_min
        spec.length_max = length_max or spec.length_max
        model.kinds[name] = 'str'
    return True


def _add_chain(model: Model, clause: str, src: str) -> bool:
    pieces = _REL.split(clause)
    ops = [_REL_NORM[m.group(0)] for m in _REL.finditer(clause)]
    if not ops:
        return False
    elements = [_subjects(piece) for piece in pieces]
    # Handle ellipsis chains such as ``T_1 < T_2 < \dots < T_N``.
    for index, subjects in enumerate(elements):
        if any(_ELLIPSIS.search(item) for item in subjects):
            if index == 0 or index + 1 >= len(elements) or len(subjects) != 1:
                return False
            left, right = elements[index - 1], elements[index + 1]
            if len(left) != 1 or len(right) != 1:
                return False
            base_l, base_r = _bare_base(left[0]), _bare_base(right[0])
            if not base_l or base_l != base_r or ops[index - 1] not in ('<', '<=') or ops[index - 1] != ops[index]:
                return False
            ref = Ref(base_l, 'i')
            model.rels.append(Rel(('ref', ref), ops[index - 1], ('ref', Ref(base_l, 'i+1')), src))
            generic = [f'{base_l}_i']
            elements[index - 1], elements[index + 1] = generic, generic
            ops = ops[:index - 1] + ['<skip>'] + ops[index + 1:]
            elements[index] = []
            break
    try:
        for index, op in enumerate(ops):
            if op == '<skip>' or not elements[index] or not elements[index + 1]:
                continue
            if op == '<=' and index > 0 and ops[index - 1] == '<skip>':
                pass
            for left in elements[index]:
                for right in elements[index + 1]:
                    model.rels.append(Rel(parse_expr(left), op, parse_expr(right), src))
    except ExprError:
        return False
    return True


def _normalize_rel(rel: Rel):
    if rel.op == '>=':
        return Rel(rel.rhs, '<=', rel.lhs, rel.src)
    if rel.op == '>':
        return Rel(rel.rhs, '<', rel.lhs, rel.src)
    return rel


def _parse_constraint_line(model: Model, raw: str):
    line = re.sub(r'(?<=[A-Za-z0-9)\]}])\.$', '', raw.strip()).strip()
    declared = set(model.kinds)
    if not line:
        return
    if _BOILERPLATE.match(line) and not _STRING_WORDS.search(line):
        return
    match = re.fullmatch(r'\|\s*([A-Za-z]+)\s*\|\s*=\s*(.+)', line)
    if match and match.group(1) in declared:
        spec = model.str_specs.setdefault(match.group(1), StrSpec())
        spec.length_min = spec.length_max = match.group(2).strip()
        model.kinds[match.group(1)] = 'str'
        return
    match = re.fullmatch(r'the sum of ([A-Za-z]+) over all test cases is at most (.+)', line, re.I)
    if match and match.group(1) in declared:
        model.sum_caps.append((match.group(1), match.group(2).strip()))
        return
    low = line.lower()
    if 'distinct' in low:
        match = re.search(r'(?:elements|values) of ([A-Za-z]+)', line) or re.match(r'([A-Za-z]+)_i\b', line) \
            or re.match(r'([A-Za-z]+)\s+(?:are|is)\s+distinct', line)
        if match and match.group(1) in model.arrays and re.fullmatch(
                r'(?:the )?(?:elements|values) of [A-Za-z]+(?:_i)?(?: \(?[^)]*\)?)? (?:are|is) (?:pairwise )?distinct|'
                r'[A-Za-z]+(?:_i)?\s+(?:are|is) (?:pairwise )?distinct', line, re.I):
            model.distinct.add(match.group(1))
            return
    if re.fullmatch(r'the given graph is (?:a |an )?(?:simple|undirected tree|tree|simple undirected graph)', low):
        if 'tree' in low:
            model.flags.update({'tree', 'simple'})
        else:
            model.flags.add('simple')
        return
    if re.fullmatch(r'the given graph does not contain multi-?edges?', low):
        model.flags.add('no_multi')
        return
    if re.fullmatch(r'the given graph does not contain self-?loops?', low):
        model.flags.add('no_loops')
        return
    pair = re.fullmatch(r'\(\s*([A-Za-z])_([A-Za-z])\s*,\s*([A-Za-z])_\2\s*\)\s*(?:\\neq|\\ne|≠)\s*'
                        r'\(\s*\1_([A-Za-z])\s*,\s*\3_\4\s*\)(?:\s*\\?\s*\(.*\))?', line)
    if pair and pair.group(1) in model.arrays and pair.group(3) in model.arrays:
        model.distinct_rows.append((pair.group(1), pair.group(3)))
        return
    match = re.fullmatch(r'(.+?)\s+(?:is|are)\s+(?:between|an integer between)\s+(.+?)\s+and\s+(.+?)(?:,?\s*inclusive)?', line)
    if match and not _STRING_WORDS.search(line):
        names = _find_names(match.group(1), declared)
        if names:
            for name in names:
                sub = 'i' if name in model.arrays else None
                for lo, hi in ((match.group(2), None), (None, match.group(3))):
                    ref = ('ref', Ref(name, sub))
                    if lo is not None:
                        model.rels.append(Rel(parse_expr(lo), '<=', ref, line))
                    else:
                        model.rels.append(Rel(ref, '<=', parse_expr(hi), line))
            return
    # string alphabets / lengths
    if (_STRING_WORDS.search(line) or re.search(r'_\{[ij],[ij]\}', line)
            or re.search(r'\bis (?:either )?\S+(?:, \S+)*,? or \S+$', line)) and \
            not re.search(r'\\leq?|\\le\b|\\neq', line):
        if _parse_string_line(line, model):
            return
    match = re.fullmatch(r'(?:each of )?(.+?)\s+(?:is|are)\s+(?:one of\s+)?([A-Za-z0-9]+(?:,\s*[A-Za-z0-9]+)*,?\s*(?:or\s+)?[A-Za-z0-9]+)', line, re.I)
    if match and not _STRING_WORDS.search(line) and 'integer' not in low:
        names = _find_names(match.group(1), declared)
        words = [w for w in re.split(r'\s*,\s*|\s+or\s+', match.group(2)) if w]
        if names and len(words) >= 2 and all(re.fullmatch(r'[A-Za-z0-9]+', w) for w in words):
            for name in names:
                model.choices[name] = words
                model.kinds[name] = 'str'
            return
    # numeric relations
    stripped = _INDEX_RANGE.sub('', line).strip()
    prose = re.sub(r'\\[A-Za-z]+', '', stripped)
    prose = re.sub(r'[A-Za-z]_\{[^{}]*\}', '', prose)
    if _REL.search(stripped) and not re.search(r'[a-z]{3,}', re.sub(r'\b(?:min|max|frac)\b', '', prose)):
        ok = True
        for clause in _split_clauses(stripped):
            ok = _add_chain(model, clause, line) and ok
        if ok:
            return
    model.unrecognized.append(line)


def _validate_refs(model: Model):
    declared = set(model.kinds)
    kept = []
    for rel in model.rels:
        bad = [ref for ref in expr_refs(rel.lhs) + expr_refs(rel.rhs)
               if ref.base not in declared and not (ref.base in _INDEX_LETTERS and ref.sub is None)]
        if bad:
            model.unrecognized.append(f'undeclared symbol {bad[0].base!r} in: {rel.src}')
        elif any(model.kinds.get(ref.base) == 'str' for ref in expr_refs(rel.lhs) + expr_refs(rel.rhs)):
            model.unrecognized.append(f'relation over string variable: {rel.src}')
        else:
            kept.append(_normalize_rel(rel))
    model.rels = kept


def build_model(statement: str) -> Model:
    """Parse the Input and Constraints sections into a grammar plus constraint model (or raise GrammarError)."""
    sections = split_sections(statement)
    blocks = _split_blocks(sections['input'])
    blocks = [(prose, fmt) for prose, fmt in blocks if fmt]
    if not blocks:
        raise GrammarError('no_input_format')
    nodes = _parse_format_lines(blocks[0][1])
    case_nodes = [node for node in nodes if isinstance(node, RowsBlock) and node.fields == ['case']]
    if case_nodes:
        if len(blocks) != 2 or len(case_nodes) != 1:
            raise GrammarError('unrecognized_multi_testcase_format')
        body = _parse_format_lines(blocks[1][1])
        if any(isinstance(node, CasesBlock) or (isinstance(node, RowsBlock) and node.fields == ['case'])
               for node in body):
            raise GrammarError('nested_testcases')
        nodes = [CasesBlock(node.count, body) if node is case_nodes[0] else node for node in nodes]
    elif len(blocks) != 1:
        raise GrammarError('multiple_input_formats')
    if not nodes:
        raise GrammarError('empty_input_grammar')
    model = _model_from_nodes(nodes)
    if len(model.kinds) != len(set(model.scalars) | set(model.arrays)):
        raise GrammarError('inconsistent_variable_declarations')
    if set(model.scalars) & set(model.arrays):
        raise GrammarError('scalar_and_array_share_a_name')
    for line in constraint_lines(sections['constraints']):
        _parse_constraint_line(model, line)
    _validate_refs(model)
    for node in _all_nodes(nodes):
        exprs = []
        if isinstance(node, ArrayLine):
            exprs = [node.length]
        elif isinstance(node, RowsBlock):
            exprs = [node.count]
        elif isinstance(node, GridBlock):
            exprs = [node.rows, node.cols]
        elif isinstance(node, CasesBlock):
            exprs = [node.count]
        for expr in exprs:
            try:
                refs = expr_refs(parse_expr(expr))
            except ExprError as error:
                raise GrammarError(f'bad_length_expression: {expr}') from error
            for ref in refs:
                if ref.base not in model.scalars or model.kinds.get(ref.base) != 'int':
                    raise GrammarError(f'length_not_a_scalar: {expr}')
                model.size_vars.add(ref.base)
    for name, spec in model.str_specs.items():
        for expr in (spec.length_min, spec.length_max):
            if expr is None:
                continue
            try:
                for ref in expr_refs(parse_expr(expr)):
                    if ref.base not in model.scalars:
                        raise GrammarError(f'string_length_not_a_scalar: {expr}')
                    model.size_vars.add(ref.base)
            except ExprError as error:
                raise GrammarError(f'bad_string_length: {expr}') from error
    for node in _all_nodes(nodes):
        if isinstance(node, GridBlock):
            spec = model.str_specs.get(node.name)
            if spec is None or not spec.alphabet:
                raise GrammarError(f'grid_alphabet_unknown: {node.name}')
            continue
        names = ([node.name] if isinstance(node, ArrayLine) else
                 node.fields if isinstance(node, RowsBlock) else
                 node.names if isinstance(node, ScalarsLine) else [])
        for name in names:
            if model.kinds[name] == 'str' and name not in model.choices:
                spec = model.str_specs.get(name)
                if spec is None or not spec.alphabet or spec.length_min is None:
                    raise GrammarError(f'string_spec_incomplete: {name}')
            if isinstance(node, ArrayLine) and model.kinds[name] != 'int':
                raise GrammarError('string_array_unsupported')
    return model



# --------------------------------------------------------------------------------------------------
# Compiled relations, instance validation, rendering and parsing
# --------------------------------------------------------------------------------------------------

class GenError(ValueError):
    pass


def _pow(base, exponent):
    if exponent < 0 or exponent > 256 or abs(base) > 10 ** 6:
        raise ArithmeticError('exponent out of range')
    return base ** exponent


def _tree_src(node, model: Model) -> str:
    kind = node[0]
    if kind == 'num':
        return repr(node[1])
    if kind == 'neg':
        return f'(-{_tree_src(node[1], model)})'
    if kind == 'call':
        return f'{node[1]}({", ".join(_tree_src(arg, model) for arg in node[2])})'
    if kind == 'bin':
        op = node[1]
        left, right = _tree_src(node[2], model), _tree_src(node[3], model)
        if op == '**':
            return f'_pow({left}, {right})'
        return f'({left} {op} {right})'
    ref = node[1]
    if ref.base in model.arrays:
        if ref.sub is None:
            raise ExprError(f'array {ref.base} used without a subscript')
        if ref.sub in _INDEX_LETTERS:
            return f'E[{ref.base!r}][i - 1]'
        if ref.sub in ('i+1', 'j+1', 'k+1'):
            return f'E[{ref.base!r}][i]'
        if ref.sub in ('i-1', 'j-1', 'k-1'):
            return f'E[{ref.base!r}][i - 2]'
        return f'E[{ref.base!r}][({_tree_src(parse_expr(ref.sub), model)}) - 1]'
    if ref.base in model.kinds:
        if ref.sub is not None:
            raise ExprError(f'scalar {ref.base} with subscript')
        return f'S[{ref.base!r}]'
    if ref.base in _INDEX_LETTERS and ref.sub is None:
        return 'i'
    raise ExprError(f'unknown symbol {ref.base}')


_COMPILE_NS = {'_pow': _pow, 'min': min, 'max': max, '__builtins__': {}}


def compile_tree(node, model: Model):
    return eval('lambda S, E, i: ' + _tree_src(node, model), _COMPILE_NS)   # noqa: S307 - source is built from our own tree


@dataclass
class CompiledRel:
    rel: Rel
    lhs: Callable
    rhs: Callable
    arrays: tuple
    index_shift: tuple      # (lowest, highest) shift of i used by array refs
    scope: str
    bare_lhs: Any = None    # Ref when lhs is a bare variable
    bare_rhs: Any = None


_COMPARE = {'<=': lambda a, b: a <= b, '<': lambda a, b: a < b, '!=': lambda a, b: a != b, '=': lambda a, b: a == b}


def _bare_ref(tree):
    return tree[1] if tree[0] == 'ref' else None


def _case_names(model: Model) -> set:
    names = set()
    for node in model.nodes:
        if isinstance(node, CasesBlock):
            for inner in node.body:
                if isinstance(inner, ScalarsLine):
                    names.update(inner.names)
                elif isinstance(inner, ArrayLine):
                    names.add(inner.name)
                elif isinstance(inner, RowsBlock):
                    names.update(inner.fields)
                elif isinstance(inner, GridBlock):
                    names.add(inner.name)
    return names


def compile_rels(model: Model) -> list:
    out, case_names = [], _case_names(model)
    kept = []
    for rel in model.rels:
        refs = expr_refs(rel.lhs) + expr_refs(rel.rhs)
        try:
            lhs, rhs = compile_tree(rel.lhs, model), compile_tree(rel.rhs, model)
        except ExprError as error:
            model.unrecognized.append(f'uncompilable relation ({error}): {rel.src}')
            continue
        arrays = tuple(sorted({ref.base for ref in refs if ref.base in model.arrays}))
        shifts = [1 if (ref.sub or '').endswith('+1') else -1 if (ref.sub or '').endswith('-1') else 0
                  for ref in refs if ref.base in model.arrays]
        scope = 'case' if any(ref.base in case_names for ref in refs) else 'outer'
        out.append(CompiledRel(rel, lhs, rhs, arrays, (min(shifts, default=0), max(shifts, default=0)), scope,
                               _bare_ref(rel.lhs), _bare_ref(rel.rhs)))
        kept.append(rel)
    model.rels = kept
    model.compiled = out
    return out


def _check_compiled(c: CompiledRel, S: dict, E: dict) -> str | None:
    compare = _COMPARE[c.rel.op]
    try:
        if not c.arrays:
            return None if compare(c.lhs(S, E, 1), c.rhs(S, E, 1)) else f'violates {c.rel.src}'
        lengths = {len(E[name]) for name in c.arrays}
        if len(lengths) != 1:
            return f'array lengths differ in {c.rel.src}'
        count = lengths.pop()
        lo, hi = 1 + max(0, -c.index_shift[0]), count - max(0, c.index_shift[1])
        if hi < lo:
            return None
        for ref_side, other in ((c.bare_lhs, c.rhs), (c.bare_rhs, c.lhs)):
            if (ref_side is not None and ref_side.base in c.arrays and ref_side.sub in _INDEX_LETTERS
                    and not _uses_index(c, other)):
                value = other(S, E, 1)
                array = E[ref_side.base]
                if ref_side is c.bare_lhs:
                    ok = {'<=': max(array) <= value, '<': max(array) < value, '!=': value not in array,
                          '=': min(array) == max(array) == value}[c.rel.op]
                else:
                    ok = {'<=': min(array) >= value, '<': min(array) > value, '!=': value not in array,
                          '=': min(array) == max(array) == value}[c.rel.op]
                return None if ok else f'violates {c.rel.src}'
        for i in range(lo, hi + 1):
            if not compare(c.lhs(S, E, i), c.rhs(S, E, i)):
                return f'violates {c.rel.src} at index {i}'
        return None
    except (KeyError, IndexError, ArithmeticError, ZeroDivisionError, TypeError, ValueError) as error:
        return f'relation error ({type(error).__name__}) in {c.rel.src}'


def _uses_index(c: CompiledRel, fn) -> bool:
    tree = c.rel.rhs if fn is c.rhs else c.rel.lhs
    return _tree_uses_index(tree)


def _tree_uses_index(tree) -> bool:
    kind = tree[0]
    if kind == 'ref':
        ref = tree[1]
        if ref.sub is not None:
            return bool(re.fullmatch(r'[ijkl]([+-]1)?', ref.sub))
        return ref.base in _INDEX_LETTERS
    if kind == 'bin':
        return _tree_uses_index(tree[2]) or _tree_uses_index(tree[3])
    if kind == 'neg':
        return _tree_uses_index(tree[1])
    if kind == 'call':
        return any(_tree_uses_index(arg) for arg in tree[2])
    return False


Instance = dict   # {'S': {...}, 'E': {...}, 'cases': [{'S':..., 'E':...}]}


def _scope_env(inst, case=None):
    S, E = dict(inst['S']), dict(inst['E'])
    if case is not None:
        S.update(case['S'])
        E.update(case['E'])
    return S, E


def _eval_int(src: str, S: dict) -> int:
    tree = parse_expr(src)
    return eval_expr(tree, lambda ref: S[ref.base])


def check_instance(model: Model, inst: Instance) -> str | None:
    """Return None if the instance satisfies every recognized constraint, else a reason."""
    compiled = getattr(model, 'compiled', None)
    if compiled is None:
        compiled = compile_rels(model)
    scopes = [(None, 'outer')] + [(case, 'case') for case in inst.get('cases', ())]
    for case, scope in scopes:
        S, E = _scope_env(inst, case)
        for c in compiled:
            if c.scope != scope:
                continue
            reason = _check_compiled(c, S, E)
            if reason:
                return reason
        reason = _check_strings(model, S, E, case is not None)
        if reason:
            return reason
    for base in model.distinct:
        for case, _ in scopes:
            S, E = _scope_env(inst, case)
            if base in E and len(set(E[base])) != len(E[base]):
                return f'{base} is not distinct'
    for fields in model.distinct_rows:
        for case, _ in scopes:
            S, E = _scope_env(inst, case)
            if all(f in E for f in fields):
                rows = list(zip(*(E[f] for f in fields)))
                if len(set(rows)) != len(rows):
                    return f'rows over {fields} are not distinct'
    for var, cap_src in model.sum_caps:
        if inst.get('cases'):
            try:
                cap = _eval_int(cap_src, inst['S'])
            except (ExprError, KeyError):
                return f'cannot evaluate sum cap {cap_src}'
            if sum(case['S'].get(var, 0) for case in inst['cases']) > cap:
                return f'sum of {var} exceeds {cap}'
    reason = _check_graph(model, inst)
    if reason:
        return reason
    return None


def _check_strings(model: Model, S: dict, E: dict, in_case: bool) -> str | None:
    case_names = _case_names(model)
    for name, kind in model.kinds.items():
        if kind != 'str' or ((name in case_names) != in_case):
            continue
        spec = model.str_specs.get(name)
        values = []
        if name in S:
            values = [S[name]]
        elif name in E:
            values = E[name]
        if name in model.choices:
            if any(value not in model.choices[name] for value in values):
                return f'{name} outside its choices'
            continue
        if spec is None:
            continue
        for value in values:
            if spec.alphabet and any(char not in spec.alphabet for char in value):
                return f'{name} outside its alphabet'
            try:
                if spec.length_min is not None and len(value) < _eval_int(spec.length_min, S):
                    return f'{name} too short'
                if spec.length_max is not None and len(value) > _eval_int(spec.length_max, S):
                    return f'{name} too long'
            except (ExprError, KeyError):
                return f'cannot evaluate the length of {name}'
        grid = next((n for n in _all_nodes(model.nodes) if isinstance(n, GridBlock) and n.name == name), None)
        if grid is not None:
            rows, cols = _eval_int(grid.rows, S), _eval_int(grid.cols, S)
            if len(values) != rows or any(len(v) != cols for v in values):
                return f'grid {name} has the wrong shape'
    return None


def _edge_block(model: Model):
    for node in _all_nodes(model.nodes):
        if isinstance(node, RowsBlock) and len(node.fields) == 2 and all(model.kinds[f] == 'int' for f in node.fields):
            if model.flags & {'tree', 'simple', 'no_multi', 'no_loops'}:
                return node
    return None


def _check_graph(model: Model, inst: Instance) -> str | None:
    node = _edge_block(model)
    if node is None:
        return None
    for case in [None] + list(inst.get('cases', ())):
        S, E = _scope_env(inst, case)
        if node.fields[0] not in E:
            continue
        u, v = E[node.fields[0]], E[node.fields[1]]
        pairs = set()
        for a, b in zip(u, v):
            key = (min(a, b), max(a, b))
            if ('simple' in model.flags or 'no_loops' in model.flags) and a == b:
                return 'self-loop in a simple graph'
            if ('simple' in model.flags or 'no_multi' in model.flags) and key in pairs:
                return 'repeated edge in a simple graph'
            pairs.add(key)
        if 'tree' in model.flags:
            vertices = len(u) + 1
            parent = list(range(vertices + 1))

            def find(x):
                while parent[x] != x:
                    parent[x] = parent[parent[x]]
                    x = parent[x]
                return x
            for a, b in zip(u, v):
                if not (1 <= a <= vertices and 1 <= b <= vertices):
                    return 'tree vertex outside 1..N'
                ra, rb = find(a), find(b)
                if ra == rb:
                    return 'tree contains a cycle'
                parent[ra] = rb
    return None


def render_instance(model: Model, inst: Instance) -> str:
    lines: list[str] = []

    def emit(nodes, S, E, case_iter):
        for node in nodes:
            if isinstance(node, ScalarsLine):
                lines.append(' '.join(str(S[name]) for name in node.names))
            elif isinstance(node, ArrayLine):
                lines.append(' '.join(map(str, E[node.name])))
            elif isinstance(node, RowsBlock):
                columns = [E[f] for f in node.fields]
                lines.extend(' '.join(str(col[k]) for col in columns) for k in range(len(columns[0])))
            elif isinstance(node, GridBlock):
                lines.extend(E[node.name])
            elif isinstance(node, CasesBlock):
                for case in inst['cases']:
                    cS, cE = _scope_env(inst, case)
                    emit(node.body, cS, cE, None)

    S, E = _scope_env(inst)
    emit(model.nodes, S, E, None)
    return '\n'.join(lines) + '\n'


_INT = re.compile(r'-?\d+')


def parse_instance(model: Model, text: str) -> Instance | None:
    """Parse text with the grammar; return None unless it matches structurally."""
    lines = text.replace('\r', '').split('\n')
    while lines and lines[-1].strip() == '':
        lines.pop()
    state = {'pos': 0}

    def next_line():
        if state['pos'] >= len(lines):
            raise ValueError('eof')
        line = lines[state['pos']]
        state['pos'] += 1
        return line

    def value(token, name):
        if model.kinds[name] == 'int':
            if not _INT.fullmatch(token):
                raise ValueError('not an int')
            return int(token)
        return token

    def read(nodes, S, E, case_slot):
        for node in nodes:
            if isinstance(node, ScalarsLine):
                tokens = next_line().split()
                if len(tokens) != len(node.names):
                    raise ValueError('scalar count')
                for name, token in zip(node.names, tokens):
                    S[name] = value(token, name)
            elif isinstance(node, ArrayLine):
                length = _eval_int(node.length, S)
                tokens = next_line().split() if length > 0 else []
                if len(tokens) != length:
                    raise ValueError('array length')
                E[node.name] = [value(token, node.name) for token in tokens]
            elif isinstance(node, RowsBlock):
                count = _eval_int(node.count, S)
                columns = {name: [] for name in node.fields}
                for _ in range(count):
                    tokens = next_line().split()
                    if len(tokens) != len(node.fields):
                        raise ValueError('row width')
                    for name, token in zip(node.fields, tokens):
                        columns[name].append(value(token, name))
                E.update(columns)
            elif isinstance(node, GridBlock):
                rows, cols = _eval_int(node.rows, S), _eval_int(node.cols, S)
                grid = [next_line().strip() for _ in range(rows)]
                if any(len(row) != cols for row in grid):
                    raise ValueError('grid width')
                E[node.name] = grid
            elif isinstance(node, CasesBlock):
                for _ in range(_eval_int(node.count, S)):
                    case = {'S': {}, 'E': {}}
                    merged_S, merged_E = dict(S), dict(E)
                    read(node.body, merged_S, merged_E, case)
                    case['S'] = {k: v for k, v in merged_S.items() if k not in S}
                    case['E'] = {k: v for k, v in merged_E.items() if k not in E}
                    inst.setdefault('cases', []).append(case)

    inst: Instance = {'S': {}, 'E': {}, 'cases': []}
    try:
        read(model.nodes, inst['S'], inst['E'], None)
    except (ValueError, KeyError, ExprError, IndexError):
        return None
    if state['pos'] != len(lines):
        return None
    return inst


# --------------------------------------------------------------------------------------------------
# Deterministic input synthesis
# --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Profile:
    """size_mode picks counts, scalar_mode picks free scalars, elem_mode picks array/row values."""
    name: str
    size_mode: str = 'max'
    scalar_mode: str = 'hi'
    elem_mode: str = 'dense'
    graph_mode: str = 'path'
    string_mode: str = 'alt'
    seed: int = 0


def _pick_size(lo: int, hi: int, mode: str, rng: random.Random) -> int:
    if mode == 'max':
        return hi
    if mode == 'min':
        return lo
    if mode == 'tiny':
        return min(hi, lo + 1)
    if mode == 'five':
        return min(hi, lo + 4)
    if mode == 'eight':
        return min(hi, lo + 7)
    if mode == 'many':
        return min(hi, lo + 999)
    return rng.randint(lo, min(hi, lo + 7))


def _pick_value(lo: int, hi: int, mode: str, rng: random.Random, idx: int = 0, count: int = 1) -> int:
    if mode == 'lo':
        return lo
    if mode == 'hi':
        return hi
    if mode == 'mid':
        return (lo + hi) // 2
    if mode == 'small2':
        return min(hi, lo + 1)
    if mode == 'small5':
        return min(hi, lo + 4)
    if mode == 'small10':
        return min(hi, lo + 9)
    if mode == 'small20':
        return min(hi, lo + 19)
    if mode == 'small100':
        return min(hi, lo + 99)
    if mode == 'small1000':
        return min(hi, lo + 999)
    if mode == 'dense':
        return min(hi, lo + idx)
    if mode == 'dense_desc':
        return max(lo, hi - idx)
    if mode == 'alt':
        return lo if idx % 2 == 0 else hi
    if mode == 'spread':
        return lo + (hi - lo) * idx // max(1, count - 1)
    if mode == 'rand_small':
        return rng.randint(lo, min(hi, lo + 9))
    if mode == 'rand_med':
        return rng.randint(lo, min(hi, lo + 99))
    return rng.randint(lo, hi)


def _interval_row_spec(model: Model, node: RowsBlock):
    """Detect coupled 2-field integer rows like ``L_i <= R_i`` with optional ``R_i < L_{i+1}``."""
    if len(node.fields) != 2 or any(model.kinds[f] != 'int' for f in node.fields):
        return None
    if _edge_block(model) is node:
        return None
    f0, f1 = node.fields
    intra = None
    cross = {}
    for rel in model.rels:
        left, right = _bare_ref(rel.lhs), _bare_ref(rel.rhs)
        if not (left and right and rel.op in ('<=', '<')):
            continue
        if {left.base, right.base} != {f0, f1}:
            continue
        gap = 1 if rel.op == '<' else 0
        if left.sub in _INDEX_LETTERS and right.sub in _INDEX_LETTERS:
            intra = (left.base, right.base, gap)
        elif left.sub in _INDEX_LETTERS and right.sub in ('i+1', 'j+1', 'k+1'):
            cross[(left.base, right.base)] = gap
    if intra is None:
        return None
    lo_f, hi_f, gap = intra
    step = cross.get((hi_f, lo_f))
    return lo_f, hi_f, gap, step


def _sorted_flags(model: Model) -> dict:
    flags = {}
    for rel in model.rels:
        left, right = _bare_ref(rel.lhs), _bare_ref(rel.rhs)
        if (left and right and left.base == right.base and left.base in model.arrays and rel.op in ('<=', '<')):
            if left.sub in _INDEX_LETTERS and right.sub in ('i+1', 'j+1', 'k+1'):
                flags[left.base] = ('asc', rel.op == '<')
            elif left.sub in ('i+1', 'j+1', 'k+1') and right.sub in _INDEX_LETTERS:
                flags[left.base] = ('desc', rel.op == '<')
    return flags


class _Generator:
    def __init__(self, model: Model, profile: Profile):
        self.model, self.profile = model, profile
        self.rng = random.Random(profile.seed * 1_000_003 + sum(map(ord, profile.name)))
        self.S: dict = {}
        self.E: dict = {}
        self.sorted = _sorted_flags(model)
        self.sum_left: dict = {}
        self.case_counts = {n.count for n in model.nodes if isinstance(n, CasesBlock)}
        self.upper: dict = {}
        self.lower: dict = {}
        for rel in model.rels:
            left, right = _bare_ref(rel.lhs), _bare_ref(rel.rhs)
            strict = 1 if rel.op == '<' else 0
            if rel.op == '=':
                strict = 0
            if left and self._boundable(left, rel.rhs) and rel.op in ('<=', '<', '='):
                self.upper.setdefault(left.base, []).append((rel.rhs, strict))
            if right and self._boundable(right, rel.lhs) and rel.op in ('<=', '<', '='):
                self.lower.setdefault(right.base, []).append((rel.lhs, strict))
            if rel.op == '=' and left and self._boundable(left, rel.rhs):
                self.lower.setdefault(left.base, []).append((rel.rhs, 0))

    def _boundable(self, ref: Ref, other) -> bool:
        if ref.base not in self.model.kinds:
            return False
        if ref.base in self.model.arrays:
            if ref.sub not in _INDEX_LETTERS:
                return False
        else:
            if ref.sub is not None:
                return False
            if any(r.base in self.model.arrays for r in expr_refs(other)):
                return False
        return all(r.base != ref.base for r in expr_refs(other))

    # ---- unresolved-variable proxies ------------------------------------------------------------
    def _assigned(self, ref: Ref) -> bool:
        if ref.base in self.model.arrays:
            return ref.base in self.E
        return ref.base in self.S or (ref.base in _INDEX_LETTERS and ref.base not in self.model.kinds)

    def _subst(self, tree, direction: str, depth: int):
        kind = tree[0]
        if kind == 'ref':
            ref = tree[1]
            if self._assigned(ref):
                return tree
            if depth <= 0:
                raise GenError(f'cyclic bound through {ref.base}')
            return ('num', self._proxy(ref.base, direction, depth - 1))
        if kind == 'bin':
            return ('bin', tree[1], self._subst(tree[2], direction, depth), self._subst(tree[3], direction, depth))
        if kind == 'neg':
            return ('neg', self._subst(tree[1], 'lo' if direction == 'hi' else 'hi', depth))
        if kind == 'call':
            return ('call', tree[1], [self._subst(arg, direction, depth) for arg in tree[2]])
        return tree

    def _proxy(self, base: str, direction: str, depth: int) -> int:
        rels = self.upper.get(base, []) if direction == 'hi' else self.lower.get(base, [])
        values = []
        for tree, strict in rels:
            if _tree_uses_index(tree):
                continue
            try:
                sub = self._subst(tree, direction, depth)
                if _tree_uses_index(sub):
                    continue
                value = compile_tree(sub, self.model)(self.S, self.E, 1)
            except (GenError, ExprError, KeyError, IndexError, ArithmeticError):
                continue
            values.append(value - strict if direction == 'hi' else value + strict)
        if not values:
            raise GenError(f'no usable {direction} bound for {base}')
        return min(values) if direction == 'hi' else max(values)

    def _bounds(self, base: str, count: int | None):
        """Return (lo, hi) ints, or (lo_list, hi_list) for index-dependent bounds."""
        lows, highs, per_index = [], [], False
        for direction, store in (('lo', lows), ('hi', highs)):
            rels = self.lower.get(base, []) if direction == 'lo' else self.upper.get(base, [])
            for tree, strict in rels:
                sub = self._subst(tree, direction, 3)
                fn = compile_tree(sub, self.model)
                shift = -strict if direction == 'hi' else strict
                if count is not None and _tree_uses_index(sub):
                    per_index = True
                    store.append((fn, shift))
                else:
                    store.append((fn(self.S, self.E, 1) + shift, None))
        if not highs:
            raise GenError(f'no upper bound for {base}')
        if not lows:
            raise GenError(f'no lower bound for {base}')
        if not per_index:
            return max(v for v, _ in lows), min(v for v, _ in highs)
        lo_list, hi_list = [], []
        for i in range(1, count + 1):
            lo_list.append(max((f(self.S, self.E, i) + s) if s is not None else f for f, s in lows))
            hi_list.append(min((f(self.S, self.E, i) + s) if s is not None else f for f, s in highs))
        return lo_list, hi_list

    # ---- scalars ----------------------------------------------------------------------------------
    def _cases_hi_cap(self, name: str, hi: int) -> int:
        if name in self.sum_left:
            remaining, cases_left = self.sum_left[name]
            return min(hi, max(1, remaining // max(1, cases_left)))
        return hi

    def _scalar_only_bounds(self, base: str):
        """Return (lo, hi) for an array/row field using only bounds that do not depend on arrays."""
        lows, highs = [], []
        for direction, store in (('lo', lows), ('hi', highs)):
            rels = self.lower.get(base, []) if direction == 'lo' else self.upper.get(base, [])
            for tree, strict in rels:
                if _tree_uses_index(tree) or any(r.base in self.model.arrays for r in expr_refs(tree)):
                    continue
                try:
                    sub = self._subst(tree, direction, 3)
                    value = compile_tree(sub, self.model)(self.S, self.E, 1)
                except (GenError, ExprError, KeyError, IndexError, ArithmeticError):
                    continue
                store.append(value - strict if direction == 'hi' else value + strict)
        return (max(lows) if lows else None), (min(highs) if highs else None)

    def _count_capacity(self, name: str) -> int | None:
        caps = []
        for node in _all_nodes(self.model.nodes):
            if isinstance(node, ArrayLine) and node.length == name and node.name in self.model.distinct:
                lo, hi = self._scalar_only_bounds(node.name)
                if lo is not None and hi is not None:
                    caps.append(max(0, hi - lo + 1))
            elif isinstance(node, RowsBlock) and node.count == name:
                for fs in self.model.distinct_rows:
                    if set(fs) == set(node.fields) and len(node.fields) == 2:
                        la, ha = self._scalar_only_bounds(node.fields[0])
                        lb, hb = self._scalar_only_bounds(node.fields[1])
                        if None not in (la, ha, lb, hb):
                            caps.append(max(0, ha - la + 1) * max(0, hb - lb + 1))
                spec = _interval_row_spec(self.model, node)
                if spec is not None and spec[3] is not None:
                    lo_f, hi_f, gap, step = spec
                    lo, _ = self._scalar_only_bounds(lo_f)
                    _, hi = self._scalar_only_bounds(hi_f)
                    if lo is not None and hi is not None:
                        if hi - lo < gap:
                            caps.append(0)
                        elif gap + step > 0:
                            caps.append(1 + (hi - lo - gap) // (gap + step))
        return min(caps) if caps else None

    def gen_scalar(self, name: str):
        model = self.model
        if name in model.choices:
            words = model.choices[name]
            mode = self.profile.scalar_mode
            index = 0 if mode == 'lo' else len(words) - 1 if mode == 'hi' else self.rng.randrange(len(words))
            self.S[name] = words[index]
            return
        if model.kinds[name] == 'str':
            self.S[name] = self._gen_string(name, 0)
            return
        lo, hi = self._bounds(name, None)
        hi = self._cases_hi_cap(name, hi)
        cap = self._count_capacity(name)
        if cap is not None:
            hi = min(hi, cap)
        if lo > hi:
            raise GenError(f'empty range for {name}: [{lo}, {hi}]')
        if name in self.case_counts:
            mode = self.profile.size_mode
            value = lo if mode in ('max', 'min') else min(hi, 300) if mode == 'many' else _pick_size(lo, hi, mode, self.rng)
        elif name in model.size_vars:
            value = _pick_size(lo, hi, self.profile.size_mode, self.rng)
        else:
            value = _pick_value(lo, hi, self.profile.scalar_mode, self.rng)
        self.S[name] = value

    def _string_length(self, spec: StrSpec, name: str) -> int:
        lo = _eval_int(spec.length_min, self.S)
        hi = _eval_int(spec.length_max, self.S)
        if lo > hi:
            raise GenError(f'empty string length range for {name}')
        if spec.length_min == spec.length_max:
            return lo
        return _pick_size(lo, hi, self.profile.size_mode, self.rng)

    def _gen_string(self, name: str, row: int, length: int | None = None) -> str:
        spec = self.model.str_specs[name]
        alphabet = spec.alphabet
        if length is None:
            length = self._string_length(spec, name)
        mode = self.profile.string_mode
        if mode == 'lo':
            return alphabet[0] * length
        if mode == 'hi':
            return alphabet[-1] * length
        if mode == 'alt':
            return ''.join(alphabet[(k + row) % len(alphabet)] for k in range(length))
        if mode == 'two':
            return ''.join(alphabet[k % min(2, len(alphabet))] for k in range(length))
        return ''.join(self.rng.choice(alphabet) for _ in range(length))

    # ---- arrays and rows --------------------------------------------------------------------------
    def gen_array(self, name: str, count: int):
        if count < 0:
            raise GenError('negative length')
        self.E[name] = self._values(name, count)

    def _values(self, name: str, count: int) -> list:
        bounds = self._bounds(name, count) if count else (0, 0)
        mode = self.profile.elem_mode
        uniform = isinstance(bounds[0], int)
        sort_info = self.sorted.get(name)
        needs_distinct = name in self.model.distinct or (sort_info and sort_info[1])
        if needs_distinct:
            if not uniform:
                raise GenError(f'index-dependent bounds with distinctness for {name}')
            lo, hi = bounds
            if hi - lo + 1 < count:
                raise GenError(f'cannot place {count} distinct values in [{lo}, {hi}]')
            if mode in ('hi', 'dense_desc'):
                values = [hi - k for k in range(count)]
            elif mode in ('lo', 'dense', 'spread'):
                values = [lo + k for k in range(count)]
            else:
                values = self.rng.sample(range(lo, hi + 1), count)
        elif uniform:
            lo, hi = bounds
            if count and lo > hi:
                raise GenError(f'empty range for {name}: [{lo}, {hi}]')
            values = [_pick_value(lo, hi, mode, self.rng, k, count) for k in range(count)]
        else:
            lo_list, hi_list = bounds
            if any(a > b for a, b in zip(lo_list, hi_list)):
                raise GenError(f'empty per-index range for {name}')
            values = [_pick_value(a, b, mode, self.rng, k, count) for k, (a, b) in enumerate(zip(lo_list, hi_list))]
        if sort_info:
            values.sort(reverse=sort_info[0] == 'desc')
        return values

    def gen_rows(self, node: RowsBlock, count: int):
        model = self.model
        fields = node.fields
        edge = _edge_block(model)
        if edge is node:
            self._gen_edges(node, count)
            return
        for fs in model.distinct_rows:
            if set(fs) == set(fields):
                self._gen_distinct_rows(node, count, fs)
                return
        spec = _interval_row_spec(model, node)
        if spec is not None:
            self._gen_ordered_rows(node, count, spec)
            return
        for name in fields:
            if model.kinds[name] == 'str':
                self.E[name] = [self._gen_string(name, k) for k in range(count)]
            else:
                self.E[name] = self._values(name, count)

    def _gen_ordered_rows(self, node: RowsBlock, count: int, spec: tuple):
        lo_f, hi_f, gap, step = spec
        if count == 0:
            self.E[lo_f], self.E[hi_f] = [], []
            return
        lo_a, hi_a = self._scalar_only_bounds(lo_f)
        lo_b, hi_b = self._scalar_only_bounds(hi_f)
        if lo_a is None or hi_b is None:
            raise GenError(f'missing bounds for ordered rows ({lo_f}, {hi_f})')
        lo = lo_a if lo_b is None else min(lo_a, lo_b)
        hi = hi_b if hi_a is None else max(hi_a, hi_b)
        eff_lo_a, eff_hi_b = lo_a, hi_b
        eff_hi_a = hi_b - gap if hi_a is None else min(hi_a, hi_b - gap)
        eff_lo_b = lo_a + gap if lo_b is None else max(lo_b, lo_a + gap)
        mode = self.profile.elem_mode
        if step is not None:
            min_span = (count - 1) * (gap + step) + gap
            if eff_lo_a + min_span > eff_hi_b:
                raise GenError(f'interval range [{eff_lo_a}, {eff_hi_b}] too narrow for {count} rows')
            if count == 1:
                a_val = _pick_value(eff_lo_a, eff_hi_b - gap, mode, self.rng, 0, 1)
                b_hi = min(eff_hi_b, a_val + gap + (0 if mode in ('lo', 'dense', 'spread') else 3))
                b_val = _pick_value(max(eff_lo_b, a_val + gap), b_hi, mode, self.rng, 0, 1)
                self.E[lo_f], self.E[hi_f] = [a_val], [b_val]
                return
            if mode == 'lo':
                a_vals = [eff_lo_a + k * (gap + step) for k in range(count)]
                b_vals = [a + gap for a in a_vals]
            elif mode in ('dense', 'spread'):
                stride = (eff_hi_b - eff_lo_a - gap) // (count - 1)
                a_vals = [eff_lo_a + k * stride for k in range(count)]
                b_vals = [a + gap for a in a_vals]
            elif mode in ('hi', 'dense_desc'):
                start = eff_hi_b - min_span
                a_vals = [start + k * (gap + step) for k in range(count)]
                b_vals = [a + gap for a in a_vals]
            else:
                stride = (eff_hi_b - eff_lo_a - gap) // (count - 1)
                a_vals, b_vals = [], []
                for k in range(count):
                    a = eff_lo_a + k * stride
                    max_b = min(eff_hi_b, a + stride - step) if k + 1 < count else eff_hi_b
                    cap_b = min(max_b, a + gap + 3)
                    b = self.rng.randint(a + gap, max(a + gap, cap_b))
                    a_vals.append(a)
                    b_vals.append(b)
            self.E[lo_f], self.E[hi_f] = a_vals, b_vals
            return
        if eff_lo_a > eff_hi_a or eff_lo_b > eff_hi_b:
            raise GenError(f'empty ordered row range for ({lo_f}, {hi_f})')
        a_vals = [_pick_value(eff_lo_a, eff_hi_a, mode, self.rng, k, count) for k in range(count)]
        b_vals = [_pick_value(max(eff_lo_b, a + gap), eff_hi_b, mode, self.rng, k, count)
                  for k, a in enumerate(a_vals)]
        self.E[lo_f], self.E[hi_f] = a_vals, b_vals

    def _gen_distinct_rows(self, node: RowsBlock, count: int, fields: tuple):
        if any(self.model.kinds[f] != 'int' for f in node.fields) or len(node.fields) != 2:
            raise GenError('distinct rows need exactly two integer fields')
        first, second = node.fields
        lo_a, hi_a = self._bounds(first, None)
        lo_b, hi_b = self._bounds(second, None)
        total = (hi_a - lo_a + 1) * (hi_b - lo_b + 1)
        if total < count:
            raise GenError('not enough distinct rows')
        mode = self.profile.elem_mode
        rows = []
        if mode in ('hi', 'dense_desc'):
            for a in range(hi_a, lo_a - 1, -1):
                for b in range(hi_b, lo_b - 1, -1):
                    rows.append((a, b))
                    if len(rows) == count:
                        break
                if len(rows) == count:
                    break
        elif mode in ('rand', 'rand_small', 'mid', 'alt') and total > 4 * count:
            seen = set()
            while len(rows) < count:
                row = (self.rng.randint(lo_a, hi_a), self.rng.randint(lo_b, hi_b))
                if row not in seen:
                    seen.add(row)
                    rows.append(row)
        else:
            width = hi_b - lo_b + 1
            for k in range(count):
                rows.append((lo_a + k // width, lo_b + k % width))
        self.E[first] = [row[0] for row in rows]
        self.E[second] = [row[1] for row in rows]

    def _gen_edges(self, node: RowsBlock, count: int):
        model = self.model
        u_name, v_name = node.fields
        if count == 0:
            self.E[u_name], self.E[v_name] = [], []
            return
        _, hi_v = self._bounds(v_name, None)
        _, hi_u = self._bounds(u_name, None)
        n = max(hi_u, hi_v)
        tree = 'tree' in model.flags
        if tree:
            n = count + 1
        if n < 2 or count > n * (n - 1) // 2:
            raise GenError('not enough vertices for the requested edges')
        ordered = any(c.rel.op == '<' and c.bare_lhs is not None and c.bare_rhs is not None
                      and {c.bare_lhs.base, c.bare_rhs.base} == {u_name, v_name}
                      and c.bare_lhs.base == u_name for c in getattr(model, 'compiled', []))
        mode = self.profile.graph_mode
        edges, seen = [], set()
        base_count = min(count, n - 1)
        for k in range(1, base_count + 1):
            if mode == 'star':
                edge = (1, k + 1)
            elif mode == 'path':
                edge = (k, k + 1)
            else:
                edge = (self.rng.randint(1, k), k + 1)
            edges.append(edge)
            seen.add(edge)
        tries = 0
        while len(edges) < count:
            tries += 1
            if tries > 200 * count + 10_000:
                raise GenError('could not place the extra distinct edges')
            a, b = self.rng.randint(1, n), self.rng.randint(1, n)
            if a == b:
                continue
            edge = (min(a, b), max(a, b))
            if edge in seen:
                continue
            seen.add(edge)
            edges.append(edge)
        if mode == 'rand' and not ordered:
            edges = [(b, a) if self.rng.random() < 0.5 else (a, b) for a, b in edges]
        self.E[u_name] = [a for a, _ in edges]
        self.E[v_name] = [b for _, b in edges]

    def gen_grid(self, node: GridBlock):
        rows, cols = _eval_int(node.rows, self.S), _eval_int(node.cols, self.S)
        self.E[node.name] = [self._gen_string(node.name, r, cols) for r in range(rows)]

    # ---- driver -----------------------------------------------------------------------------------
    def gen_nodes(self, nodes: list):
        for node in nodes:
            if isinstance(node, ScalarsLine):
                for name in node.names:
                    self.gen_scalar(name)
            elif isinstance(node, ArrayLine):
                self.gen_array(node.name, _eval_int(node.length, self.S))
            elif isinstance(node, RowsBlock):
                self.gen_rows(node, _eval_int(node.count, self.S))
            elif isinstance(node, GridBlock):
                self.gen_grid(node)
            elif isinstance(node, CasesBlock):
                self.gen_cases(node)

    def gen_cases(self, node: CasesBlock):
        count = _eval_int(node.count, self.S)
        outer_S, outer_E = dict(self.S), dict(self.E)
        cases = []
        sum_vars = {var: _eval_int(cap, self.S) for var, cap in self.model.sum_caps}
        remaining = dict(sum_vars)
        for index in range(count):
            self.S, self.E = dict(outer_S), dict(outer_E)
            self.sum_left = {var: (remaining[var], count - index) for var in sum_vars}
            self.gen_nodes(node.body)
            cases.append({'S': {k: v for k, v in self.S.items() if k not in outer_S},
                          'E': {k: v for k, v in self.E.items() if k not in outer_E}})
            for var in sum_vars:
                remaining[var] -= cases[-1]['S'].get(var, 0)
        self.S, self.E, self.sum_left = outer_S, outer_E, {}
        self.cases = cases


def generate_instance(model: Model, profile: Profile) -> Instance:
    if getattr(model, 'compiled', None) is None:
        compile_rels(model)
    gen = _Generator(model, profile)
    gen.cases = []
    try:
        gen.gen_nodes(model.nodes)
    except (KeyError, IndexError, ExprError, ArithmeticError, RecursionError) as error:
        raise GenError(f'generation failed: {type(error).__name__}: {error}') from error
    return {'S': gen.S, 'E': gen.E, 'cases': gen.cases}


def make_input(model: Model, profile: Profile) -> tuple[str, Instance]:
    """Generate, validate against the constraint model and round-trip through the grammar."""
    inst = generate_instance(model, profile)
    reason = check_instance(model, inst)
    if reason:
        raise GenError(f'generated input is invalid: {reason}')
    text = render_instance(model, inst)
    again = parse_instance(model, text)
    if again is None or again['S'] != inst['S'] or again['E'] != inst['E'] or len(again['cases']) != len(inst['cases']):
        raise GenError('generated input does not round-trip through the grammar')
    return text, inst


# --------------------------------------------------------------------------------------------------
# Grammar inference with fail-closed abstention
# --------------------------------------------------------------------------------------------------

@dataclass
class GrammarInfo:
    supported: bool
    reason: str
    kind: str | None = None
    samples_checked: int = 0
    model: Model | None = None
    unrecognized: tuple = ()

    def public(self) -> dict:
        return {'supported': self.supported, 'reason': self.reason, 'kind': self.kind,
                'samples_checked': self.samples_checked, 'unrecognized': list(self.unrecognized)}


def _grammar_kind(model: Model) -> str:
    nodes = list(_all_nodes(model.nodes))
    if any(isinstance(node, CasesBlock) for node in nodes):
        return 'multi_testcase'
    if any(isinstance(node, GridBlock) for node in nodes):
        return 'grid'
    if _edge_block(model) is not None:
        return 'tree_or_graph_edges'
    rows = [node for node in nodes if isinstance(node, RowsBlock)]
    arrays = [node for node in nodes if isinstance(node, ArrayLine)]
    if rows:
        if any(model.kinds[f] == 'str' for node in rows for f in node.fields):
            return 'string_or_strings'
        width = len(rows[0].fields)
        if width == 2 and len(model.scalars) <= 4 and not arrays:
            return 'n_pairs'
        return 'n_tuples'
    if arrays:
        if any(model.kinds[name] == 'str' for name in model.scalars):
            return 'string_or_strings'
        return {1: 'n_and_array', 2: 'n_and_two_arrays'}.get(len(arrays), 'n_and_arrays')
    if any(model.kinds[name] == 'str' for name in model.scalars):
        return 'string_or_strings'
    return 'single_int' if len(model.scalars) == 1 else 'few_scalars'


def infer_grammar(statement_text: str, *, require_deterministic: bool = True) -> GrammarInfo:
    """Recognize a deterministic AtCoder-style input grammar, or abstain with an explicit reason."""
    reason = detect_unsupported_statement(statement_text, allow_multi_answer=not require_deterministic)
    if reason:
        return GrammarInfo(False, f'unsupported_statement: {reason}')
    try:
        model = build_model(statement_text)
    except GrammarError as error:
        return GrammarInfo(False, f'grammar_error: {error}')
    except (ExprError, RecursionError, ValueError, KeyError, IndexError) as error:
        return GrammarInfo(False, f'grammar_error: {type(error).__name__}: {error}')
    try:
        compile_rels(model)
    except (ExprError, KeyError) as error:
        return GrammarInfo(False, f'constraint_compile_error: {error}')
    if model.unrecognized:
        return GrammarInfo(False, 'unrecognized_constraint: ' + model.unrecognized[0][:160],
                           unrecognized=tuple(model.unrecognized))
    samples = split_sections(statement_text)['samples_in']
    if not samples:
        return GrammarInfo(False, 'no_sample_input_to_validate_grammar')
    for index, sample in enumerate(samples, 1):
        inst = parse_instance(model, sample)
        if inst is None:
            return GrammarInfo(False, f'sample_{index}_does_not_match_the_inferred_grammar')
        problem = check_instance(model, inst)
        if problem:
            return GrammarInfo(False, f'sample_{index}_violates_the_constraint_model: {problem[:120]}')
    try:
        make_input(model, Profile('probe', 'tiny', 'lo', 'lo', 'path', 'alt', 0))
    except GenError as error:
        return GrammarInfo(False, f'cannot_generate_valid_inputs: {error}')
    return GrammarInfo(True, 'ok', _grammar_kind(model), len(samples), model)


# --------------------------------------------------------------------------------------------------
# Static complexity trigger (V1) and the ablation AST veto
# --------------------------------------------------------------------------------------------------

_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_COMPS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_SCAN_FUNCS = {'sum', 'min', 'max', 'sorted', 'list', 'set', 'tuple', 'reversed', 'any', 'all'}
_HASHED_CTORS = {'set', 'dict', 'frozenset', 'defaultdict', 'Counter', 'OrderedDict'}  # deque membership is O(n)
_MEMO_NAMES = re.compile(r'memo|cache|seen|visited|dp', re.I)


def _small_iter(node) -> bool:
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return len(node.elts) <= 32 and not any(isinstance(item, ast.Starred) for item in node.elts)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'range'
            and 1 <= len(node.args) <= 3 and not node.keywords
            and all(isinstance(arg, ast.Constant) and type(arg.value) is int for arg in node.args)):
        try:
            return len(range(*(arg.value for arg in node.args))) <= 32
        except (ValueError, OverflowError):
            return False
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return len(node.value) <= 32
    return False


def _loop_counts(node) -> bool:
    return isinstance(node, ast.While) or not _small_iter(node.iter)


def max_loop_depth(code: str) -> int:
    """Lexical depth of for/async for/while ancestors (the H1 naive rule's definition)."""
    tree = ast.parse(code)
    best = 0

    def walk(node, depth):
        nonlocal best
        if isinstance(node, _LOOPS):
            depth += 1
            best = max(best, depth)
        for child in ast.iter_child_nodes(node):
            walk(child, depth)

    walk(tree, 0)
    return best


def ast_nested_loop_veto(code: str, statement_text: str) -> dict:
    """H1's naive rule on a clean parser: loop depth >= 2 and the Constraints-only maximum >= 10^4."""
    try:
        depth = max_loop_depth(code)
    except SyntaxError:
        return {'veto': True, 'reason': 'unparsable_source', 'max_loop_depth': None, 'max_constraint_log10': None}
    info = parse_constraints(statement_text)
    veto = depth >= 2 and info.max_constraint_log10 >= 4.0
    return {'veto': bool(veto), 'reason': 'nested_loops_with_large_constraint' if veto else 'clear',
            'max_loop_depth': depth, 'max_constraint_log10': info.max_constraint_log10}


def _logarithmic_while(node: ast.While) -> bool:
    """`while n: n //= 2` / `n >>= 1` style loops halve their own test variable (log-bounded)."""
    names = {part.id for part in ast.walk(node.test) if isinstance(part, ast.Name)}
    for statement in node.body:
        if any(isinstance(part, ast.Continue) for part in ast.walk(statement)):
            return False
        if isinstance(statement, ast.AugAssign):
            target, op, value = statement.target, statement.op, statement.value
        elif (isinstance(statement, ast.Assign) and len(statement.targets) == 1
              and isinstance(statement.targets[0], ast.Name) and isinstance(statement.value, ast.BinOp)
              and isinstance(statement.value.left, ast.Name)
              and statement.targets[0].id == statement.value.left.id):
            target, op, value = statement.targets[0], statement.value.op, statement.value.right
        else:
            continue
        if isinstance(target, ast.Name) and target.id in names and isinstance(value, ast.Constant):
            if type(value.value) is int and (isinstance(op, ast.FloorDiv) and value.value >= 2
                                           or isinstance(op, ast.RShift) and value.value >= 1):
                return True
    return False


def _scan_patterns(tree, bounds: dict | None = None) -> set:
    """Suspicious-scaling patterns; `bounds` maps Constraints-only variable names to their upper bounds."""
    bounds = bounds or {}
    hashed: set = set()
    list_names: set = set()
    stores: dict[str, int] = {}
    assignments: dict[str, ast.expr] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            stores[node.id] = stores.get(node.id, 0) + 1
        elif isinstance(node, ast.arg):
            stores[node.arg] = stores.get(node.arg, 0) + 1
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            value = node.value
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            assignments.update((target.id, value) for target in targets if isinstance(target, ast.Name))
            if (isinstance(value, (ast.List, ast.ListComp))
                    or isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id == 'list'):
                list_names.update(t.id for t in targets if isinstance(t, ast.Name))
            is_hashed = (isinstance(value, (ast.Set, ast.SetComp, ast.Dict, ast.DictComp))
                         or (isinstance(value, ast.Call) and (
                             (isinstance(value.func, ast.Name) and value.func.id in _HASHED_CTORS)
                             or (isinstance(value.func, ast.Attribute) and value.func.attr in _HASHED_CTORS))))
            if is_hashed:
                hashed.update(t.id for t in targets if isinstance(t, ast.Name))
    hashed = {name for name in hashed if stores.get(name) == 1}  # rebinding to a list voids the O(1) claim
    patterns: set = set()

    def range_bound(expr, seen=frozenset()):
        """Best-effort integer upper bound of a range() stop expression (literal, alias, max(A), A+B, 10**k)."""
        if isinstance(expr, ast.Constant) and type(expr.value) is int:
            return expr.value
        if isinstance(expr, ast.Name) and expr.id not in seen:
            alias = range_bound(assignments.get(expr.id), seen | {expr.id}) if expr.id in assignments else None
            return alias if alias is not None else bounds.get(expr.id, bounds.get(expr.id.upper()))
        if (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == 'max'
                and len(expr.args) == 1 and isinstance(expr.args[0], ast.Name)):
            name = expr.args[0].id.upper()  # loops bounded by an array's *values*, e.g. range(max(A))
            return bounds.get(name + '_i', bounds.get(name))
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Add, ast.Sub, ast.Pow)):
            left, right = range_bound(expr.left, seen), range_bound(expr.right, seen)
            if left is not None and right is not None:
                if isinstance(expr.op, ast.Add):
                    return left + right
                if isinstance(expr.op, ast.Sub):
                    return left - right
                if abs(left) <= 10 ** 18 and 0 <= right <= 30:
                    return left ** right
        return None

    def membership_is_risky(right) -> bool:
        if isinstance(right, (ast.Set, ast.SetComp, ast.Dict, ast.DictComp)):
            return False
        if isinstance(right, (ast.List, ast.Tuple)):
            return len(right.elts) > 32
        if isinstance(right, ast.Constant):
            return False
        if isinstance(right, ast.Name):
            return right.id not in hashed
        if isinstance(right, ast.Call):
            if isinstance(right.func, ast.Attribute) and right.func.attr in ('keys', 'values', 'items'):
                return (right.func.attr == 'values' or not isinstance(right.func.value, ast.Name)
                        or right.func.value.id not in hashed)
            return not (isinstance(right.func, ast.Name) and right.func.id in _HASHED_CTORS | {'range'})
        return True

    def walk(node, loops, function):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            function = node if not isinstance(node, ast.Lambda) else function
            loops = 0
        counted = isinstance(node, _LOOPS) and _loop_counts(node)
        if isinstance(node, _LOOPS):
            if counted and loops >= 1:
                patterns.add('nested_loop')
            if isinstance(node, ast.While):
                if not _logarithmic_while(node):
                    patterns.add('while_loop')
            elif isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == 'range' \
                    and not _small_iter(node.iter):
                patterns.add('range_loop')
                if 1 <= len(node.iter.args) <= 3:
                    stop = node.iter.args[min(len(node.iter.args) - 1, 1)]
                    bound = range_bound(stop)
                    if bound is not None and (abs(bound) >= 10 ** 7 or abs(bound) >= SINGLE_LOOP_MIN_BOUND
                                              and not isinstance(stop, ast.Constant)):
                        patterns.add('large_range')
        if isinstance(node, _COMPS):
            big = any(not _small_iter(gen.iter) for gen in node.generators)
            if big and loops >= 1:
                patterns.add('comprehension_in_loop')
            if big and len(node.generators) >= 2:
                patterns.add('nested_comprehension')
        if loops >= 1:
            if isinstance(node, ast.Compare):
                for op, right in zip(node.ops, node.comparators):
                    if isinstance(op, (ast.In, ast.NotIn)) and membership_is_risky(right):
                        patterns.add('membership_in_loop')
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr in ('count', 'index', 'remove', 'insert'):
                    patterns.add('list_scan_or_insert_in_loop')
                if attr == 'pop' and node.args and not (
                        isinstance(node.args[0], ast.UnaryOp) and isinstance(node.args[0].op, ast.USub)
                        and isinstance(node.args[0].operand, ast.Constant) and node.args[0].operand.value == 1):
                    if not (isinstance(node.func.value, ast.Name) and node.func.value.id in hashed):
                        patterns.add('indexed_pop_in_loop')
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SCAN_FUNCS \
                    and len(node.args) == 1 and isinstance(node.args[0], (ast.Name, ast.Subscript, ast.GeneratorExp,
                                                                          ast.ListComp)):
                patterns.add('collection_scan_in_loop')
            if isinstance(node, ast.Delete) and any(isinstance(t, ast.Subscript) for t in node.targets):
                patterns.add('indexed_delete_in_loop')
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and isinstance(node.value, ast.BinOp) and isinstance(node.value.op, ast.Add):
                name = node.targets[0].id
                operands = (node.value.left, node.value.right)
                known_list = name in list_names or any(
                    isinstance(item, (ast.List, ast.ListComp, ast.Subscript)) for item in operands)
                if any(isinstance(item, ast.Name) and item.id == name for item in operands) and known_list:
                    patterns.add('list_rebuild_in_loop')
            if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
                patterns.add('slice_in_loop')
        if isinstance(node, ast.Call) and function is not None and isinstance(node.func, ast.Name) \
                and node.func.id == function.name:
            decorators = {ast.unparse(item).split('(')[0].split('.')[-1] for item in function.decorator_list}
            reads, writes = set(), set()  # a container both read and written by subscript is a memo table
            for inner in ast.walk(function):
                if isinstance(inner, ast.Subscript) and isinstance(inner.value, ast.Name):
                    if isinstance(inner.ctx, ast.Load):
                        reads.add(inner.value.id)
                    elif isinstance(inner.ctx, ast.Store):
                        writes.add(inner.value.id)
            memo_used = bool(reads & writes) or any(isinstance(inner, ast.Name) and _MEMO_NAMES.search(inner.id)
                                                    for inner in ast.walk(function))
            if not decorators & {'cache', 'lru_cache'} and not memo_used:
                patterns.add('unmemoized_recursion')
        next_loops = loops + (1 if counted else 0)
        for child in ast.iter_child_nodes(node):
            walk(child, next_loops, function)

    walk(tree, 0, None)
    return patterns


@dataclass
class RiskResult:
    triggered: bool
    reasons: list
    max_constraint: int
    max_constraint_log10: float
    scale_large: bool
    large_scalar: int
    patterns: list
    max_loop_depth: int | None
    parsed_constraints: dict = field(default_factory=dict)

    @property
    def should_trigger(self) -> bool:
        return self.triggered

    def public(self) -> dict:
        return asdict(self)


_NESTING_PATTERNS = {'nested_loop', 'comprehension_in_loop', 'nested_comprehension', 'membership_in_loop',
                     'list_scan_or_insert_in_loop', 'indexed_pop_in_loop', 'collection_scan_in_loop',
                     'indexed_delete_in_loop', 'list_rebuild_in_loop', 'slice_in_loop', 'unmemoized_recursion'}


def evaluate_static_complexity_risk(code: str, statement_text: str) -> RiskResult:
    """Broad trigger: a large Constraints-only scale AND any suspicious scaling pattern in the source."""
    info = parse_constraints(statement_text)
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return RiskResult(True, ['unparsable_source'], info.max_constraint, info.max_constraint_log10, True,
                          info.max_constraint, [], None)
    patterns = _scan_patterns(tree, info.var_upper)
    scale_large = info.max_constraint >= TRIGGER_MIN_CONSTRAINT or info.max_n * info.max_m >= TRIGGER_MIN_PRODUCT
    large_scalar = info.max_constraint
    try:
        model = build_model(statement_text)
        scalars = [value for name, value in info.var_upper.items() if name not in model.arrays]
        large_scalar = max(scalars, default=0)
    except (GrammarError, ExprError, KeyError, IndexError, ValueError, RecursionError):
        pass
    reasons = []
    if scale_large:
        reasons.extend(sorted(patterns & _NESTING_PATTERNS))
    if (large_scalar >= SINGLE_LOOP_MIN_BOUND and patterns & {'while_loop', 'range_loop'}) \
            or (scale_large and patterns & {'large_range', 'while_loop'}):
        reasons.append('single_loop_over_large_bound')
    try:
        depth = max_loop_depth(code)
    except SyntaxError:
        depth = None
    return RiskResult(bool(reasons), reasons, info.max_constraint, info.max_constraint_log10, scale_large,
                      large_scalar, sorted(patterns), depth, dict(info.var_upper))


# --------------------------------------------------------------------------------------------------
# Output normalization and deterministic V1 / V2 input banks
# --------------------------------------------------------------------------------------------------

def _stripped_lines(text: str | bytes) -> list[str]:
    """Mirror `judge/container/judge.py::_stripped_lines` (csc2108-judge 0.2.1): strip the whole output, then each line."""
    if isinstance(text, bytes):
        text = text.decode('utf-8', errors='replace')
    return [line.strip() for line in text.strip().split('\n')]


def normalize_output(text: str | bytes) -> str:
    """Judge-equivalent normal form: whole-output strip, then per-line strip (no newline rewriting)."""
    return '\n'.join(_stripped_lines(text))


def _line_decimals(line: str):
    """Whitespace-separated exact `Decimal`s, or None. NEVER lossy IEEE float; NaN/sNaN/Infinity fail closed.

    The judge also accepts equal non-finite spellings via list equality; here a non-finite token never earns the
    Decimal-equivalence fallback (only an exact string match does), so V2 can only err toward escalation.
    """
    try:
        values = [Decimal(token) for token in line.split()]
    except (InvalidOperation, ValueError):
        return None
    return values if all(value.is_finite() for value in values) else None


def outputs_match(a: str | bytes, b: str | bytes) -> bool:
    """Judge-contract comparison: equal line counts; per line, exact match or equal exact-Decimal token lists.

    Same decision as `judge.py::outputs_match` (so `1.50` == `1.5`, `007` == `7`, `1  2` == `1 2`), except that
    non-finite numbers are never treated as equivalent unless the stripped lines are identical strings.
    """
    got, want = _stripped_lines(a), _stripped_lines(b)
    if len(got) != len(want):
        return False
    for x, y in zip(got, want):
        if x == y:
            continue
        dx, dy = _line_decimals(x), _line_decimals(y)
        if dx is None or dy is None or dx != dy:
            return False
    return True


_STRESS_PROFILES = (
    Profile('stress_dense', 'max', 'hi', 'dense', 'path', 'alt', 1),
    Profile('stress_lo', 'max', 'hi', 'lo', 'star', 'lo', 2),
)

_DIFF_PROFILES = (
    Profile('diff_min', 'min', 'lo', 'lo', 'path', 'lo', 101),
    Profile('diff_tiny_lo', 'tiny', 'small2', 'dense', 'path', 'alt', 102),
    Profile('diff_tiny_hi', 'tiny', 'small5', 'dense_desc', 'star', 'hi', 103),
    Profile('diff_five_alt', 'five', 'small10', 'alt', 'rand', 'two', 104),
    Profile('diff_five_rand', 'five', 'rand_small', 'rand_small', 'rand', 'rand', 105),
    Profile('diff_eight_dense', 'eight', 'small20', 'dense', 'path', 'alt', 106),
    Profile('diff_eight_spread', 'eight', 'rand_med', 'spread', 'star', 'rand', 107),
    Profile('diff_boundary', 'five', 'small100', 'hi', 'rand', 'alt', 108),
    Profile('diff_extra_1', 'tiny', 'small1000', 'rand_small', 'rand', 'rand', 109),
    Profile('diff_extra_2', 'rand', 'rand_small', 'dense', 'path', 'two', 110),
    Profile('diff_extra_3', 'rand', 'rand_med', 'dense_desc', 'star', 'alt', 111),
    Profile('diff_extra_4', 'five', 'small5', 'rand', 'rand', 'rand', 112),
    Profile('diff_extra_5', 'eight', 'small10', 'rand_small', 'path', 'lo', 113),
    Profile('diff_extra_6', 'tiny', 'rand_med', 'alt', 'star', 'hi', 114),
    Profile('diff_extra_7', 'min', 'small20', 'hi', 'path', 'alt', 115),
    Profile('diff_extra_8', 'five', 'small2', 'lo', 'star', 'two', 116),
    Profile('diff_extra_9', 'rand', 'small10', 'spread', 'rand', 'rand', 117),
    Profile('diff_extra_10', 'eight', 'small5', 'alt', 'path', 'rand', 118),
    Profile('diff_extra_11', 'tiny', 'small100', 'dense', 'rand', 'alt', 119),
    Profile('diff_extra_12', 'five', 'rand_med', 'rand_small', 'star', 'two', 120),
    Profile('diff_extra_13', 'rand', 'small20', 'rand_small', 'path', 'alt', 121),
    Profile('diff_extra_14', 'eight', 'small100', 'dense_desc', 'rand', 'hi', 122),
    Profile('diff_extra_15', 'min', 'small5', 'dense', 'path', 'alt', 123),
    Profile('diff_extra_16', 'five', 'small1000', 'dense', 'star', 'alt', 124),
)


def build_stress_inputs(model: Model) -> list[tuple[str, str]]:
    """Build 1-2 deduplicated max-scale high-work inputs (high-cardinality + concentrated)."""
    inputs, seen, errors = [], set(), []
    for profile in _STRESS_PROFILES:
        try:
            text, _ = make_input(model, profile)
        except GenError as error:
            errors.append(f'{profile.name}: {error}')
            continue
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
        if digest not in seen:
            seen.add(digest)
            inputs.append((profile.name, text))
    if not inputs:
        raise GenError('; '.join(errors) or 'no valid stress input generated')
    return inputs


def build_diff_inputs(model: Model, count: int = DIFF_INPUT_COUNT) -> list[tuple[str, str]]:
    """Build ``count`` deterministic valid small & boundary inputs (distinct whenever the domain allows)."""
    profiles = list(_DIFF_PROFILES)
    if _grammar_kind(model) == 'single_int':
        profiles.insert(7, Profile('diff_single_hi', 'min', 'hi', 'hi', 'path', 'alt', 125))
    inputs, seen, errors = [], set(), []
    for profile in profiles:
        if len(inputs) >= count:
            break
        try:
            text, _ = make_input(model, profile)
        except GenError as error:
            errors.append(f'{profile.name}: {error}')
            continue
        digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
        if digest not in seen:
            seen.add(digest)
            inputs.append((profile.name, text))
    if not inputs:
        raise GenError('; '.join(errors) or 'no valid differential input generated')
    base = list(inputs)
    pad = 0
    while len(inputs) < count:
        name, text = base[pad % len(base)]
        inputs.append((f'{name}_rep{pad + 1}', text))
        pad += 1
    return inputs[:count]


# --------------------------------------------------------------------------------------------------
# Sandboxed Docker batch runner (timing strictly inside container, excluding container startup)
# --------------------------------------------------------------------------------------------------

_SANDBOX_DRIVER = r"""
import hashlib, json, subprocess, sys, time, zlib
from decimal import Decimal, InvalidOperation

def norm_out(data):
    text = data.decode('utf-8', errors='replace')
    return '\n'.join(line.strip() for line in text.strip().split('\n'))

def line_dec(line):
    try:
        values = [Decimal(tok) for tok in line.split()]
    except (InvalidOperation, ValueError):
        return None
    return values if all(v.is_finite() for v in values) else None

def out_match(a, b):
    got, want = norm_out(a).split('\n'), norm_out(b).split('\n')
    if len(got) != len(want):
        return False
    for x, y in zip(got, want):
        if x == y:
            continue
        dx, dy = line_dec(x), line_dec(y)
        if dx is None or dy is None or dx != dy:
            return False
    return True

def run_one(path, inp_bytes, timeout_s, out_cap):
    t0 = time.perf_counter()
    proc = subprocess.Popen(['python3', '-I', path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = proc.communicate(input=inp_bytes, timeout=max(0.01, timeout_s))
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.communicate(timeout=2.0)
        except Exception:
            pass
        return {'status': 'timeout', 'exec_seconds': time.perf_counter() - t0, 'returncode': None, 'stdout': b'', 'stderr': ''}
    dt = time.perf_counter() - t0
    if dt > timeout_s:
        return {'status': 'timeout', 'exec_seconds': dt, 'returncode': proc.returncode, 'stdout': b'', 'stderr': ''}
    if proc.returncode != 0:
        return {'status': 'runtime_error', 'exec_seconds': dt, 'returncode': proc.returncode, 'stdout': b'',
                'stderr': err.decode('utf-8', errors='replace')[:400]}
    if len(out) > out_cap:
        return {'status': 'output_limit', 'exec_seconds': dt, 'returncode': 0, 'stdout': b'', 'stderr': ''}
    return {'status': 'ok', 'exec_seconds': dt, 'returncode': 0, 'stdout': out, 'stderr': ''}

payload = json.loads(zlib.decompress(sys.stdin.buffer.read()).decode('utf-8'))
candidates = payload['candidates']
inputs = payload['inputs']
per_run_cap = float(payload['per_run_cap_s'])
batch_cap = float(payload['batch_cap_s'])
compare = bool(payload.get('compare_outputs', False))
stop_on_failure = bool(payload.get('stop_on_failure', True))
out_cap = int(payload.get('output_cap_bytes', 4_000_000))

paths = []
for idx, src in enumerate(candidates):
    p = f'/tmp/cand_{idx}.py'
    with open(p, 'w', encoding='utf-8') as fh:
        fh.write(src)
    paths.append(p)

inner_start = time.perf_counter()
total_exec = 0.0
max_case_exec = 0.0
runs = []
overall = 'passed'
diff_matches = 0

for item in inputs:
    name, inp_text = item['name'], item['text']
    inp_bytes = inp_text.encode('utf-8')
    inp_sha = hashlib.sha256(inp_bytes).hexdigest()[:16]
    if not compare:
        rem = batch_cap - total_exec
        if rem <= 0:
            overall = 'batch_timeout'
            runs.append({'name': name, 'input_sha256': inp_sha, 'status': 'batch_timeout', 'exec_seconds': 0.0, 'returncode': None})
            break
        cap = min(per_run_cap, rem)
        res = run_one(paths[0], inp_bytes, cap, out_cap)
        total_exec += res['exec_seconds']
        max_case_exec = max(max_case_exec, res['exec_seconds'])
        rec = {'name': name, 'input_sha256': inp_sha, 'status': res['status'],
               'exec_seconds': round(res['exec_seconds'], 6), 'returncode': res['returncode']}
        if res['stderr']:
            rec['stderr'] = res['stderr']
        runs.append(rec)
        if res['status'] != 'ok':
            overall = res['status']
            if stop_on_failure:
                break
    else:
        pair_results = []
        failed_status = None
        for c_idx, path in enumerate(paths[:2]):
            rem = batch_cap - total_exec
            if rem <= 0:
                failed_status = 'batch_timeout'
                break
            cap = min(per_run_cap, rem)
            res = run_one(path, inp_bytes, cap, out_cap)
            total_exec += res['exec_seconds']
            max_case_exec = max(max_case_exec, res['exec_seconds'])
            pair_results.append(res)
            if res['status'] != 'ok':
                failed_status = f'cand{c_idx + 1}_{res["status"]}'
                break
        if failed_status is not None:
            overall = failed_status
            runs.append({'name': name, 'input_sha256': inp_sha, 'status': failed_status, 'match': False,
                         'exec_seconds': round(sum(r['exec_seconds'] for r in pair_results), 6),
                         'returncodes': [r['returncode'] for r in pair_results],
                         'stderrs': [r['stderr'] for r in pair_results if r['stderr']]})
            if stop_on_failure:
                break
        else:
            matched = out_match(pair_results[0]['stdout'], pair_results[1]['stdout'])
            if matched:
                diff_matches += 1
            else:
                overall = 'mismatch'
            rec = {'name': name, 'input_sha256': inp_sha, 'status': 'ok' if matched else 'mismatch',
                   'match': matched,
                   'exec_seconds': round(sum(r['exec_seconds'] for r in pair_results), 6),
                   'returncodes': [r['returncode'] for r in pair_results],
                   'stdout_sha256': [hashlib.sha256(norm_out(r['stdout']).encode('utf-8')).hexdigest()[:16] for r in pair_results]}
            if not matched:
                rec['first_output'] = norm_out(pair_results[0]['stdout'])[:400]
                rec['second_output'] = norm_out(pair_results[1]['stdout'])[:400]
            runs.append(rec)
            if not matched and stop_on_failure:
                break

if overall == 'passed' and total_exec > batch_cap:
    overall = 'batch_timeout'

inner_wall = time.perf_counter() - inner_start
print(json.dumps({
    'ok': overall == 'passed',
    'status': overall,
    'exec_seconds': round(total_exec, 6),
    'max_case_exec_seconds': round(max_case_exec, 6),
    'inner_wall_seconds': round(inner_wall, 6),
    'diff_matches': diff_matches if compare else None,
    'diff_total': len(inputs) if compare else None,
    'runs': runs,
}))
"""


def run_sandbox_batch(
    candidates: list[str],
    inputs: list[tuple[str, str]],
    *,
    per_run_cap_s: float,
    batch_cap_s: float,
    compare_outputs: bool = False,
    stop_on_failure: bool = True,
    image: str = SANDBOX_IMAGE,
    memory: str = SANDBOX_MEMORY,
) -> dict:
    """Execute candidate(s) inside a network-less, memory-capped Docker container via stdin JSON."""
    payload = {
        'candidates': candidates,
        'inputs': [{'name': name, 'text': text} for name, text in inputs],
        'per_run_cap_s': float(per_run_cap_s),
        'batch_cap_s': float(batch_cap_s),
        'compare_outputs': bool(compare_outputs),
        'stop_on_failure': bool(stop_on_failure),
        'output_cap_bytes': OUTPUT_CAP_BYTES,
        'int_digit_limit': INT_DIGIT_LIMIT,
    }
    blob = zlib.compress(json.dumps(payload).encode('utf-8'), level=1)
    cmd = [
        'docker', 'run', '--rm', '-i',
        '--network', 'none',
        '--memory', memory,
        '--pids-limit', '64',
        '--cap-drop', 'ALL',
        '--security-opt', 'no-new-privileges',
        '--read-only',
        '--tmpfs', '/tmp:rw,noexec,nosuid,size=64m',
        image, 'python3', '-I', '-c', _SANDBOX_DRIVER,
    ]
    outer_timeout = max(30.0, batch_cap_s + 25.0)
    started = time.perf_counter()
    try:
        proc = subprocess.run(cmd, input=blob, capture_output=True, timeout=outer_timeout)
    except subprocess.TimeoutExpired:
        outer = time.perf_counter() - started
        return {
            'ok': False, 'status': 'sandbox_timeout', 'exec_seconds': 0.0, 'max_case_exec_seconds': 0.0,
            'inner_wall_seconds': 0.0, 'outer_wall_seconds': round(outer, 6),
            'container_overhead_seconds': round(outer, 6),
            'diff_matches': 0 if compare_outputs else None, 'diff_total': len(inputs) if compare_outputs else None,
            'runs': [], 'error': f'docker outer timeout after {outer_timeout:.1f}s',
        }
    except Exception as error:
        outer = time.perf_counter() - started
        return {
            'ok': False, 'status': 'sandbox_error', 'exec_seconds': 0.0, 'max_case_exec_seconds': 0.0,
            'inner_wall_seconds': 0.0, 'outer_wall_seconds': round(outer, 6),
            'container_overhead_seconds': round(outer, 6),
            'diff_matches': 0 if compare_outputs else None, 'diff_total': len(inputs) if compare_outputs else None,
            'runs': [], 'error': f'{type(error).__name__}: {error}',
        }
    outer = time.perf_counter() - started
    stdout = proc.stdout.decode('utf-8', errors='replace').strip()
    stderr = proc.stderr.decode('utf-8', errors='replace').strip()
    if proc.returncode != 0 or not stdout:
        return {
            'ok': False, 'status': 'sandbox_error', 'exec_seconds': 0.0, 'max_case_exec_seconds': 0.0,
            'inner_wall_seconds': 0.0, 'outer_wall_seconds': round(outer, 6),
            'container_overhead_seconds': round(outer, 6),
            'diff_matches': 0 if compare_outputs else None, 'diff_total': len(inputs) if compare_outputs else None,
            'runs': [], 'error': f'docker rc={proc.returncode}: {stderr[:400]}',
        }
    try:
        data = json.loads(stdout.splitlines()[-1])
    except json.JSONDecodeError as error:
        return {
            'ok': False, 'status': 'sandbox_error', 'exec_seconds': 0.0, 'max_case_exec_seconds': 0.0,
            'inner_wall_seconds': 0.0, 'outer_wall_seconds': round(outer, 6),
            'container_overhead_seconds': round(outer, 6),
            'diff_matches': 0 if compare_outputs else None, 'diff_total': len(inputs) if compare_outputs else None,
            'runs': [], 'error': f'invalid sandbox json: {error}',
        }
    inner_wall = float(data.get('inner_wall_seconds') or 0.0)
    data['outer_wall_seconds'] = round(outer, 6)
    data['container_overhead_seconds'] = round(max(0.0, outer - inner_wall), 6)
    data.setdefault('error', None)
    return data


# --------------------------------------------------------------------------------------------------
# V1: Conditional Sandboxed Timing Verification
# --------------------------------------------------------------------------------------------------

def validate_witness_input(model: Model, text: str) -> str | None:
    """Validate an optional witness input against the inferred grammar & constraints; return normalized text or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    norm = text.replace('\\n', '\n').replace('\r\n', '\n').replace('\r', '\n').strip() + '\n'
    try:
        inst = parse_instance(model, norm)
        if inst is None:
            return None
        if check_instance(model, inst) is not None:
            return None
        return norm
    except Exception:
        return None


def run_timing_verification(
    code: str | bytes,
    statement_text: str,
    *,
    cap_seconds: float = TIMING_CAP_SECONDS,
    sandbox_runner: Callable | None = None,
    grammar: GrammarInfo | None = None,
    force_run: bool = False,
    extra_inputs: list[tuple[str, str]] | None = None,
) -> dict:
    """V1: Run max-scale high-work sandboxed timing verification when static complexity risk triggers."""
    src = code.decode('utf-8', errors='replace') if isinstance(code, bytes) else code
    risk = evaluate_static_complexity_risk(src, statement_text)
    base = {
        'schema': SCHEMA,
        'verifier': 'v1_timing',
        'triggered': risk.triggered,
        'trigger_reasons': list(risk.reasons),
        'risk': risk.public(),
        'grammar': None,
        'abstention_reason': None,
        'sandbox_ran': False,
        'cap_seconds': float(cap_seconds),
        'exec_seconds': 0.0,
        'max_case_exec_seconds': 0.0,
        'container_overhead_seconds': 0.0,
        'outer_wall_seconds': 0.0,
        'runs': [],
        'failed_input_shape': None,
        'error': None,
    }
    if not risk.triggered and not force_run and not extra_inputs:
        return base | {'decision': 'accept', 'reason': 'not_triggered'}

    gram = grammar if grammar is not None else infer_grammar(statement_text, require_deterministic=False)
    base['grammar'] = gram.public()
    if not gram.supported or gram.model is None:
        if not risk.triggered and not force_run:
            return base | {'decision': 'accept', 'reason': 'not_triggered'}
        return base | {
            'decision': 'escalate',
            'reason': 'unsupported_grammar',
            'abstention_reason': gram.reason,
        }

    validated_extras: list[tuple[str, str]] = []
    if extra_inputs:
        for wname, wtext in extra_inputs:
            validated = validate_witness_input(gram.model, wtext)
            if validated is not None:
                validated_extras.append((wname, validated))

    if not risk.triggered and not force_run and not validated_extras:
        return base | {'decision': 'accept', 'reason': 'not_triggered'}

    try:
        stress_inputs = build_stress_inputs(gram.model)
    except GenError as error:
        if not risk.triggered and not force_run and validated_extras:
            stress_inputs = []
        else:
            return base | {
                'decision': 'escalate',
                'reason': 'stress_input_generation_failed',
                'abstention_reason': str(error),
            }

    if validated_extras:
        seen = {hashlib.sha256(text.encode('utf-8')).hexdigest() for _, text in stress_inputs}
        for wname, validated in validated_extras:
            digest = hashlib.sha256(validated.encode('utf-8')).hexdigest()
            if digest not in seen:
                seen.add(digest)
                stress_inputs.append((wname, validated))

    runner = sandbox_runner or run_sandbox_batch
    res = runner(
        [src],
        stress_inputs,
        per_run_cap_s=cap_seconds,
        batch_cap_s=cap_seconds * len(stress_inputs),
        compare_outputs=False,
        stop_on_failure=True,
    )
    passed = bool(res.get('ok')) and res.get('status') == 'passed' and float(res.get('max_case_exec_seconds', 0.0)) <= cap_seconds
    runs = res.get('runs') or []
    failed_shape = None
    if not passed:
        by_name = {name: text for name, text in stress_inputs}
        bad = next((r for r in runs if r.get('status') != 'ok'), None)
        if bad is not None:
            raw_inp = by_name.get(bad.get('name'), '')
            first_line = raw_inp.splitlines()[0][:80] if raw_inp else ''
            failed_shape = f"{gram.kind or 'max_scale'} ({bad.get('name')}, header={first_line!r}, {len(raw_inp)} chars)"
        elif stress_inputs:
            name0, raw_inp = stress_inputs[0]
            first_line = raw_inp.splitlines()[0][:80] if raw_inp else ''
            failed_shape = f"{gram.kind or 'max_scale'} ({name0}, header={first_line!r}, {len(raw_inp)} chars)"
    return base | {
        'decision': 'accept' if passed else 'escalate',
        'reason': 'timing_passed' if passed else f"timing_{res.get('status', 'failed')}",
        'sandbox_ran': True,
        'exec_seconds': float(res.get('exec_seconds') or 0.0),
        'max_case_exec_seconds': float(res.get('max_case_exec_seconds') or 0.0),
        'container_overhead_seconds': float(res.get('container_overhead_seconds') or 0.0),
        'outer_wall_seconds': float(res.get('outer_wall_seconds') or 0.0),
        'runs': runs,
        'failed_input_shape': failed_shape,
        'error': res.get('error'),
    }


# --------------------------------------------------------------------------------------------------
# V2: Bounded Tier-2 Differential Verification
# --------------------------------------------------------------------------------------------------

def tier2_eligible(stage: dict) -> tuple[bool, str]:
    """Return whether a local stage is a clean 513..1024-token authoritative public pass."""
    tokens = stage.get('first_reply_tokens')
    lo, hi = TIER2_TOKEN_RANGE
    if type(tokens) is not int or not (lo <= tokens <= hi):
        return False, 'tokens_outside_tier2_range'
    if stage.get('repairs', 0):
        return False, 'repair_started'
    if stage.get('truncations', 0) or stage.get('truncated'):
        return False, 'truncation'
    if stage.get('error_category'):
        return False, 'local_error'
    actions, elapsed = stage.get('actions'), stage.get('elapsed_seconds')
    if type(actions) is not int or not 0 <= actions <= 3:
        return False, 'action_limit'
    if type(elapsed) not in (int, float) or not 0 <= elapsed <= 45.0:
        return False, 'local_deadline'
    if stage.get('format_errors', 0):
        return False, 'format_error'
    if stage.get('public_failures', 0):
        return False, 'public_failure'
    if stage.get('public_hash_mismatches', 0):
        return False, 'public_hash_mismatch'
    if stage.get('exit_status') != 'Submitted':
        return False, 'not_submitted'
    digest = stage.get('submission_sha256')
    checks = stage.get('public_checks') or ()
    matched = any(
        check and check.get('authoritative') is True and check.get('status') == 'passed'
        and type(check.get('total')) is int and check['total'] > 0
        and type(check.get('passed')) is int and check['passed'] == check['total']
        and check.get('source_sha256') and check['source_sha256'] == digest
        for check in checks
    )
    if not matched:
        return False, 'no_exact_public_pass'
    return True, 'eligible'


def run_tier2_diff_verification(
    code1: str | bytes,
    statement_text: str,
    *,
    attempt2_runner: Callable[[int], dict],
    stage: dict | None = None,
    seed: int = 2108,
    diff_cap_seconds: float = TIER2_DIFF_CAP_SECONDS,
    timing_cap_seconds: float = TIMING_CAP_SECONDS,
    sandbox_runner: Callable | None = None,
    seed_offset: int = ATTEMPT2_SEED_OFFSET,
    extra_inputs: list[tuple[str, str]] | None = None,
    skip_v1: bool = False,
) -> dict:
    """V2: Bounded Tier-2 differential verification (8 deterministic small/boundary inputs + V1 timing)."""
    src1_bytes = code1 if isinstance(code1, bytes) else code1.encode('utf-8')
    src1 = src1_bytes.decode('utf-8', errors='replace')
    attempt2_seed = seed + seed_offset
    result: dict[str, Any] = {
        'schema': SCHEMA,
        'verifier': 'v2_tier2_diff',
        'decision': 'escalate',
        'reason': 'uninitialized',
        'abstention_reason': None,
        'trigger_reasons': [],
        'grammar': None,
        'v1': None,
        'attempt2_seed': attempt2_seed,
        'attempt2_ran': False,
        'attempt2_gpu_s': 0.0,
        'attempt2_wall_s': 0.0,
        'attempt2_tokens': None,
        'attempt2_coding_s': 0.0,
        'attempt2_outer_wall_s': 0.0,
        'attempt2_actions': None,
        'attempt2_hash': None,
        'attempt2_passed_public': False,
        'attempt2': None,
        'hash_identical': None,
        'eligible': False,
        'grammar_supported': None,
        'v2_order': 'v1_then_v2_grammar',
        'diff_matches': 0,
        'diff_total': DIFF_INPUT_COUNT,
        'diff_inputs_count': 0,
        'exec_seconds': 0.0,
        'container_overhead_seconds': 0.0,
        'outer_wall_seconds': 0.0,
        'diff_runs': [],
        'disagreement': None,
        'error': None,
    }

    if stage is not None:
        ok, why = tier2_eligible(stage)
        if ok and hashlib.sha256(src1_bytes).hexdigest() != stage.get('submission_sha256'):
            ok, why = False, 'submission_hash_mismatch'
        if not ok:
            result['reason'] = f'not_tier2_eligible:{why}'
            result['abstention_reason'] = why
            return result
    result['eligible'] = True

    # ORDER (Astra/H2 plan): V1 timing runs BEFORE any V2 grammar rejection, so a scaling failure on a statement V2 cannot
    # difference-test is still caught and labelled `v1_failed:*` (trigger T1-V1) instead of `unsupported_grammar`.
    if not skip_v1:
        v1 = run_timing_verification(
            src1, statement_text, cap_seconds=timing_cap_seconds, sandbox_runner=sandbox_runner,
        )
        result['v1'] = v1
        result['trigger_reasons'] = list(v1.get('trigger_reasons') or [])
        result['exec_seconds'] = round(result['exec_seconds'] + float(v1.get('exec_seconds') or 0.0), 6)
        result['container_overhead_seconds'] = round(
            result['container_overhead_seconds'] + float(v1.get('container_overhead_seconds') or 0.0), 6
        )
        result['outer_wall_seconds'] = round(
            result['outer_wall_seconds'] + float(v1.get('outer_wall_seconds') or 0.0), 6
        )
        if v1['decision'] != 'accept':
            result['reason'] = f"v1_failed:{v1['reason']}"
            result['abstention_reason'] = v1.get('abstention_reason')
            result['error'] = v1.get('error')
            return result

    # Fail closed BEFORE calling Ollama if the statement grammar or determinism is unsupported.
    gram = infer_grammar(statement_text, require_deterministic=True)
    result['grammar'] = gram.public()
    result['grammar_supported'] = gram.supported
    if not gram.supported or gram.model is None:
        result['reason'] = 'unsupported_grammar'
        result['abstention_reason'] = gram.reason
        return result

    try:
        diff_inputs = build_diff_inputs(gram.model, DIFF_INPUT_COUNT)
    except GenError as error:
        result['reason'] = 'diff_input_generation_failed'
        result['abstention_reason'] = str(error)
        return result

    if extra_inputs:
        for wname, wtext in extra_inputs:
            validated = validate_witness_input(gram.model, wtext)
            if validated is not None:
                diff_inputs.append((wname, validated))
    expected_total = len(diff_inputs)
    result['diff_total'] = expected_total
    result['diff_inputs_count'] = expected_total

    # Independent fresh no-history 2nd-seed local Qwen solve.
    result['attempt2_ran'] = True
    attempt_started = time.perf_counter()
    try:
        a2 = attempt2_runner(attempt2_seed)
    except Exception as error:
        result['reason'] = 'attempt2_error'
        result['error'] = f'{type(error).__name__}: {error}'
        result['attempt2_outer_wall_s'] = round(time.perf_counter() - attempt_started, 6)
        result['attempt2_wall_s'] = result['attempt2_outer_wall_s']
        return result

    outer_s = a2.get('outer_wall_seconds', a2.get('wall_seconds'))
    coding_s = a2.get('coding_seconds', a2.get('wall_seconds'))
    result['attempt2_gpu_s'] = round(float(a2.get('gpu_seconds') or 0.0), 6)
    result['attempt2_wall_s'] = round(float(a2.get('wall_seconds') or 0.0), 6)
    result['attempt2_outer_wall_s'] = round(float(outer_s or 0.0), 6)
    result['attempt2_coding_s'] = round(float(coding_s or 0.0), 6)
    result['attempt2_tokens'] = a2.get('first_reply_tokens')
    result['attempt2_actions'] = a2.get('actions')
    result['attempt2'] = {k: v for k, v in a2.items() if k != 'source'}

    if not a2.get('accepted') or a2.get('source') is None:
        result['reason'] = f"attempt2_rejected:{a2.get('reason', 'not_accepted')}"
        return result

    src2_raw = a2['source']
    src2_bytes = src2_raw if isinstance(src2_raw, bytes) else src2_raw.encode('utf-8')
    src2 = src2_bytes.decode('utf-8', errors='replace')
    sha1 = hashlib.sha256(src1_bytes).hexdigest()
    sha2 = hashlib.sha256(src2_bytes).hexdigest()
    result['attempt2_hash'] = sha2
    result['hash_identical'] = (sha1 == sha2)
    if a2.get('source_sha256') is not None and sha2 != a2.get('source_sha256'):
        result['reason'] = 'attempt2_rejected:submission_hash_mismatch'
        return result
    result['attempt2_passed_public'] = True
    if stage is not None:
        limits = ATTEMPT2_LIMITS
        actions, tokens = a2.get('actions'), a2.get('first_reply_tokens')
        # The 15 s limit binds the local CODING clock; the 45 s outer wall is only a safety cap on the whole attempt.
        if type(coding_s) not in (int, float) or not 0 <= coding_s <= limits['max_seconds']:
            result['reason'] = 'attempt2_rejected:coding_clock_limit'
            return result
        if type(outer_s) not in (int, float) or not 0 <= outer_s <= limits['outer_wall_seconds']:
            result['reason'] = 'attempt2_rejected:outer_wall_limit'
            return result
        if (type(actions) is not int or not 0 <= actions <= limits['max_actions']
                or type(tokens) is not int or not 0 <= tokens <= limits['max_first_tokens']
                or a2.get('repairs') != limits['repairs']):
            result['reason'] = 'attempt2_rejected:attempt_limits'
            return result

    runner = sandbox_runner or run_sandbox_batch
    diff_res = runner(
        [src1, src2],
        diff_inputs,
        per_run_cap_s=diff_cap_seconds,
        batch_cap_s=diff_cap_seconds,
        compare_outputs=True,
        stop_on_failure=True,
    )
    result['diff_runs'] = diff_res.get('runs') or []
    result['diff_matches'] = int(diff_res.get('diff_matches') or 0)
    result['diff_total'] = int(diff_res.get('diff_total') or expected_total)
    result['exec_seconds'] = round(result['exec_seconds'] + float(diff_res.get('exec_seconds') or 0.0), 6)
    result['container_overhead_seconds'] = round(
        result['container_overhead_seconds'] + float(diff_res.get('container_overhead_seconds') or 0.0), 6
    )
    result['outer_wall_seconds'] = round(
        result['outer_wall_seconds'] + float(diff_res.get('outer_wall_seconds') or 0.0), 6
    )
    result['diff_exec_s'] = float(diff_res.get('exec_seconds') or 0.0)
    result['error'] = diff_res.get('error')

    if diff_res.get('status') == 'mismatch':
        by_name = {name: text for name, text in diff_inputs}
        bad = next((r for r in result['diff_runs'] if r.get('status') == 'mismatch'), None)
        if bad is not None and bad.get('first_output') is not None and bad.get('second_output') is not None:
            inp_text = by_name.get(bad.get('name'), '')
            result['disagreement'] = {
                'input': inp_text[:400],
                'first_output': str(bad['first_output'])[:400],
                'second_output': str(bad['second_output'])[:400],
                'both_terminated': True,
            }

    if diff_res.get('ok') and diff_res.get('status') == 'passed' and result['diff_matches'] == expected_total:
        result['decision'] = 'accept'
        result['reason'] = 'tier2_diff_and_v1_passed'
    else:
        result['decision'] = 'escalate'
        result['reason'] = f"diff_{diff_res.get('status', 'failed')}"
    return result
