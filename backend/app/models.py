from typing import List, Optional, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=72)
    confirm_password: str
    role: Literal['student', 'teacher']
    usn: Optional[str] = None
    branch: str = Field(default='', max_length=100)
    semester: int = Field(default=1, ge=1, le=8)
    department: str = Field(default='', max_length=100)
    subject: str = 'Software Engineering and Project Management'
    invite_code: str = ''

    @field_validator('email')
    @classmethod
    def college(cls, value):
        if not str(value).lower().endswith('@sit.ac.in'):
            raise ValueError('Use your @sit.ac.in college email')
        return str(value).lower()

    @model_validator(mode='after')
    def valid(self):
        if self.password != self.confirm_password:
            raise ValueError('Passwords do not match')
        if len(self.password.encode()) > 72:
            raise ValueError('Password must be at most 72 UTF-8 bytes')
        if self.role == 'student':
            import re
            if not re.fullmatch(r'(1SI|4SI)[A-Z0-9]{3,17}', (self.usn or '').upper()):
                raise ValueError('USN must start with 1SI or 4SI and contain only letters and digits')
            if not self.branch.strip():
                raise ValueError('Branch is required')
            self.usn = self.usn.upper()
        elif not self.department.strip():
            raise ValueError('Department is required')
        return self


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)
    role: Optional[Literal['student', 'teacher']] = None
    usn: Optional[str] = Field(default=None, max_length=30)


class Question(BaseModel):
    number: str = Field(min_length=1, max_length=30)
    text: str = Field(min_length=1, max_length=5000)
    max_marks: float = Field(gt=0, le=100)
    expected_answer: str = Field(default='', max_length=15000)
    topic: str = Field(default='', max_length=150)


class TestDraft(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    branch: str = Field(min_length=1, max_length=100)
    semester: int = Field(ge=1, le=8)
    questions: List[Question] = Field(default_factory=list, max_length=100)

    @field_validator('questions')
    @classmethod
    def unique(cls, value):
        if len({q.number for q in value}) != len(value):
            raise ValueError('Question numbers must be unique')
        return value


class TestCreate(TestDraft):
    # Maximum for the whole paper. Questions may add up to more when the paper has a choice, never to less.
    total_marks: Optional[float] = Field(default=None, gt=0, le=1000)

    @model_validator(mode='after')
    def paper_total(self):
        if self.total_marks and self.questions and self.total_marks > sum(q.max_marks for q in self.questions):
            raise ValueError(f'Questions add up to {sum(q.max_marks for q in self.questions):g} marks but the paper total is {self.total_marks:g}. Add the remaining questions or change the total')
        return self


class Answer(BaseModel):
    number: str = Field(min_length=1, max_length=30)
    text: str = Field(max_length=30000)
    teacher_marks: Optional[float] = Field(default=None, ge=0, le=100)
    page_numbers: List[int] = Field(default_factory=list)


class Review(BaseModel):
    answers: List[Answer] = Field(min_length=1, max_length=100)
    marks_confirmed: bool


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=3000)


class DashboardChatRequest(ChatRequest):
    submission_id: Optional[str] = Field(default=None, max_length=60)


class Forgot(BaseModel):
    email: EmailStr


class Reset(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=10, max_length=72)


class Feedback(BaseModel):
    correct_concepts: List[str]
    incorrect_concepts: List[str]
    missing_key_points: List[str]
    possible_reasons_for_marks_deduction: List[str]
    improvement_suggestions: List[str]
    recommended_study_topics: List[str]
    relevance: str
    explanation_quality: str
    limitations: str


class EvidenceFinding(BaseModel):
    observation: str = Field(max_length=800, description='A precise observation about ONLY the student quote, without adding absent concepts')
    student_quote: str = Field(max_length=1000, description='An exact verbatim substring from this student answer. Never quote the expected answer here.')
    source_quote: str = Field(max_length=1200, description='An exact verbatim substring from a retrieved source that supports the correctness judgment')
    source_id: str = Field(description='The source identifier supplied in the input, e.g. S1')


class GroundedFeedback(Feedback):
    correct_concepts: List[EvidenceFinding] = Field(max_length=8, description='Only ideas actually present and correct in the student answer; each requires a real student quote. Use at most 5 concise findings.')
    incorrect_concepts: List[EvidenceFinding] = Field(max_length=8, description='Only affirmative student claims that contradict a source. Omissions belong in missing_key_points, never here. Use at most 5 concise findings.')
