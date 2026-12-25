# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""facts.py: every number and every name a film puts on screen, checked against the film's own fact sheet.

    python3.11 facts.py check TEXTS.json FACTS.md [--out CHECKED.json]      # exit 0 only if every text stands

TEXTS.json is the list of everything that will be readable on screen (a design sequence or graphics on the
picture write it; one row per text):

  {"id": "mast", "text": "Relay mast, 48 m", "basis": "sourced", "names": ["Relay mast"],
   "quote": "the relay mast is 48 m tall"}
  {"id": "speed", "text": "about 1,670 km/h", "basis": "derived", "names": [],
   "from": ["circumference of 40,075 km", "one turn in 24 h"], "expr": "40075 / 24", "how": "circumference / day",
   "round_to": 10, "approx_word": "about"}
  {"id": "title", "text": "Before dawn", "basis": "plain"}

  sourced   "quote" is a passage of the fact sheet, word for word. Every number in the text must be in that
            passage, and every name in "names" must be in the fact sheet, spelled the same.
  derived   computed from sourced facts: "from" are passages of the fact sheet, "expr" is the arithmetic (numbers
            and + - * / only; each number in it comes from the passages or is listed in "constants", which is for
            unit conversions), "how" says it in words. The value must equal the number shown, to the digits shown;
            a coarser rounding needs "round_to" and a word in the text that says so ("approx_word").
            A derived text without a number gives "from" and "how" only.
  plain     no number and no name (a mood, a direction): nothing to check, and a digit in it is an error.

Numbers are compared as values: "2,179", "2 179" and "2179" are the same number. The result file records, for
every text, whether it is sourced or derived: derived ones are marked as such in the film's record.
A film without a fact sheet can put only plain texts on screen.
"""
import ast
import hashlib
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

NUM = re.compile(r'\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d[\d,.]*\d|\d')
BASES = ('sourced', 'derived', 'plain')


def numbers(text):
    """The numbers written in a text, as (Decimal, decimals shown, the written form)."""
    out = []
    for m in NUM.finditer(str(text)):
        raw = m.group(0)
        s = re.sub(r'[ \u00a0\u202f]', '', raw).rstrip('.,')
        if re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d+)?', s):
            s = s.replace(',', '')
        elif re.fullmatch(r'\d+,\d+', s):
            s = s.replace(',', '.')                                   # a decimal comma
        elif s.count('.') > 1 or ',' in s:
            for part in re.split(r'[.,]', s):                         # a date or a version: each part is a number
                if part:
                    out.append((Decimal(part), 0, part))
            continue
        try:
            out.append((Decimal(s), len(s.partition('.')[2]), raw))
        except InvalidOperation:
            pass
    return out


def norm(text):
    """A passage as it is compared: lower case, one space between words, without markdown marks."""
    t = re.sub(r'[*_`#>|]', ' ', str(text))
    t = t.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"').replace('\u2013', '-').replace('\u2014', '-')
    return re.sub(r'\s+', ' ', t).strip().lower()


def value(expr):
    """The value of an arithmetic expression, and the numbers written in it. Nothing but numbers and + - * / ( )."""
    used = []

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            used.append(Decimal(str(n.value)))
            return float(n.value)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(n.left), ev(n.right)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else a / b
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        raise ValueError('only numbers and + - * / ( ) are allowed in "expr"')
    return ev(ast.parse(str(expr).replace(',', ''), mode='eval')), used


def check(texts, facts):
    """(rows, problems). rows: one per text with its mark; problems: sentences, empty if every text stands."""
    sheet = norm(facts or '')
    sheet_numbers = {n for n, _, _ in numbers(facts or '')}
    rows, bad, seen = [], [], set()
    items = texts.get('texts') if isinstance(texts, dict) else texts
    for k, it in enumerate(items or []):
        tid = str(it.get('id') or '#%d' % (k + 1))
        text = str(it.get('text') or '')
        basis = it.get('basis')
        e = lambda s: bad.append('%s ("%s"): %s' % (tid, text[:48], s))        # noqa: E731
        if tid in seen:
            e('the id is used twice')
        seen.add(tid)
        if not text.strip():
            e('no text')
        if basis not in BASES:
            e('"basis" must be one of %s' % ', '.join(BASES))
            continue
        shown = numbers(text)
        names = it.get('names') or []
        row = dict(id=tid, text=text, mark=basis, numbers=[str(n) for n, _, _ in shown], names=names)
        if basis == 'plain':
            if shown:
                e('a number on screen needs a source: basis "sourced" with the passage, or "derived"')
            if names:
                e('a name on screen needs a source: basis "sourced"')
            rows.append(row)
            continue
        if not sheet:
            e('this film has no fact sheet: only plain texts can go on screen')
            continue
        if not isinstance(it.get('names'), list):
            e('"names" is missing: list the names this text shows ([] if none)')
        for name in names:
            if norm(name) not in sheet:
                e('the name "%s" is not in the fact sheet (same spelling)' % name)
        quotes = [it.get('quote')] if basis == 'sourced' else list(it.get('from') or [])
        quotes = [q for q in quotes if q]
        if not quotes:
            e('no passage of the fact sheet given (%s)' % ('"quote"' if basis == 'sourced' else '"from"'))
        for q in quotes:
            if len(norm(q)) < 6 or norm(q) not in sheet:
                e('this passage is not in the fact sheet word for word: "%s"' % str(q)[:80])
        quoted = {n for q in quotes for n, _, _ in numbers(q)}
        if basis == 'sourced':
            for n, _, raw in shown:
                if n not in quoted:
                    e('the number %s is not in the quoted passage%s' % (raw, ' (it is elsewhere in the fact sheet: quote that passage)' if n in sheet_numbers else ''))
        else:
            if not str(it.get('how') or '').strip():
                e('"how" is missing: say in words how it was derived')
            if shown:
                if not it.get('expr'):
                    e('a derived number needs "expr", the arithmetic that gives it')
                else:
                    try:
                        val, used = value(it['expr'])
                    except (ValueError, SyntaxError, ZeroDivisionError) as exc:
                        e('"expr" cannot be computed: %s' % exc)
                        val, used = None, []
                    consts = {Decimal(str(c)) for c in (it.get('constants') or [])}
                    for u in used:
                        if u not in quoted and u not in consts:
                            e('the number %s in "expr" is neither in the "from" passages nor in "constants"' % u)
                    target = [s for s in shown if s[2] == str(it.get('shows'))] if it.get('shows') else shown
                    if len(target) != 1:
                        e('the text shows %d numbers: name the derived one in "shows", written as on screen' % len(shown))
                    elif val is not None:
                        n, dec, raw = target[0]
                        tol = float(it['round_to']) / 2 if it.get('round_to') else 0.5 * 10 ** -dec
                        if abs(float(n) - val) > tol * (1 + 1e-9):
                            e('shows %s but "expr" gives %.6g' % (raw, val))
                        if it.get('round_to') and float(it['round_to']) > 10 ** -dec:
                            w = str(it.get('approx_word') or '')
                            if not w or w.lower() not in text.lower():
                                e('rounded to %s: the text must say so with a word ("approx_word", for example "about")' % it['round_to'])
                        row['value'] = val
                    for n, _, raw in shown:
                        if target and len(target) == 1 and (n, raw) != (target[0][0], target[0][2]) and n not in quoted:
                            e('the number %s is not in the "from" passages' % raw)
        rows.append(row)
    return rows, bad


def main(argv):
    if len(argv) < 3 or argv[0] != 'check':
        print(__doc__)
        return 2
    texts = json.loads(Path(argv[1]).read_text())
    fp = Path(argv[2])
    facts = fp.read_text(errors='replace') if fp.is_file() else ''
    rows, bad = check(texts, facts)
    for b in bad:
        print('PROBLEM', b)
    n = dict((b, sum(r['mark'] == b for r in rows)) for b in BASES)
    print('%d texts: %d sourced, %d derived, %d plain; %d problems%s' % (len(rows), n['sourced'], n['derived'], n['plain'], len(bad),
                                                                       '' if facts else ' (no fact sheet at %s)' % fp))
    if '--out' in argv:
        out = dict(ok=not bad, facts_sha256=hashlib.sha256(facts.encode()).hexdigest() if facts else None,
                   texts_sha256=hashlib.sha256(Path(argv[1]).read_bytes()).hexdigest(), texts=rows, problems=bad)
        Path(argv[argv.index('--out') + 1]).write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
