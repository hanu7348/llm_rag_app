from functools import lru_cache
from pymongo import MongoClient
from .config import settings


@lru_cache
def database():
    cfg = settings()
    return MongoClient(cfg.mongo_uri, serverSelectionTimeoutMS=3000)[cfg.mongo_database]


def initialize(db):
    db.users.create_index('email', unique=True)
    db.users.create_index('usn', unique=True, sparse=True)
    db.submissions.create_index([('owner', 1), ('test_id', 1), ('sha256', 1)], unique=True)
    db.resources.create_index([('test_id', 1), ('kind', 1)])
    db.chunks.create_index('resource_id')
    db.chats.create_index([('owner', 1), ('submission_id', 1)])
    db.reset_tokens.create_index('expires_at', expireAfterSeconds=0)
    db.sessions.create_index('expires_at', expireAfterSeconds=0)
    # Local single API process: interrupted tasks can be explicitly retried.
    for name in ('resources', 'submissions'):
        db[name].update_many({'status': {'$in': ['processing', 'analyzing']}},
                            {'$set': {'status': 'failed', 'error': 'Processing interrupted. Please retry.'}})
