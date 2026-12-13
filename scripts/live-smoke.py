"""Live MongoDB + Ollama integration check using synthetic typed PDFs, never mocked AI."""
import json
import secrets
import time
from pathlib import Path
import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
config = dotenv_values(ROOT / 'backend' / '.env')
BASE = 'http://127.0.0.1:8000/api'
stamp = str(int(time.time()))
password = secrets.token_urlsafe(18)
teacher_email = f'live.demo.teacher.{stamp}@sit.ac.in'
student_email = f'live.demo.student.{stamp}@sit.ac.in'
teacher = httpx.Client(base_url=BASE, timeout=330)
student = httpx.Client(base_url=BASE, timeout=330)


def request(client, method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    if response.status_code >= 400:
        raise RuntimeError(f'{method} {path}: {response.status_code} {response.text[:600]}')
    return response.json()


def wait_for(client, path, identifier=None, desired=('ready', 'review', 'complete')):
    for _ in range(450):
        value = request(client, 'GET', path)
        row = next(r for r in value if r['_id'] == identifier) if identifier else value
        if row['status'] in desired:
            return row
        if row['status'] == 'failed':
            raise RuntimeError(row.get('error', 'Processing failed'))
        time.sleep(2)
    raise RuntimeError('Timed out waiting for processing')


def main():
    started = time.monotonic()
    health = request(teacher, 'GET', '/health')
    assert health['database'] == health['ollama'] == 'ready', health
    assert all(m in health['models'] or m + ':latest' in health['models'] for m in health['required_models']), 'Download the configured models first'
    for client, role, email, name in [(teacher,'teacher',teacher_email,'Synthetic Demo Teacher'),(student,'student',student_email,'Synthetic Demo Student')]:
        request(client,'POST','/auth/register',json={'name':name,'email':email,'password':password,'confirm_password':password,
            'role':role,'usn':'4SI'+stamp,'branch':'DEMO','semester':5,'department':'Computer Science','invite_code':config['TEACHER_INVITE_CODE']})
    questions = [
        {'number':'1(a)','text':'Explain the Waterfall model, including its phases and one limitation.','max_marks':10,
         'expected_answer':'Sequential progression (2). Requirements, design, implementation, testing, deployment, maintenance (6). Explain a limitation such as expensive late changes (2).','topic':'Waterfall model'},
        {'number':'1(b)','text':'Explain why identifying project risks early is useful. Give one example.','max_marks':5,
         'expected_answer':'Identify uncertainty (1), assess likelihood and impact (1), plan mitigation or contingency (2), relevant example (1).','topic':'Project risk management'}]
    test = request(teacher,'POST','/tests',json={'title':'Synthetic demonstration · Test 1','branch':'DEMO','semester':5,'questions':questions})
    tid = test['_id']
    for kind, filename in [('question_paper','sample-question-paper.pdf'),('answer_scheme','sample-answer-scheme.pdf'),('textbook','sample-reference-notes.pdf')]:
        with (ROOT / 'output' / 'pdf' / filename).open('rb') as document:
            row = request(teacher,'POST',f'/tests/{tid}/resources',data={'kind':kind},files={'file':(filename,document,'application/pdf')})
        ready = wait_for(teacher,f'/tests/{tid}/resources',row['_id'])
        print(f"Indexed {kind}: {ready['chunk_count']} chunks",flush=True)
    draft = request(teacher,'POST',f'/tests/{tid}/draft-questions')
    print(f"Question-drafting model returned {len(draft['questions'])} questions for teacher review",flush=True)
    file_path = ROOT / 'output' / 'pdf' / 'sample-typed-evaluated-sheet.pdf'
    with file_path.open('rb') as document:
        row = request(student,'POST',f'/tests/{tid}/submissions',files={'file':(file_path.name,document,'application/pdf')})
    sid = row['_id']
    review = wait_for(student,f'/submissions/{sid}')
    print(f"OCR completed: {len(review['pages'])} pages, {len(review['answers'])} segments",flush=True)
    # Simulate the mandatory user review against the known source fixture.
    correct_text = {
        '1(a)': 'The Waterfall model works in sequential phases. First the requirements are collected. Next the software is designed and implemented. However, the phases can always be completed in any random order without affecting the result.',
        '1(b)': 'Finding risks early helps the team prepare. A developer may be absent, so documentation and cross-training can reduce the impact. The team can prepare a backup staffing plan.'}
    reviewed = [{'number':number,'text':correct_text[number],'teacher_marks':marks,'page_numbers':[page]} for number,marks,page in [('1(a)',5,1),('1(b)',4,2)]]
    request(student,'PUT',f'/submissions/{sid}/review',json={'answers':reviewed,'marks_confirmed':True})
    request(student,'POST',f'/submissions/{sid}/analyze')
    report = wait_for(student,f'/submissions/{sid}',desired=('complete',))
    assert report['total_marks'] == 9 and report['max_marks'] == 15
    assert len(report['report']) == 2
    assert all(r['sources'] and r['feedback']['improvement_suggestions'] for r in report['report'])
    by_question = {r['question']['number']: r for r in report['report']}
    assert by_question['1(a)']['feedback']['incorrect_concepts'], 'Known false random-order claim was missed'
    assert not by_question['1(b)']['feedback']['incorrect_concepts'], 'Correct risk-response example was incorrectly labeled false'
    print('Live RAG + structured feedback complete; teacher marks preserved at 9/15',flush=True)
    chat = request(student,'POST',f'/submissions/{sid}/chat',json={'message':'Why might I have lost marks in question 1(a), and what should I practice?'})
    dashboard = request(teacher,'GET','/dashboard')
    assert dashboard['classes'][0]['scores'][0]['marks'] == 9
    assert teacher.get(f'/submissions/{sid}').status_code == 403
    result = {'fixture_type':'synthetic typed; not handwritten accuracy validation', 'models':health['required_models'],
              'elapsed_seconds':round(time.monotonic()-started,1),
              'ocr_teacher_marks_match':{a['number']:a.get('teacher_marks') for a in review['answers']} == {'1(a)':5,'1(b)':4},
              'test_id':tid, 'submission_id':sid, 'ocr_pages':review['pages'], 'ocr_answers':review['answers'],
              'reviewed_answers':reviewed, 'question_draft':draft, 'report':report['report'], 'total_marks':9,'maximum_marks':15,
              'chat_response':chat['response'],'teacher_dashboard':dashboard}
    (ROOT / 'docs' / 'live-smoke-result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    private = ROOT / '.runtime' / 'demo-login.json'
    private.write_text(json.dumps({'teacher_email':teacher_email,'student_email':student_email,'student_usn':'4SI'+stamp,'password':password,'submission_id':sid},indent=2),encoding='utf8')
    print('PASS. Full results: docs/live-smoke-result.json. Local demo credentials: .runtime/demo-login.json (gitignored).',flush=True)


if __name__ == '__main__':
    main()
