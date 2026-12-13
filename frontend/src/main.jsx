import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowUpRight, ArrowRight, ArrowLeft, Building2, Eye, EyeOff, IdCard, ListChecks, Lock, LogIn, Mail, ScanText, User, UserPlus, TrendingUp, BookOpen, LayoutDashboard, Upload, FileText, MessageSquare, LogOut, GraduationCap, Check, Plus, Trash2, RefreshCw, ChevronRight, ShieldCheck, Download, X, Activity } from 'lucide-react';
import { ResponsiveContainer, XAxis, YAxis, Tooltip, CartesianGrid, LineChart, Line } from 'recharts';
import { api } from './api';
import './style.css';

const APP_NAME = 'SIT';
const COLLEGE = 'Siddaganga Institute of Technology';
const SUBJECT = 'Software Engineering and Project Management';
// A student only sees tests whose branch matches, so both forms use this list.
const BRANCHES = ['CSE', 'CSE (AI & ML)', 'ISE', 'AI & DS', 'ECE', 'EEE', 'EIE', 'ETE', 'ME', 'CV', 'CH', 'BT', 'IEM', 'Other'];
const PAPER_TOTAL = 50;
const emptyQuestion = () => ({ number: '', text: '', max_marks: 10, expected_answer: '', topic: '' });
const pretty = s => s?.replaceAll('_', ' ') || '';
const date = value => new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
function Brand() { return <div className="brand"><img src="/sit-logo.png" alt=""/><div><strong>{APP_NAME}</strong><small>{COLLEGE}</small></div></div>; }
function Button({children, className = '', ...props}) { return <button className={`button ${className}`} {...props}>{children}</button>; }
function Empty({title, children, icon: Icon = BookOpen}) { return <div className="empty"><span className="empty-icon"><Icon size={30}/></span><h3>{title}</h3><p>{children}</p></div>; }
function Status({value}) { return <span className={`status ${value}`}>{['processing', 'analyzing'].includes(value) && <RefreshCw size={12} className="spin"/>}{pretty(value)}</span>; }
function Field({label, children}) { const id = React.useId(); return <div className="field"><label htmlFor={id}>{label}</label>{React.cloneElement(children,{id})}</div>; }
function App() {
  const [user, setUser] = useState(null), [loading, setLoading] = useState(true), [page, setPage] = useState('overview');
  const [notice, setNotice] = useState(''), [error, setError] = useState('');
  const [tests, setTests] = useState([]), [submissions, setSubmissions] = useState([]), [selected, setSelected] = useState(null);
  const [version, setVersion] = useState(0);
  const [health,setHealth] = useState(null);
  const refresh = () => setVersion(v => v + 1);
  const clearSession = () => {setUser(null);setPage('overview');setSelected(null);setTests([]);setSubmissions([]);setNotice('');setError('');setHealth(null);};
  const run = async fn => { setError(''); try { return await fn(); } catch (e) { setError(e.message); return null; } };
  useEffect(() => { api('/auth/me').then(setUser).catch(() => {}).finally(() => setLoading(false)); }, []);
  useEffect(() => {if (!user) return; const check = () => api('/health').then(setHealth).catch(() => {}); check(); const timer = setInterval(check,30000); return () => clearInterval(timer);}, [user]);
  useEffect(() => { let active = true; if (user) Promise.all([api('/tests'), user.role === 'student' ? api('/submissions') : Promise.resolve([])]).then(([t,s]) => {if(active){setTests(t);setSubmissions(s);}}).catch(e => {if(active)setError(e.message);}); return () => {active=false;}; }, [user, version]);
  useEffect(() => { if (!notice) return; const timer = setTimeout(() => setNotice(''), 6000); return () => clearTimeout(timer); }, [notice]);
  useEffect(() => { if (!submissions.some(s => ['processing', 'analyzing', 'waiting'].includes(s.status))) return; const timer = setInterval(refresh, 5000); return () => clearInterval(timer); }, [submissions]);
  const open = row => { setSelected(row._id); setPage('report'); };
  if (loading) return <div className="boot"><Brand/><p>Loading…</p></div>;
  if (!user) return <Auth onLogin={setUser}/>;
  const teacher = user.role === 'teacher';
  const nav = [['overview', LayoutDashboard, 'Overview'], ['resources', BookOpen, 'Learning resources'], ...(!teacher ? [['upload', Upload, 'Upload answer sheet'], ['history', FileText, 'My evaluations'], ['progress', Activity, 'My progress']] : [])];
  return <div className="app"><aside className="sidebar"><Brand/><div className="workspace-label">{teacher ? 'Teacher' : 'Student'}</div><nav>{nav.map(([id, Icon, label]) => <button key={id} className={page === id ? 'active' : ''} onClick={() => {setPage(id); setError('');}}><Icon size={19}/>{label}{page === id && <span className="nav-dot"/>}</button>)}</nav><div className="sidebar-bottom"><div className="privacy-card"><ShieldCheck size={22}/><strong>Privacy</strong><p>{teacher ? 'You see marks and categories only. Feedback and chats stay with the student.' : 'Your reports and chats are visible only to you.'}</p></div><button className="account" onClick={() => run(async () => { await api('/auth/logout', {method:'POST'}); clearSession(); })}><span className="avatar">{user.name[0]}</span><span><strong>{user.name}</strong><small>{teacher ? 'Teacher' : user.usn}</small></span><LogOut size={17}/></button></div></aside>
  <div className="main"><header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14}/> <b>{page === 'report' ? 'Evaluation report' : nav.find(n => n[0] === page)?.[2]}</b></div><span className="subject-pill"><span/>{SUBJECT}</span></header><main>
  {error && <div className="alert error" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError('')}><X size={18}/></button></div>}{notice && <div className="alert success" role="status">{notice}</div>}
  {health && (health.ollama !== 'ready' || health.required_models.some(m => !health.models.includes(m) && !health.models.includes(m + ':latest'))) && <div className="alert service-note" role="status">Local AI is still being set up. You can manage your account and resources; extraction and feedback need the configured models to finish downloading.</div>}
  {page === 'overview' && teacher && <TeacherDashboard user={user} version={version} navigate={setPage} run={run}/>}
  {!teacher && (page === 'overview' || page === 'progress') && <Dashboard user={user} version={version} submissions={submissions} open={open} navigate={setPage} run={run} progress={page === 'progress'}/>}
  {page === 'resources' && <Resources teacher={teacher} tests={tests} refresh={refresh} run={run} notify={setNotice}/>}
  {page === 'upload' && <UploadSheet user={user} tests={tests} run={run} onUploaded={row => {refresh(); open(row);}}/>}
  {page === 'history' && <><PageHeading eyebrow="" title="My evaluations" subtitle="All your uploaded answer sheets."/><History rows={submissions} open={open}/></>}
  {page === 'report' && selected && <Report id={selected} tests={tests} run={run} refresh={refresh} notify={setNotice}/>}
  </main><footer>{APP_NAME} · {COLLEGE}, Tumakuru<span>Teacher-awarded marks are never changed by the app.</span></footer></div></div>;
}

function AuthField({label, icon: Icon, children, action}) {
  const id = React.useId();
  return <div className="field auth-field"><div className="field-top"><label className="required" htmlFor={id}>{label}</label>{action}</div>
    <div className="input-icon"><Icon size={20}/>{React.cloneElement(children, {id, required: true})}</div></div>;
}

function PasswordField({label, action, ...props}) {
  const [visible, setVisible] = useState(false), id = React.useId();
  return <div className="field auth-field"><div className="field-top"><label className="required" htmlFor={id}>{label}</label>{action}</div>
    <div className="input-icon"><Lock size={20}/><input id={id} type={visible ? 'text' : 'password'} required {...props}/>
      <button type="button" className="reveal" aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()} text`} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={19}/> : <Eye size={19}/>}</button></div></div>;
}

function Landing({enter}) {
  const features = [
    [ScanText, 'Reads handwriting', 'Upload the scanned PDF your teacher has marked. Every page is read and split question by question.'],
    [ListChecks, 'Explains each question', 'See what you got right, what was wrong and what was missing, checked against the answer scheme.'],
    [Activity, 'Tracks your progress', 'Follow your marks across tests and revise the topics that keep costing you marks.']];
  const steps = [['Upload', 'Add your evaluated answer sheet as a PDF.'], ['Get feedback', 'Your marks and answers are read and checked against the scheme.'], ['Prepare', 'Ask the AI study assistant what to work on next.']];
  return <div className="landing">
    <header className="site-header"><Brand/><nav><button className="nav-link" onClick={() => enter('student')}>Student Portal</button><Button onClick={() => enter('teacher')}>Faculty Portal</Button></nav></header>
    <section className="hero">
      <span className="hero-badge"><GraduationCap size={18}/>{COLLEGE} · Test Evaluation</span>
      <h1>{SUBJECT}</h1>
      <p>Upload your evaluated answer sheet and get question-by-question feedback, mistake analysis and suggestions for what to study next.</p>
      <div className="hero-actions"><Button className="large" onClick={() => enter('student')}>Student Login (@sit.ac.in) <ArrowRight size={20}/></Button><Button className="large secondary" onClick={() => enter('teacher')}>Faculty Login</Button></div>
    </section>
    <section className="features">{features.map(([Icon, title, text]) => <article key={title}><span><Icon size={26}/></span><h3>{title}</h3><p>{text}</p></article>)}</section>
    <section className="steps"><h2>How it works</h2><ol>{steps.map(([title, text], i) => <li key={title}><span>{i + 1}</span><div><h3>{title}</h3><p>{text}</p></div></li>)}</ol></section>
    <footer className="site-footer"><span>{APP_NAME} · {COLLEGE}, Tumakuru</span><span>Teacher-awarded marks are never changed by the app.</span></footer>
  </div>;
}

function Auth({onLogin}) {
  const resetToken = new URLSearchParams(location.search).get('reset');
  const [mode, setMode] = useState(resetToken ? 'reset' : 'landing'), [role, setRole] = useState('student');
  const [busy, setBusy] = useState(false), [error, setError] = useState(''), [message, setMessage] = useState('');
  const change = value => {setMode(value); setError(''); setMessage(''); window.scrollTo(0, 0);};
  const enter = value => {setRole(value); change('login');};
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      if (mode === 'forgot') setMessage((await api('/auth/forgot', {method:'POST', body:values})).message);
      else if (mode === 'reset') {setMessage((await api('/auth/reset', {method:'POST', body:{token:resetToken, password:values.password}})).message); history.replaceState({}, '', '/'); setMode('login');}
      else if (mode === 'register') onLogin(await api('/auth/register', {method:'POST', body:{...values, role, semester:Number(values.semester || 1)}}));
      else onLogin(await api('/auth/login', {method:'POST', body:{...values, role}}));
    } catch (e) {setError(e.message);} finally {setBusy(false);}
  }
  if (mode === 'landing') return <Landing enter={enter}/>;
  const student = role === 'student', register = mode === 'register', login = mode === 'login';
  const title = mode === 'forgot' ? 'Forgot Password' : mode === 'reset' ? 'Set a New Password' : register ? `Create ${student ? 'Student' : 'Faculty'} Account` : `${student ? 'Student' : 'Faculty'} Portal Login`;
  return <div className="portal">
    <button className="back" onClick={() => change('landing')}><ArrowLeft size={17}/>Back to Home</button>
    <img className="portal-logo" src="/sit-logo.png" alt={`${COLLEGE} logo`}/>
    <h1>{title}</h1><p className="portal-subtitle">{SUBJECT} · SIT Tumakuru</p>
    {(login || register) && <div className="portal-tabs"><button className={login ? 'active' : ''} aria-pressed={login} onClick={() => change('login')}><LogIn size={20}/>Login</button><button className={register ? 'active' : ''} aria-pressed={register} onClick={() => change('register')}><UserPlus size={20}/>Register Account</button></div>}
    <div className="portal-card">
      {error && <div className="alert error" role="alert">{error}</div>}{message && <div className="alert success" role="status">{message}</div>}
      {mode === 'forgot' && <p className="muted">Enter your college email. We’ll send you a link to set a new password.</p>}
      <form key={mode + role} onSubmit={submit}>
        {register && <AuthField label="Full name" icon={User}><input name="name" minLength={2} autoComplete="name" placeholder="Your full name"/></AuthField>}
        {student && (login || register) && <AuthField label="Student USN" icon={IdCard}><input className="code" name="usn" pattern="(1|4)[sS][iI][A-Za-z0-9]{3,17}" title="Starts with 1SI or 4SI, for example 1SI23CS026" autoCapitalize="characters" placeholder="e.g. 1SI23CS026"/></AuthField>}
        {mode !== 'reset' && <AuthField label="SIT email (@sit.ac.in)" icon={Mail}><input className="code" name="email" type="email" autoComplete="email" placeholder={student ? '1si23cs026@sit.ac.in' : 'name@sit.ac.in'}/></AuthField>}
        {register && student && <><AuthField label="Branch" icon={Building2}><select name="branch" defaultValue=""><option value="" disabled>Select Branch</option>{BRANCHES.map(b => <option key={b}>{b}</option>)}</select></AuthField>
          <AuthField label="Semester" icon={GraduationCap}><select name="semester" defaultValue=""><option value="" disabled>Select Semester</option>{[1,2,3,4,5,6,7,8].map(n => <option key={n} value={n}>Semester {n}</option>)}</select></AuthField></>}
        {register && !student && <><AuthField label="Department" icon={Building2}><input name="department" placeholder="e.g. Computer Science"/></AuthField><PasswordField label="Faculty invitation code" name="invite_code" autoComplete="off" placeholder="Provided by your administrator"/></>}
        {mode !== 'forgot' && <PasswordField label="Password" name="password" minLength={login ? 1 : 10} maxLength={72} autoComplete={login ? 'current-password' : 'new-password'} placeholder={login ? 'Enter your password' : 'At least 10 characters'}
          action={login && <button type="button" className="text-button" onClick={() => change('forgot')}>Forgot Password?</button>}/>}
        {register && <PasswordField label="Confirm password" name="confirm_password" autoComplete="new-password" placeholder="Re-enter password"/>}
        <Button className="large" disabled={busy} type="submit">{busy ? 'Please wait…' : register ? 'Create Account' : mode === 'forgot' ? 'Send Reset Link' : mode === 'reset' ? 'Save Password' : `Login to ${student ? 'Student' : 'Faculty'} Portal`}</Button>
      </form>
      <div className="portal-switch">{login || register ? <>{student ? 'Faculty member?' : 'Student?'} <button className="text-button" onClick={() => enter(student ? 'teacher' : 'student')}>Go to {student ? 'Faculty' : 'Student'} Portal</button></> : <button className="text-button" onClick={() => change('login')}>Back to login</button>}</div>
    </div>
  </div>;
}

function PageHeading({eyebrow, title, subtitle, action}) { return <div className="page-heading"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div>{action}</div>; }
function Stat({label, value, note, icon: Icon}) { return <div className="stat"><div><span>{label}</span><Icon size={18}/></div><strong>{value}</strong><small>{note}</small></div>; }
const CATEGORIES = [['Above Average', 'above'], ['Average', 'average'], ['Below Average', 'below']];
const MARK_SOURCES = {cover: 'Read from first page', questions: 'Added up from question marks', student: 'Entered by student', unverified: 'Check against booklet', mismatch: 'Does not match this test’s questions'};

function TeacherDashboard({user, version, navigate, run}) {
  const [data, setData] = useState(null), [testId, setTestId] = useState(''), [filter, setFilter] = useState('');
  useEffect(() => {
    const load = () => run(async () => setData(await api('/dashboard')));
    load(); const timer = setInterval(load, 15000); return () => clearInterval(timer);
  }, [version, user]);
  const classes = data?.classes || [];
  const current = classes.find(c => c.id === testId) || classes.find(c => c.scores.length) || classes[0];
  const scores = current?.scores || [], rows = scores.filter(s => !filter || s.category === filter);
  const value = v => v != null ? `${v}%` : '—';
  return <><PageHeading title={`Hi, ${user.name.split(' ')[0]}`} subtitle="Student marks and how each student compares with the class average." action={<Button onClick={() => navigate('resources')}><Plus size={17}/>Manage resources</Button>}/>
  {classes.length > 0 && <div className="selection-bar"><Field label="Test"><select value={current.id} onChange={e => {setTestId(e.target.value); setFilter('');}}>{classes.map(c => <option key={c.id} value={c.id}>{c.title} · {c.branch} · Semester {c.semester}</option>)}</select></Field></div>}
  <div className="stats"><Stat label="Booklets read" value={current ? scores.length : '—'} note="Students in this test" icon={FileText}/><Stat label="Class average" value={value(current?.average)} note="For this test" icon={Activity}/><Stat label="Highest" value={value(current?.highest)} note="For this test" icon={TrendingUp}/><Stat label="Lowest" value={value(current?.lowest)} note="For this test" icon={TrendingUp}/></div>
  <div className="categories">{CATEGORIES.map(([name, tone]) => <button key={name} className={`category-card ${tone}`} aria-pressed={filter === name} onClick={() => setFilter(filter === name ? '' : name)}><strong>{current?.distribution[name] ?? 0}</strong><span>{name}</span></button>)}</div>
  <section className="panel"><div className="panel-heading"><div><h3>Student performance</h3><p>Average means within {data?.band ?? 5} percentage points of the class average. Marks appear as soon as a booklet is read.</p></div>{filter && <button className="text-button" onClick={() => setFilter('')}>Show all</button>}</div>
  {rows.length ? <div className="table-wrap"><table><thead><tr><th>Student</th><th>USN</th><th>Total marks</th><th>Percentage</th><th>Category</th><th>Marks source</th></tr></thead><tbody>{rows.map(s => <tr key={s.usn}><td>{s.student}</td><td>{s.usn}</td><td>{s.marks != null ? <b>{s.marks}{s.max_marks != null && ` / ${s.max_marks}`}</b> : 'Not readable'}</td><td>{value(s.percentage)}</td><td>{s.category ? <span className={`category ${CATEGORIES.find(c => c[0] === s.category)[1]}`}>{s.category}</span> : '—'}</td><td className="muted">{MARK_SOURCES[s.marks_source] || 'Waiting for student'}</td></tr>)}</tbody></table></div> : <Empty title={filter ? `No students in ${filter}` : 'No booklets yet'}>{filter ? 'Choose another category or show all.' : 'Names, USNs and marks appear here after students upload their evaluated booklets.'}</Empty>}</section></>;
}

function Dashboard({user, version, submissions, open, navigate, run, progress}) {
  const [data, setData] = useState(null);
  useEffect(() => {run(async () => setData(await api('/dashboard')));}, [version, user]);
  const scores = data?.scores || [];
  const chart = scores.map(s => ({...s, percentage:s.percentage ?? (s.marks != null && s.max_marks ? Math.round(s.marks / s.max_marks * 100) : null)}));
  const graded = chart.filter(s => s.percentage != null);
  const average = graded.length ? Math.round(graded.reduce((a,s) => a + s.percentage,0) / graded.length) : null;
  return <><PageHeading title={progress ? 'Progress' : `Hi, ${user.name.split(' ')[0]}`} subtitle="Your tests, marks and the topics to revise." action={<Button onClick={() => navigate('upload')}><Plus size={17}/>New evaluation</Button>}/>
  {!progress && !submissions.length && <div className="hero-card"><div><h2>No evaluations yet</h2><p>Upload an evaluated answer sheet to get question-wise feedback based on your course resources.</p><button onClick={() => navigate('upload')}>Upload a sheet <ArrowUpRight size={18}/></button></div></div>}
  <div className="stats"><><Stat label="Tests completed" value={scores.length} note="With completed analysis" icon={FileText}/><Stat label="Overall performance" value={average != null ? `${average}%` : '—'} note="Average of tests with readable marks" icon={Activity}/><Stat label="Focus topics" value={data?.weak_topics?.length || 0} note="Missing or incorrect in a report" icon={BookOpen}/><Stat label="Repeated topics" value={data?.repeated_topics?.length || 0} note="Concepts to revisit" icon={RefreshCw}/></></div>
  <div className="dashboard-grid"><section className="panel"><div className="panel-heading"><div><h3>Marks by test</h3><p>Teacher-awarded marks, normalized to 100%</p></div><span className="mini-label">All tests</span></div>{graded.length ? <div className="chart"><ResponsiveContainer width="100%" height={230}><LineChart data={chart}><CartesianGrid vertical={false} stroke="#e6eaef"/><XAxis dataKey="test" padding={{left:50,right:50}} tick={{fontSize:14}}/><YAxis domain={[0,100]} tick={{fontSize:14}}/><Tooltip formatter={v => `${v}%`}/><Line type="monotone" dataKey="percentage" stroke="#b91c1c" strokeWidth={3} dot={{r:5}} connectNulls={false}/></LineChart></ResponsiveContainer></div> : <Empty title="No marks yet" icon={Activity}>The chart shows up after your first completed evaluation.</Empty>}</section>
  <section className="panel focus-panel"><div className="panel-heading"><div><h3>Topics to revise</h3></div></div>{data?.weak_topics?.length ? <ul className="topic-list">{data.weak_topics.slice(0,5).map(([topic,count],i) => <li key={topic}><span className="topic-number">0{i+1}</span><div><strong>{topic}</strong><small>{count} test(s) need attention</small></div></li>)}</ul> : <p className="focus-empty">Your personalized study topics will appear after your first evaluation.</p>}<div className="focus-bottom">Based on missing or incorrect points in your reports.</div></section></div>
  {!progress && <Chat run={run} evaluations={submissions.filter(r => r.status === 'complete')}/>}
  <><section className="panel"><div className="panel-heading"><div><h3>Recent evaluations</h3><p>Latest uploads first.</p></div><button className="text-button" onClick={() => navigate('history')}>View all <ArrowRight size={15}/></button></div><History rows={submissions.slice(0,4)} open={open} compact/></section>{progress && <div className="dashboard-grid"><section className="panel"><h3>Strong areas</h3>{data?.strengths?.length ? <ul className="plain-list">{data.strengths.map(([t,n]) => <li key={t}>{t} <small>({n} mentions)</small></li>)}</ul> : <p className="muted">Shows up after your first completed evaluation.</p>}</section><section className="panel"><span className="eyebrow">PERFORMANCE PREDICTION</span><h3>{data?.prediction?.available ? `${data.prediction.estimated_percentage}% estimated` : 'Evidence comes first.'}</h3><p className="muted">{data?.prediction?.available ? data.prediction.note : data?.prediction?.reason}</p>{data?.prediction?.available ? <><p className="muted">Historical validation error: {data.prediction.validation_mae} percentage points (MAE).</p><span className="status review">Experimental · next completed test</span></> : <span className="status review">Not enough validated data</span>}</section></div>}</>
  </>;
}

function History({rows, open, compact}) { return <div className={compact ? '' : 'panel'}>{!rows.length ? <Empty title="No evaluations yet" icon={FileText}>Upload an evaluated answer sheet to get started.</Empty> : <div className="table-wrap"><table><thead><tr><th>Evaluation</th><th>Uploaded</th><th>Marks</th><th>Status</th><th/></tr></thead><tbody>{rows.map(r => <tr key={r._id}><td><div className="table-title"><span className="file-icon"><FileText size={19}/></span><div><strong>{r.test_title}</strong><small>{r.filename}</small></div></div></td><td>{date(r.created_at)}</td><td>{r.total_marks != null ? `${r.total_marks}${r.max_marks != null ? ` / ${r.max_marks}` : ''}` : '—'}</td><td><Status value={r.status}/></td><td><button className="icon-button" aria-label={`Open ${r.test_title}`} onClick={() => open(r)}><ArrowUpRight size={19}/></button></td></tr>)}</tbody></table></div>}</div>; }

function Resources({teacher, tests, refresh, run, notify}) {
  const [testId,setTestId] = useState(''), [rows,setRows] = useState([]), [edit,setEdit] = useState(null), [busy,setBusy] = useState(false);
  const test = tests.find(t => t._id === testId);
  useEffect(() => {if (!testId && tests.length) setTestId(tests[0]._id);}, [tests]);
  const load = () => testId && run(async () => setRows(await api(`/tests/${testId}/resources`)));
  const missing = test ? [['question_paper','question paper'],['answer_scheme','answer scheme'],['textbook','reference textbook']].filter(([kind]) => !rows.some(r => r.kind === kind && r.status === 'ready')).map(([,name]) => name) : [];
  useEffect(() => {setRows([]); load();}, [testId]);
  useEffect(() => {if (!rows.some(r => r.status === 'processing')) return; const timer = setInterval(load,5000); return () => clearInterval(timer);}, [rows,testId]);
  async function upload(event) {event.preventDefault(); const form = event.currentTarget; setBusy(true); await run(async () => {await api(`/tests/${testId}/resources`,{method:'POST',body:new FormData(form)}); form.reset(); await load(); notify('Resource uploaded. Indexing has started.');}); setBusy(false);}
  return <><PageHeading eyebrow="" title="Resources" subtitle="Question papers, answer schemes and textbooks used for feedback." action={teacher && <Button onClick={() => setEdit({title:'',branch:'CSE',semester:5,questions:[],total_marks:PAPER_TOTAL})}><Plus size={17}/>Create test</Button>}/>
  {!tests.length ? <div className="panel"><Empty title={teacher ? 'Create your first test' : 'Your library is on its way'}>{teacher ? 'Add a test, upload academic resources, then review its question mapping.' : 'Your teacher’s resources appear here automatically for your branch and semester.'}</Empty></div> : <><div className="selection-bar"><Field label="Select test"><select value={testId} onChange={e => setTestId(e.target.value)}>{tests.map(t => <option value={t._id} key={t._id}>{t.title} · {t.branch} · Semester {t.semester}</option>)}</select></Field>{teacher && <Button className="secondary" onClick={() => setEdit({...test})}>Edit question mapping</Button>}</div>
  {teacher && test && !test.questions.length && <div className="alert error" role="status">Students cannot upload for this test yet. Open “Edit question mapping”, add the questions and save.</div>}
  {teacher && missing.length > 0 && <div className="alert error" role="status">Feedback needs a processed {missing.join(', ')} for this test.</div>}
  {teacher && <form className="panel upload-inline" onSubmit={upload}><div><h3>Add academic resources</h3><p className="muted">PDF or DOCX · up to 30 MB. Upload a replacement first, then delete the old version once it is ready.</p></div><div className="form-grid"><Field label="Resource type"><select name="kind"><option value="question_paper">Question paper</option><option value="answer_scheme">Answer scheme</option><option value="textbook">Reference textbook</option><option value="additional">Additional material</option></select></Field><Field label="Document"><input name="file" type="file" accept=".pdf,.docx" required/></Field></div><Button disabled={busy}>{busy ? 'Uploading…' : 'Upload & index'}<Upload size={16}/></Button></form>}
  <div className="resource-grid">{rows.map(r => <section className="panel resource-card" key={r._id}><div className="resource-top"><span className="file-icon"><FileText size={24}/></span><Status value={r.status}/></div><span className="eyebrow">{pretty(r.kind)}</span><h3>{r.filename}</h3><p>{r.page_count ? `${r.page_count} pages · ${r.chunk_count} searchable passages` : 'Preparing your learning resource'}</p>{r.error && <p className="inline-error">{r.error}</p>}<div className="resource-actions"><a className="text-button" href={`/api/resources/${r._id}/file`} target="_blank" rel="noreferrer">Open document <ArrowUpRight size={16}/></a>{teacher && <><button className="icon-button" aria-label={`Reprocess ${r.filename}`} disabled={r.status === 'processing'} onClick={() => run(async () => {await api(`/resources/${r._id}/retry`,{method:'POST'}); load();})}><RefreshCw size={16}/></button><button className="icon-button danger" aria-label={`Delete ${r.filename}`} disabled={r.status === 'processing'} onClick={() => {if(window.confirm(`Delete ${r.filename}? Existing reports keep their source excerpts.`)) run(async () => {await api(`/resources/${r._id}`,{method:'DELETE'}); load();});}}><Trash2 size={16}/></button></>}</div></section>)}</div>{!rows.length && <div className="panel"><Empty title="No resources for this test yet">Question papers, answer schemes and textbooks will live here.</Empty></div>}
  {test?.questions?.length > 0 && <section className="panel"><div className="panel-heading"><div><h3>Question map</h3><p>Teacher-reviewed questions and maximum marks</p></div></div>{test.questions.map(q => <div className="question-map" key={q.number}><b>{q.number}</b><div><strong>{q.text}</strong><small>{q.topic}</small></div><span>{q.max_marks} marks</span></div>)}</section>}
  </>}
  {edit && <TestEditor value={edit} close={() => setEdit(null)} run={run} saved={id => {refresh();setTestId(id);setEdit(null);notify('Test and question mapping saved.');}}/>}
  </>;
}

function TestEditor({value, close, run, saved}) {
  const [draft,setDraft] = useState(value), [busy,setBusy] = useState(false);
  const sum = draft.questions.reduce((total, q) => total + (Number(q.max_marks) || 0), 0);
  const changeQ = (index,key,val) => setDraft(d => ({...d,questions:d.questions.map((q,i) => i === index ? {...q,[key]:val} : q)}));
  const save = async e => {e.preventDefault();setBusy(true);await run(async () => {const row = await api(value._id ? `/tests/${value._id}` : '/tests',{method:value._id ? 'PUT':'POST',body:draft}); saved(row._id);});setBusy(false);};
  return <div className="modal-backdrop"><section className="modal" role="dialog" aria-modal="true" aria-label="Test editor"><div className="panel-heading"><div><span className="eyebrow">Teacher</span><h2>{value._id ? 'Review your question map' : 'Create a new test'}</h2></div><button className="icon-button" onClick={close} aria-label="Close"><X/></button></div><p className="muted">Use the exact question labels on the paper. Question mapping locks once students start submitting.</p><form onSubmit={save}><div className="form-grid"><Field label="Test title"><input required value={draft.title} onChange={e => setDraft({...draft,title:e.target.value})}/></Field><Field label="Branch"><select required value={draft.branch} onChange={e => setDraft({...draft,branch:e.target.value})}>{[...new Set([...BRANCHES, draft.branch])].map(b => <option key={b}>{b}</option>)}</select></Field><Field label="Semester"><input type="number" min="1" max="8" required value={draft.semester} onChange={e => setDraft({...draft,semester:Number(e.target.value)})}/></Field><Field label="Total marks of the paper"><input type="number" min="1" step="0.5" placeholder="Sum of all questions" value={draft.total_marks ?? ''} onChange={e => setDraft({...draft,total_marks:e.target.value === '' ? null : Number(e.target.value)})}/></Field></div>
  {value._id && <Button type="button" className="secondary" disabled={busy} onClick={async () => {setBusy(true);await run(async () => {const result = await api(`/tests/${value._id}/draft-questions`,{method:'POST'});setDraft({...draft,questions:result.questions});});setBusy(false);}}><FileText size={16}/>{busy ? 'Working…' : 'Draft from uploaded paper & scheme'}</Button>}
  {draft.questions.map((q,i) => <div className="question-editor" key={i}><div className="form-grid"><Field label="Question number"><input required placeholder="3(a)" value={q.number} onChange={e => changeQ(i,'number',e.target.value)}/></Field><Field label="Maximum marks"><input type="number" min="0.5" max="100" step="0.5" required value={q.max_marks} onChange={e => changeQ(i,'max_marks',Number(e.target.value))}/></Field><Field label="Topic"><input value={q.topic} onChange={e => changeQ(i,'topic',e.target.value)}/></Field></div><Field label="Question"><textarea required value={q.text} onChange={e => changeQ(i,'text',e.target.value)}/></Field><Field label="Expected answer / marking criteria"><textarea value={q.expected_answer} onChange={e => changeQ(i,'expected_answer',e.target.value)}/></Field><button type="button" className="text-button danger" onClick={() => setDraft({...draft,questions:draft.questions.filter((_,j) => j !== i)})}><Trash2 size={14}/>Remove question</button></div>)}
  {draft.questions.length > 0 && <p className={sum < (draft.total_marks || 0) ? 'inline-error' : 'muted'}>Questions add up to {sum} marks{draft.total_marks ? ` · paper total ${draft.total_marks}` : ''}{sum < (draft.total_marks || 0) ? '. Add the remaining questions before saving.' : sum > draft.total_marks && draft.total_marks ? ' (paper with a choice of questions)' : ''}</p>}
  <div className="button-row"><Button type="button" className="secondary" onClick={() => setDraft({...draft,questions:[...draft.questions,emptyQuestion()]})}><Plus size={16}/>Add question</Button><Button disabled={busy}>{busy ? 'Working…' : 'Save test & mapping'}<Check size={16}/></Button></div></form></section></div>;
}

function UploadSheet({user, tests, run, onUploaded}) {
  const open = tests.filter(t => t.questions.length);
  const blocked = !tests.length ? `There is no test for ${user.branch}, semester ${user.semester} yet. Ask your teacher to create one for your branch and semester.` : !open.length ? 'Your teacher has created a test but has not added its questions yet. You can upload once they are saved.' : '';
  const [busy,setBusy] = useState(false), [file,setFile] = useState(null);
  async function submit(e) {e.preventDefault();const values = new FormData(e.currentTarget);const testId = values.get('test');values.delete('test');setBusy(true);await run(async () => onUploaded(await api(`/tests/${testId}/submissions`,{method:'POST',body:values})));setBusy(false);}
  return <><PageHeading eyebrow="" title="Upload answer sheet" subtitle="Upload the scanned PDF your teacher has already marked."/><div className="upload-layout"><form className="panel" onSubmit={submit}>{blocked && <div className="alert error" role="alert">{blocked}</div>}<Field label="Subject"><input value={SUBJECT} readOnly/></Field><Field label="Test"><select name="test" required defaultValue=""><option value="" disabled>Select your test</option>{tests.map(t => <option key={t._id} value={t._id} disabled={!t.questions.length}>{t.title}{t.questions.length ? '' : ' (questions not added yet)'}</option>)}</select></Field><label className="dropzone"><span className="empty-icon"><Upload size={29}/></span><h3>{file?.name || 'Choose your evaluated answer sheet'}</h3><p>Scanned PDF · up to 30 MB · up to 40 pages</p><span className="button secondary">Browse files</span><input type="file" name="file" accept="application/pdf,.pdf" required onChange={e => setFile(e.target.files[0])}/></label><Button disabled={busy || !open.length}>{busy ? 'Uploading…' : 'Upload & get feedback'}<ArrowRight size={17}/></Button></form><aside className="panel upload-tips"><span className="eyebrow"></span><h3>Before you upload</h3>{[['01','Keep it clear','Use well-lit, straight scans with all page edges visible.'],['02','Include teacher markings','Upload the already evaluated sheet, with awarded marks visible.'],['03','Feedback comes by itself','The total is read from the first page. You can correct anything that was read wrongly.']].map(([n,t,d]) => <div className="tip" key={n}><span>{n}</span><div><h4>{t}</h4><p>{d}</p></div></div>)}<div className="hint"><ShieldCheck size={20}/>Your original teacher-awarded marks are never replaced by an AI score.</div></aside></div></>;
}

/* Questions that cost the most marks first, with the gaps the report already found. */
function nextTestPlan(report) {
  return report.map(({question, answer, feedback}) => ({number: question.number, marks: answer.teacher_marks, max: question.max_marks,
    topic: question.topic || feedback.recommended_study_topics[0] || question.text,
    points: [...feedback.incorrect_concepts, ...feedback.missing_key_points].slice(0, 3),
    lost: answer.teacher_marks == null ? 0 : (question.max_marks - answer.teacher_marks) / question.max_marks}))
    .filter(f => f.lost > 0 || f.points.length).sort((a, b) => b.lost - a.lost).slice(0, 5);
}

function Report({id, tests, run, refresh, notify}) {
  const [row,setRow] = useState(null), [answers,setAnswers] = useState([]), [confirmed,setConfirmed] = useState(false), [busy,setBusy] = useState(false), [tab,setTab] = useState('feedback'), [correcting,setCorrecting] = useState(false);
  const load = async () => {const data = await api(`/submissions/${id}`);setRow(data);setAnswers(data.answers || []);setConfirmed(data.marks_confirmed || false);};
  useEffect(() => {setRow(null);setTab('feedback');setCorrecting(false);run(load);}, [id]);
  useEffect(() => {if (!['processing','analyzing','waiting'].includes(row?.status)) return;const timer = setInterval(() => run(load),5000);return () => clearInterval(timer);}, [row?.status,id]);
  const task = async fn => {setBusy(true);await run(fn);setBusy(false);};
  if (!row) return <Empty title="Opening your evaluation…"></Empty>;
  const editable = correcting || ['review','reviewed','failed'].includes(row.status);
  const focus = row.status === 'complete' ? nextTestPlan(row.report) : [];
  const test = tests.find(t => t._id === row.test_id);
  const setAnswer = (index,key,value) => {setConfirmed(false);setAnswers(a => a.map((item,i) => i === index ? {...item,[key]:value} : item));};
  return <><PageHeading eyebrow="" title={row.test_title} subtitle={`${row.filename} · ${date(row.created_at)}`} action={<a className="button secondary" target="_blank" rel="noreferrer" href={`/api/submissions/${id}/file`}><FileText size={16}/>Original answer sheet</a>}/><div className="report-status"><Status value={row.status}/><span></span></div>
  {row.error && <div className="alert error">{row.error}</div>}
  {['processing','analyzing'].includes(row.status) && <section className="panel"><Empty title={row.status === 'processing' ? 'Reading your booklet, page by page.' : 'Comparing your answers with the scheme and textbook.'} icon={RefreshCw}>Your feedback will appear here by itself. This can take several minutes, and you can leave this page meanwhile.</Empty></section>}
  {row.status === 'waiting' && <section className="panel"><Empty title="Your booklet is read. Waiting for course material." icon={BookOpen}>Your teacher still has to add the question paper, answer scheme or textbook for this test. Your feedback starts by itself once they are ready.</Empty></section>}
  {row.marks_source && !correcting && row.status !== 'complete' && <div className="marks-strip"><span>Teacher’s total</span><strong>{row.total_marks}{row.max_marks != null && ` / ${row.max_marks}`}</strong><small>{MARK_SOURCES[row.marks_source]}</small></div>}
  {editable && <><section className="panel"><div className="panel-heading"><div><h3>{correcting ? 'Correct what was read from your booklet' : 'We need your help with this booklet'}</h3><p>Fix the text, match each answer to a question and check the marks against your original sheet. Leave unreadable marks blank. If you change the teacher’s total, your teacher sees that it was entered by you.</p></div></div>{row.pages?.map(p => <details className="ocr-page" key={p.page}><summary>Page {p.page} · extracted text {p.warnings?.length ? '· needs review' : ''}</summary><pre>{p.text}</pre>{p.warnings?.map((w,i) => <p className="inline-error" key={i}>{w}</p>)}</details>)}
  {answers.map((a,i) => <div className="question-editor" key={i}><div className="form-grid"><Field label="Question number"><select value={a.number} onChange={e => setAnswer(i,'number',e.target.value)}><option value={a.number}>{a.number || 'Select question'}</option>{test?.questions.filter(q => q.number !== a.number).map(q => <option key={q.number}>{q.number}</option>)}</select></Field><Field label="Teacher-awarded marks (blank if unreadable)"><input type="number" min="0" step="0.5" value={a.teacher_marks ?? ''} onChange={e => setAnswer(i,'teacher_marks',e.target.value === '' ? null : Number(e.target.value))}/></Field></div><Field label="Your extracted answer"><textarea rows={7} value={a.text} onChange={e => setAnswer(i,'text',e.target.value)}/></Field><div className="button-row"><small className="muted">Source pages: {a.page_numbers?.join(', ') || 'Manually added'}</small><button className="text-button danger" onClick={() => {setAnswers(answers.filter((_,j) => j !== i));setConfirmed(false);}}><Trash2 size={14}/>Remove segment</button></div></div>)}
  <Button className="secondary" onClick={() => {setAnswers([...answers,{number:test?.questions[0]?.number || '',text:'',teacher_marks:null,page_numbers:[]}]);setConfirmed(false);}}><Plus size={16}/>Add answer / unattempted question</Button><p className="muted">For an unattempted required question, add it with an empty answer and the teacher’s recorded marks. Totals cover the questions you include.</p><label className="checkbox"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)}/>I checked the question mapping, answer text and teacher marks against my original sheet.</label><div className="button-row"><Button disabled={busy || !confirmed || !answers.length} onClick={() => task(async () => {await api(`/submissions/${id}/review`,{method:'PUT',body:{answers,marks_confirmed:confirmed}});await api(`/submissions/${id}/analyze`,{method:'POST'});setCorrecting(false);await load();refresh();})}>{busy ? 'Starting…' : 'Confirm & analyze answers'}<ArrowRight size={17}/></Button>{['review','failed'].includes(row.status) && <Button className="secondary" disabled={busy} onClick={() => task(async () => {await api(`/submissions/${id}/retry-ocr`,{method:'POST'});await load();})}>Retry OCR</Button>}{correcting && <Button type="button" className="secondary" onClick={() => {setCorrecting(false);setAnswers(row.answers);}}>Cancel</Button>}</div></section></>}
  {row.status === 'complete' && !correcting && <><div className="report-summary"><span className="summary-icon"><Check size={25}/></span><div><h3>Analysis complete</h3><p>Feedback is grounded in your course resources. Deduction reasons are suggestions, not your teacher’s explanation.</p></div><div className="report-marks"><strong>{row.total_marks ?? '—'}<small> / {row.max_marks}</small></strong><span>Teacher’s marks · {MARK_SOURCES[row.marks_source] || 'Not readable'}</span></div></div>
  {(!row.marks_source || row.marks_source === 'unverified') && <div className="alert error" role="status">The teacher’s total could not be {row.marks_source ? 'confirmed' : 'read'}. Check it against your booklet and correct it.</div>}
  <div className="correct-row"><span>{row.unmatched?.length ? 'Some text did not match any question. ' : ''}Was something read wrongly?</span><button className="text-button" onClick={() => setCorrecting(true)}>Correct answers or marks</button></div>
  {row.unmatched?.length > 0 && <details className="ocr-page"><summary>Text not matched to a question</summary>{row.unmatched.map((u,i) => <pre key={i}>{u.text}</pre>)}</details>}
  {focus.length > 0 && <section className="panel focus-plan"><h3>Focus on these before your next test</h3><ol>{focus.map(f => <li key={f.number}><div><strong>{f.topic}</strong><span className="marks-badge">Question {f.number}: {f.marks ?? '?'} / {f.max}</span></div>{f.points.length > 0 && <p>{f.points.join(' · ')}</p>}</li>)}</ol></section>}<div className="tabs report-tabs"><button className={tab === 'feedback' ? 'active' : ''} onClick={() => setTab('feedback')}><FileText size={16}/>Your feedback</button><button className={tab === 'chat' ? 'active' : ''} onClick={() => setTab('chat')}><MessageSquare size={16}/>Ask about this report</button><button onClick={() => window.print()}><Download size={16}/>Print / save PDF</button></div>
  {tab === 'feedback' ? row.report.map((r,i) => <section className="panel feedback-card" key={i}><div className="feedback-heading"><span className="question-number">{r.question.number}</span><div><span className="eyebrow">{r.question.topic || 'QUESTION REVIEW'}</span><h3>{r.question.text}</h3></div><span className="marks-badge">{r.answer.teacher_marks ?? 'Unreadable'} / {r.question.max_marks}</span></div><details className="ocr-page"><summary>Your answer</summary><p className="preserve">{r.answer.text || 'No answer provided'}</p></details><div className="feedback-grid">{[['correct_concepts','What you understood','positive'],['incorrect_concepts','Concepts to rethink','warm'],['missing_key_points','What’s missing','warm'],['possible_reasons_for_marks_deduction','Possible reasons for lost marks','neutral'],['improvement_suggestions','Your next steps','positive'],['recommended_study_topics','Topics to revisit','neutral']].map(([key,label,color]) => <div className={`feedback-block ${color}`} key={key}><h4>{label}</h4>{r.feedback[key]?.length ? <ul>{r.feedback[key].map((v,j) => <li key={j}>{v}</li>)}</ul> : <p>None identified in the available evidence.</p>}</div>)}</div>{r.feedback.evidence?.length > 0 && <details className="sources evidence"><summary><ShieldCheck size={15}/> Answer and source evidence ({r.feedback.evidence.length})</summary>{r.feedback.evidence.map((e,j) => <div key={j}><strong>{e.observation}</strong><p><b>Your words:</b> “{e.student_quote}”</p><p><b>Reference:</b> “{e.source_quote}”</p><small>{e.filename} · page / section {e.page}</small></div>)}</details>}<div className="analysis-notes"><p><b>Relevance:</b> {r.feedback.relevance}</p><p><b>Explanation:</b> {r.feedback.explanation_quality}</p>{r.feedback.limitations && <p><b>Limitations:</b> {r.feedback.limitations}</p>}</div><details className="sources"><summary><BookOpen size={15}/> Retrieved source passages ({r.sources.length})</summary><p className="muted">These passages were supplied to the model; they are not a guarantee that every generated claim is supported. PDF page numbers are file page positions.</p>{r.sources.map((s,j) => <div key={j}><strong>{s.filename} · page / section {s.page}</strong><p>{s.text}</p></div>)}</details></section>) : <Chat id={id} run={run}/>}</>}
  </>;
}

/* Without an id this is the dashboard assistant, which can use every completed evaluation. */
function Chat({id, run, evaluations = []}) {
  const path = id ? `/submissions/${id}/chat` : '/chat', ready = id || evaluations.length > 0;
  const [messages,setMessages] = useState([]), [text,setText] = useState(''), [asked,setAsked] = useState(''), [focus,setFocus] = useState('');
  const list = React.useRef(null), busy = Boolean(asked);
  useEffect(() => {run(async () => setMessages(await api(path)));}, [path]);
  useEffect(() => {if (list.current) list.current.scrollTop = list.current.scrollHeight;}, [messages, asked]);
  async function ask(message) {
    if (!message.trim() || busy) return;
    setAsked(message); setText('');
    const row = await run(() => api(path,{method:'POST',body:id ? {message} : {message, submission_id:focus || null}}));
    if (row) setMessages(m => [...m,row]); else setText(message);
    setAsked('');
  }
  const prompts = id ? ['Which topics should I study next?','How can I improve my answer?'] : ['What concepts did I get wrong?','Which points did I miss?','How should I prepare for my next test?'];
  return <section className={`panel chat-panel ${id ? '' : 'dashboard-chat'}`}><div className="panel-heading"><div><h3><MessageSquare size={20}/> {id ? 'Ask about this report' : 'AI study assistant'}</h3><p>Ask about your answers, mistakes, missing points or your next test. Only you can see this chat.</p></div>
    {!id && evaluations.length > 1 && <Field label="About"><select value={focus} onChange={e => setFocus(e.target.value)}><option value="">All my tests</option>{evaluations.map(r => <option key={r._id} value={r._id}>{r.test_title} · {date(r.created_at)}</option>)}</select></Field>}</div>
  <div className="messages" ref={list}>{!messages.length && !busy && <Empty title={ready ? 'Ask your first question' : 'Opens after your first feedback'} icon={MessageSquare}>{ready ? 'Pick a question below or type your own.' : 'Upload an evaluated booklet. The assistant answers from your own feedback and course material.'}</Empty>}{messages.map(m => <div key={m._id}><div className="chat-message user-message">{m.question}</div><div className="chat-message assistant-message"><p className="preserve">{m.response}</p></div></div>)}{busy && <><div className="chat-message user-message">{asked}</div><p className="muted"><RefreshCw size={14} className="spin"/> Reading your feedback…</p></>}</div>
  <div className="chat-prompts">{prompts.map(t => <button key={t} disabled={!ready || busy} onClick={() => ask(t)}>{t}</button>)}</div>
  <form className="chat-form" onSubmit={e => {e.preventDefault(); ask(text);}}><input aria-label="Message the study assistant" placeholder="Ask about your answers…" value={text} disabled={!ready} onChange={e => setText(e.target.value)} maxLength={3000}/><Button disabled={!ready || busy || !text.trim()}><ArrowRight size={19}/><span>Send</span></Button></form></section>;
}

createRoot(document.getElementById('root')).render(<App/>);
