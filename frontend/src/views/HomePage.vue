<script setup>
import { auth } from '../auth'

const features = [
  {
    title: '현재·과거 유사 기업 비교',
    description: '사업 내용 및 공시 연도별 유사 기업 탐색',
  },
  {
    title: '사업 변화 타임라인',
    description: '계획·연구개발·수주·양산의 변화 추적',
  },
  {
    title: '근거 기반 신사업 후보',
    description: '진출 사례와 위험요인을 함께 검토',
  },
]
</script>

<template>
  <section class="hero" aria-labelledby="home-title">
    <div class="content-width">
      <h1 id="home-title">기업 공시 데이터로<br />다음 신사업의 방향을 찾으세요.</h1>
      <p>
        OpenDART 사업보고서에서 유사 기업과 사업 변화의 근거를 비교하고
        실무자가 검토할 수 있는 신사업 후보를 정리합니다.
      </p>
      <a v-if="auth.user" class="primary-link" href="/companies">기업 검색 시작하기</a>
      <a v-else-if="auth.ready && !auth.error" class="primary-link" href="/login">로그인하고 시작하기</a>
    </div>
  </section>

  <section class="features content-width" aria-labelledby="features-title">
    <h2 id="features-title">INDUSTRY RADAR가 제공하는 분석</h2>
    <ul class="feature-list">
      <li v-for="feature in features" :key="feature.title">
        <h3>{{ feature.title }}</h3>
        <p>{{ feature.description }}</p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.content-width {
  width: min(1232px, calc(100% - 2 * clamp(20px, 6vw, 104px)));
  margin-inline: auto;
}

.hero {
  box-sizing: border-box;
  display: grid;
  align-items: center;
  min-height: 515px;
  padding-block: 64px;
  background:
    linear-gradient(180deg, var(--header-navy), transparent 88px),
    var(--header-navy) url('../assets/home_banner.png') center right / cover no-repeat;
  color: #fff;
}

h1 {
  margin: 0;
  font-size: clamp(30px, 4.2vw, 49px);
  line-height: 1.2;
  word-break: keep-all;
  text-shadow: 0 1px 4px #071a38;
}

.hero p {
  max-width: 35em;
  margin: 24px 0 0;
  color: #d5e2f8;
  font-size: clamp(16px, 1.5vw, 20px);
  line-height: 1.6;
  word-break: keep-all;
  text-shadow: 0 1px 4px #071a38;
}

.primary-link {
  box-sizing: border-box;
  display: inline-grid;
  place-items: center;
  min-height: 44px;
  margin-top: 36px;
  padding: 8px 18px;
  border: 1px solid rgb(255 255 255 / 44%);
  border-radius: 7px;
  background: rgb(255 255 255 / 16%);
  color: #fff;
  font-size: 14px;
  font-weight: 700;
  text-decoration: none;
}

.primary-link:hover {
  background: rgb(255 255 255 / 26%);
}

.primary-link:focus-visible {
  outline: 2px solid #fff;
  outline-offset: 3px;
}

.features {
  padding-block: 50px 80px;
}

h2 {
  margin: 0 0 28px;
  font-size: clamp(21px, 2vw, 26px);
}

.feature-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.feature-list li {
  box-sizing: border-box;
  min-height: 132px;
  padding: 20px 22px;
  border: 1px solid #dde5f0;
  border-radius: 9px;
  background: #fff;
}

h3 {
  margin: 0;
  font-size: 19px;
  word-break: keep-all;
}

.feature-list p {
  margin: 14px 0 0;
  color: #52647b;
  font-size: 15px;
  line-height: 1.55;
}

@media (max-width: 760px) {
  .hero {
    min-height: 0;
    padding-block: 48px clamp(142px, 34vw, 240px);
    background-image:
      linear-gradient(var(--header-navy) 0%, transparent 42px),
      url('../assets/home_banner.png');
    background-position: center bottom;
    background-repeat: no-repeat;
    background-size: max(100%, 535px) auto;
  }

  .features {
    padding-block: 36px 48px;
  }

  .feature-list {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }

  .feature-list li {
    min-height: 0;
  }
}
</style>
