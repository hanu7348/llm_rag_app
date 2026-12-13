"""Generate original, typed fixtures. These do not validate handwritten OCR accuracy."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
import fitz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output' / 'pdf'
OUT.mkdir(parents=True, exist_ok=True)
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleGreen', fontName='Helvetica-Bold', fontSize=24, leading=30, textColor=colors.HexColor('#244f41'), spaceAfter=18))
styles.add(ParagraphStyle(name='BodyGreen', fontName='Helvetica', fontSize=11, leading=18, textColor=colors.HexColor('#405449'), spaceAfter=12))
styles.add(ParagraphStyle(name='Label', fontName='Helvetica-Bold', fontSize=9, leading=14, textColor=colors.HexColor('#81946b'), spaceAfter=14))


def footer(canvas, doc):
    canvas.setFont('Helvetica', 8)
    canvas.setFillColor(colors.HexColor('#89957d'))
    canvas.drawString(48, 30, 'SIT / Original synthetic fixture - not an actual examination or student record')
    canvas.drawRightString(547, 30, str(doc.page))


def write(name, title, paragraphs):
    items = [Paragraph('SOFTWARE PROJECT MANAGEMENT / DEMONSTRATION', styles['Label']), Paragraph(title, styles['TitleGreen'])]
    for text in paragraphs:
        items.append(PageBreak() if text == 'PAGE_BREAK' else Paragraph(text, styles['BodyGreen']))
    SimpleDocTemplate(str(OUT / name), pagesize=(595,842), leftMargin=48, rightMargin=48, topMargin=48, bottomMargin=55).build(items,onFirstPage=footer,onLaterPages=footer)


write('sample-question-paper.pdf', 'Test 1 - Question paper', [
    'This is an original typed fixture for verifying software integration. It is not an official SIT question paper.',
    '<b>1(a). Explain the Waterfall model, including its phases and one limitation. [10 marks]</b>',
    '<b>1(b). Explain why identifying project risks early is useful. Give one example. [5 marks]</b>',
    'Attempt both questions. Maximum marks: 15.'])
write('sample-answer-scheme.pdf', 'Test 1 - Answer scheme', [
    '<b>1(a) - 10 marks</b>',
    'Sequential, phase-oriented development: 2 marks. Requirements, design, implementation, testing, deployment and maintenance: 6 marks (1 per phase). One limitation with explanation, such as costly changes after requirements are fixed: 2 marks.',
    '<b>1(b) - 5 marks</b>',
    'Identify uncertainty before it becomes an issue: 1 mark. Assess likelihood and impact: 1 mark. Plan mitigation or contingency: 2 marks. Relevant example: 1 mark.',
    'A correct concise answer can earn full marks. Length alone does not earn marks.'])
write('sample-reference-notes.pdf', 'Reference notes', [
    '<b>Section 1 - Waterfall model</b>',
    'The Waterfall model organizes software work into phases. Requirements describe what stakeholders need. Design defines the solution structure. Implementation develops the software. Testing checks expected behavior. Deployment delivers the solution, and maintenance addresses issues and changes after delivery.',
    'The model emphasizes an ordered progression and documented outputs. It can be useful when requirements are well understood and stable. A limitation is that changes identified late may require revisiting completed work and can be costly.',
    '<b>Section 2 - Project risk management</b>',
    'A risk is an uncertain event or condition that can affect project objectives. Early identification gives the team time to assess likelihood and impact and plan a response. Mitigation reduces likelihood or impact; a contingency plan defines what to do if the risk happens.',
    'Example: a key developer may become unavailable. Cross-training and documentation reduce dependency on one person. A backup staffing plan can help if the absence occurs.',
    'These notes are original demonstration content. Upload your actual approved textbook for real evaluations.'])
write('sample-typed-evaluated-sheet.pdf', 'Synthetic evaluated answer sheet', [
    'TYPED TEST FIXTURE - NOT A HANDWRITTEN ACCURACY TEST',
    '<b>Question 1(a)</b>',
    'The Waterfall model works in sequential phases. First the requirements are collected. Next the software is designed and implemented. However, the phases can always be completed in any random order without affecting the result.',
    '<b>Teacher-awarded marks: 5 / 10</b>',
    'PAGE_BREAK',
    '<b>Question 1(b)</b>',
    'Finding risks early helps the team prepare. A developer may be absent, so documentation and cross-training can reduce the impact. The team can prepare a backup staffing plan.',
    '<b>Teacher-awarded marks: 4 / 5</b>'])

render_dir = ROOT / 'tmp' / 'pdfs'
render_dir.mkdir(parents=True, exist_ok=True)
for path in OUT.glob('*.pdf'):
    with fitz.open(path) as doc:
        for i, page in enumerate(doc):
            page.get_pixmap(matrix=fitz.Matrix(1.2,1.2)).save(str(render_dir / f'{path.stem}-{i+1}.png'))
print(f'Generated four synthetic PDFs in {OUT}')
