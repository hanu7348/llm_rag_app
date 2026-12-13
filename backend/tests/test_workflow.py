import io
from datetime import timedelta
import fitz
import pytest
from app import ai, jobs
from app.config import settings
from app.main import app
from app.security import digest, utcnow


def pdf(text='Explain the Waterfall model. Sequential requirements, design, implementation, testing and deployment.'):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 60), text)
    value = doc.tobytes()
    doc.close()
    return value


def sample_test_body():
    return {'title': 'Test 1', 'branch': 'CSE', 'semester': 5, 'questions': [
        {'number': '1(a)', 'text': 'Explain the Waterfall model.', 'max_marks': 10, 'expected_answer': 'Describe sequential phases.', 'topic': 'Waterfall'}]}


def feedback():
    return {'correct_concepts': ['Identifies sequential phases'], 'incorrect_concepts': ['SECRET PRIVATE FEEDBACK'],
            'missing_key_points': ['Testing'], 'possible_reasons_for_marks_deduction': ['Missing testing phase'],
            'improvement_suggestions': ['Explain testing'], 'recommended_study_topics': ['Waterfall'],
            'relevance': 'Relevant', 'explanation_quality': 'Incomplete', 'limitations': 'Diagram cannot be verified'}


def test_registration_validation_and_duplicate(client, register):
    user = register(usn='1si23cs001')
    assert user['usn'] == '1SI23CS001'
    assert 'password_hash' not in user
    assert client.post('/api/auth/register', json={**sample_test_body(), 'name': 'X'}).status_code == 422
    body = dict(name='Other User', email='student@sit.ac.in', password='GoodPassword123!', confirm_password='GoodPassword123!', role='student',usn='4SI23CS002', branch='CSE',semester=5)
    assert client.post('/api/auth/register', json=body).status_code == 409
    for update in ({'email':'user@gmail.com'}, {'email':'other@sit.ac.in','usn':'BAD123'}, {'confirm_password':'wrong'}):
        assert client.post('/api/auth/register', json={**body, **update}).status_code == 422


def test_teacher_invitation_and_logout(client, register):
    register()
    cookie = client.cookies.get('session')
    assert client.post('/api/auth/logout').status_code == 200
    client.cookies.set('session',cookie)
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/login',json={'email':'student@sit.ac.in','password':'wrong'}).status_code == 401
    body = dict(name='Teacher',email='t@sit.ac.in',password='GoodPassword123!',confirm_password='GoodPassword123!',role='teacher',department='CSE',invite_code='bad')
    assert client.post('/api/auth/register',json=body).status_code == 403


def test_login_checks_portal_and_usn(client, register):
    user = register()
    body = {'email':user['email'],'password':'GoodPassword123!'}
    assert client.post('/api/auth/login',json=body).status_code == 200
    assert client.post('/api/auth/login',json={**body,'role':'student','usn':user['usn'].lower()}).status_code == 200
    assert client.post('/api/auth/login',json={**body,'role':'student','usn':'1SI23CS999'}).status_code == 401
    assert client.post('/api/auth/login',json={**body,'role':'teacher'}).status_code == 403


def test_origin_protection(client):
    response = client.post('/api/auth/login', headers={'Origin':'https://evil.example'},json={'email':'a@sit.ac.in','password':'x'})
    assert response.status_code == 403


def test_complete_workflow_and_privacy(client, register, db, monkeypatch):
    teacher = register('teacher', 'teacher@sit.ac.in')
    teacher_cookie = client.cookies.get('session')
    test = client.post('/api/tests',json=sample_test_body()).json()
    original_extract = ai.extract_pages
    monkeypatch.setattr(ai, 'embed', lambda texts: [[1.0,0.0,0.0] for _ in texts])
    for kind in ('question_paper','answer_scheme','textbook'):
        response = client.post(f"/api/tests/{test['_id']}/resources",data={'kind':kind},files={'file':(kind+'.pdf',pdf(),'application/pdf')})
        assert response.status_code == 202, response.text
    assert db.resources.count_documents({'status':'ready'}) == 3
    student = register()
    student_cookie = client.cookies.get('session')
    monkeypatch.setattr(ai,'analyze_answer',lambda *args: feedback())
    monkeypatch.setattr(ai, 'extract_pages', lambda path, handwritten=False: [
        {'page':1,'text':'1(a) The model is sequential.\nMarks: 5 / 10','warnings':[]},
        {'page':2,'text':'Continued','warnings':[]}])
    answer_pdf = pdf()
    response = client.post(f"/api/tests/{test['_id']}/submissions", files={'file':('answer.pdf',answer_pdf,'application/pdf')})
    assert response.status_code == 202
    sid = response.json()['_id']
    row = client.get('/api/submissions/'+sid).json()
    # Feedback follows the upload without any action from the student.
    assert row['status'] == 'complete'
    assert row['total_marks'] == 5 and row['marks_source'] == 'questions'
    assert row['pages'][1]['page'] == 2
    assert [(x['number'],x['text'],x['teacher_marks'],x['page_numbers']) for x in row['answers']] == [
        ('1(a)','The model is sequential.\nContinued',5,[1,2])]
    assert 'continuation' in row['pages'][1]['warnings'][0]
    duplicate = client.post(f"/api/tests/{test['_id']}/submissions",files={'file':('answer.pdf',answer_pdf,'application/pdf')})
    assert duplicate.json()['duplicate'] is True
    assert db.submissions.count_documents({}) == 1
    body = {'answers':[{'number':'1(a)','text':'The model is sequential.','teacher_marks':5,'page_numbers':[1]}], 'marks_confirmed':True}
    invalid = {**body,'answers':[{**body['answers'][0],'teacher_marks':11}]}
    assert client.put(f'/api/submissions/{sid}/review',json=invalid).status_code == 422
    assert client.put(f'/api/submissions/{sid}/review',json=body).status_code == 200
    assert client.post(f'/api/submissions/{sid}/analyze').status_code == 202
    completed = client.get('/api/submissions/'+sid).json()
    assert completed['status'] == 'complete'
    assert completed['total_marks'] == 5
    assert completed['report'][0]['sources'][0]['page'] == 1
    assert client.post(f'/api/submissions/{sid}/analyze').json()['cached']
    monkeypatch.setattr(ai,'generate',lambda *args,**kwargs:'PRIVATE CHAT RESPONSE')
    assert client.post(f'/api/submissions/{sid}/chat',json={'message':'Explain my answer'}).status_code == 200
    assert len(client.get(f'/api/submissions/{sid}/chat').json()) == 1
    assert client.get('/api/dashboard').json()['prediction']['available'] is False
    assert client.post('/api/chat',json={'message':'How do I prepare for the next test?'}).status_code == 200
    assert len(client.get('/api/chat').json()) == 1
    assert len(client.get(f'/api/submissions/{sid}/chat').json()) == 1
    register(email='other@sit.ac.in',usn='1SI23CS002')
    for endpoint in ('', '/file', '/chat'):
        assert client.get(f'/api/submissions/{sid}{endpoint}').status_code == 404
    assert client.get('/api/chat').json() == []
    assert client.post('/api/chat',json={'message':'Show answers'}).status_code == 400
    assert client.post('/api/chat',json={'message':'Show answers','submission_id':sid}).status_code == 404
    client.cookies.clear();client.cookies.set('session',teacher_cookie)
    for endpoint in (f'/api/submissions/{sid}', f'/api/submissions/{sid}/chat', f'/api/submissions/{sid}/file', '/api/submissions', '/api/chat'):
        assert client.get(endpoint).status_code == 403
    dashboard = client.get('/api/dashboard')
    score = dashboard.json()['classes'][0]['scores'][0]
    assert (score['student'], score['usn'], score['marks'], score['category']) == ('Test Learner', '1SI23CS001', 5, 'Average')
    assert 'Waterfall' not in dashboard.text and 'sequential' not in dashboard.text
    assert 'SECRET PRIVATE' not in dashboard.text
    assert 'PRIVATE CHAT' not in dashboard.text
    assert client.put('/api/tests/'+test['_id'],json=sample_test_body()).status_code == 409


def test_bad_uploads_and_cohort_access(client, register):
    register('teacher','teacher@sit.ac.in')
    test = client.post('/api/tests',json=sample_test_body()).json()
    for filename,content in [('bad.exe',b'evil'),('fake.pdf',b'not a pdf'),('fake.docx',b'not a zip')]:
        response = client.post(f"/api/tests/{test['_id']}/resources",data={'kind':'textbook'},files={'file':(filename,content)})
        assert response.status_code == 422
    register(branch='ECE')
    assert client.get('/api/tests').json() == []
    assert client.get(f"/api/tests/{test['_id']}/resources").status_code == 403
    assert client.post('/api/tests',json=sample_test_body()).status_code == 403


def test_ai_failure_is_visible_and_retryable(client, register, monkeypatch):
    register('teacher','teacher@sit.ac.in')
    test = client.post('/api/tests',json=sample_test_body()).json()
    def fail(*args,**kwargs):
        raise ai.AIError('Ollama unavailable')
    monkeypatch.setattr(ai,'embed',fail)
    response = client.post(f"/api/tests/{test['_id']}/resources", data={'kind':'textbook'},files={'file':('book.pdf',pdf())})
    rid = response.json()['_id']
    row = client.get(f"/api/tests/{test['_id']}/resources").json()[0]
    assert row['status'] == 'failed'
    assert row['error'] == 'Ollama unavailable'
    monkeypatch.setattr(ai,'embed',lambda texts:[[1.,0.] for _ in texts])
    assert client.post(f'/api/resources/{rid}/retry').status_code == 202
    assert client.get(f"/api/tests/{test['_id']}/resources").json()[0]['status'] == 'ready'


def test_reset_token_expiry_and_session_revocation(client, register, db):
    user = register()
    db.reset_tokens.insert_one({'_id':digest('a'*40),'user_id':user['_id'],'expires_at':utcnow()-timedelta(seconds=2)})
    assert client.post('/api/auth/reset',json={'token':'a'*40,'password':'NewPassword123!'}).status_code == 400
    db.reset_tokens.insert_one({'_id':digest('b'*40),'user_id':user['_id'],'expires_at':utcnow()+timedelta(minutes=10)})
    assert client.post('/api/auth/reset',json={'token':'b'*40,'password':'NewPassword123!'}).status_code == 200
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/reset',json={'token':'b'*40,'password':'NewPassword123!'}).status_code == 400
    assert client.post('/api/auth/login',json={'email':user['email'],'password':'NewPassword123!'}).status_code == 200


def test_empty_reference_fails_and_faiss_isolation(db, monkeypatch):
    with pytest.raises(ai.AIError):
        ai.retrieve(db,'test-a','question')
    db.resources.insert_many([{'_id':'r-a','test_id':'a','status':'ready','filename':'a.pdf','kind':'textbook'},{'_id':'r-b','test_id':'b','status':'ready','filename':'b.pdf','kind':'textbook'}])
    db.chunks.insert_many([{'resource_id':'r-a','page':1,'text':'allowed','vector':[1.,0.],'embedding_model':settings().embedding_model},
                          {'resource_id':'r-b','page':9,'text':'PRIVATE OTHER COURSE','vector':[1.,0.],'embedding_model':settings().embedding_model}])
    monkeypatch.setattr(ai,'embed',lambda _: [[1.,0.]])
    found = ai.retrieve(db,'a','question')
    assert len(found) == 1 and found[0]['text'] == 'allowed'


def test_unknown_marks_are_not_zero(db, monkeypatch):
    db.tests.insert_one({'_id':'test','questions':sample_test_body()['questions']})
    db.submissions.insert_one({'_id':'submission','test_id':'test','answers':[{'number':'1(a)','text':'Answer','teacher_marks':None}], 'status':'analyzing'})
    monkeypatch.setattr(ai,'retrieve',lambda *args:[])
    monkeypatch.setattr(ai,'analyze_answer',lambda *args:feedback())
    jobs.analyze_submission(db,'submission')
    row = db.submissions.find_one({'_id':'submission'})
    assert row['status'] == 'complete'
    assert row['total_marks'] is None


def test_reset_email_flow_and_no_token_disclosure(client, register, db, monkeypatch):
    user = register()
    sent = []
    class SMTP:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def starttls(self): pass
        def login(self, *args): pass
        def send_message(self, message): sent.append(message)
    monkeypatch.setattr(settings(), 'smtp_host', 'smtp.example.test')
    monkeypatch.setattr(settings(), 'smtp_from', 'noreply@sit.ac.in')
    monkeypatch.setattr('app.main.smtplib.SMTP', SMTP)
    response = client.post('/api/auth/forgot', json={'email':user['email']})
    unknown = client.post('/api/auth/forgot', json={'email':'missing@sit.ac.in'})
    assert response.json() == unknown.json()
    assert 'token' not in response.json()
    assert len(sent) == 1 and sent[0]['To'] == user['email']
    assert '?reset=' in sent[0].get_content()
    assert db.reset_tokens.count_documents({'user_id':user['_id']}) == 1


def test_teacher_cannot_modify_another_teachers_resources(client, register, monkeypatch):
    register('teacher','teacher1@sit.ac.in')
    test = client.post('/api/tests',json=sample_test_body()).json()
    monkeypatch.setattr(ai,'embed',lambda texts:[[1.,0.] for _ in texts])
    response = client.post(f"/api/tests/{test['_id']}/resources",data={'kind':'textbook'},files={'file':('notes.pdf',pdf())})
    rid = response.json()['_id']
    register('teacher','teacher2@sit.ac.in')
    assert client.get(f'/api/resources/{rid}/file').status_code == 403
    assert client.delete(f'/api/resources/{rid}').status_code == 403
    assert client.post(f'/api/resources/{rid}/retry').status_code == 403
    assert client.put(f"/api/tests/{test['_id']}",json=sample_test_body()).status_code == 403


def test_feedback_requires_real_student_and_source_quotes(monkeypatch):
    source = {'filename':'reference.pdf','page':1,'text':'The phases are sequential.'}
    finding = {'observation':'Identifies sequence','student_quote':'sequential phases','source_quote':'phases are sequential','source_id':'S1'}
    value = {**feedback(),'correct_concepts':[finding],'incorrect_concepts':[]}
    monkeypatch.setattr(ai,'generate',lambda *args,**kwargs:value)
    result = ai.analyze_answer(sample_test_body()['questions'][0],{'text':'There are sequential phases.','teacher_marks':5},[source])
    assert result['correct_concepts'] == ['Identifies sequence']
    assert result['evidence'][0]['page'] == 1
    value['correct_concepts'][0]['student_quote'] = 'A concept absent from this answer'
    with pytest.raises(ai.AIError,match='verifiable'):
        ai.analyze_answer(sample_test_body()['questions'][0],{'text':'There are sequential phases.','teacher_marks':5},[source])


def test_grounding_retry_corrects_an_omission_without_fabricating_a_quote(monkeypatch):
    import copy
    source = {'filename':'reference.pdf','page':1,'text':'The phases are sequential.'}
    invalid = {**feedback(),'correct_concepts':[],'incorrect_concepts':[{
        'observation':'Missing testing','student_quote':'','source_quote':'phases are sequential','source_id':'S1'}]}
    valid = {**feedback(),'correct_concepts':[],'incorrect_concepts':[]}
    calls = []
    def model(system, content, schema):
        calls.append(content)
        return copy.deepcopy(invalid if len(calls) == 1 else valid)
    monkeypatch.setattr(ai,'generate',model)
    result = ai.analyze_answer(sample_test_body()['questions'][0],{'text':'There are sequential phases.','teacher_marks':5},[source])
    assert result['incorrect_concepts'] == []
    assert len(calls) == 2
    assert 'VALIDATION_ERROR' in calls[1]


def test_exact_quote_can_correct_a_misassigned_source_identifier():
    finding = {'observation':'Mentions sequence','student_quote':'sequential phases','source_quote':'phases are sequential','source_id':'S1'}
    output = {**feedback(),'correct_concepts':[finding],'incorrect_concepts':[]}
    sources = [{'source_id':'S1','filename':'paper.pdf','page':1,'text':'Explain the model.'},
               {'source_id':'S2','filename':'book.pdf','page':8,'text':'The phases are sequential.'}]
    result = ai.validate_evidence(output,'There are sequential phases.',sources)
    assert result['evidence'][0]['source_id'] == 'S2'
    assert result['evidence'][0]['filename'] == 'book.pdf'
    assert result['evidence'][0]['page'] == 8


def test_same_student_claim_cannot_be_both_correct_and_incorrect():
    finding = {'observation':'Mentions a backup plan','student_quote':'Prepare a backup plan.','source_quote':'A backup plan is a contingency.','source_id':'S1'}
    output = {**feedback(),'correct_concepts':[finding],'incorrect_concepts':[dict(finding,observation='Contingency planning is incorrect')]}
    sources = [{'source_id':'S1','filename':'book.pdf','page':1,'text':'A backup plan is a contingency.'}]
    with pytest.raises(ai.AIError, match='both correct and incorrect'):
        ai.validate_evidence(output,'Prepare a backup plan.',sources)


def test_final_attempt_never_credits_a_source_contradicted_claim():
    false_claim = 'Phases can run in any random order.'
    student = 'Waterfall has sequential phases. ' + false_claim
    source_text = 'Waterfall organizes work into phases with an ordered progression.'
    sources = [{'source_id':'S1','filename':'book.pdf','page':1,'text':source_text}]
    output = {**feedback(),'correct_concepts':[
        {'observation':'Sequential phases','student_quote':'Waterfall has sequential phases.','source_quote':'organizes work into phases','source_id':'S1'},
        {'observation':'Whole answer','student_quote':student,'source_quote':'ordered progression','source_id':'S1'},
        {'observation':'Random order','student_quote':false_claim,'source_quote':'ordered progression','source_id':'S1'}],
        'incorrect_concepts':[{'observation':'Order is not random','student_quote':false_claim,'source_quote':'ordered progression','source_id':'S1'}]}
    result = ai.validate_evidence(output,student,sources,resolve_conflicts=True)
    assert result['correct_concepts'] == ['Sequential phases']
    assert result['incorrect_concepts'] == ['Order is not random']
    assert [e['category'] for e in result['evidence']] == ['correct_concepts','incorrect_concepts']


def test_weak_topics_require_actual_gaps_and_recurrence_across_tests(client, register, db):
    user = register()
    weak_report = {'question':{'topic':'Waterfall','text':'Explain Waterfall'},'feedback':feedback()}
    strong_report = {'question':{'topic':'Risk management','text':'Explain risks'},
        'feedback':{**feedback(),'incorrect_concepts':[],'missing_key_points':[],'recommended_study_topics':['Risk management']}}
    row = {'owner':user['_id'],'test_id':'t1','test_title':'Test 1','status':'complete','completed_at':utcnow(),
           'report':[weak_report,weak_report,strong_report],'total_marks':9,'max_marks':15}
    db.submissions.insert_one({'_id':'first',**row})
    first = client.get('/api/dashboard').json()
    assert first['weak_topics'] == [['Waterfall',1]]
    assert first['repeated_topics'] == []
    db.submissions.insert_one({**row,'_id':'second','test_id':'t2','test_title':'Test 2','completed_at':utcnow()})
    assert client.get('/api/dashboard').json()['repeated_topics'] == [['Waterfall',2]]

