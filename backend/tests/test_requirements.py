"""The four project requirements: automatic feedback, cover total, class-average categories and private chat."""
import json
from datetime import timedelta
import pytest
from app import ai, jobs, sheet
from app.main import CHAT_LIMIT, class_report
from app.models import TestCreate, TestDraft
from app.security import utcnow
from test_workflow import feedback, pdf, sample_test_body

TEST = {'questions': [{'number': '1(a)', 'max_marks': 10}, {'number': '1(b)', 'max_marks': 5}]}


def answers(a, b):
    return [{'number': '1(a)', 'text': 'x', 'teacher_marks': a}, {'number': '1(b)', 'text': 'y', 'teacher_marks': b}]


def test_cover_total_is_verified_only_when_rows_add_up():
    row = {'question': '1', 'a': 5, 'b': 4, 'total': 9}
    assert sheet.cover_total({'rows': [row], 'grand_total': 9}) == {'total': 9, 'verified': True}
    assert sheet.cover_total({'rows': [row], 'grand_total': 12}) == {'total': 12, 'verified': False}
    assert sheet.cover_total({'rows': [], 'grand_total': 12})['verified'] is False
    assert sheet.cover_total({'rows': [row], 'grand_total': None}) is None
    assert sheet.printed_total('Name: X\nTotal marks awarded: 39 / 50')['total'] == 39
    assert sheet.printed_total('Maximum marks: 50') is None


@pytest.mark.parametrize('marks,cover,confirmed,expected', [
    ((5, 4), {'total': 9, 'verified': True}, False, (9, 15, 'cover')),
    ((None, None), {'total': 9, 'verified': True}, False, (9, 15, 'cover')),
    ((None, None), {'total': 9, 'verified': False}, False, (9, 15, 'unverified')),
    ((None, None), {'total': 99, 'verified': True}, False, (99, None, 'mismatch')),
    ((None, None), {'total': 99, 'verified': False}, False, (None, 15, None)),
    ((5, 4), None, False, (9, 15, 'questions')),
    ((5, None), None, False, (None, 15, None)),
    ((10, 5), {'total': 9, 'verified': True}, True, (15, 15, 'student')),
])
def test_paper_total_never_invents_marks(marks, cover, confirmed, expected):
    assert sheet.paper_total(TEST, answers(*marks), cover, confirmed) == expected


def test_choice_papers_use_the_teachers_paper_total():
    assert sheet.paper_total({**TEST, 'total_marks': 10}, answers(None, None), {'total': 9, 'verified': True}) == (9, 10, 'cover')


def test_marks_are_out_of_the_paper_total():
    paper = {**TEST, 'total_marks': 15}
    assert sheet.paper_total(paper, answers(5, 4)) == (9, 15, 'questions')
    assert sheet.paper_total(paper, answers(5, 4)[:1]) == (5, 15, 'unverified')
    with pytest.raises(ValueError, match='add up to 10'):
        TestCreate(**{**sample_test_body(), 'total_marks': 50})


def test_categories_compare_with_the_class_average():
    people = {str(i): {'name': f'S{i}', 'usn': f'1SI{i}'} for i in range(5)}
    rows = [{'owner': str(i), 'total_marks': m, 'max_marks': 50, 'marks_source': s}
            for i, (m, s) in enumerate([(45, 'cover'), (30, 'cover'), (15, 'student'), (50, 'unverified'), (None, None)])]
    report = class_report(rows, people)
    assert report['average'] == 60
    assert {s['usn']: s['category'] for s in report['scores']} == {
        '1SI0': 'Above Average', '1SI1': 'Average', '1SI2': 'Below Average', '1SI3': None, '1SI4': None}
    assert report['distribution'] == {'Above Average': 1, 'Average': 1, 'Below Average': 1}
    assert class_report([], {})['average'] is None


def upload(client, register, monkeypatch, pages):
    register('teacher', 'teacher@sit.ac.in')
    teacher = client.cookies.get('session')
    test = client.post('/api/tests', json=sample_test_body()).json()
    monkeypatch.setattr(ai, 'embed', lambda texts: [[1., 0.] for _ in texts])
    monkeypatch.setattr(ai, 'analyze_answer', lambda *args: feedback())
    original = ai.extract_pages
    monkeypatch.setattr(ai, 'extract_pages', lambda path, handwritten=False: pages if handwritten else original(path))
    register()
    row = client.post(f"/api/tests/{test['_id']}/submissions", files={'file': ('a.pdf', pdf(), 'application/pdf')}).json()
    return test['_id'], row['_id'], teacher, client.cookies.get('session')


def use(client, cookie):
    client.cookies.clear()
    client.cookies.set('session', cookie)


def test_marks_reach_the_teacher_first_and_feedback_starts_when_resources_are_ready(client, register, monkeypatch):
    cover = {'page': 1, 'text': 'Marks sheet', 'warnings': [], 'cover': True, 'marks': {'1a': 7}, 'total': {'total': 7, 'verified': True}}
    tid, sid, teacher, student = upload(client, register, monkeypatch, [cover, {'page': 2, 'text': '1(a) It is sequential.', 'warnings': []}])
    assert client.get(f'/api/submissions/{sid}').json()['status'] == 'waiting'
    use(client, teacher)
    score = client.get('/api/dashboard').json()['classes'][0]['scores'][0]
    assert (score['marks'], score['max_marks'], score['marks_source']) == (7, 10, 'cover')
    for kind in jobs.REQUIRED:
        assert client.post(f'/api/tests/{tid}/resources', data={'kind': kind}, files={'file': ('r.pdf', pdf())}).status_code == 202
    use(client, student)
    row = client.get(f'/api/submissions/{sid}').json()
    assert (row['status'], row['total_marks'], row['marks_source']) == ('complete', 7, 'cover')
    # A student correction is allowed, but the teacher can see that the mark did not come from the cover.
    body = {'answers': [{'number': '1(a)', 'text': 'It is sequential.', 'teacher_marks': 10, 'page_numbers': [2]}], 'marks_confirmed': True}
    assert client.put(f'/api/submissions/{sid}/review', json=body).status_code == 200
    assert client.post(f'/api/submissions/{sid}/analyze').status_code == 202
    use(client, teacher)
    assert client.get('/api/dashboard').json()['classes'][0]['scores'][0]['marks_source'] == 'student'


def test_booklet_for_another_paper_shows_its_total_but_gets_no_feedback(client, register, monkeypatch):
    cover = {'page': 1, 'text': 'Marks sheet', 'warnings': [], 'cover': True, 'marks': {}, 'total': {'total': 39, 'verified': True}}
    _, sid, teacher, _ = upload(client, register, monkeypatch, [cover, {'page': 2, 'text': '1(a) Text.', 'warnings': []}])
    row = client.get(f'/api/submissions/{sid}').json()
    assert row['status'] == 'review' and 'right test' in row['error'] and row['total_marks'] == 39
    use(client, teacher)
    score = client.get('/api/dashboard').json()['classes'][0]['scores'][0]
    assert (score['marks'], score['percentage'], score['category'], score['marks_source']) == (39, None, None, 'mismatch')


def test_sheet_without_recognised_answers_asks_the_student(client, register, monkeypatch):
    _, sid, _, _ = upload(client, register, monkeypatch, [{'page': 1, 'text': 'Text without any label', 'warnings': []}])
    row = client.get(f'/api/submissions/{sid}').json()
    assert row['status'] == 'review' and row['answers'][0]['number'].startswith('UNKNOWN')


def test_dashboard_chat_covers_all_own_tests_and_stays_within_the_limit(client, register, db, monkeypatch):
    user = register()
    for i in range(6):
        report = [{'question': {'number': n, 'text': 'Q', 'max_marks': 10, 'expected_answer': 'e' * 900}, 'feedback': feedback(),
                   'answer': {'number': n, 'text': f'answer{i} ' * 250, 'teacher_marks': 5}, 'sources': []} for n in ('1(a)', '11(a)')]
        db.submissions.insert_one({'_id': f's{i}', 'owner': user['_id'], 'test_id': f't{i}', 'sha256': str(i), 'test_title': f'Test {i}', 'status': 'complete',
                                   'completed_at': utcnow() + timedelta(minutes=i), 'report': report, 'total_marks': 10, 'max_marks': 20})
    db.submissions.insert_one({'_id': 'theirs', 'owner': 'someone-else', 'test_id': 't0', 'sha256': 'z', 'test_title': 'OTHER STUDENT', 'status': 'complete',
                               'completed_at': utcnow(), 'report': []})
    seen = []
    monkeypatch.setattr(ai, 'retrieve', lambda *a, **k: [])
    monkeypatch.setattr(ai, 'generate', lambda system, content, schema=None: seen.append(content) or 'ok')
    assert client.post('/api/chat', json={'message': 'What should I study?'}).status_code == 200
    assert client.post('/api/chat', json={'message': 'Explain 1(a)', 'submission_id': 's2'}).status_code == 200
    assert len(seen[0]) <= CHAT_LIMIT and 'OTHER STUDENT' not in seen[0]
    assert json.loads(seen[0])['evaluations'][0]['test'] == 'Test 5'
    second = json.loads(seen[1])['evaluations']
    assert [e['test'] for e in second] == ['Test 2'] and [q['number'] for q in second[0]['questions']] == ['1(a)']


def test_question_draft_does_not_ask_the_model_for_a_paper_total():
    assert 'total_marks' not in TestDraft.model_json_schema()['properties']


def test_line_ids_never_leak_into_feedback():
    output = {'missing_key_points': ['S2.4: Assess likelihood and impact', 'Line A5 is short', 'See (A3 through A7) again'], 'correct_concepts': [], 'incorrect_concepts': []}
    assert ai.lines_to_quotes(output, {}, {})['missing_key_points'] == ['Assess likelihood and impact', 'your answer is short', 'See again']
