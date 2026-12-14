<script setup>
import { computed, onMounted, ref } from 'vue'
import { apiRequest } from '../api'
import { auth, authenticatedRequest } from '../auth'

const props = defineProps({
  postId: Number,
  writing: Boolean,
  editing: Boolean,
  authReady: Promise,
})

const base = '/api/radar/'
const post = ref(null)
const posts = ref([])
const comments = ref([])
const companies = ref([])
const companyQuery = ref('')
const params = new URLSearchParams(window.location.search)
const query = ref(params.get('q')?.slice(0, 100) ?? '')
const searchBy = ref(params.get('search_by') === 'body' ? 'body' : 'title')
const onlyMine = ref(params.get('mine') === 'true')
const parsedPage = Number(params.get('page'))
const page = ref(Number.isSafeInteger(parsedPage) && parsedPage > 0 ? parsedPage : 1)
const commentPage = ref(1)
const listInfo = ref({ count: 0, next: null, previous: null })
const commentInfo = ref({ count: 0, next: null, previous: null })
const loading = ref(true)
const locationSearch = ref(window.location.search)
const missing = ref(false)
const error = ref('')
const companyError = ref('')
const busy = ref(false)
const editComment = ref(null)
const commentBody = ref('')
const commentDraft = ref('')
const draft = ref({ title: '', body: '', companyId: '', companyName: '' })
const editor = props.writing || props.editing
const canEdit = computed(() => post.value && owns(post.value))
const listHref = `/insights${window.location.search}`
const loginHref = `/login?next=${encodeURIComponent(window.location.pathname)}`
const commentDate = new Intl.DateTimeFormat('ko-KR', {
  month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
})
const dateFormat = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'medium' })

const postPath = (id) => `${base}posts/${id}/`
const commentPath = (id) => `${base}comments/${id}/`
const commentsPath = () => `${postPath(props.postId)}comments/`
const currentUser = computed(() => auth.user)
const owns = (item) => item.is_mine

function communityRequest(path, options = {}) {
  if (!auth.user && (options.method ?? 'GET') === 'GET') return apiRequest(path, options)
  return authenticatedRequest(path, options)
}
const day = (date) => dateFormat.format(new Date(date))
document.title = '커뮤니티 | Industry Radar'

async function loadCompanies() {
  companyError.value = ''
  try {
    const q = new URLSearchParams({ q: companyQuery.value.trim() })
    companies.value = (await communityRequest(`${base}post-companies/?${q}`)).results
  } catch (err) {
    companyError.value = err.message
  }
}

async function loadPosts(updateUrl = true, requestedPage = page.value) {
  const search = new URLSearchParams()
  if (query.value.trim()) search.set('q', query.value.trim())
  search.set('search_by', searchBy.value)
  if (onlyMine.value && currentUser.value) search.set('mine', 'true')
  if (requestedPage > 1) search.set('page', String(requestedPage))
  const suffix = search.size ? `?${search}` : ''
  const result = await communityRequest(`${base}posts/${suffix}`)
  if (updateUrl) {
    window.history.replaceState(null, '', `/insights${suffix}`)
    locationSearch.value = suffix
  }
  page.value = requestedPage
  posts.value = result.results
  listInfo.value = result
}

async function loadComments(requestedPage = commentPage.value) {
  const result = await communityRequest(`${commentsPath()}?page=${requestedPage}`)
  commentPage.value = requestedPage
  comments.value = result.results
  commentInfo.value = result
}

async function run(action) {
  if (busy.value || loading.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (err) {
    error.value = err.message
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  try {
    await props.authReady
    if (props.postId !== undefined) {
      post.value = await communityRequest(postPath(props.postId))
      document.title = `${props.editing ? '글 수정' : post.value.title} | Industry Radar`
      if (props.editing && canEdit.value) {
        const { title, body, company_id, company_name } = post.value
        draft.value = { title, body, companyId: company_id ?? '', companyName: company_name }
        await loadCompanies()
      } else if (!editor) {
        await loadComments()
      }
    } else if (props.writing) {
      if (currentUser.value) await loadCompanies()
    } else {
      await loadPosts(false)
    }
  } catch (err) {
    missing.value = err.status === 404 && props.postId !== undefined && !post.value
    if (!missing.value) error.value = err.message
  } finally {
    loading.value = false
  }
})

function searchPosts() {
  run(() => loadPosts(true, 1))
}

function savePost() {
  run(async () => {
    if (!draft.value.title.trim() || !draft.value.body.trim()) {
      throw new Error('제목과 본문을 입력해 주세요.')
    }
    const body = {
      title: draft.value.title.trim(),
      body: draft.value.body.trim(),
      company_id: draft.value.companyId || null,
    }
    const result = await communityRequest(props.editing ? postPath(props.postId) : `${base}posts/`, {
      method: props.editing ? 'PATCH' : 'POST', body,
    })
    window.location.assign(`/insights/${result.id}`)
  })
}

function removePost() {
  if (!window.confirm('게시글을 삭제할까요?')) return
  run(async () => {
    await communityRequest(postPath(props.postId), { method: 'DELETE' })
    window.location.assign(listHref)
  })
}

function submitCommentOnEnter(event) {
  if (event.shiftKey || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  if (!event.repeat && !busy.value && commentBody.value.trim()) saveComment()
}

function saveComment(comment = null) {
  run(async () => {
    const body = (comment ? commentDraft.value : commentBody.value).trim()
    if (!body) throw new Error('댓글 내용을 입력해 주세요.')
    await communityRequest(comment ? commentPath(comment.id) : commentsPath(), {
      method: comment ? 'PATCH' : 'POST', body: { body },
    })
    if (comment) {
      editComment.value = null
    } else {
      commentBody.value = ''
      commentPage.value = Math.ceil((commentInfo.value.count + 1) / 20)
    }
    await loadComments()
  })
}

function removeComment(comment) {
  if (!window.confirm('댓글을 삭제할까요?')) return
  run(async () => {
    await communityRequest(commentPath(comment.id), { method: 'DELETE' })
    if (comments.value.length === 1 && commentPage.value > 1) commentPage.value -= 1
    if (editComment.value === comment.id) editComment.value = null
    await loadComments()
  })
}

function toggleLike(item, path) {
  run(async () => {
    const result = await communityRequest(`${path}like/`, { method: item.liked ? 'DELETE' : 'PUT' })
    Object.assign(item, result)
  })
}
</script>

<template>
  <div class="community">
    <header v-if="postId === undefined && !editor" class="intro">
      <div class="content">
        <h1>커뮤니티</h1>
        <p>기업 공시를 읽고, 산업과 신사업에 대한 의견을 나눠보세요.</p>
      </div>
    </header>

    <div class="content body" :aria-busy="loading">
      <p v-if="loading" class="muted" role="status">불러오는 중이에요.</p>
      <p v-if="error" class="notice" role="alert">{{ error }}</p>
      <p v-if="companyError" class="notice" role="status">기업 목록을 불러오지 못했어요. {{ companyError }}</p>
      <template v-if="!loading">
        <template v-if="missing">
          <a class="back" :href="listHref">← 글 목록</a>
          <h1>게시글을 찾을 수 없어요.</h1>
        </template>
        <template v-else-if="editor">
          <a class="back" :href="editing ? `/insights/${postId}` : '/insights'">← {{ editing ? '글 상세' : '커뮤니티' }}</a>
          <h1>{{ editing ? '글 수정' : '글 작성' }}</h1>
          <p v-if="!currentUser" class="muted">이 기능을 사용하려면 <a :href="loginHref">로그인</a>해 주세요.</p>
          <p v-else-if="editing && !canEdit" class="muted">작성자만 게시글을 수정할 수 있어요.</p>
          <form v-else class="editor" @submit.prevent="savePost">
            <label>연결 기업 <span class="muted">(선택)</span>
              <select v-model="draft.companyId">
                <option value="">기업 선택 안 함</option>
                <option v-if="draft.companyId && !companies.some(({ id }) => id === draft.companyId)" :value="draft.companyId">
                  {{ draft.companyName ?? '선택한 기업' }}
                </option>
                <option v-for="company in companies" :key="company.id" :value="company.id">{{ company.name }}</option>
              </select>
            </label>
            <div class="actions">
              <input v-model="companyQuery" maxlength="100" placeholder="연결할 기업명 또는 종목코드" aria-label="연결할 기업 검색어" @keydown.enter.prevent="loadCompanies" />
              <button type="button" @click="loadCompanies">기업 찾기</button>
            </div>
            <label>제목 <input v-model="draft.title" maxlength="200" required /></label>
            <label>본문 <textarea v-model="draft.body" rows="8" maxlength="10000" required></textarea></label>
            <div class="actions">
              <button class="primary" type="submit" :disabled="busy">{{ editing ? '수정 저장' : '게시하기' }}</button>
              <a :href="editing ? `/insights/${postId}` : '/insights'">취소</a>
            </div>
          </form>
        </template>

        <template v-else-if="postId !== undefined">
          <a class="back post-back" :href="listHref">&lt; 돌아가기</a>
          <template v-if="post">
            <article class="post">
              <p v-if="post.company_name" class="company-label">{{ post.company_name }}</p>
              <h1>{{ post.title }}</h1>
              <div class="post-byline">
                <p class="muted metadata">익명 · <time :datetime="post.created_at">{{ day(post.created_at) }}</time></p>
                <div v-if="canEdit" class="post-management">
                  <a class="post-action" :href="`/insights/${post.id}/edit`">수정</a>
                  <span aria-hidden="true">|</span>
                  <button class="post-action post-delete" type="button" :disabled="busy" @click="removePost">삭제</button>
                </div>
              </div>
              <p class="post-text">{{ post.body }}</p>
              <div class="post-actions">
                <button
                  v-if="currentUser"
                  class="post-action"
                  type="button"
                  :aria-pressed="post.liked"
                  :aria-label="`좋아요 ${post.like_count}개`"
                  :disabled="busy"
                  @click="toggleLike(post, postPath(post.id))"
                >
                  <svg viewBox="0 0 24 24" :fill="post.liked ? 'currentColor' : 'none'" aria-hidden="true">
                    <path d="M20.8 8.6c0 4.2-8.8 9.4-8.8 9.4S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.8 1.9Z" />
                  </svg>
                  <span>좋아요 {{ post.like_count }}</span>
                </button>
                <a v-else class="post-action" :href="loginHref" :aria-label="`좋아요 ${post.like_count}개, 로그인`">
                  <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M20.8 8.6c0 4.2-8.8 9.4-8.8 9.4S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.8 1.9Z" />
                  </svg>
                  <span>좋아요 {{ post.like_count }}</span>
                </a>
              </div>
            </article>
            <section class="comments" aria-labelledby="comments-title">
              <h2 id="comments-title">댓글 {{ commentInfo.count }}</h2>
              <form v-if="currentUser" class="comment-compose" @submit.prevent="saveComment()">
                <div class="comment-compose-field">
                  <div class="comment-compose-measure" aria-hidden="true">{{ commentBody + ' ' }}</div>
                  <textarea v-model="commentBody" aria-label="댓글 작성" placeholder="댓글을 입력하세요." rows="2" maxlength="2000" required @keydown.enter="submitCommentOnEnter"></textarea>
                </div>
                <button class="primary" type="submit" :disabled="busy || !commentBody.trim()">등록</button>
                <small class="muted">댓글은 익명으로 등록됩니다.</small>
              </form>
              <p v-else class="muted login-notice">댓글을 작성하려면 <a :href="loginHref">로그인</a>해 주세요.</p>
              <ul v-if="comments.length" class="comment-list">
                <li v-for="comment in comments" :key="comment.id">
                  <div class="comment-header">
                    <div class="comment-byline">
                      <strong>익명</strong>
                      <time class="comment-time" :datetime="comment.created_at">{{ commentDate.format(new Date(comment.created_at)) }}</time>
                    </div>
                    <div v-if="editComment !== comment.id" class="comment-actions">
                      <button v-if="currentUser" class="post-action" type="button" :aria-pressed="comment.liked" :aria-label="`댓글 좋아요 ${comment.like_count}개`" :disabled="busy" @click="toggleLike(comment, commentPath(comment.id))">
                        <svg viewBox="0 0 24 24" :fill="comment.liked ? 'currentColor' : 'none'" aria-hidden="true">
                    <path d="M20.8 8.6c0 4.2-8.8 9.4-8.8 9.4S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.8 1.9Z" />
                  </svg>
                        <span>{{ comment.like_count }}</span>
                      </button>
                      <a v-else class="post-action" :href="loginHref" :aria-label="`댓글 좋아요 ${comment.like_count}개, 로그인`">
                        <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M20.8 8.6c0 4.2-8.8 9.4-8.8 9.4S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.8 1.9Z" />
                  </svg>
                        <span>{{ comment.like_count }}</span>
                      </a>
                      <template v-if="owns(comment)">
                        <button class="post-action" type="button" :disabled="busy" @click="editComment = comment.id; commentDraft = comment.body">수정</button>
                        <button class="post-action post-delete" type="button" aria-label="댓글 삭제" title="삭제" :disabled="busy" @click="removeComment(comment)">
                          <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                      <path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 4v5m4-5v5" />
                    </svg>
                        </button>
                      </template>
                    </div>
                  </div>
                  <form v-if="editComment === comment.id" class="editor" @submit.prevent="saveComment(comment)">
                    <textarea v-model="commentDraft" aria-label="댓글 수정 내용" maxlength="2000" required></textarea>
                    <div class="actions">
                      <button type="submit" :disabled="busy">저장</button>
                      <button type="button" @click="editComment = null">취소</button>
                    </div>
                  </form>
                  <p v-else class="comment-body">{{ comment.body }}</p>
                </li>
              </ul>
              <p v-else class="muted">아직 댓글이 없어요.</p>
              <div v-if="commentInfo.previous || commentInfo.next" class="actions pagination">
                <button type="button" :disabled="busy || !commentInfo.previous" @click="run(() => loadComments(commentPage - 1))">이전 댓글</button>
                <span>{{ commentPage }}페이지</span>
                <button type="button" :disabled="busy || !commentInfo.next" @click="run(() => loadComments(commentPage + 1))">다음 댓글</button>
              </div>
            </section>
          </template>
        </template>

        <template v-else>
          <div class="toolbar">
            <form class="filters" role="search" @submit.prevent="searchPosts">
              <select v-model="searchBy" aria-label="검색 대상">
                <option value="title">제목</option>
                <option value="body">본문</option>
              </select>
              <input v-model="query" type="search" :placeholder="searchBy === 'title' ? '제목 검색' : '본문 검색'" aria-label="게시글 검색어" maxlength="100" />
              <button type="submit" :disabled="busy">검색</button>
            </form>
            <div class="list-actions">
              <label v-if="currentUser" class="mine-filter">
                <input v-model="onlyMine" type="checkbox" :disabled="busy || loading" @change="searchPosts" />
                내 글만 보기
              </label>
              <span v-if="currentUser" class="list-actions-divider" aria-hidden="true">|</span>
              <a class="write-link" :href="currentUser ? '/insights/new' : '/login?next=%2Finsights%2Fnew'">글 작성</a>
            </div>
          </div>
          <p class="muted count" role="status">게시글 {{ listInfo.count }}건</p>
          <ul v-if="posts.length" class="post-list">
            <li v-for="item in posts" :key="item.id">
              <a :href="`/insights/${item.id}${locationSearch}`">
                <span class="company-label">{{ item.company_name ?? '일반' }}</span>
                <h2>{{ item.title }}</h2>
                <p class="excerpt">{{ item.body }}</p>
                <div class="post-list-stats">
                  <span class="post-list-likes" :aria-label="`좋아요 ${item.like_count}개`">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 8.6c0 4.2-8.8 9.4-8.8 9.4S3.2 12.8 3.2 8.6A4.6 4.6 0 0 1 12 6.7a4.6 4.6 0 0 1 8.8 1.9Z" /></svg>
                    {{ item.like_count }}
                  </span>
                  <span class="post-list-comments" :aria-label="`댓글 ${item.comment_count}개`">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-3.6-.8l-4.9 1 1.1-4.4A8.5 8.5 0 1 1 20.5 11.5Z" /></svg>
                    {{ item.comment_count }}
                  </span>
                  <span>조회 {{ item.view_count }}</span>
                  <time :datetime="item.created_at">{{ day(item.created_at) }}</time>
                  <span>익명</span>
                </div>
              </a>
            </li>
          </ul>
          <p v-else-if="!error" class="empty muted">검색 조건에 맞는 게시글이 없어요.</p>
          <div v-if="listInfo.previous || listInfo.next" class="actions pagination">
            <button type="button" :disabled="busy || !listInfo.previous" @click="run(() => loadPosts(true, page - 1))">이전</button>
            <span>{{ page }}페이지</span>
            <button type="button" :disabled="busy || !listInfo.next" @click="run(() => loadPosts(true, page + 1))">다음</button>
          </div>
        </template>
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
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.post-actions { display: flex; align-items: center; gap: 16px; margin-bottom: 16px; }
.post-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-width: 28px;
  min-height: 32px;
  padding: 0;
  border: 0;
  background: transparent;
  color: #52647b;
  font: inherit;
  font-size: 14px;
  text-decoration: none;
  cursor: pointer;
}
.post-action svg { width: 20px; height: 20px; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.post-delete { justify-content: center; }
.post-action:hover { color: #1d4ed8; }
.post-action[aria-pressed='true'], .post-delete:hover { color: #b42346; }
.toolbar {
  display: grid;
  gap: 10px;
}
.filters {
  display: grid;
  grid-template-columns: minmax(0, max-content) minmax(0, 320px) auto;
  justify-content: start;
  align-items: stretch;
  gap: 8px;
}
.filters input, .filters select { min-width: 0; width: 100%; }
.filters select { max-width: 150px; }
.filters button { white-space: nowrap; }
.list-actions { display: flex; align-items: center; justify-content: flex-end; gap: 12px; }
.mine-filter, .write-link {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  color: var(--header-navy);
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
}
.mine-filter { gap: 6px; }
.list-actions-divider { color: #64748b; font-size: 14px; }
.write-link { text-decoration: none; }
.write-link:hover { color: #1d4ed8; }
.mine-filter input { width: 16px; height: 16px; min-height: 0; margin: 0; padding: 0; accent-color: #2563eb; }
input, select, textarea, .primary { box-sizing: border-box; min-height: 44px; padding: 9px 12px; border: 1px solid #cbd5e1; border-radius: 7px; background: #fff; color: inherit; font: inherit; }
.primary { display: inline-grid; place-items: center; border-color: var(--header-navy); background: var(--header-navy); color: #fff; font-weight: 600; text-decoration: none; cursor: pointer; }
.count { margin: 24px 0 10px; font-size: 14px; }
.post-list, .comment-list { margin: 0; padding: 0; list-style: none; border-top: 1px solid #e2e8f0; }
.post-list li, .comment-list li { border-bottom: 1px solid #e2e8f0; }
.post-list a { display: block; padding: 18px 12px; color: inherit; text-decoration: none; }
.post-list .company-label {
  box-sizing: border-box;
  max-width: 100%;
  margin: 0 0 7px;
  padding: 3px 8px;
  border-radius: 5px;
  background: #edf3fc;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
}
.post-list h2 { margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 18px; }
.post-list-stats { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; color: #52647b; font-size: 12px; }
.post-list-stats span { display: inline-flex; align-items: center; gap: 4px; }
.post-list-stats svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linejoin: round; }
.post-list-stats .post-list-likes { color: #b42346; }
.post-list-stats .post-list-comments { color: #146c75; }
.post-list a:hover { background: #f4f7fb; }
.company-label { display: inline-block; margin-bottom: 8px; color: #1d4ed8; font-size: 14px; font-weight: 600; }
.excerpt {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  margin: 5px 0 10px;
  overflow: hidden;
  overflow-wrap: anywhere;
  color: #52647b;
  font-size: 14px;
  line-height: 1.5;
}
.metadata { font-size: 14px; }
.back { display: inline-block; margin-bottom: 22px; }
.post-back { font-weight: 700; text-decoration: none; }
.post, .comments, .editor, .preview { max-width: 780px; }
.post-text { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.75; }
.post > .post-text { margin-block: 16px 20px; }
.post-byline, .post-management, .comment-byline { display: flex; align-items: center; gap: 8px; }
.post-byline {
  justify-content: space-between;
  flex-wrap: wrap;
  padding-bottom: 8px;
  border-bottom: 1px solid #dce5f1;
}
.post-byline .metadata { margin: 0; }
.post-management { color: #52647b; font-size: 12px; }
.post-management .post-action { min-height: 28px; font-size: 13px; }
.post-actions .post-action { padding-inline: 9px; border: 1px solid #cbd5e1; border-radius: 5px; }
.comments { padding-top: 12px; border-top: 1px solid #dce5f1; }
.comments h2 { margin: 0 0 10px; font-size: 17px; }
.comments h2 { margin-bottom: 14px; }
.comment-list li { padding-block: 16px 0; }
.comment-list time { margin-inline-start: 10px; font-size: 13px; }
.login-notice, .preview { margin-top: 20px; padding: 16px; background: #f4f7fb; border-radius: 7px; }
.editor { display: grid; gap: 18px; margin-top: 24px; }
.editor label { display: grid; gap: 6px; }
.editor textarea { resize: vertical; }
.empty { padding-block: 28px; text-align: center; }
.actions button:not(.primary), .filters button { min-height: 40px; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 7px; background: #fff; color: inherit; font: inherit; cursor: pointer; }
.actions button[aria-pressed='true'] { border-color: #2563eb; background: #eaf2ff; color: #1d4ed8; }
button:disabled { opacity: 0.55; cursor: default; }
.comment-list li { padding-block: 9px 12px; }
.comment-header, .comment-actions { display: flex; align-items: center; }
.comment-header { justify-content: space-between; gap: 8px; font-size: 13px; }
.comment-actions { gap: 8px; }
.comment-actions .post-action { min-width: 24px; min-height: 28px; font-size: 12px; }
.comment-actions svg { width: 16px; height: 16px; }
.comment-body { margin: 2px 0 5px; font-size: 14px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; }
.comment-time { color: #52647b; font-size: 12px; }
.comment-compose {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: end;
  gap: 6px 8px;
  margin-bottom: 12px;
  font-size: 13px;
}
.comment-compose-field {
  position: relative;
  min-width: 0;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  line-height: 1.5;
}
.comment-compose-field:focus-within { border-color: #2563eb; }
.comment-compose-measure,
.comment-compose textarea {
  box-sizing: border-box;
  padding: 6px 10px;
  border: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.comment-compose-measure {
  min-height: calc(3em + 12px);
  visibility: hidden;
}
.comment-compose textarea {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  min-height: 0;
  margin: 0;
  background: transparent;
  font: inherit;
  color: #142846;
  overflow: hidden;
  resize: none;
}
.comment-compose .primary { align-self: stretch; min-width: 64px; padding: 5px 12px; white-space: nowrap; }
.comment-compose small { grid-column: 1 / -1; }
.notice { padding: 12px; background: #fff3ef; color: #7d2e1b; }
.pagination { margin-top: 16px; }
@media (max-width: 540px) {
  .intro {
    padding-bottom: 76px;
    background-position: right bottom;
    background-size: auto 100%;
    text-shadow: 0 1px 4px #071a38;
  }
  .filters { grid-template-columns: minmax(0, max-content) minmax(0, 1fr) auto; }
  .filters select { max-width: 105px; }
}
</style>
