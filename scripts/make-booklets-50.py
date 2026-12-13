"""Generate a synthetic 50-mark test: paper, scheme, notes and three typed booklets. Not a handwriting accuracy test."""
from pathlib import Path
import fitz

OUT = Path(__file__).resolve().parents[1] / 'output' / 'pdf-50-marks'
OUT.mkdir(parents=True, exist_ok=True)
NOTE = 'SIT / Original synthetic fixture - not an actual examination or student record'
# label: (question, scheme, reference note, {booklet: (marks, answer)})
TEST = {
    '1(a)': ('Explain the Waterfall model, including its phases and one limitation.',
             'Sequential development: 2 marks. Requirements, design, implementation, testing, deployment and maintenance: 6 marks, 1 per phase. One limitation with explanation: 2 marks.',
             'The Waterfall model organizes software work into sequential phases: requirements, design, implementation, testing, deployment and maintenance. Each phase follows the previous one. A limitation is that changes identified late require revisiting completed work and are costly.',
             {'high': (9, 'The Waterfall model develops software in sequential phases. The phases are requirements, design, implementation, testing, deployment and maintenance. One limitation is that a late change is costly because completed work must be redone.'),
              'middle': (6, 'The Waterfall model works in sequential phases. The phases are requirements, design, implementation and testing. The phases can be completed in any random order without affecting the result.'),
              'low': (3, 'The Waterfall model is a way to make software. It collects requirements and then writes the code.')}),
    '1(b)': ('Explain the Spiral model and its main advantage.',
             'Iterative cycles: 3 marks. Planning, risk analysis, engineering and evaluation in each cycle: 4 marks. Main advantage, risk handling in every cycle: 3 marks.',
             'The Spiral model develops software in repeated cycles. Each cycle contains planning, risk analysis, engineering and customer evaluation. Its main advantage is that risks are identified and reduced in every cycle. It reduces risk but does not remove it, and it needs expertise in risk assessment.',
             {'high': (9, 'The Spiral model repeats cycles. Every cycle has planning, risk analysis, engineering and evaluation by the customer. Its main advantage is that risks are found and reduced in every cycle.'),
              'middle': (6, 'The Spiral model is developed in cycles with planning and engineering. It is completely risk free.'),
              'low': (3, 'The Spiral model looks like a spiral and has many rounds.')}),
    '2(a)': ('Explain why identifying project risks early is useful. Give one example.',
             'Identify uncertainty before it becomes an issue: 2 marks. Assess likelihood and impact: 2 marks. Plan mitigation or contingency: 4 marks. Relevant example: 2 marks.',
             'A risk is an uncertain event that can affect project objectives. Early identification gives time to assess likelihood and impact and to plan mitigation or contingency. Example: a key developer may become unavailable; cross-training and a backup staffing plan reduce the impact.',
             {'high': (9, 'Finding risks early gives the team time to assess likelihood and impact and to plan mitigation. For example, if a key developer may leave, cross-training and a backup staffing plan reduce the impact.'),
              'middle': (7, 'Finding risks early helps the team prepare. A developer may be absent, so documentation and cross-training can reduce the impact.'),
              'low': (3, 'Risks are problems in a project.')}),
    '2(b)': ('Differentiate between functional and non-functional requirements with examples.',
             'Functional requirement definition: 3 marks. Non-functional requirement definition: 3 marks. One example of each: 4 marks.',
             'Functional requirements describe what the system must do, for example withdrawing cash at an ATM. Non-functional requirements describe how well the system must work, such as performance, security and usability, for example responding within two seconds.',
             {'high': (9, 'Functional requirements say what the system must do, for example an ATM must allow cash withdrawal. Non-functional requirements say how well it works, for example the ATM must respond within two seconds.'),
              'middle': (5, 'Functional requirements say what the system must do, for example cash withdrawal. Response time is also a functional requirement.'),
              'low': (4, 'Functional requirements are the functions of the system like login.')}),
    '3(a)': ('Explain white box testing and black box testing.',
             'White box testing, based on internal code structure: 4 marks. Black box testing, based on inputs and outputs without code knowledge: 4 marks. One technique of either: 2 marks.',
             'White box testing checks the internal structure of the code, for example with basis path testing. Black box testing checks inputs and outputs against the requirements without knowledge of the code, for example with equivalence partitioning or boundary value analysis.',
             {'high': (9, 'White box testing checks the internal structure of the code, for example basis path testing. Black box testing checks inputs and outputs without knowing the code, for example boundary value analysis.'),
              'middle': (6, 'White box testing uses the internal code. Black box testing checks the output.'),
              'low': (2, 'Testing is done to find errors in the software.')}),
}


def document(name, title, paragraphs):
    with fitz.open() as doc:
        page, y = None, 999
        for text in paragraphs:
            if y > 660:
                page, y = doc.new_page(), 120
                page.insert_text((60, 70), title, fontsize=18)
                page.insert_text((60, 800), NOTE, fontsize=8)
            spare = page.insert_textbox(fitz.Rect(60, y, 535, 780), text, fontsize=12, lineheight=1.5)
            assert spare >= 0, f'{name}: text does not fit'
            y = 780 - spare + 14
        doc.save(str(OUT / name))


def booklet(name):
    marks = {label: item[3][name][0] for label, item in TEST.items()}
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((60, 70), 'ANSWER BOOKLET - MARKS SHEET', fontsize=20)
        page.insert_text((60, 100), 'Software Engineering and Project Management - Maximum marks: 50', fontsize=12)
        widths, y = (90, 55, 55, 55, 55, 55, 80), 150
        rows = [('Q. No.', 'a', 'b', 'c', 'd', 'e', 'Total')]
        for number in ('1', '2', '3'):
            cells = [marks.get(f'{number}({c})', '') for c in 'abcde']
            rows.append((number, *cells, sum(c for c in cells if c != '')))
        for row in rows:
            x = 60
            for width, value in zip(widths, row):
                page.draw_rect(fitz.Rect(x, y, x + width, y + 34))
                page.insert_textbox(fitz.Rect(x, y + 9, x + width, y + 34), str(value), fontsize=12, align=1)
                x += width
            y += 34
        page.draw_rect(fitz.Rect(60, y, 425, y + 38))
        page.insert_textbox(fitz.Rect(60, y + 10, 425, y + 38), 'Grand Total', fontsize=12, align=1)
        page.draw_rect(fitz.Rect(425, y, 505, y + 38))
        page.insert_textbox(fitz.Rect(425, y + 8, 505, y + 38), str(sum(marks.values())), fontsize=15, align=1)
        page.insert_text((60, 800), NOTE, fontsize=8)
        for label, item in TEST.items():
            page = doc.new_page()
            written = f'{label[0]} {label[2]}) {item[3][name][1]}'
            assert page.insert_textbox(fitz.Rect(60, 60, 535, 700), written, fontsize=14, lineheight=1.6) >= 0
        doc.save(str(OUT / f'student-booklet-{name}-{sum(marks.values())}-of-50.pdf'))


document('1-question-paper.pdf', 'Test - Question paper (50 marks)', ['Answer all questions. Maximum marks: 50.'] + [f'{k}. {v[0]} [10 marks]' for k, v in TEST.items()])
document('2-answer-scheme.pdf', 'Test - Answer scheme (50 marks)', [f'{k} - 10 marks. {v[1]}' for k, v in TEST.items()])
document('3-reference-notes.pdf', 'Reference notes', [v[2] for v in TEST.values()])
for name in ('high', 'middle', 'low'):
    booklet(name)
print(*sorted(p.name for p in OUT.glob('*.pdf')), sep='\n')
