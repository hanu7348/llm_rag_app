import hashlib
import secrets
from datetime import datetime, timedelta, timezone
import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from .config import settings
from .db import database


def utcnow():
    return datetime.now(timezone.utc)


def hash_password(value):
    if len(value.encode()) > 72:
        raise HTTPException(422, 'Password exceeds 72 UTF-8 bytes')
    return bcrypt.hashpw(value.encode(), bcrypt.gensalt()).decode()


def verify_password(value, hashed):
    return len(value.encode()) <= 72 and bcrypt.checkpw(value.encode(), hashed.encode())


def issue_session(user, response, db):
    cfg = settings()
    jti = secrets.token_urlsafe(24)
    expires = utcnow() + timedelta(hours=8)
    token = jwt.encode({'sub': user['_id'], 'jti': jti, 'exp': expires}, cfg.jwt_secret, algorithm='HS256')
    db.sessions.insert_one({'_id': jti, 'user_id': user['_id'], 'expires_at': expires})
    response.set_cookie('session', token, httponly=True, secure=cfg.cookie_secure, samesite='strict', max_age=28800)


def current_user(request: Request, db=Depends(database)):
    try:
        payload = jwt.decode(request.cookies.get('session', ''), settings().jwt_secret, algorithms=['HS256'])
        session = db.sessions.find_one({'_id': payload['jti'], 'user_id': payload['sub']})
        user = db.users.find_one({'_id': payload['sub']}) if session else None
        if not user:
            raise ValueError()
        request.state.session_id = payload['jti']
        return user
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, 'Please log in to continue')


def teacher(user=Depends(current_user)):
    if user['role'] != 'teacher':
        raise HTTPException(403, 'Teacher access required')
    return user


def student(user=Depends(current_user)):
    if user['role'] != 'student':
        raise HTTPException(403, 'Student access required')
    return user


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def public_user(user):
    return {k: v for k, v in user.items() if k not in ('password_hash',)}
