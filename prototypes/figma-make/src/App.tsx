import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'

const icons = {
  radar: <><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 7-7"/><circle cx="16" cy="8" r="1.3" fill="currentColor"/></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></>,
  arrow: <><path d="M4 12h15m-6-6 6 6-6 6"/></>,
  chevron: <path d="m9 18 6-6-6-6"/>,
  down: <path d="m6 9 6 6 6-6"/>,
  chip: <><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/></>,
  battery: <><rect x="3" y="7" width="16" height="10" rx="2"/><path d="M22 10v4M11 9l-2 3h4l-2 3"/></>,
  layers: <><path d="m12 3 9 5-9 5-9-5 9-5Zm-9 9 9 5 9-5m-18 4 9 5 9-5"/></>,
  car: <><path d="m5 11 2-5h10l2 5M5 18v2m14-2v2"/><rect x="3" y="11" width="18" height="7" rx="2"/><path d="M7 14h2m6 0h2"/></>,
  file: <><path d="M13 3H5v18h14V9l-6-6Zm0 0v6h6M8 13h8m-8 4h6"/></>,
  chart: <><path d="M4 4v16h16M8 16v-4m4 4V8m4 8v-6m4 6V5"/></>,
  spark: <><path d="M12 2c0 6 3 9 9 10-6 1-9 4-9 10-1-6-4-9-10-10 6-1 9-4 10-10Zm7 1v4m-2-2h4"/></>,
  info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></>,
  close: <path d="m6 6 12 12M6 18 18 6"/>,
  external: <path d="M13 5h6v6m0-6-8 8m-2-8H5v14h14v-4"/>,
} satisfies Record<string, ReactNode>

type IconName = keyof typeof icons
function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" className="shrink-0">{icons[name]}</svg>
}

const latest = new Date().getFullYear() - (new Date().getMonth() < 3 ? 2 : 1)
const companies = [
  { name: '삼성전자', en: 'Samsung Electronics', industry: '반도체·전자', code: '005930', icon: 'chip', color: 'bg-blue-50 text-blue-700', years: 5, products: '메모리 반도체, 파운드리, 모바일 기기', business: '반도체와 전자제품의 개발 및 제조', area: '고성능 컴퓨팅용 부품', feature: '전자부품 제조 및 품질 검증' },
  { name: 'LG화학', en: 'LG Chem', industry: '화학·소재', code: '051910', icon: 'battery', color: 'bg-violet-50 text-violet-700', years: 5, products: '석유화학 제품, 양극재, 첨단소재', business: '화학 제품 및 첨단소재의 개발과 생산', area: '고부가가치 기능성 소재', feature: '소재 설계 및 공정 최적화' },
  { name: '포스코홀딩스', en: 'POSCO Holdings', industry: '철강·소재', code: '005490', icon: 'layers', color: 'bg-teal-50 text-teal-700', years: 4, products: '철강, 리튬, 이차전지 소재', business: '철강 및 소재 사업을 운영하는 지주회사', area: '재활용 기반 산업 소재', feature: '대규모 소재 가공 및 공급망 관리' },
  { name: '현대자동차', en: 'Hyundai Motor', industry: '자동차·모빌리티', code: '005380', icon: 'car', color: 'bg-sky-50 text-sky-700', years: 5, products: '승용차, 전기차, 상용차', business: '자동차 및 모빌리티 제품의 개발과 제조', area: '산업용 전동화 플랫폼', feature: '완제품 조립 및 생산 검증' },
] as const
type Company = typeof companies[number]
type Tab = typeof tabs[number]
const tabs = ['현재 유사 기업', '과거 유사 기업', '사업 변화 타임라인', '신사업 검토 후보'] as const
const steps = [
  { icon: 'search', title: '기업 검색', text: '분석할 기업을 찾고 기준 사업연도를 선택하세요.' },
  { icon: 'chart', title: '유사 사례 비교', text: '현재와 과거의 유사 기업을 비교하고 연도별 사업 변화를 확인하세요.' },
  { icon: 'spark', title: '신사업 후보 검토', text: '진출 사례와 공시 근거를 살펴보고 AI에 질문하세요.' },
] as const

const primary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-blue-700 px-5 text-sm font-bold text-white hover:bg-blue-800'
const secondary = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 text-sm font-bold text-slate-800 hover:bg-slate-50'
const field = 'min-h-11 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 placeholder:text-slate-500'
const frame = 'mx-auto w-full max-w-[1440px] px-5 sm:px-10 lg:px-[72px]'

function RadarArt() {
  const rings = [49, 97, 145, 193]
  const points = [[65, -109], [143, -51], [-96, -50], [-107, 77], [85, 92], [33, -37], [-33, 37], [-155, -73], [161, 53]]
  return <svg viewBox="0 0 630 440" className="h-auto w-full" aria-hidden="true">
    <defs>
      <pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0v28" stroke="#29517d" strokeOpacity=".36" fill="none"/></pattern>
      <radialGradient id="radar-fade"><stop offset="0" stopColor="white"/><stop offset=".83" stopColor="white" stopOpacity=".8"/><stop offset="1" stopColor="white" stopOpacity="0"/></radialGradient>
      <mask id="grid-mask"><ellipse cx="336" cy="222" rx="305" ry="217" fill="url(#radar-fade)"/></mask>
      <linearGradient id="beam" x1="0" y1="1" x2="1" y2="0"><stop stopColor="#2d73e2" stopOpacity=".04"/><stop offset="1" stopColor="#4a9bff" stopOpacity=".46"/></linearGradient>
      <radialGradient id="blip"><stop stopColor="#7dcbff" stopOpacity=".6"/><stop offset="1" stopColor="#4b9bff" stopOpacity="0"/></radialGradient>
    </defs>
    <rect width="630" height="440" fill="url(#grid)" mask="url(#grid-mask)"/>
    <g transform="translate(330 220)">
      <circle r="207" fill="none" stroke="#375d8c" strokeDasharray="2 7"/>
      {rings.map(r => <circle key={r} r={r} fill="none" stroke="#33577f" strokeWidth="1"/>)}
      <path d="M-193 0H193M0-193V193M-136-136 136 136M-136 136 136-136" stroke="#355b8a" strokeWidth="1" strokeDasharray="3 5"/>
      <path d="M0 0 0-193A193 193 0 0 1 169-94Z" fill="url(#beam)"/>
      <path d="M0 0 169-94" stroke="#579eff" strokeWidth="1.4"/>
      <path d="m-96-50 161-59 78 58M-107 77l74-40 118 55" fill="none" stroke="#4a8bd7" strokeOpacity=".65" strokeDasharray="4 5"/>
      {Array.from({length: 48}, (_, i) => <path key={i} d={i % 6 === 0 ? 'M0-202v8' : 'M0-200v4'} transform={`rotate(${i*7.5})`} stroke="#5179aa" />)}
      {points.map(([x, y], i) => <g key={i} transform={`translate(${x} ${y})`}><circle r={i < 5 ? 16 : 9} fill="url(#blip)"/>{i < 5 && <circle r="8" fill="none" stroke="#6ab5ff" strokeOpacity=".55"/>}<circle r={i < 5 ? 3.6 : 2.5} fill={i < 5 ? '#94d7ff' : '#5d9fec'}/></g>)}
      <circle r="12" fill="#14335c" stroke="#5288c7"/><circle r="4.5" fill="#84caff"/>
    </g>
    <g fill="#94b1d6" fontFamily="monospace" fontSize="12" letterSpacing="2"><text x="89" y="84">01 / SIGNAL</text><text x="458" y="353">02 / PATTERN</text></g>
    <path d="M88 97h58l25 24m294 211h62l24-24" fill="none" stroke="#446d9d"/>
    <g transform="translate(515 105)"><rect width="74" height="30" rx="4" fill="#112947" stroke="#315780"/><circle cx="13" cy="15" r="3" fill="#7ed3ff"/><path d="M24 15h8l4-6 6 12 5-8 4 2h11" fill="none" stroke="#78baff"/></g>
  </svg>
}

function Dialog({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return <dialog ref={ref} onCancel={e => { e.preventDefault(); onClose() }} aria-labelledby="dialog-title" className="fixed inset-0 m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-xl overflow-auto rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-2xl backdrop:bg-[#071429]/65 sm:p-8">
    <div className="mb-5 flex items-center justify-between gap-4"><h2 id="dialog-title" className="text-2xl font-extrabold">{title}</h2><button type="button" onClick={onClose} aria-label="닫기" className="grid size-11 shrink-0 place-items-center rounded-lg hover:bg-slate-100"><Icon name="close"/></button></div>
    {children}
  </dialog>
}

function Auth({ mode, setMode, onClose }: { mode: 'login' | 'signup'; setMode: (m: 'login' | 'signup') => void; onClose: () => void }) {
  const [error, setError] = useState('')
  const [complete, setComplete] = useState(false)
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    if (mode === 'signup' && !String(data.get('name') ?? '').trim()) return setError('이름을 입력해 주세요.')
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(data.get('email') ?? '').trim())) return setError('올바른 이메일 주소를 입력해 주세요.')
    if (String(data.get('password') ?? '').length < 8) return setError('비밀번호는 8자 이상 입력해 주세요.')
    if (mode === 'signup' && data.get('password') !== data.get('confirm')) return setError('비밀번호 확인이 일치하지 않습니다.')
    setError(''); setComplete(true)
  }
  return <Dialog title={mode === 'login' ? '로그인' : '회원가입'} onClose={onClose}>
    <p className="mb-5 text-sm leading-6 text-slate-600">인증 화면 테스트입니다. 입력값은 전송하거나 저장하지 않습니다. 실제 계정 정보를 입력하지 마세요.</p>
    {complete ? <div role="status" className="rounded-lg bg-blue-50 p-4 text-sm text-blue-900">입력값 검증이 완료되었습니다. 프로토타입에서는 계정을 만들거나 로그인하지 않습니다.</div> : <form noValidate onSubmit={submit} className="grid gap-4">
      {(mode === 'signup' ? [['name','이름','text'],['email','이메일','email'],['password','비밀번호','password'],['confirm','비밀번호 확인','password']] : [['email','이메일','email'],['password','비밀번호','password']]).map(([name,label,type]) => <label key={name} className="grid gap-2 text-sm font-bold">{label}<input className={field} type={type} name={name} autoComplete="off" required aria-describedby={error ? 'auth-error' : undefined}/></label>)}
      {error && <p id="auth-error" role="alert" className="text-sm text-red-700">{error}</p>}
      <button className={primary}>{mode === 'login' ? '로그인' : '가입하기'}</button>
    </form>}
    <button type="button" onClick={() => setMode(mode === 'login' ? 'signup' : 'login')} className="mt-3 min-h-11 text-sm font-bold text-blue-700">{mode === 'login' ? '회원가입 화면으로 이동' : '로그인 화면으로 이동'}</button>
  </Dialog>
}

type Evidence = { company: Company; year: number; section: string; quote: string; status: string }
const phases = [
  { status: '계획', title: '신규 사업 타당성 검토', text: '기존 생산설비를 활용할 수 있는 신규 제품군을 검토했습니다.', section: 'II. 사업의 내용 · 사업의 개요' },
  { status: '연구개발', title: '시제품 개발 및 성능 검증', text: '시제품 제작을 마치고 고객 요구 사양에 따른 성능 시험을 진행했습니다.', section: 'II. 사업의 내용 · 연구개발활동' },
  { status: '공급', title: '고객사에 평가용 제품 공급', text: '고객 평가를 위한 초도 물량을 공급했습니다. 양산 계약과 매출 규모는 확인되지 않았습니다.', section: 'II. 사업의 내용 · 매출 및 수주상황' },
]
function Notice({ title, children }: { title: string; children: ReactNode }) {
  return <div className="rounded-xl border border-slate-200 bg-slate-50 p-6"><p className="font-bold">{title}</p><p className="mt-2 text-sm leading-6 text-slate-600">{children}</p></div>
}

export default function App() {
  const [draft, setDraft] = useState('')
  const [query, setQuery] = useState('')
  const [industry, setIndustry] = useState('')
  const [company, setCompany] = useState<Company | null>(null)
  const [year, setYear] = useState(latest)
  const [tab, setTab] = useState<Tab>(tabs[0])
  const [peer, setPeer] = useState<Company | null>(null)
  const [auth, setAuth] = useState<'login' | 'signup' | null>(null)
  const [source, setSource] = useState<Evidence | null>(null)
  const [ai, setAi] = useState<{ caseCompany: Company; evidence: Evidence | null } | null>(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<{ question: string; text: string; evidence: Evidence | null } | null>(null)
  const [aiStatus, setAiStatus] = useState<'idle' | 'loading' | 'error'>('idle')
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const target = useRef<HTMLElement>(null)
  const results = companies.filter(c => (!industry || c.industry === industry) && `${c.name} ${c.en} ${c.code}`.toLowerCase().replace(/\s/g, '').includes(query.toLowerCase().replace(/\s/g, '')))
  const peers = companies.filter(c => c !== company)
  const caseCompany = peer ?? peers[0]
  const yearFloor = company ? latest - company.years + 1 : latest
  const historical = year < latest
  const caseYear = year - 1
  const caseEvents = phases.map((phase, i) => ({ ...phase, eventYear: caseYear - 2 + i, reportYear: caseYear - 2 + i + (i === 1 ? 1 : 0) }))
  const caseEvidence = { company: caseCompany, year: caseEvents[2].reportYear, section: phases[2].section, quote: phases[2].text, status: phases[2].status }

  useEffect(() => () => { if (timer.current) clearTimeout(timer.current) }, [])
  function goTo(id: string) {
    requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView({ block: 'start' }))
  }
  function home(id?: string) {
    setCompany(null)
    if (id) goTo(id)
    else window.scrollTo(0, 0)
  }
  function openCompany(c: Company) {
    setCompany(c); setYear(latest); setTab(tabs[0]); setPeer(null); window.scrollTo(0, 0)
    requestAnimationFrame(() => target.current?.focus({ preventScroll: true }))
  }
  function changeTab(next: Tab) {
    setTab(next)
    goTo('analysis-tabs')
    requestAnimationFrame(() => document.getElementById(`tab-${tabs.indexOf(next)}`)?.focus({ preventScroll: true }))
  }
  function search(e: FormEvent) { e.preventDefault(); setQuery(draft.trim()); goTo('companies') }
  function openAi(evidence: Evidence | null, context = caseCompany) {
    setQuestion(''); setAnswer(null); setAiStatus('idle'); setAi({ caseCompany: context, evidence })
  }
  function closeAi() {
    if (timer.current) clearTimeout(timer.current)
    setAi(null); setAiStatus('idle')
  }
  const prompts = ['이 사례는 어느 단계까지 진행됐나요?', '매출이나 양산이 확인되나요?', '공시에 어떤 근거가 있나요?']
  function ask(q: string) {
    const clean = q.trim()
    if (timer.current) clearTimeout(timer.current)
    if (!clean) { setAiStatus('error'); return }
    setQuestion(clean); setAnswer(null); setAiStatus('loading')
    timer.current = setTimeout(() => {
      const known = prompts.includes(clean) || /^(공급|단계|양산|매출|근거|출처)[?？]?$/.test(clean)
      const evidence = known ? ai?.evidence ?? null : null
      const text = !evidence
        ? '제공된 예시 공시만으로는 확인할 수 없습니다. 실제 공시 원문과 추가 자료를 확인해야 합니다.'
        : /매출|양산/.test(clean)
          ? '이 예시 근거에서는 양산 계약이나 매출 발생 여부를 확인할 수 없습니다.'
          : `선택한 인용은 ‘${evidence.status}’ 단계의 근거입니다. ${evidence.quote}`
      setAnswer({ question: clean, text, evidence })
      setAiStatus('idle')
    }, 550)
  }

  return <div className="min-h-screen bg-[#f5f7fa] text-[#101c31]">
    <header className="border-b border-slate-200 bg-white">
      <div className={`${frame} flex min-h-[72px] flex-wrap items-center justify-between gap-x-6 gap-y-1 py-2`}>
        <button type="button" onClick={() => home()} className="inline-flex min-h-11 items-center gap-2.5 whitespace-nowrap text-[19px] font-extrabold tracking-[-.045em]"><span className="grid size-9 place-items-center rounded-[9px] bg-blue-700 text-white"><Icon name="radar" size={23}/></span>INDUSTRY RADAR</button>
        <nav aria-label="주 메뉴" className="order-last flex items-center gap-5 sm:order-none lg:gap-9">
          <button onClick={() => home('companies')} className="min-h-11 text-sm font-bold text-slate-700 hover:text-blue-700">기업 검색</button>
          <button onClick={() => home('how')} className="min-h-11 text-sm font-bold text-slate-700 hover:text-blue-700">이용 방법</button>
        </nav>
        <div className="flex items-center gap-2 sm:gap-3"><button onClick={() => setAuth('login')} className="min-h-11 px-2 text-sm font-bold text-slate-700 hover:text-blue-700 sm:px-3">로그인</button><button onClick={() => setAuth('signup')} className={primary}>회원가입</button></div>
      </div>
    </header>
    {!company ? <main>
      <section className="relative isolate overflow-hidden bg-[#0b1b35] text-white">
        <div className={`${frame} relative flex min-h-[448px] items-center py-13 sm:py-15`}>
          <div className="relative z-10 w-full max-w-[590px]">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#345984] bg-[#142d50] px-3.5 py-1.5 text-xs font-bold tracking-[.09em] text-[#b6d8ff]"><span className="size-1.5 rounded-full bg-[#77bbff]"/> AI 기반 기업 공시 분석</div>
            <h1 className="mt-5 break-keep text-[clamp(2.05rem,4vw,3.625rem)] leading-[1.19] font-extrabold tracking-[-.065em]">기업의 사업 변화에서<br/><span className="text-[#83baff]">신사업 기회</span>를 찾으세요<span className="text-[#83baff]">.</span></h1>
            <p className="mt-5 max-w-[470px] break-keep text-base leading-[1.85] text-[#c3d1e5] sm:text-[17px]">OpenDART 공시를 바탕으로 유사 기업의 사업 변화와<br className="hidden sm:block"/> 신사업 진출 사례를 살펴보고, 우리 기업의 다음 사업을 검토하세요.</p>
            <form onSubmit={search} className="mt-7 flex max-w-[555px] items-center gap-2 rounded-[11px] bg-white p-1.5 pl-3.5 text-slate-600 shadow-lg sm:pl-4">
              <Icon name="search" size={22}/><input aria-label="기업명 또는 종목코드" value={draft} onChange={e => setDraft(e.target.value)} className="min-h-11 min-w-0 flex-1 rounded px-1.5 text-sm text-slate-900 placeholder:text-slate-500" placeholder="기업명 또는 종목코드 검색"/><button className={`${primary} shrink-0 px-3 sm:px-5`}>기업 검색 <span className="hidden sm:block"><Icon name="arrow" size={17}/></span></button>
            </form>
            <div className="mt-2 flex flex-wrap items-center gap-x-2.5 text-sm text-[#c3d1e5]"><span className="mr-1 font-semibold">추천 검색</span>{companies.slice(0, 3).map(c => <button key={c.code} onClick={() => { setDraft(c.name); setQuery(c.name); setIndustry(''); goTo('companies') }} className="min-h-11 text-[#c3d9f6] underline decoration-[#758bad] underline-offset-4 hover:text-white">{c.name}</button>)}</div>
          </div>
          <div className="pointer-events-none absolute top-1/2 right-4 hidden w-[52%] -translate-y-1/2 lg:block"><RadarArt/></div>
        </div>
      </section>
      <section id="companies" className={`${frame} scroll-mt-5 py-11 sm:py-12`}>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div><p className="mb-2 text-xs font-extrabold tracking-[.17em] text-blue-700">COMPANY EXPLORER</p><h2 className="text-[28px] font-extrabold tracking-[-.045em] sm:text-[32px]">분석 가능한 기업</h2><p className="mt-2 text-sm leading-6 text-slate-600">기업을 선택해 사업보고서 기반 예시 분석을 확인하세요.</p></div>
          <label className="relative shrink-0"><span className="sr-only">산업 분류</span><select className={`${field} min-w-40 appearance-none pr-10 font-semibold`} value={industry} onChange={e => setIndustry(e.target.value)}><option value="">전체 산업</option>{companies.map(c => <option key={c.code}>{c.industry}</option>)}</select><span className="pointer-events-none absolute top-3 right-3 text-slate-600"><Icon name="down" size={17}/></span></label>
        </div>
        <div className="mt-5 flex min-h-10 flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t border-slate-200 pt-2 text-sm text-slate-600"><p aria-live="polite"><strong className="text-slate-900">{results.length}개</strong> 기업{query && <> · ‘{query}’ 검색 결과 <button className="ml-1 min-h-11 font-bold text-blue-700 underline" onClick={() => { setQuery(''); setDraft('') }}>검색 지우기</button></>}</p><span className="inline-flex items-center gap-1.5 rounded-md bg-[#e9eff8] px-2.5 py-1 text-xs font-bold text-[#35517b]"><Icon name="info" size={14}/> 프로토타입 · 예시 데이터</span></div>
        {results.length ? <div className="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{results.map(c => <button key={c.code} onClick={() => openCompany(c)} className="group min-w-0 rounded-xl border border-[#dce4ef] bg-white p-5 text-left shadow-[0_2px_3px_#10254405] hover:border-blue-400 hover:shadow-md">
          <div className="flex items-start justify-between gap-2"><span className={`grid size-11 place-items-center rounded-lg ${c.color}`}><Icon name={c.icon} size={23}/></span><span className="rounded-md bg-slate-100 px-2 py-1 text-xs font-bold text-slate-600">{c.industry}</span></div>
          <h3 className="mt-3.5 text-xl font-extrabold tracking-[-.04em]">{c.name}</h3><p className="mt-0.5 text-sm text-slate-600">{c.en}</p>
          <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3"><span className="flex items-center gap-1.5 text-sm font-medium text-slate-600"><Icon name="file" size={16}/>{latest - c.years + 1}–{latest} 사업보고서</span><span className="text-blue-700"><Icon name="arrow" size={18}/></span></div>
        </button>)}</div> : <div className="mt-4"><Notice title="검색 결과가 없습니다">다른 기업명이나 종목코드를 입력하거나 산업 필터를 변경해 보세요.</Notice><button className={`${secondary} mt-3`} onClick={() => { setIndustry(''); setQuery(''); setDraft('') }}>검색 및 필터 초기화</button></div>}
      </section>
      <section id="how" className="scroll-mt-4 border-y border-slate-200 bg-white py-12"><div className={frame}><p className="text-xs font-extrabold tracking-[.17em] text-blue-700">HOW IT WORKS</p><h2 className="mt-2 text-3xl font-extrabold tracking-tight">서비스 이용 방법</h2><div className="mt-6 grid gap-4 md:grid-cols-3">{steps.map((step, i) => <article key={step.title} className="rounded-xl border border-slate-200 p-5"><div className="flex items-center justify-between text-blue-700"><Icon name={step.icon} size={24}/><span className="text-sm font-extrabold">0{i + 1}</span></div><h3 className="mt-3 text-lg font-bold">{step.title}</h3><p className="mt-2 text-sm leading-6 text-slate-600">{step.text}</p></article>)}</div></div></section>
    </main> : <main ref={target} tabIndex={-1} className={`${frame} min-h-[75vh] py-7`}>
      <div className="mb-4 flex flex-wrap items-center gap-2 text-sm text-slate-600"><button onClick={() => home('companies')} className="min-h-11 font-bold text-blue-700">기업 검색</button><Icon name="chevron" size={15}/><span>{company.name}</span></div>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="flex min-w-0 items-start gap-4"><span className={`grid size-13 shrink-0 place-items-center rounded-xl ${company.color}`}><Icon name={company.icon} size={26}/></span><div><p className="text-sm font-bold text-slate-600">{company.industry} · {company.code}</p><h1 className="mt-1 text-3xl font-extrabold tracking-tight">{company.name}</h1><p className="mt-1 text-sm text-slate-600">{company.en}</p></div></div>
          <label className="grid gap-1.5 text-sm font-bold">분석 기준 사업연도<select className={field} value={year} onChange={e => { setYear(Number(e.target.value)); setPeer(null) }}>{Array.from({ length: company.years }, (_, i) => latest - i).map(y => <option key={y} value={y}>{y}년 사업보고서</option>)}</select></label>
        </div>
        <dl className="mt-5 grid gap-4 border-t border-slate-200 pt-5 sm:grid-cols-2"><div><dt className="text-sm font-bold">주요 사업</dt><dd className="mt-1 text-sm leading-6 text-slate-600">{company.business}</dd></div><div><dt className="text-sm font-bold">주요 제품</dt><dd className="mt-1 text-sm leading-6 text-slate-600">{company.products}</dd></div></dl>
      </section>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2 text-sm text-blue-950"><p className="flex items-start gap-2 py-2"><Icon name="info" size={18}/> <span><strong>예시 데이터</strong> · 기업명 외 분석 결과, 사건 및 공시 인용은 화면 검증을 위한 가상 예시입니다.</span></p><button className={secondary} onClick={() => openAi(null, company)}><Icon name="spark" size={17}/> AI에 질문</button></div>
      <section id="analysis-tabs" className="mt-6 scroll-mt-4 rounded-2xl border border-slate-200 bg-white">
        <div role="tablist" aria-label="분석 항목" className="grid grid-cols-2 border-b border-slate-200 px-3 sm:flex sm:px-5">{tabs.map((item, i) => <button role="tab" key={item} id={`tab-${i}`} aria-controls="analysis-panel" aria-selected={tab === item} tabIndex={tab === item ? 0 : -1} onKeyDown={e => {
          const next = e.key === 'ArrowRight' ? (i + 1) % tabs.length : e.key === 'ArrowLeft' ? (i + tabs.length - 1) % tabs.length : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : -1
          if (next >= 0) { e.preventDefault(); setTab(tabs[next]); document.getElementById(`tab-${next}`)?.focus() }
        }} onClick={() => setTab(item)} className={`min-h-12 border-b-2 px-2 py-2 text-sm font-bold sm:px-5 ${tab === item ? 'border-blue-700 text-blue-700' : 'border-transparent text-slate-600 hover:text-blue-700'}`}>{item}</button>)}</div>
        <div role="tabpanel" id="analysis-panel" aria-labelledby={`tab-${tabs.indexOf(tab)}`} tabIndex={0} className="p-5 sm:p-7">
          {(tab === tabs[0] || tab === tabs[1]) && <>
            <h2 className="text-2xl font-extrabold">{tab}</h2><p className="mt-2 text-sm leading-6 text-slate-600">{tab === tabs[0] ? `${year}년 같은 사업연도의 기업을 비교합니다.` : `${year}년의 ${company.name}와 비교 기업의 ${caseYear}년 사업 구성을 비교합니다.`} 유사도는 사업 및 제품 특징의 비교 점수이며 성공 확률이 아닙니다.</p>
            {tab === tabs[1] && year === yearFloor ? <div className="mt-5"><Notice title="이 기준연도에는 과거 비교 자료가 없습니다">다른 기준 사업연도를 선택해 주세요.</Notice></div> : <div className="mt-5 grid gap-4 lg:grid-cols-3">{peers.map((c, i) => <article key={c.code} className="flex flex-col rounded-xl border border-slate-200 p-4">
              <div className="flex items-center justify-between gap-2"><h3 className="text-lg font-bold">{c.name}</h3><span className="rounded bg-blue-50 px-2 py-1 text-xs font-bold text-blue-800">예시 유사도 {(tab === tabs[0] ? 86 : 89) - i * 6 - (latest - year)}%</span></div>
              <p className="mt-2 text-sm text-slate-600">비교 사업연도 · {tab === tabs[0] ? year : caseYear}년</p><dl className="my-4 grid gap-2 text-sm leading-6"><div><dt className="font-bold">공통 사업 및 제품 특징</dt><dd className="text-slate-600">제조 및 품질 검증 공정</dd></div><div><dt className="font-bold">선정 근거</dt><dd className="text-slate-600">{c.feature}의 예시 공시 표현을 비교했습니다.</dd></div></dl>
              <div className="mt-auto flex flex-wrap gap-2"><button className={secondary} onClick={() => openCompany(c)}>기업 상세</button>{tab === tabs[1] && <button className={primary} onClick={() => { setPeer(c); changeTab(tabs[2]) }}>사업 변화 보기</button>}</div>
            </article>)}</div>}
          </>}
          {(tab === tabs[2] || tab === tabs[3]) && <>
            <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="text-2xl font-extrabold">{tab}</h2><label className="flex flex-wrap items-center gap-2 text-sm font-bold">비교 사례<select className={`${field} w-auto`} value={caseCompany.code} onChange={e => setPeer(peers.find(c => c.code === e.target.value) ?? null)}>{peers.map(c => <option value={c.code} key={c.code}>{c.name}</option>)}</select></label></div>
            {year === yearFloor ? <div className="mt-5"><Notice title="표시할 예시 사례가 없습니다">다른 기준 사업연도를 선택해 주세요.</Notice></div> : tab === tabs[2] ? <>
              <p className="mt-2 text-sm leading-6 text-slate-600">{caseCompany.name}의 가상 진출 사례입니다. 사건 시점은 사업 활동이 일어난 시기이며, 보고서 사업연도는 사례를 인용한 예시 보고서의 기준연도입니다.</p>
              <ol className="mt-6 space-y-4 border-l-2 border-blue-200 pl-5">{caseEvents.map(event => <li key={event.status} className="relative rounded-xl border border-slate-200 p-4"><span className="absolute top-6 -left-[27px] size-3 rounded-full bg-blue-700 ring-4 ring-white"/><div className="flex flex-wrap items-center gap-2 text-sm"><strong>사건 시점 · {event.eventYear}년</strong><span className="rounded bg-blue-50 px-2 py-1 text-xs font-bold text-blue-800">{event.status}</span></div><h3 className="mt-2 text-lg font-bold">{event.title}</h3><p className="mt-1 text-sm leading-6 text-slate-600">{event.text}</p><div className="mt-2 flex flex-wrap items-center gap-3 text-sm"><span className="text-slate-600">보고서 사업연도 · {event.reportYear}년</span><button className="inline-flex min-h-11 items-center gap-1 font-bold text-blue-700 underline" onClick={() => setSource({ company: caseCompany, year: event.reportYear, section: event.section, quote: event.text, status: event.status })}><Icon name="file" size={16}/> 공시 근거 보기</button></div></li>)}</ol>
              <button className={`${primary} mt-5`} onClick={() => changeTab(tabs[3])}>신사업 검토 후보 보기 <Icon name="arrow" size={17}/></button>
            </> : <article className="mt-5 rounded-xl border border-slate-200 p-5"><div className="flex flex-wrap items-center gap-3"><h3 className="text-xl font-bold">{company.area}</h3><span className="rounded bg-blue-50 px-2 py-1 text-xs font-bold text-blue-800">사례 단계 · 공급</span></div><dl className="mt-4 grid gap-4 text-sm leading-6 md:grid-cols-2">{[
              ['유사 기업 진출 사례', `${caseCompany.name}가 ${caseEvents[2].eventYear}년에 고객 평가용 제품을 공급한 가상 사례입니다. 실제 진출을 확인한 것이 아닙니다.`],
              ['추천 근거', '검토 → 시제품 검증 → 평가용 공급의 단계가 예시 공시에 나타납니다.'],
              ['기존 사업과의 연관성', `${company.feature} 역량과 기존 생산 인프라의 활용 가능성을 검토할 수 있습니다.`],
              ['위험요인 및 미확인 정보', '시설 투자비와 고객 수요를 추가로 조사해야 합니다. 양산 여부와 매출은 확인되지 않았습니다.'],
              ['관련 사업보고서', `${caseCompany.name} · ${caseEvidence.year}년 사업보고서 · ${caseEvidence.section} (예시)`],
            ].map(([label, text]) => <div key={label}><dt className="font-bold">{label}</dt><dd className="text-slate-600">{text}</dd></div>)}</dl><div className="mt-5 flex flex-wrap gap-2"><button className={secondary} onClick={() => setSource(caseEvidence)}><Icon name="file" size={17}/> 공시 근거 보기</button><button className={primary} onClick={() => openAi(caseEvidence)}><Icon name="spark" size={17}/> 이 사례에 질문</button></div></article>}
          </>}
          {tab === tabs[0] && <button className={`${secondary} mt-5`} onClick={() => changeTab(tabs[1])}>과거 유사 기업 확인 <Icon name="arrow" size={17}/></button>}
        </div>
      </section>
      <p className="mt-4 text-sm text-slate-600">기준: {year}년 사업보고서 · {historical ? '선택 연도' : '최신 예시 연도'}</p>
    </main>}
    <footer className="border-t border-slate-200 bg-[#f5f7fa]"><div className={`${frame} flex flex-wrap items-center justify-between gap-3 py-6`}><span className="flex items-center gap-2 text-sm font-extrabold"><Icon name="radar" size={18}/> INDUSTRY RADAR</span><p className="text-sm text-slate-600">UI/UX 프로토타입 · 실제 공시 조회 및 AI 연동 없음</p></div></footer>
    {auth && <Auth key={auth} mode={auth} setMode={setAuth} onClose={() => setAuth(null)}/>}
    {source && <Dialog title="공시 근거" onClose={() => setSource(null)}><p className="mb-4 text-sm font-bold text-blue-800">가상 인용 · 실제 공시 원문이 아닙니다.</p><dl className="grid gap-2 text-sm leading-6 text-slate-700"><div><dt className="inline font-bold">기업명</dt> <dd className="inline">{source.company.name}</dd></div><div><dt className="inline font-bold">보고서 사업연도</dt> <dd className="inline">{source.year}년</dd></div><div><dt className="inline font-bold">섹션</dt> <dd className="inline">{source.section}</dd></div></dl><blockquote className="mt-4 rounded-lg border-l-4 border-blue-600 bg-blue-50 p-4 text-sm leading-6">“{source.quote}”</blockquote><p className="mt-3 text-sm text-slate-600">이 예시와 연결된 실제 보고서는 없습니다.</p><div className="mt-4 flex flex-wrap gap-2"><a className={secondary} href="https://dart.fss.or.kr/" target="_blank" rel="noreferrer">DART 공시 검색 <Icon name="external" size={16}/></a><button className={primary} onClick={() => { const evidence = source; setSource(null); openAi(evidence, evidence.company) }}><Icon name="spark" size={17}/> 이 근거에 질문</button></div></Dialog>}
    {ai && <Dialog title="AI 공시 질의응답" onClose={closeAi}>
      <p className="text-sm leading-6 text-slate-600">{company?.name} · {year}년 기준{ai.evidence ? ` / ${ai.caseCompany.name} 사례` : ''}<br/>정해진 예시 응답을 보여 주며, 실제 AI나 공시 검색은 연결하지 않습니다.</p>
      <div className="mt-4 flex flex-wrap gap-2">{prompts.map(p => <button key={p} type="button" className={`${secondary} text-left`} onClick={() => ask(p)}>{p}</button>)}</div>
      <form className="mt-4" onSubmit={e => { e.preventDefault(); ask(question) }}><label className="grid gap-2 text-sm font-bold">질문<textarea className={`${field} py-2`} value={question} onChange={e => { setQuestion(e.target.value); if (aiStatus === 'error') setAiStatus('idle') }} placeholder="기업 또는 선택한 사례에 대해 질문해 보세요." rows={2}/></label><button className={`${primary} mt-2`}>질문 보내기 <Icon name="arrow" size={16}/></button></form>
      <div className="mt-4" aria-live="polite">{aiStatus === 'loading' && <Notice title="예시 근거 확인 중">선택한 사례를 바탕으로 응답을 준비하고 있습니다.</Notice>}{aiStatus === 'error' && <p role="alert" className="text-sm font-bold text-red-700">질문을 입력한 뒤 다시 보내 주세요.</p>}{answer && <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6"><p className="font-bold">질문: {answer.question}</p><p className="mt-2"><strong>{answer.evidence ? '예시 답변' : '근거 부족'} · </strong>{answer.text}</p>{answer.evidence && <><blockquote className="mt-3 border-l-2 border-blue-600 pl-3">“{answer.evidence.quote}”</blockquote><p className="mt-2 text-slate-600">{answer.evidence.company.name} · {answer.evidence.year}년 · {answer.evidence.section} (가상 인용)</p><a className="inline-flex min-h-11 items-center gap-1 font-bold text-blue-700 underline" href="https://dart.fss.or.kr/" target="_blank" rel="noreferrer">DART 공시 검색 <Icon name="external" size={15}/></a></>}</div>}</div>
    </Dialog>}
  </div>
}
