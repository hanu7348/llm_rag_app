import logging
from uuid import uuid4
from . import ai, sheet
from .config import settings
from .security import utcnow

logger = logging.getLogger(__name__)


def fail(db, collection, identifier, exc):
    logger.exception('Processing task failed: %s', identifier)
    message = str(exc) if isinstance(exc, ai.AIError) else 'Document processing failed. Check the file and server logs, then retry.'
    db[collection].update_one({'_id': identifier}, {'$set': {'status': 'failed', 'error': message}})


REQUIRED = {'question_paper': 'question paper', 'answer_scheme': 'answer scheme', 'textbook': 'reference textbook'}


def missing_resources(db, test_id):
    ready = {r['kind'] for r in db.resources.find({'test_id': test_id, 'status': 'ready'})}
    return [name for kind, name in REQUIRED.items() if kind not in ready]


def start_waiting(db, test_id):
    """Run feedback for sheets that were uploaded before the teacher's documents were ready."""
    if missing_resources(db, test_id):
        return
    for row in list(db.submissions.find({'test_id': test_id, 'status': 'waiting'})):
        claimed = db.submissions.update_one({'_id': row['_id'], 'status': 'waiting'}, {'$set': {'status': 'analyzing', 'error': None}})
        if claimed.modified_count:
            analyze_submission(db, row['_id'])


def index_resource(db, identifier):
    row = db.resources.find_one({'_id': identifier})
    try:
        pages = ai.extract_pages(row['path'])
        chunks = list(ai.chunks_for(pages))
        if not chunks:
            raise ai.AIError('No readable text found in this resource')
        entries = []
        for start in range(0, len(chunks), 16):
            batch = chunks[start:start + 16]
            vectors = ai.embed([c['text'] for c in batch])
            entries.extend({'_id': str(uuid4()), 'resource_id': identifier, 'embedding_model': settings().embedding_model,
                            **chunk, 'vector': vector} for chunk, vector in zip(batch, vectors))
        if not db.resources.find_one({'_id': identifier, 'status': 'processing'}):
            return
        db.chunks.delete_many({'resource_id': identifier})
        db.chunks.insert_many(entries)
        db.resources.update_one({'_id': identifier}, {'$set': {'status': 'ready', 'page_count': len(pages), 'chunk_count': len(entries), 'error': None}})
    except Exception as exc:
        fail(db, 'resources', identifier, exc)
    else:
        start_waiting(db, row['test_id'])


def ocr_submission(db, identifier):
    row = db.submissions.find_one({'_id': identifier})
    try:
        test = db.tests.find_one({'_id': row['test_id']})
        questions = test['questions']
        pages = ai.extract_pages(row['path'], handwritten=True)
        answers = sheet.split_answers(pages, [q['number'] for q in questions])
        cover = next((p for p in pages if p.get('marks')), None)
        if cover:
            answers = sheet.apply_marks(answers, cover['marks'], questions, cover['warnings'])
        known = {q['number'] for q in questions}
        matched, unmatched = [a for a in answers if a['number'] in known], [a for a in answers if a['number'] not in known]
        written = next((p['total'] for p in pages if p.get('total')), None)
        total, maximum, source = sheet.paper_total(test, matched, written)
        # Feedback against another paper's questions would be misleading, so stop and say why.
        error = (f"The teacher's total on this booklet is {total:g}, but this test allows only {test.get('total_marks') or sum(q['max_marks'] for q in questions):g}. "
                 'Check that you chose the right test. If you did, ask your teacher to add all the questions to it.') if source == 'mismatch' else None
        automatic = not error and any(a['text'].strip() for a in matched)
        # Without one recognised answer there is nothing to analyse, so the student has to match the text first.
        status = 'review' if not automatic else 'waiting' if missing_resources(db, row['test_id']) else 'analyzing'
        db.submissions.update_one({'_id': identifier}, {'$set': {
            'pages': pages, 'answers': matched if automatic else answers, 'unmatched': unmatched if automatic else [],
            'cover_total': written, 'total_marks': total, 'max_marks': maximum, 'marks_source': source,
            'read_at': utcnow(), 'status': status, 'error': error}})
    except Exception as exc:
        fail(db, 'submissions', identifier, exc)
        return
    if status == 'analyzing':
        analyze_submission(db, identifier)
    elif status == 'waiting':
        start_waiting(db, row['test_id'])


def analyze_submission(db, identifier):
    row = db.submissions.find_one({'_id': identifier})
    try:
        test = db.tests.find_one({'_id': row['test_id']})
        questions = {q['number']: q for q in test['questions']}
        report, failures = [], []
        contexts = {}
        # Retrieve all contexts before generation to avoid repeatedly swapping models on small GPUs.
        for answer in row['answers']:
            question = questions[answer['number']]
            contexts[answer['number']] = ai.retrieve(db, row['test_id'], question['text'] + '\n' + question.get('expected_answer', ''))
        for answer in row['answers']:
            question = questions[answer['number']]
            sources = contexts[answer['number']]
            try:
                feedback = ai.analyze_answer(question, answer, sources)
            except ai.AIUnavailable:
                raise
            except ai.AIError as exc:
                # One question without reliable feedback must not discard the others.
                logger.warning('No verified feedback for question %s: %s', answer['number'], exc)
                failures.append(exc)
                feedback = ai.no_feedback()
            report.append({'question': question, 'answer': answer, 'feedback': feedback, 'sources': sources})
        if failures and len(failures) == sum(bool(a['text'].strip()) for a in row['answers']):
            raise failures[0]
        total, max_marks, source = sheet.paper_total(test, row['answers'], row.get('cover_total'), row.get('marks_confirmed', False))
        db.submissions.update_one({'_id': identifier}, {'$set': {'report': report, 'status': 'complete', 'error': None,
            'total_marks': total, 'max_marks': max_marks, 'marks_source': source, 'completed_at': utcnow(),
            'resource_snapshot': [r['_id'] for r in db.resources.find({'test_id': row['test_id'], 'status': 'ready'})]}})
    except Exception as exc:
        fail(db, 'submissions', identifier, exc)
