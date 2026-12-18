<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { auth, accountRequest, updateNickname } from '../auth'
import MemberAnalysisPanel from '../components/MemberAnalysisPanel.vue'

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
  if (id) loadCompany()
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
        <h1>마이페이지</h1>
        <p>계정 정보와 소속 기업 정보를 확인할 수 있어요.</p>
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
      <div v-if="auth.user" class="profile-sections">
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
        <section class="profile-card company-card" aria-labelledby="company-profile-title">
          <div class="card-heading"><h2 id="company-profile-title">소속 기업 정보</h2><span class="section-tag">AI 추천에 사용</span></div>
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
        </section>
      </div>
      <MemberAnalysisPanel v-if="auth.user" :profile-version="savedCompany" :dirty="!!companyDirty"
        :profile-loading="loading" :profile-saving="saving" />
    </div>
    <dialog ref="nicknameDialog" aria-labelledby="nickname-confirm-title">
      <h2 id="nickname-confirm-title">닉네임을 변경하시겠습니까?</h2>
      <p>‘{{ nickname }}’으로 변경하면 다시 바꿀 수 없습니다.</p>
      <div class="dialog-actions"><button class="secondary-button" @click="nicknameDialog.close()">취소</button><button @click="applyNickname">변경하기</button></div>
    </dialog>
    <dialog ref="completedDialog" aria-labelledby="nickname-completed-title">
      <h2 id="nickname-completed-title">닉네임이 변경되었습니다.</h2>
      <button @click="completedDialog.close()">확인</button>
    </dialog>
  </div>
</template>

<style scoped>
dialog { box-sizing: border-box; width: min(440px, calc(100% - 32px)); max-width: none; border: 1px solid #e1e8f1; border-radius: 16px; padding: 28px; color: #142846; }
dialog::backdrop { background: rgb(11 31 70 / 45%); }
dialog p { color: #60718a; line-height: 1.8; overflow-wrap: anywhere; }
dialog > button { margin-top: 16px; }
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
