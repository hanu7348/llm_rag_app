"""Generate three typed, synthetic booklets with a marks table on the first page. Not a handwriting accuracy test."""
from pathlib import Path
import fitz

OUT = Path(__file__).resolve().parents[1] / 'output' / 'pdf'
NOTE = 'SIT / Original synthetic fixture - not an actual examination or student record'
ANSWERS = {
    'high': (9, 5,
             'The Waterfall model develops software in sequential phases. The phases are requirements, design, implementation, testing, deployment and maintenance. '
             'Each phase is finished before the next one starts. One limitation is that a requirement changed late is costly, because completed work must be redone.',
             'Finding risks early gives the team time to assess likelihood and impact and to plan mitigation. For example, if a key developer may leave, cross-training and a backup staffing plan reduce the impact.'),
    'middle': (5, 4,
               'The Waterfall model works in sequential phases. First the requirements are collected. Next the software is designed and implemented. '
               'However, the phases can always be completed in any random order without affecting the result.',
               'Finding risks early helps the team prepare. A developer may be absent, so documentation and cross-training can reduce the impact.'),
    'low': (3, 1,
            'The Waterfall model is a way to make software. It collects requirements and then writes the code.',
            'Risks are problems in a project.')}


def cell(page, rect, text, size=12, align=1):
    page.draw_rect(rect, width=1)
    page.insert_textbox(rect + (4, 9, -4, 0), str(text), fontsize=size, align=align)


for name, (a, b, first, second) in ANSWERS.items():
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 70), 'ANSWER BOOKLET - MARKS SHEET', fontsize=20)
        page.insert_text((60, 100), 'Software Engineering and Project Management - Demo Test', fontsize=12)
        widths, x0, y = (90, 55, 55, 55, 55, 55, 80), 60, 150
        for row in (('Q. No.', 'a', 'b', 'c', 'd', 'e', 'Total'), ('1', a, b, '', '', '', a + b)):
            x = x0
            for width, value in zip(widths, row):
                cell(page, fitz.Rect(x, y, x + width, y + 34), value)
                x += width
            y += 34
        cell(page, fitz.Rect(x0, y, x0 + sum(widths[:-1]), y + 38), 'Grand Total')
        cell(page, fitz.Rect(x0 + sum(widths[:-1]), y, x0 + sum(widths), y + 38), a + b, 15)
        page.insert_text((60, 800), NOTE, fontsize=8)
        for label, text in (('1 a)', first), ('1 b)', second)):
            page = doc.new_page()
            page.insert_textbox(fitz.Rect(60, 60, 535, 700), f'{label} {text}', fontsize=14, lineheight=1.6)
        doc.save(str(OUT / f'sample-booklet-{name}.pdf'))
print(f'Generated three synthetic booklets in {OUT}')
