import fitz
import pytest
from app import ai, sheet

LABELS = ['1(a)', '1(b)', '1(c)', '2(a)', '2(b)', '3(a)']


def page(number, text, **extra):
    return {'page': number, 'text': text, 'warnings': [], **extra}


def split(*pages, labels=LABELS):
    return {a['number']: a for a in sheet.split_answers(list(pages), labels)}


def test_labels_lists_and_continuation_pages():
    pages = [page(1, 'cover 1a) ignored', cover=True),
             page(2, '(a) Definition\n1) first point\n2) second point\n1'),
             page(3, '1b) Spiral\nit repeats\n2'),
             page(4, 'Advantages\n1c)\nPhases\n1) inception\n2) elaboration'),
             page(5, '3) construction\n2a) 1) satisfy needs\n2) react\nc) not a label')]
    result = split(*pages)
    assert list(result) == ['1(a)', '1(b)', '1(c)', '2(a)']
    assert result['1(a)']['text'] == 'Definition\n1) first point\n2) second point'
    assert result['1(b)']['text'] == 'Spiral\nit repeats\nAdvantages'
    assert result['1(b)']['page_numbers'] == [3, 4]
    assert result['1(c)']['page_numbers'] == [4, 5]
    assert result['1(c)']['text'].endswith('3) construction')
    assert result['2(a)']['text'] == '1) satisfy needs\n2) react\nc) not a label'
    assert 'assumed question 1(a)' in pages[1]['warnings'][0]
    assert 'continuation' in pages[3]['warnings'][0]


@pytest.mark.parametrize('text', ['1a) X', '1(a) X', '1.a) X', 'Q1(a) X', 'Question 1(a)\nX', '1 a) X', 'la) X', '10) X', '1) a) X'])
def test_label_spellings(text):
    result = split(page(1, text))
    assert list(result) == ['1(a)']
    assert result['1(a)']['text'] == 'X'


def test_unknown_label_and_unlabelled_text_are_not_hidden():
    result = split(page(1, 'No label here'), page(2, '2b) Known\n7a) Not mapped'))
    assert set(result) == {'UNKNOWN-page-1', '2(b)', '7a'}


def test_out_of_order_answers():
    assert split(page(1, '3a) Third\n1b) First'))['1(b)']['text'] == 'First'


def test_plain_number_questions_do_not_split_on_lists():
    result = split(page(1, '1) Intro\n1) point\n2) point\n3) point\n2) Second question\nQ3. Third'), labels=['1', '2', '3'])
    assert result['1']['text'] == 'Intro\n1) point\n2) point\n3) point'
    assert result['2']['text'] == 'Second question'
    assert result['3']['text'] == 'Third'


def row(question, total, **cells):
    return {'question': question, 'total': total, **cells}


def test_marks_are_accepted_only_when_they_add_up():
    marks, warnings = sheet.read_marks_table({'rows': [row('1', 14, a=4, b=5, c=5), row('2', 9, a=4, b=4)], 'grand_total': 23})
    assert marks == {'1a': 4, '1b': 5, '1c': 5, '1': 14}
    assert len(warnings) == 1 and 'question 2' in warnings[0]
    _, warnings = sheet.read_marks_table({'rows': [row('1', 9, a=4, b=5)], 'grand_total': 12})
    assert 'grand total' in warnings[0]


def test_cover_marks_add_unattempted_and_reject_impossible_values():
    questions = [{'number': n, 'max_marks': 5} for n in ('1(a)', '1(b)', '1(c)')]
    answers = [{'number': '1(a)', 'text': 'x', 'teacher_marks': None, 'page_numbers': [1]}]
    warnings = []
    result = sheet.apply_marks(answers, {'1a': 4, '1b': 0, '1c': 9}, questions, warnings)
    assert [(a['number'], a['text'], a['teacher_marks']) for a in result] == [('1(a)', 'x', 4), ('1(b)', '', 0)]
    assert len(warnings) == 2


def scan(path, pages):
    with fitz.open() as doc:
        for _ in range(pages):
            doc.new_page()
        doc.save(path)
    return path


def test_one_bad_page_does_not_fail_the_sheet(tmp_path, monkeypatch):
    replies = iter([{'message': {'content': '1a) fine'}, 'done_reason': 'stop'},
                    {'message': {'content': ''}, 'done_reason': 'stop'}, {'message': {'content': ''}, 'done_reason': 'stop'},
                    {'message': {'content': 'start\n' + 'loop\n' * 50}, 'done_reason': 'length'},
                    {'message': {'content': 'start\nend'}, 'done_reason': 'stop'}])
    monkeypatch.setattr(ai, 'ollama', lambda path, body: next(replies))
    pages = ai.extract_pages(scan(tmp_path / 'a.pdf', 3), handwritten=True)
    assert [p['text'] for p in pages] == ['1a) fine', '', 'start\nend']
    assert 'could not be read' in pages[1]['warnings'][0]


def test_unreadable_or_unavailable_sheet_fails_visibly(tmp_path, monkeypatch):
    path = scan(tmp_path / 'a.pdf', 2)
    monkeypatch.setattr(ai, 'ollama', lambda path, body: {'message': {'content': ''}})
    with pytest.raises(ai.AIError, match='None of the pages'):
        ai.extract_pages(path, handwritten=True)

    def down(path, body):
        raise ai.AIUnavailable('Ollama is not running')
    monkeypatch.setattr(ai, 'ollama', down)
    with pytest.raises(ai.AIUnavailable):
        ai.extract_pages(path, handwritten=True)


def test_blank_answer_never_reaches_the_model(monkeypatch):
    monkeypatch.setattr(ai, 'generate', lambda *a, **k: pytest.fail('model must not be called'))
    result = ai.analyze_answer({'number': '3(c)', 'expected_answer': 'Explain X', 'topic': 'X'}, {'text': ' ', 'teacher_marks': 0}, [])
    assert result['correct_concepts'] == [] and result['missing_key_points'] == ['Explain X']


def test_findings_can_only_cite_real_student_lines(monkeypatch):
    text = 'Waterfall is sequential.\nPhases run in any order.'
    schemas = []

    def model(system, content, schema):
        schemas.append(schema)
        return {'correct_concepts': [{'student_line': 'A1', 'source_line': 'S1.1', 'observation': 'Sequence'}],
                'incorrect_concepts': [{'student_line': 'A2', 'source_line': 'S1.2', 'observation': 'Order matters'}],
                'missing_key_points': [], 'possible_reasons_for_marks_deduction': [], 'improvement_suggestions': [],
                'recommended_study_topics': [], 'relevance': '', 'explanation_quality': '', 'limitations': ''}
    monkeypatch.setattr(ai, 'generate', model)
    source = {'filename': 'n.pdf', 'page': 1, 'text': 'The model is sequential in nature. Phases follow a fixed\norder of work.'}
    result = ai.analyze_answer({'number': '1'}, {'text': text, 'teacher_marks': 5}, [source])
    assert [e['student_quote'] for e in result['evidence']] == text.splitlines()
    assert result['evidence'][1]['source_quote'] == 'Phases follow a fixed order of work.'
    assert schemas[0]['$defs']['EvidenceFinding']['properties']['student_line']['enum'] == ['A1', 'A2']


def test_one_failed_question_keeps_the_rest_of_the_report(db, monkeypatch):
    from app import jobs
    questions = [{'number': n, 'text': n, 'max_marks': 5, 'topic': n} for n in ('1', '2')]
    db.tests.insert_one({'_id': 't', 'questions': questions})
    answers = [{'number': n, 'text': n, 'teacher_marks': 3, 'page_numbers': [1]} for n in ('1', '2')]
    db.submissions.insert_one({'_id': 's', 'test_id': 't', 'status': 'analyzing', 'answers': answers})
    monkeypatch.setattr(ai, 'retrieve', lambda *a: [])

    def analyze(question, answer, sources):
        if answer['number'] == '2' or broken:
            raise ai.AIError('unverified')
        return {**ai.no_feedback(), 'relevance': 'good'}
    monkeypatch.setattr(ai, 'analyze_answer', analyze)
    broken = False
    jobs.analyze_submission(db, 's')
    row = db.submissions.find_one({'_id': 's'})
    assert row['status'] == 'complete' and row['total_marks'] == 6
    assert [r['feedback']['relevance'] for r in row['report']] == ['good', 'Not assessed.']
    broken = True
    jobs.analyze_submission(db, 's')
    assert db.submissions.find_one({'_id': 's'})['status'] == 'failed'


def test_answer_lines_keep_list_items_whole():
    lines = ai.numbered('intro line\n1) Inception -> start\nof the work\n2) Elicitation ->\ncollect needs\nrank them\n- note', 'A', 3)
    assert list(lines.values()) == ['intro line', '1) Inception -> start of the work', '2) Elicitation -> collect needs rank them', '- note']


def test_internal_line_ids_are_not_shown_to_students():
    result = ai.lines_to_quotes({'relevance': 'Good (A1, A2). See A3 and A4, as in S1.2.', 'limitations': ''}, {}, {})
    assert result['relevance'] == 'Good. See your answer, as in the reference.'
