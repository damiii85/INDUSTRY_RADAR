<script setup>
import { computed, ref } from 'vue'
import { sampleCompanies } from '../data/sampleCompanies'

const props = defineProps({
  postId: Number,
  writing: Boolean,
})

const posts = [
  { id: 1, company_id: 1, title: '삼성전자 사업보고서에서 연구개발 추이를 볼 때', body: '연도별 연구개발비를 비교할 때 매출액 대비 비율을 함께 보면 투자 규모의 변화를 읽기 좋았습니다.\n\n여러분은 기업 간 연구개발 투자 차이를 비교할 때 어떤 지표를 먼저 보시나요?', author: { username: '공시읽는사람' }, created_at: '2026-12-11', comments: [{ id: 1, author: { username: '기업리서치' }, body: '같은 연결 기준과 같은 기간의 수치를 비교하고, 공시 주석에 비용 처리 기준이 바뀌었는지도 확인합니다.', created_at: '2026-12-11' }] },
  { id: 2, company_id: 2, title: '배터리 기업의 신규 수주와 공급 실적을 구분하는 방법', body: '계약 발표, 생산 시작, 매출 반영을 각각 기록해두면 사업 변화 시점을 비교하기 쉬웠습니다. 다른 분들의 정리 방법도 궁금합니다.', author: { username: '기업리서치' }, created_at: '2026-12-10', comments: [] },
  { id: 3, company_id: 3, title: '자동차 업종의 사업 변화 타임라인을 정리해 봤어요', body: '사업보고서를 연도별로 보면서 발표 시점과 실제 보고서에 반영된 시점을 따로 표시하고 있습니다.', author: { username: '산업노트' }, created_at: '2026-12-09', comments: [] },
  { id: 4, company_id: null, title: '처음 읽는 사업보고서, 어떤 항목부터 보면 좋을까요?', body: '기업의 사업 구조를 이해하려고 합니다. 사업의 내용과 재무제표 중 어떤 항목부터 읽으시는지 궁금합니다.', author: { username: '데이터초보' }, created_at: '2026-12-08', comments: [] },
]

const post = posts.find((item) => item.id === props.postId)
const params = new URLSearchParams(window.location.search)
const query = ref((params.get('q') ?? '').slice(0, 100))
const companyId = ref(params.get('company_id') ?? '')
if (!sampleCompanies.some(({ id }) => String(id) === companyId.value)) companyId.value = ''

const filteredPosts = computed(() => {
  const keyword = query.value.trim().toLowerCase()
  return posts.filter((item) =>
    (!companyId.value || String(item.company_id) === companyId.value)
    && (item.title.toLowerCase().includes(keyword) || item.body.toLowerCase().includes(keyword)),
  )
})

const draft = ref({ title: '', body: '', companyId: '' })
const preview = ref(false)
const previewError = ref('')
const companyName = (id) => sampleCompanies.find((company) => company.id === Number(id))?.name
const listHref = `/insights${window.location.search}`

const filterSuffix = computed(() => {
  const next = new URLSearchParams()
  if (query.value.trim()) next.set('q', query.value.trim())
  if (companyId.value) next.set('company_id', companyId.value)
  const search = next.toString()
  return search ? `?${search}` : ''
})

function updateFilters() {
  window.history.replaceState(null, '', `/insights${filterSuffix.value}`)
}

function showPreview() {
  preview.value = Boolean(draft.value.title.trim() && draft.value.body.trim())
  previewError.value = preview.value ? '' : '제목과 본문을 입력해 주세요.'
}

document.title = `${post?.title ?? (props.writing ? '글 작성' : '커뮤니티')} | Industry Radar`
</script>

<template>
  <div class="community">
    <header v-if="!postId && !writing" class="intro">
      <div class="content">
        <h1>커뮤니티</h1>
        <p>기업 공시를 읽고, 산업과 신사업에 대한 의견을 나눠보세요.</p>
      </div>
    </header>

    <div class="content body">
      <template v-if="writing">
        <a class="back" href="/insights">← 커뮤니티</a>
        <h1>글 작성</h1>
        <p class="muted">작성 화면을 미리 볼 수 있어요. 게시 기능은 계정 서비스 연결 후 이용할 수 있습니다.</p>
        <form class="editor" @submit.prevent="showPreview" @input="preview = false; previewError = ''">
          <label>연결 기업 <span class="muted">(선택)</span>
            <select v-model="draft.companyId">
              <option value="">기업 선택 안 함</option>
              <option v-for="company in sampleCompanies" :key="company.id" :value="company.id">{{ company.name }}</option>
            </select>
          </label>
          <label>제목 <input v-model="draft.title" maxlength="200" required /></label>
          <label>본문 <textarea v-model="draft.body" rows="8" maxlength="10000" required></textarea></label>
          <p v-if="previewError" role="alert">{{ previewError }}</p>
          <div class="actions"><button class="primary" type="submit">미리보기</button><a href="/insights">취소</a></div>
        </form>
        <article v-if="preview" class="preview" aria-label="게시글 미리보기">
          <p v-if="draft.companyId" class="muted">{{ companyName(draft.companyId) }}</p>
          <h2>{{ draft.title.trim() }}</h2>
          <p class="post-text">{{ draft.body.trim() }}</p>
        </article>
      </template>

      <template v-else-if="postId">
        <a class="back" :href="listHref">← 글 목록</a>
        <template v-if="post">
          <article class="post">
            <a v-if="post.company_id" class="company-label" :href="`/companies/${post.company_id}`">{{ companyName(post.company_id) }} 기업 상세 →</a>
            <h1>{{ post.title }}</h1>
            <p class="muted metadata">{{ post.author.username }} · <time :datetime="post.created_at">{{ post.created_at }}</time> · 예시 게시글</p>
            <p class="post-text">{{ post.body }}</p>
          </article>
          <section class="comments" aria-labelledby="comments-title">
            <h2 id="comments-title">댓글 ({{ post.comments.length }})</h2>
            <ul v-if="post.comments.length" class="comment-list">
              <li v-for="comment in post.comments" :key="comment.id">
                <strong>{{ comment.author.username }}</strong>
                <time class="muted" :datetime="comment.created_at">{{ comment.created_at }}</time>
                <p class="post-text">{{ comment.body }}</p>
              </li>
            </ul>
            <p v-else class="muted">아직 댓글이 없어요.</p>
            <p class="muted login-notice">댓글을 작성하려면 <a href="/login">로그인</a>해 주세요.</p>
          </section>
        </template>
        <h1 v-else>게시글을 찾을 수 없어요.</h1>
      </template>

      <template v-else>
        <div class="toolbar">
          <form class="filters" role="search" @submit.prevent="updateFilters">
            <input v-model="query" type="search" placeholder="제목 또는 본문 검색" aria-label="게시글 검색" maxlength="100" @input="updateFilters" />
            <select v-model="companyId" aria-label="연결 기업" @change="updateFilters">
              <option value="">전체 기업</option>
              <option v-for="company in sampleCompanies" :key="company.id" :value="String(company.id)">{{ company.name }}</option>
            </select>
          </form>
          <a class="primary" href="/insights/new">글 작성</a>
        </div>
        <p class="muted count" role="status">예시 게시글 {{ filteredPosts.length }}건</p>
        <ul v-if="filteredPosts.length" class="post-list">
          <li v-for="item in filteredPosts" :key="item.id">
            <a :href="`/insights/${item.id}${filterSuffix}`">
              <span class="company-label">{{ companyName(item.company_id) ?? '일반' }}</span>
              <h2>{{ item.title }}</h2>
              <p class="excerpt">{{ item.body }}</p>
              <span class="muted metadata">{{ item.author.username }} · <time :datetime="item.created_at">{{ item.created_at }}</time> · 댓글 {{ item.comments.length }}</span>
            </a>
          </li>
        </ul>
        <p v-else class="empty muted">검색 조건에 맞는 게시글이 없어요.</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.community { min-height: calc(100vh - var(--header-height)); background: #fff; color: #101c35; }
.content { width: min(1152px, calc(100% - 2 * clamp(16px, 5vw, 72px))); margin-inline: auto; }
.intro {
  padding-block: clamp(36px, 5.5vw, 72px);
  background: var(--header-navy) url('../assets/community-neon-banner.png') right center / cover no-repeat;
  color: #fff;
}
.intro p { max-width: 36ch; color: #d5e2f8; margin: 14px 0 0; line-height: 1.6; word-break: keep-all; }
.body { padding-block: 28px 64px; }
h1, h2 { margin: 0; overflow-wrap: anywhere; }
h1 { font-size: clamp(28px, 4vw, 42px); }
h2 { font-size: 20px; }
a { color: #1d4ed8; }
:focus-visible { outline: 2px solid #2563eb; outline-offset: 3px; }
.muted { color: #52647b; }
.toolbar, .filters, .actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.toolbar { justify-content: space-between; }
.filters input { width: min(100%, 320px); }
input, select, textarea, .primary { box-sizing: border-box; min-height: 44px; padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 7px; background: #fff; color: inherit; font: inherit; }
.primary { display: inline-grid; place-items: center; border-color: var(--header-navy); background: var(--header-navy); color: #fff; font-weight: 600; text-decoration: none; cursor: pointer; }
.count { margin: 24px 0 10px; font-size: 14px; }
.post-list, .comment-list { margin: 0; padding: 0; list-style: none; border-top: 1px solid #e2e8f0; }
.post-list li, .comment-list li { border-bottom: 1px solid #e2e8f0; }
.post-list a { display: block; padding: 22px 12px; color: inherit; text-decoration: none; }
.post-list a:hover { background: #f4f7fb; }
.company-label { display: inline-block; margin-bottom: 8px; color: #1d4ed8; font-size: 14px; font-weight: 600; }
.excerpt { margin: 8px 0 12px; overflow: hidden; color: #52647b; text-overflow: ellipsis; white-space: nowrap; }
.metadata { font-size: 14px; }
.back { display: inline-block; margin-bottom: 22px; }
.post, .comments, .editor, .preview { max-width: 780px; }
.post-text { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.75; }
.post > .post-text { margin-block: 28px 40px; }
.comments h2 { margin-bottom: 14px; }
.comment-list li { padding-block: 16px 0; }
.comment-list time { margin-inline-start: 10px; font-size: 13px; }
.login-notice, .preview { margin-top: 20px; padding: 16px; background: #f4f7fb; border-radius: 7px; }
.editor { display: grid; gap: 18px; margin-top: 24px; }
.editor label { display: grid; gap: 6px; }
.editor textarea { resize: vertical; }
.empty { padding-block: 28px; text-align: center; }
@media (max-width: 540px) {
  .intro {
    padding-bottom: 76px;
    background-position: right bottom;
    background-size: auto 100%;
    text-shadow: 0 1px 4px #071a38;
  }
  .filters { width: 100%; }
  .filters input { flex: 1 1 100%; width: 100%; }
}
</style>
