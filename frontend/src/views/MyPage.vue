<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { auth, accountRequest, authenticatedRequest, updateNickname } from '../auth'
import MemberAnalysisPanel from '../components/MemberAnalysisPanel.vue'
import AnalysisTargetPicker from '../components/AnalysisTargetPicker.vue'

const props = defineProps({ editingCompany: Boolean })
const tabs = [
  { id: 'profile', label: '내 정보' },
  { id: 'scraps', label: '스크랩' },
  { id: 'reports', label: '분석보고서' },
]
const paths = { scraps: '/api/radar/me/scraps/', reports: '/api/benchmark/me/reports/' }
const initialTab = new URLSearchParams(window.location.search).get('tab')
const tab = ref(tabs.some(item => item.id === initialTab) ? initialTab : 'profile')
const list = ref(null)
const listPath = ref('')
const listRefresh = ref(0)
const listLoading = ref(false)
const listError = ref('')
const updatingScrap = ref(null)
const savedDate = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium', timeZone: 'Asia/Seoul' })

function selectTab(id) {
  tab.value = id
  window.history.replaceState(null, '', id === 'profile' ? '/mypage' : `/mypage?tab=${id}`)
}

function moveTab(event, index) {
  const next = { ArrowLeft: (index + 2) % 3, ArrowRight: (index + 1) % 3, Home: 0, End: 2 }[event.key]
  if (typeof next !== 'number') return
  event.preventDefault()
  selectTab(tabs[next].id)
  document.getElementById(`my-tab-${tab.value}`)?.focus()
}

watch([tab, () => auth.user?.id], ([id, owner]) => {
  list.value = null
  listPath.value = owner && !props.editingCompany ? paths[id] || '' : ''
}, { immediate: true })

function refreshList() {
  listRefresh.value++
}

async function loadList(path, signal) {
  const owner = auth.user?.id
  listLoading.value = true
  listError.value = ''
  try {
    const response = await authenticatedRequest(path, { signal })
    if (!signal.aborted && owner === auth.user?.id && path === listPath.value) list.value = response
  } catch (failure) {
    if (!signal.aborted && path === listPath.value) listError.value = failure.message || '목록을 불러오지 못했어요.'
  } finally {
    if (!signal.aborted && path === listPath.value) listLoading.value = false
  }
}

watch([listPath, listRefresh, () => auth.user?.id], ([path], _, onCleanup) => {
  if (!path) {
    listLoading.value = false
    return
  }
  const request = new AbortController()
  onCleanup(() => request.abort())
  loadList(path, request.signal)
}, { immediate: true })

async function toggleScrap(item) {
  if (updatingScrap.value !== null) return
  const wasScrapped = item.scrapped !== false
  updatingScrap.value = item.id
  listError.value = ''
  item.scrapped = !wasScrapped
  try {
    const result = await authenticatedRequest(`/api/radar/posts/${item.id}/scrap/`, {
      method: wasScrapped ? 'DELETE' : 'PUT',
    })
    item.scrapped = result.scrapped
  } catch (failure) {
    item.scrapped = wasScrapped
    if (tab.value === 'scraps') listError.value = failure.message || '스크랩 상태를 변경하지 못했어요.'
  } finally {
    updatingScrap.value = null
  }
}

const nickname = ref('')
const company = reactive({ company_name: '', industry: '', business_description: '', interests: '' })
const savedCompany = ref(null)
const companyDirty = computed(() => savedCompany.value
  ? Object.keys(company).some((key) => company[key] !== savedCompany.value[key])
  : Object.values(company).some(Boolean))
// Match the server enum; retain choices if profile loading temporarily fails.
const industries = ref([
  ['mobility', '자동차·모빌리티'], ['electronics', '전기·전자·반도체'],
  ['machinery', '기계·장비·로봇'], ['materials', '소재·화학'],
  ['energy', '에너지·환경'], ['software', 'IT·소프트웨어'],
  ['healthcare', '바이오·헬스케어'], ['consumer', '식품·소비재'],
  ['construction', '건설·인프라'], ['services', '유통·물류·서비스'],
  ['other', '기타'], ['unknown', '잘 모르겠음'],
].map(([value, label]) => ({ value, label })))
const loading = ref(false)
const saving = ref(false)
const message = ref('')
const errors = ref({})
const nicknameDialog = ref(null)
const completedDialog = ref(null)

function confirmNickname() {
  nickname.value = nickname.value.trim()
  if (nickname.value === auth.user?.nickname) {
    message.value = '현재와 다른 닉네임을 입력해 주세요.'
    return
  }
  nicknameDialog.value.showModal()
}

async function applyNickname() {
  nicknameDialog.value.close()
  await save('nickname')
}

async function loadCompany() {
  const owner = auth.user?.id
  loading.value = true
  message.value = ''
  try {
    const data = await accountRequest('me/company')
    if (auth.user?.id !== owner) return
    if (Array.isArray(data.industries) && data.industries.length) industries.value = data.industries
    savedCompany.value = data.company_profile ? { ...data.company_profile } : null
    if (data.company_profile) Object.assign(company, data.company_profile)
  } catch {
    message.value = '회사 정보를 불러오지 못했습니다. 다시 시도해 주세요.'
  } finally {
    loading.value = false
  }
}

watch(() => auth.user?.id, (id) => {
  nickname.value = auth.user?.nickname || ''
  savedCompany.value = null
  Object.assign(company, { company_name: '', industry: '', business_description: '', interests: '' })
  if (id && props.editingCompany) loadCompany()
}, { immediate: true })

async function save(kind) {
  if (saving.value) return
  const owner = auth.user?.id
  saving.value = true
  message.value = ''
  errors.value = {}
  try {
    if (kind === 'nickname') await updateNickname(nickname.value)
    else {
      const data = await accountRequest('me/company', { method: 'PUT', body: { ...company } })
      if (auth.user?.id !== owner) return
      Object.assign(company, data.company_profile)
      savedCompany.value = { ...data.company_profile }
    }
    message.value = '저장했습니다.'
    if (kind === 'nickname') completedDialog.value.showModal()
  } catch (error) {
    errors.value = error.fields || {}
    message.value = error.status === 401 ? '로그인이 만료되었습니다. 다시 로그인해 주세요.'
      : error.status ? error.message : '서버 연결을 확인한 뒤 다시 시도해 주세요.'
  } finally {
    saving.value = false
  }
}
document.title = '마이페이지 | Industry Radar'
</script>

<template>
  <div class="mypage">
    <header class="page-intro">
      <div class="content">
        <span class="intro-eyebrow">MY PROFILE</span>
        <h1>{{ editingCompany ? '회사 정보 입력' : '마이페이지' }}</h1>
        <p>{{ editingCompany ? '직접 입력한 회사 정보를 맞춤 분석에 사용합니다.' : '계정, 스크랩, 저장한 기업 비교 보고서를 관리할 수 있어요.' }}</p>
      </div>
    </header>

    <div class="content profile-content">
      <p v-if="!auth.ready" role="status">계정 정보를 확인하고 있습니다.</p>
      <div v-else-if="!auth.user" class="sign-in">
        <div>
          <h2>로그인이 필요해요</h2>
          <p>로그인하면 계정 정보를 확인할 수 있습니다.</p>
        </div>
        <a href="/login">로그인</a>
      </div>

      <p v-if="message" role="status" class="profile-message">{{ message }}</p>
      <template v-if="auth.user && !editingCompany">
        <div class="profile-tabs" role="tablist" aria-label="마이페이지 메뉴">
          <button v-for="(item, index) in tabs" :id="`my-tab-${item.id}`" :key="item.id" type="button" role="tab"
            :aria-selected="tab === item.id" :aria-controls="`my-panel-${item.id}`" :tabindex="tab === item.id ? 0 : -1"
            @click="selectTab(item.id)" @keydown="moveTab($event, index)">{{ item.label }}</button>
        </div>
      <div v-show="tab === 'profile'" id="my-panel-profile" class="profile-sections" role="tabpanel" aria-labelledby="my-tab-profile" tabindex="0">
        <section class="profile-card account-card" aria-labelledby="account-title">
          <div class="card-heading"><h2 id="account-title">계정 정보</h2><span class="section-tag">내 계정</span></div>
          <dl>
            <div><dt>아이디</dt><dd>{{ auth.user.login_id }}</dd></div>
            <div><dt>닉네임</dt><dd>{{ auth.user.nickname || '미설정' }}</dd></div>
            <div><dt>이메일</dt><dd>{{ auth.user.email }}</dd></div>
          </dl>
          <p v-if="!auth.user.can_change_nickname" class="field-help">닉네임 변경을 완료했습니다. 다시 변경할 수 없습니다.</p>
          <form v-else class="nickname-form" @submit.prevent="confirmNickname">
            <p class="field-help">닉네임은 한 번만 변경할 수 있습니다. 신중하게 선택해 주세요.</p>
            <label for="nickname">닉네임 변경</label>
            <div class="nickname-action">
              <input id="nickname" v-model="nickname" minlength="2" maxlength="20" required />
              <button :disabled="saving">닉네임 저장</button>
            </div>
            <small v-if="errors.nickname" role="alert" class="field-error">{{ errors.nickname.join(' ') }}</small>
          </form>
        </section>
        <AnalysisTargetPicker :key="auth.user.id" />
      </div>
      <section v-for="id in ['scraps', 'reports']" v-show="tab === id" :id="`my-panel-${id}`" :key="id"
        class="profile-card saved-list" role="tabpanel" :aria-labelledby="`my-tab-${id}`" tabindex="0">
        <template v-if="tab === id">
          <h2>{{ id === 'scraps' ? '스크랩한 글' : '저장한 분석보고서' }}</h2>
          <p v-if="listLoading" role="status">목록을 불러오는 중입니다.</p>
          <p v-if="listError" role="alert">{{ listError }} <button type="button" class="secondary-button" @click="refreshList">다시 불러오기</button></p>
          <ul v-if="list?.results.length" class="saved-rows">
            <li v-for="item in list.results" :key="item.id">
              <div v-if="id === 'scraps'">
                <small>{{ item.company_name || '일반' }}</small>
                <a :href="`/insights/${item.id}`">{{ item.title }}</a>
                <time :datetime="item.saved_at">스크랩 {{ savedDate.format(new Date(item.saved_at)) }}</time>
              </div>
              <div v-else>
                <a :href="`/mypage/reports/${item.id}`">{{ item.company_name }} · {{ item.peer_name }}</a>
                <small>{{ item.fiscal_year ? `${item.fiscal_year}년 공시` : '공통 사업연도 없음' }} · {{ item.scope === 'CFS' ? '연결' : item.scope === 'OFS' ? '별도' : '공통 회계 범위 없음' }} · {{ item.as_of }} 기준</small>
                <time :datetime="item.created_at">저장 {{ savedDate.format(new Date(item.created_at)) }}</time>
              </div>
              <button v-if="id === 'scraps'" type="button" class="scrap-toggle"
                :aria-label="`${item.title} 스크랩`" :aria-pressed="item.scrapped !== false"
                :disabled="updatingScrap !== null" @click="toggleScrap(item)">
                <svg viewBox="0 0 24 24" :fill="item.scrapped !== false ? 'currentColor' : 'none'" aria-hidden="true">
                  <path d="m12 3 2.8 5.7 6.3.9-4.5 4.4 1.1 6.3-5.7-3-5.7 3 1.1-6.3-4.5-4.4 6.3-.9L12 3Z" />
                </svg>
              </button>
            </li>
          </ul>
          <p v-else-if="!listLoading && !listError && list">
            {{ id === 'scraps' ? '스크랩한 게시글이 없어요.' : '저장한 기업 비교 보고서가 없어요.' }}
            <a :href="id === 'scraps' ? '/insights' : '/companies/compare'">{{ id === 'scraps' ? '커뮤니티 둘러보기' : '기업 비교하기' }}</a>
          </p>
          <nav v-if="list?.previous || list?.next" class="saved-navigation" aria-label="저장 목록 페이지">
            <button type="button" class="secondary-button" :disabled="!list.previous || listLoading" @click="listPath = list.previous">이전</button>
            <button type="button" class="secondary-button" :disabled="!list.next || listLoading" @click="listPath = list.next">다음</button>
          </nav>
        </template>
      </section>
      </template>
      <section v-else-if="auth.user && editingCompany" class="profile-card company-card">
          <a href="/mypage">← 마이페이지</a>
          <p class="card-description">맞춤 분석에 사용할 정보를 입력해 주세요. 공개 가능한 내용만 작성해 주세요.</p>
          <p v-if="loading" role="status" class="loading-profile">불러오는 중…</p>
          <form v-else class="company-form" @submit.prevent="save('company')">
            <div class="company-basics">
              <label><span class="field-label">기업명 <span class="required-mark">필수</span></span><input id="company-name" v-model="company.company_name" maxlength="100" required /></label>
              <label><span class="field-label">산업 <span class="required-mark">필수</span></span><select id="company-industry" v-model="company.industry" required>
                <option disabled value="">주력 산업을 선택해 주세요</option>
                <option v-for="item in industries" :key="item.value" :value="item.value">{{ item.label }}</option>
              </select></label>
            </div>
            <small class="field-help">주력 분야를 선택해 주세요. 애매하다면 ‘기타’ 또는 ‘잘 모르겠음’을 선택할 수 있어요.</small>
            <div class="field-group">
              <label><span class="field-label">사업 소개 <span class="required-mark">필수</span></span><textarea id="company-description" v-model="company.business_description" minlength="20" maxlength="1000" required placeholder="제품·기술·주요 고객군을 20자 이상으로 소개해 주세요." /></label>
              <div class="description-help"><small class="field-help">예: 자동차 부품업체에 정밀 가공 부품을 공급하며 금속 절삭·품질 검사 기술을 보유하고 있습니다.</small><span class="character-count">{{ company.business_description.length }} / 1,000</span></div>
            </div>
            <div class="field-group">
              <label><span class="field-label">관심 사업·기술 <span class="optional-mark">선택</span></span><input id="company-interests" v-model="company.interests" maxlength="200" placeholder="예: 로봇 부품, 배터리 재활용, 스마트팩토리" /></label>
              <small class="field-help">앞으로 알아보고 싶은 사업이나 기술을 쉼표로 구분해 적어 주세요. 없으면 비워두세요. 현재 보유 기술은 사업 소개에 작성해 주세요.</small>
            </div>
            <template v-for="(items, field) in errors" :key="field">
              <small v-if="field !== 'nickname'" role="alert" class="field-error">{{ ({company_name: '기업명', industry: '산업', business_description: '사업 소개', interests: '관심 키워드'})[field] || field }}: {{ items.join(' ') }}</small>
            </template>
            <div class="form-actions">
              <button :disabled="saving || !industries.length">회사 정보 저장</button>
              <button type="button" class="secondary-button" :disabled="saving || loading" @click="loadCompany">다시 불러오기</button>
            </div>
          </form>
          <MemberAnalysisPanel :profile-version="savedCompany" :dirty="!!companyDirty"
            :profile-loading="loading" :profile-saving="saving" />
      </section>
    </div>
    <dialog ref="nicknameDialog" class="nickname-dialog" aria-labelledby="nickname-confirm-title">
      <span class="dialog-icon" aria-hidden="true">Aa</span>
      <h2 id="nickname-confirm-title">닉네임을 변경하시겠습니까?</h2>
      <p>‘{{ nickname }}’으로 변경하면 다시 바꿀 수 없습니다.</p>
      <div class="dialog-actions"><button class="secondary-button" @click="nicknameDialog.close()">취소</button><button @click="applyNickname">변경하기</button></div>
    </dialog>
    <dialog ref="completedDialog" class="nickname-dialog completed-dialog" aria-labelledby="nickname-completed-title">
      <span class="dialog-icon success-icon" aria-hidden="true">✓</span>
      <h2 id="nickname-completed-title">닉네임이 변경되었습니다.</h2>
      <p>이제 새로운 닉네임으로 활동할 수 있어요.</p>
      <div class="dialog-actions"><button autofocus @click="completedDialog.close()">확인</button></div>
    </dialog>
  </div>
</template>

<style scoped>
dialog { box-sizing: border-box; width: min(440px, calc(100% - 32px)); max-width: none; border: 1px solid #e1e8f1; border-radius: 16px; padding: 28px; color: #142846; }
dialog::backdrop { background: rgb(11 31 70 / 45%); }
dialog p { color: #60718a; line-height: 1.8; overflow-wrap: anywhere; }
.nickname-dialog { padding: 32px; box-shadow: 0 24px 80px rgb(14 35 65 / 20%); }
.nickname-dialog h2 { margin: 18px 0 10px; font-size: 21px; line-height: 1.5; letter-spacing: -.03em; word-break: keep-all; }
.nickname-dialog p { margin: 0; font-size: 14px; }
.dialog-icon { display: inline-flex; align-items: center; justify-content: center; width: 48px; height: 48px; border-radius: 16px; background: #eef4fc; color: #244e80; font-size: 20px; font-weight: 700; }
.success-icon { background: #e9f6f0; color: #237457; font-size: 26px; }
.completed-dialog { text-align: center; }
.completed-dialog .dialog-actions button { width: 100%; }
@media (max-width: 480px) { .nickname-dialog { padding: 26px 22px; }.nickname-dialog h2 { font-size: 19px; }.nickname-dialog .dialog-actions { gap: 8px; }.nickname-dialog .dialog-actions button { flex: 1; } }
.dialog-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 24px; }
form { display: grid; gap: 14px; margin-top: 24px; }
label { display: grid; gap: 10px; min-width: 0; font-size: 14px; font-weight: 600; color: #293e5a; }
input, select, textarea { box-sizing: border-box; width: 100%; min-width: 0; min-height: 48px; padding: 12px 14px; border: 1px solid #cedaea; border-radius: 8px; background: #fbfcfe; color: #142846; font: inherit; font-weight: 400; transition: border-color 150ms ease, background-color 150ms ease; }
input::placeholder, textarea::placeholder { color: #8796ab; }
input:hover, select:hover, textarea:hover { border-color: #9fb6d3; }
input:focus-visible, select:focus-visible, textarea:focus-visible { outline: 2px solid #b6d0f1; outline-offset: 2px; border-color: #658dbf; background: white; }
textarea { min-height: 184px; resize: vertical; line-height: 1.8; }
button { box-sizing: border-box; min-height: 44px; padding: 11px 18px; border: 1px solid #163c6b; border-radius: 8px; background: #163c6b; color: white; font: inherit; font-size: 14px; font-weight: 600; line-height: 1.5; cursor: pointer; transition: background-color 150ms ease; }
button:hover:enabled { background: #244f84; }
button:disabled { opacity: .5; cursor: not-allowed; }
button:focus-visible { outline: 2px solid #759dcc; outline-offset: 3px; }
.secondary-button { border-color: #d3dfed; background: white; color: #456284; }
.secondary-button:hover:enabled { background: #f1f6fc; }
.profile-message { margin: 0 0 22px; padding: 14px 18px; border: 1px solid #d4e2f4; border-radius: 9px; background: #edf4ff; color: #315d91; font-size: 14px; line-height: 1.7; overflow-wrap: anywhere; }
.profile-card { box-sizing: border-box; min-width: 0; padding: clamp(20px, 2.5vw, 30px); border: 1px solid #dfe7f1; border-radius: 14px; background: white; }
.card-heading { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; }
.section-tag { padding: 5px 9px; border-radius: 6px; background: #eef4fc; color: #587aa3; font-size: 11px; font-weight: 600; }
.card-description { margin: 14px 0 0; color: #60718a; font-size: 14px; line-height: 1.8; word-break: keep-all; }
.loading-profile { padding: 28px 0; color: #60718a; font-size: 14px; }
.company-form { gap: 0; }
.company-basics { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.field-label { display: flex; align-items: center; gap: 8px; }
.required-mark, .optional-mark { font-size: 11px; font-weight: 500; }
.required-mark { color: #497cb9; }
.optional-mark { color: #7c8da3; }
.field-help { display: block; margin: 8px 0 0; color: #728199; font-size: 12px; font-weight: 400; line-height: 1.8; word-break: keep-all; overflow-wrap: anywhere; }
.field-group { margin-top: 26px; }
.description-help { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; }
.character-count { flex-shrink: 0; margin-top: 9px; color: #7c8da3; font-size: 11px; font-variant-numeric: tabular-nums; }
.field-error { margin-top: 10px; padding: 10px 12px; border-radius: 6px; background: #fff4f1; color: #a64c43; font-size: 12px; line-height: 1.7; }
.form-actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 30px; padding-top: 22px; border-top: 1px solid #edf1f6; }
.form-actions button:first-child { min-width: 148px; }
.nickname-form { padding-top: 22px; border-top: 1px solid #edf1f6; }
.nickname-form > .field-help { margin: 0 0 6px; }
.nickname-action { display: flex; gap: 8px; min-width: 0; flex-wrap: wrap; }
.nickname-action input { flex: 1 1 160px; }
.nickname-action button { flex: 1 1 auto; }
.mypage {
  min-height: calc(100vh - var(--header-height));
  color: #101c35;
  background: #f4f7fb;
}

.content {
  width: min(1152px, calc(100% - 2 * clamp(16px, 5vw, 72px)));
  margin-inline: auto;
}

.page-intro {
  padding-block: clamp(32px, 4.5vw, 52px);
  background: var(--header-navy);
  color: #fff;
}

h1,
h2 {
  margin: 0;
}

h1 {
  font-size: clamp(28px, 4vw, 42px);
}
.intro-eyebrow { display: block; margin-bottom: 12px; color: #96b3da; font-size: 11px; font-weight: 600; letter-spacing: .15em; }

h2 {
  font-size: 20px;
}

.page-intro p {
  margin: 14px 0 0;
  color: #d5e2f8;
}

.profile-content {
  padding-block: 32px 64px;
}

.sign-in {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: clamp(18px, 3vw, 28px);
  border-radius: 8px;
  background: #f4f7fb;
}

.sign-in p {
  margin: 8px 0 0;
  color: #52647b;
  line-height: 1.5;
}

.sign-in a {
  display: inline-grid;
  place-items: center;
  min-height: 44px;
  padding-inline: 20px;
  border-radius: 7px;
  background: var(--header-navy);
  color: #fff;
  font-weight: 600;
  text-decoration: none;
}

.sign-in a:focus-visible {
  outline: 2px solid #2563eb;
  outline-offset: 3px;
}

.profile-sections {
  display: grid;
  grid-template-columns: minmax(260px, .85fr) minmax(0, 1.65fr);
  align-items: start;
  gap: 24px;
}
.profile-tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 20px; }
.profile-tabs button { border-color: #d3dfed; background: white; color: #163c6b; padding-inline: 8px; }
.profile-tabs button:hover { background: #edf4ff; }
.profile-tabs button[aria-selected="true"] { background: #163c6b; border-color: #163c6b; color: white; }
.saved-rows { list-style: none; margin: 12px 0 0; padding: 0; }
.saved-rows li { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px 20px; padding-block: 14px; border-bottom: 1px solid #edf1f6; }
.saved-rows li > div { display: grid; gap: 5px; min-width: 0; overflow-wrap: anywhere; }
.saved-rows a { font-weight: 700; color: #153b70; }
.saved-rows :is(small, time) { color: #52647b; font-size: .85rem; }
.saved-rows .scrap-toggle { display: grid; place-items: center; flex: 0 0 44px; min-width: 44px; padding: 0; border: 0; background: transparent; color: #52647b; }
.saved-rows .scrap-toggle:hover:enabled, .saved-rows .scrap-toggle[aria-pressed='true'] { color: #1d4ed8; }
.scrap-toggle svg { width: 22px; height: 22px; stroke: currentColor; stroke-width: 1.7; stroke-linejoin: round; }
.saved-navigation { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; }

dl {
  margin: 24px 0 0;
}

dl div {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr);
  gap: 12px;
  padding-block: 14px;
  border-bottom: 1px solid #edf1f6;
  font-size: 13px;
  line-height: 1.7;
}

dd {
  margin: 0;
  color: #52647b;
  overflow-wrap: anywhere;
}
dt { color: #7b8aa0; }

@media (max-width: 860px) {
  .profile-sections {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 560px) {
  .company-basics { grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .description-help { flex-wrap: wrap; gap: 0; }
  .character-count { width: 100%; margin-top: 6px; text-align: right; }
  .form-actions { flex-direction: column; }
  .form-actions button { width: 100%; }
  .profile-sections { gap: 18px; }
  .profile-content { padding-top: 22px; }
}
@media (prefers-reduced-motion: reduce) {
  input, select, textarea, button { transition: none; }
}
</style>
