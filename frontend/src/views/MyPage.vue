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

      <p v-if="message" role="status">{{ message }}</p>
      <div v-if="auth.user" class="profile-sections">
        <section aria-labelledby="account-title">
          <h2 id="account-title">계정 정보</h2>
          <dl>
            <div><dt>아이디</dt><dd>{{ auth.user.login_id }}</dd></div>
            <div><dt>닉네임</dt><dd>{{ auth.user.nickname || '미설정' }}</dd></div>
            <div><dt>이메일</dt><dd>{{ auth.user.email }}</dd></div>
          </dl>
          <p v-if="!auth.user.can_change_nickname">닉네임 변경을 완료했습니다. 다시 변경할 수 없습니다.</p>
          <form v-else @submit.prevent="confirmNickname">
            <p>닉네임은 한 번만 변경할 수 있습니다. 신중하게 선택해 주세요.</p>
            <label for="nickname">닉네임 변경</label>
            <input id="nickname" v-model="nickname" minlength="2" maxlength="20" required />
            <small v-if="errors.nickname" role="alert">{{ errors.nickname.join(' ') }}</small>
            <button :disabled="saving">닉네임 저장</button>
          </form>
        </section>
        <section aria-labelledby="company-profile-title">
          <h2 id="company-profile-title">소속 기업 정보</h2>
          <p>맞춤 분석에 사용할 정보를 입력해 주세요. 공개 가능한 내용만 작성해 주세요.</p>
          <p v-if="loading" role="status">불러오는 중…</p>
          <form v-else @submit.prevent="save('company')">
            <label>기업명<input v-model="company.company_name" maxlength="100" required /></label>
            <label>산업<select v-model="company.industry" required>
              <option disabled value="">주력 산업을 선택해 주세요</option>
              <option v-for="item in industries" :key="item.value" :value="item.value">{{ item.label }}</option>
            </select></label>
            <small>주력 분야를 선택해 주세요. 애매하다면 ‘기타’ 또는 ‘잘 모르겠음’을 선택할 수 있어요.</small>
            <label>사업 소개<textarea v-model="company.business_description" minlength="20" maxlength="1000" required placeholder="제품·기술·주요 고객군을 20자 이상으로 소개해 주세요." /></label>
            <small>예: 자동차 부품업체에 정밀 가공 부품을 공급하며 금속 절삭·품질 검사 기술을 보유하고 있습니다.</small>
            <label>관심 사업·기술 (선택)<input v-model="company.interests" maxlength="200" placeholder="예: 로봇 부품, 배터리 재활용, 스마트팩토리" /></label>
            <small>앞으로 알아보고 싶은 사업이나 기술을 쉼표로 구분해 적어 주세요. 없으면 비워두세요. 현재 보유 기술은 사업 소개에 작성해 주세요.</small>
            <template v-for="(items, field) in errors" :key="field">
              <small v-if="field !== 'nickname'" role="alert">{{ ({company_name: '기업명', industry: '산업', business_description: '사업 소개', interests: '관심 키워드'})[field] || field }}: {{ items.join(' ') }}</small>
            </template>
            <button :disabled="saving || !industries.length">회사 정보 저장</button>
            <button type="button" :disabled="saving || loading" @click="loadCompany">다시 불러오기</button>
          </form>
        </section>
      </div>
      <MemberAnalysisPanel v-if="auth.user" :profile-version="savedCompany" :dirty="!!companyDirty"
        :profile-loading="loading" :profile-saving="saving" />
    </div>
    <dialog ref="nicknameDialog" aria-labelledby="nickname-confirm-title">
      <h2 id="nickname-confirm-title">닉네임을 변경하시겠습니까?</h2>
      <p>‘{{ nickname }}’으로 변경하면 다시 바꿀 수 없습니다.</p>
      <button @click="nicknameDialog.close()">취소</button>
      <button @click="applyNickname">변경하기</button>
    </dialog>
    <dialog ref="completedDialog" aria-labelledby="nickname-completed-title">
      <h2 id="nickname-completed-title">닉네임이 변경되었습니다.</h2>
      <button @click="completedDialog.close()">확인</button>
    </dialog>
  </div>
</template>

<style scoped>
dialog { max-width: min(440px, 80vw); border: 0; border-radius: 12px; padding: 28px; }
dialog::backdrop { background: rgb(11 31 70 / 45%); }
dialog button { margin: 8px 8px 0 0; }
form { display: grid; gap: 12px; margin-top: 24px; }
label { display: grid; gap: 8px; }
input, select, textarea { box-sizing: border-box; width: 100%; padding: 12px; border: 1px solid #b8c9df; border-radius: 6px; font: inherit; }
textarea { min-height: 140px; resize: vertical; }
button { padding: 12px; border: 0; border-radius: 6px; background: #0b1f46; color: white; cursor: pointer; }
button:disabled { opacity: .6; cursor: wait; }
.mypage {
  min-height: calc(100vh - var(--header-height));
  color: #101c35;
  background: #fff;
}

.content {
  width: min(1152px, calc(100% - 2 * clamp(16px, 5vw, 72px)));
  margin-inline: auto;
}

.page-intro {
  padding-block: clamp(36px, 5.5vw, 72px);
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

h2 {
  font-size: 20px;
}

.page-intro p {
  margin: 14px 0 0;
  color: #d5e2f8;
}

.profile-content {
  padding-block: 28px 64px;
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
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: clamp(24px, 5vw, 64px);
  margin-top: 34px;
}

dl {
  margin: 15px 0 0;
  border-top: 1px solid #e2e8f0;
}

dl div {
  display: grid;
  grid-template-columns: minmax(100px, 1fr) 2fr;
  gap: 12px;
  padding-block: 15px;
  border-bottom: 1px solid #e2e8f0;
}

dd {
  margin: 0;
  color: #52647b;
}

@media (max-width: 680px) {
  .profile-sections {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
