"""Remove only named synthetic automation accounts and their owned test data."""
import argparse
from pathlib import Path
from dotenv import dotenv_values
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--email', action='append', required=True)
args = parser.parse_args()
config = dotenv_values(ROOT / 'backend' / '.env')
db = MongoClient(config['MONGO_URI'])[config['MONGO_DATABASE']]
storage = (ROOT / 'backend' / config.get('STORAGE_DIR', 'storage')).resolve()
for email in args.email:
    if not email.startswith(('eduna.teacher.', 'eduna.student.', 'live.demo.teacher.', 'live.demo.student.')) or not email.endswith('@sit.ac.in'):
        raise ValueError('Only generated automation accounts can be removed with this script')
    user = db.users.find_one({'email':email})
    if not user:
        continue
    if user['name'] not in ('Demo Educator','Demo Learner','Synthetic Demo Teacher','Synthetic Demo Student'):
        raise ValueError('Account does not match an automation fixture name')
    test_ids = [t['_id'] for t in db.tests.find({'owner':user['_id']})]
    for collection in ('resources','submissions'):
        query = {'$or':[{'owner':user['_id']},{'test_id':{'$in':test_ids}}]}
        for row in list(db[collection].find(query)):
            file_path = Path(row['path']).resolve()
            if not file_path.is_relative_to(storage):
                raise ValueError('Refusing to remove a file outside project storage')
            file_path.unlink(missing_ok=True)
            if collection == 'resources':
                db.chunks.delete_many({'resource_id':row['_id']})
            else:
                db.chats.delete_many({'submission_id':row['_id']})
            db[collection].delete_one({'_id':row['_id']})
    db.tests.delete_many({'owner':user['_id']})
    db.sessions.delete_many({'user_id':user['_id']})
    db.reset_tokens.delete_many({'user_id':user['_id']})
    db.users.delete_one({'_id':user['_id']})
print('Generated test data cleaned.')
