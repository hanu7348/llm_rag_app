"""Turn transcribed answer-sheet pages into per-question answers. No model calls here."""
import re

# 1a)  1(a)  1.a)  Q1(a)  Question 1(a)  -- the letters o/l/i/I/| cover common misreadings of digits.
LABEL = re.compile(r'^\W{0,2}(?:(?P<q>q(?:uestion|n|no)?|ans(?:wer)?)\s*[.:\-]?\s*)?\(?(?P<num>\d{1,2}|[lI|i])\s*'
                   r'(?P<sep>[).:\-]?\s*)\(?(?P<sub>[a-hA-H])\s*(?:\)|[.:](?=\s|$)|$)[.:]?\s*', re.I)
NUMBER = re.compile(r'^\(?(?P<q>(?:q(?:uestion|n|no)?|ans(?:wer)?)\s*[.:\-]?\s*)?(?P<num>\d{1,2})\s*(?:[).:](?!\d)|$)\s*', re.I)
LETTER = re.compile(r'^\((?P<sub>[a-h])\)\s*', re.I)
PRINTED_MARKS = re.compile(r'^\s*(?:teacher[- ]awarded |awarded )?marks?\s*(?:awarded)?\s*[:=]\s*(\d+(?:\.\d+)?)\s*/\s*\d+\s*$', re.I)
PRINTED_TOTAL = re.compile(r'\b(?:grand\s+total|total\s+marks(?:\s+(?:awarded|obtained|scored))?|marks\s+(?:awarded|obtained|scored))\s*[:=\-]\s*'
                           r'(\d{1,3}(?:\.\d+)?)(?:\s*/\s*(\d{1,3}))?', re.I)
LOOKALIKE = {'0': 'a', '6': 'b'}


def canon(label):
    return re.sub(r'[^a-z0-9]', '', re.sub(r'^\s*(question|qn|q)\b\.?', '', str(label).lower()))


def split_answers(pages, labels):
    """Assign text to questions by the labels written on the sheet; unlabelled text continues the previous answer."""
    known = {canon(label): label for label in labels}
    order = list(known)
    answers, current, last_item = {}, None, None

    def expected():
        position = order.index(current) + 1 if current in order else 0
        return order[position] if position < len(order) and (current is None or current in order) else None

    def detect(line):
        """Return (canonical label, remaining text, note) when a line starts a question."""
        match = LABEL.match(line)
        if match:
            digit = match['num'] if match['num'].isdigit() else '1'
            key = digit + match['sub'].lower()
            # "1) a) ..." can also be a nested list, so it must not reopen a question already seen.
            if key in known and not (match['sep'].strip() and key in answers):
                return key, line[match.end():], None
            if key not in known and match['num'].isdigit() and not match['sep'].strip():
                if digit in known:
                    return (digit, line, None) if digit != current else None
                return key, line[match.end():], f'Label "{key}" is not in the question mapping. Select the right question.'
        wanted = expected()
        match = LETTER.match(line)
        if match and current is None and wanted and wanted.endswith(match['sub'].lower()):
            return wanted, line[match.end():], f'Only "({match["sub"]})" was readable; assumed question {known[wanted]}.'
        match = NUMBER.match(line)
        if match:
            number = match['num']
            guess = number[:-1] + LOOKALIKE.get(number[-1], '')
            in_list = last_item is not None and int(number) == last_item + 1
            if number in known and (match['q'] or (number == wanted and not in_list)):
                return number, line[match.end():], None
            if len(number) == 2 and guess == wanted and not in_list:
                return wanted, line[match.end():], f'Label read as "{number}"; assumed question {known[wanted]}.'
        return None

    for page in pages:
        if page.get('cover'):
            continue
        lines = page['text'].splitlines()
        while lines and not lines[-1].strip():
            lines.pop()
        # A printed booklet page number is not part of the answer.
        if lines and re.fullmatch(r'\s*\d{1,3}\s*', lines[-1]) and abs(int(lines[-1]) - page['page']) <= 2:
            lines.pop()
        carried = False
        for line in lines:
            found = detect(line.strip())
            if found:
                current, line, note = found
                last_item = None
                if note:
                    page['warnings'].append(note)
            elif line.strip() and current is not None and not carried and page['page'] not in answers[current]['page_numbers']:
                carried = True
                page['warnings'].append(f'The start of this page was joined to question {known.get(current, current)} as a continuation. Check it.')
            marks = PRINTED_MARKS.match(line)
            item = re.match(r'\s*\(?(\d{1,2})[).]\s', line)
            if item:
                last_item = int(item[1])
            key = current
            if key is None:
                if not line.strip():
                    continue
                key = f"UNKNOWN-page-{page['page']}"
            answer = answers.setdefault(key, {'number': known.get(key, key), 'text': '', 'teacher_marks': None, 'page_numbers': []})
            if page['page'] not in answer['page_numbers']:
                answer['page_numbers'].append(page['page'])
            if marks and key in known:
                answer['teacher_marks'] = float(marks[1])
            else:
                answer['text'] += line.rstrip() + '\n'
    for answer in answers.values():
        answer['text'] = answer['text'].strip()
    ordered = [answers[k] for k in order if k in answers]
    return ordered + [a for k, a in answers.items() if k not in known]


def read_marks_table(table):
    """Accept a row only when its digits add up to the written total. Returns (marks by label, warnings)."""
    marks, warnings, totals = {}, [], []
    for row in table.get('rows', []):
        number = canon(row.get('question', ''))
        cells = {c: row.get(c) for c in 'abcde' if row.get(c) is not None}
        total = row.get('total')
        if not number or (not cells and total is None):
            continue
        totals.append(total)
        if total is None or (cells and abs(sum(cells.values()) - total) > 0.01):
            warnings.append(f'Marks for question {number} do not add up to the written total. Enter them from your sheet.')
        elif cells:
            marks.update({number + c: value for c, value in cells.items()})
            marks[number] = total
        else:
            marks[number] = total
    grand = table.get('grand_total')
    if totals and (grand is None or None in totals or abs(sum(totals) - grand) > 0.01):
        warnings.append('The grand total does not match the question totals. Check every mark against your sheet.')
    return marks, warnings


def cover_total(table):
    """Total written on the cover. It is verified only when the question rows add up to it."""
    grand = table.get('grand_total')
    if grand is None:
        return None
    _, warnings = read_marks_table(table)
    rows = [r for r in table.get('rows', []) if r.get('total') is not None]
    return {'total': grand, 'verified': bool(rows) and not warnings}


def printed_total(text):
    """Total written as a line of text on the first page, for sheets without a marks table."""
    match = PRINTED_TOTAL.search(text)
    return {'total': float(match[1]), 'verified': False} if match else None


def paper_total(test, answers, cover=None, confirmed=False):
    """Return (total, maximum, source). The total is only ever copied or added up, never judged.

    Sources: cover = first page, adds up; unverified = first page, could not be cross-checked;
    questions = marks read beside each answer; student = entered or corrected by the student;
    mismatch = the booklet total is larger than this test allows, so the test has the wrong questions.
    """
    limits = {q['number']: q['max_marks'] for q in test['questions']}
    full = test.get('total_marks') or sum(limits.values())
    included = sum(limits.get(a['number'], 0) for a in answers)
    incomplete = bool(test.get('total_marks')) and included < full
    maximum = full if test.get('total_marks') else included
    marks = [a.get('teacher_marks') for a in answers]
    added = sum(marks) if marks and None not in marks else None
    if cover and cover['verified'] and cover['total'] > full:
        return cover['total'], None, 'mismatch'
    usable = cover if cover and 0 <= cover['total'] <= full else None
    if usable and usable['verified'] and (not confirmed or added is None or abs(added - usable['total']) < 0.01):
        return usable['total'], full, 'cover'
    if confirmed and added is not None:
        return added, maximum, 'student'
    if usable:
        return usable['total'], full, 'cover' if added is not None and abs(added - usable['total']) < 0.01 else 'unverified'
    # Fewer questions than the paper needs: some may be unattempted or simply not read, so do not call it certain.
    return added, maximum, None if added is None else 'unverified' if incomplete else 'questions'


def apply_marks(answers, marks, questions, warnings):
    """Copy verified cover marks onto answers and add questions that have marks but no readable text."""
    by_key = {canon(a['number']): a for a in answers}
    result = []
    for question in questions:
        key = canon(question['number'])
        answer, value = by_key.pop(key, None), marks.get(key)
        if value is not None and not 0 <= value <= question['max_marks']:
            warnings.append(f"Marks read for {question['number']} exceed its maximum. Enter them from your sheet.")
            value = None
        if answer is None and value is not None:
            warnings.append(f"No answer text was found for {question['number']}. It was added as unattempted; check the sheet.")
            answer = {'number': question['number'], 'text': '', 'teacher_marks': None, 'page_numbers': []}
        if answer is not None:
            answer['teacher_marks'] = value
            result.append(answer)
    return result + list(by_key.values())
