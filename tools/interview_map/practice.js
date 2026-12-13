const practiceRoot = $('practice');
const practiceToggle = $('practice-toggle');
const reviewKey = 'jobs-interview-reviews-v1';
const day = 86400000;
const practiceSize = 10;
const grades = {
  hard: { label: '不会', cls: 'btn grade-hard', next: '10 分钟后复习' },
  partial: { label: '不熟', cls: 'btn grade-partial', next: '明天复习' },
  recall: { label: '会了', cls: 'btn grade-recall', next: '至少 3 天后复习' }
};
const practice = { active: false, queue: [], position: 0, revealed: false, interval: null, saved: true, skipped: 0, summary: {} };
let reviews = {};
try {
  reviews = JSON.parse(localStorage.getItem(reviewKey) || '{}') || {};
} catch {
  practice.saved = false;
}

function questionKey(a, q, index) {
  return a.id + '#' + (q.recordId || index + 1);
}

function practicePool() {
  return data.articles.filter(a => a.role === state.role).flatMap(a =>
    a.questions.flatMap((q, i) => {
      if (!isMain(q) || q.auditState === 'followup' || q.text.length < 9) return [];
      if (['条件式作答', '原帖条件有限', '结合前后题'].includes(q.answer.mode)) return [];
      const featured = a.audit?.shortlist?.includes(q.recordId);
      const rank = Number(featured) * 2 + Number(q.answer.mode === '逐题详解') * 3;
      return [{ a, q, key: questionKey(a, q, i), rank, id: q.recordId || i + 1 }];
    })
  );
}

function practiceRank(item, now) {
  const review = reviews[item.key];
  if (!review) return 2;
  return review.due <= now ? 3 : 1;
}

function stopPracticeTimer() {
  if (practice.interval !== null) clearInterval(practice.interval);
  practice.interval = null;
}

function newPracticeSession(mode) {
  stopPracticeTimer();
  const now = Date.now();
  const eligible = practicePool().filter(item => {
    if (mode === 'mistakes') return ['hard', 'partial'].includes(reviews[item.key]?.grade);
    if (mode === 'new') return item.a.discovery === '本轮补充';
    if (mode === 'post') return item.a.id === state.article;
    return true;
  });
  eligible.sort((x, y) => practiceRank(y, now) - practiceRank(x, now) || y.rank - x.rank || y.a.date.localeCompare(x.a.date));
  const queue = [];
  const counts = new Map();
  for (const item of eligible) {
    if (queue.length === practiceSize) break;
    const count = counts.get(item.a.id) || 0;
    if (count >= 2) continue;
    counts.set(item.a.id, count + 1);
    queue.push(item);
  }
  for (const item of eligible) {
    if (queue.length === practiceSize) break;
    if (!queue.includes(item)) queue.push(item);
  }
  Object.assign(practice, { queue, position: 0, revealed: false, summary: {}, skipped: 0, mode });
  renderPractice();
  $('practice-card')?.focus();
}

function setPractice(active) {
  practice.active = active;
  practiceRoot.hidden = !active;
  $('reader').hidden = active;
  document.body.classList.toggle('practice-mode', active);
  practiceToggle.textContent = active ? '← 返回面经' : '快速练习';
  practiceToggle.className = active ? 'btn btn-soft btn-sm' : 'btn btn-primary btn-sm';
  practiceToggle.setAttribute('aria-pressed', String(active));
  updateBreadcrumb();
  if (active) renderPractice();
  else stopPracticeTimer();
}

function resetPracticeForRole() {
  stopPracticeTimer();
  Object.assign(practice, { queue: [], position: 0, revealed: false, summary: {}, skipped: 0, mode: '' });
  if (practice.active) renderPractice();
}

function startPracticeTimer(button, out) {
  if (practice.interval !== null) return;
  const until = Date.now() + 60000;
  button.disabled = true;
  out.textContent = '剩余 60 秒';
  practice.interval = setInterval(() => {
    const remaining = Math.max(0, Math.ceil((until - Date.now()) / 1000));
    out.textContent = remaining ? `剩余 ${remaining} 秒` : '时间到，可展开对照答案';
    if (!remaining) stopPracticeTimer();
  }, 250);
}

function practiceNext(grade) {
  stopPracticeTimer();
  const item = practice.queue[practice.position];
  if (grade) {
    const prior = reviews[item.key];
    const streak = grade === 'recall' ? (prior?.streak || 0) + 1 : 0;
    const delay = grade === 'hard' ? 10 * 60000 : grade === 'partial' ? day : day * Math.min(21, 3 * 2 ** (streak - 1));
    reviews[item.key] = { grade, streak, due: Date.now() + delay };
    practice.summary[grade] = (practice.summary[grade] || 0) + 1;
    try {
      localStorage.setItem(reviewKey, JSON.stringify(reviews));
    } catch {
      practice.saved = false;
    }
  } else {
    practice.skipped++;
  }
  practice.position++;
  practice.revealed = false;
  renderPractice();
  $('practice-card')?.focus();
}

function practiceCard(item) {
  const { a, q } = item;
  const card = created('section', 'practice-card');
  card.id = 'practice-card';
  card.tabIndex = -1;
  const progress = created('div', 'practice-progress');
  progress.append(
    created('span', 'pill pill-a', `${a.company} · ${q.round}`),
    created('span', 'pill num', `第 ${practice.position + 1} / ${practice.queue.length} 题`)
  );
  card.append(progress, prose('h2', 'practice-question', q.text));
  if (practice.revealed) {
    card.append(answerPanel(q));
    const gradeWrap = created('div', 'grade-bar');
    gradeWrap.append(created('p', 'practice-instruction', '对照回答后标记掌握程度，系统将按艾宾浩斯间隔安排复习：'));
    const assessment = created('div', 'practice-actions');
    for (const [key, grade] of Object.entries(grades)) {
      const button = btn(`${grade.label}（${grade.next}）`, grade.cls, () => practiceNext(key));
      assessment.append(button);
    }
    const back = btn('回到这篇原面经', 'btn', () => {
      setPractice(false);
      state.profile = '';
      resetFilters();
      options();
      update(false);
      selectArticle(a.id);
      jumpToQuestion(item.id);
    });
    assessment.append(back);
    gradeWrap.append(assessment);
    card.append(gradeWrap);
  } else {
    const actions = created('div', 'practice-actions');
    const time = created('span', 'practice-time');
    const timer = btn('口答计时 60 秒', 'btn', () => startPracticeTimer(timer, time));
    const reveal = btn('查看参考回答', 'btn btn-primary', () => {
      stopPracticeTimer();
      practice.revealed = true;
      renderPractice();
      $('practice-card')?.focus();
    });
    actions.append(reveal, timer, time, btn('跳过此题', 'btn', () => practiceNext('')));
    card.append(created('p', 'practice-instruction', '先尝试口述：讲清核心原理或方案、一个工程取舍，以及如何验证。'), actions);
  }
  return card;
}

function renderPractice() {
  const learning = practicePool();
  const wrong = learning.filter(item => ['hard', 'partial'].includes(reviews[item.key]?.grade)).length;
  const due = learning.filter(item => reviews[item.key]?.due <= Date.now()).length;
  const recent = learning.filter(item => item.a.discovery === '本轮补充').length;
  const thisPost = learning.filter(item => item.a.id === state.article).length;

  const heading = created('div', 'practice-header');
  heading.append(
    created('span', 'pill pill-a', `${state.role} · 间隔复习`),
    created('h1', '', '快速口答练习'),
    created('p', 'practice-instruction', '先口答再展开解析，按「不会／不熟／会了」记录熟练度，下次优先抽取到期题目。')
  );
  const controls = created('div', 'practice-actions');
  controls.append(btn('开始 10 题训练', 'btn btn-primary', () => newPracticeSession('regular')));
  const postBtn = btn(`练当前面经 · ${thisPost}`, 'btn', () => newPracticeSession('post'));
  const wrongBtn = btn(`练错题 · ${wrong}`, 'btn', () => newPracticeSession('mistakes'));
  const recentBtn = btn(`练新增题 · ${recent}`, 'btn', () => newPracticeSession('new'));
  wrongBtn.disabled = wrong === 0;
  recentBtn.disabled = recent === 0;
  postBtn.disabled = thisPost === 0;
  controls.append(postBtn, wrongBtn, recentBtn);
  heading.append(
    controls,
    created('p', 'practice-instruction',
      `本岗位题库 ${learning.length} 题 · 待复习 ${due} 题` +
      (practice.saved ? ' · 进度保存在当前浏览器' : ' · 当前浏览器仅保留本次打开后的进度'))
  );
  practiceRoot.replaceChildren(heading);

  const current = practice.queue[practice.position];
  if (current) {
    practiceRoot.append(practiceCard(current));
  } else if (practice.queue.length) {
    const summary = Object.entries(grades).map(([k, v]) => `${v.label} ${practice.summary[k] || 0} 道`).join(' · ');
    const panel = created('div', 'practice-card');
    panel.id = 'practice-card';
    panel.tabIndex = -1;
    panel.append(
      created('span', 'pill pill-ok', '本轮完成'),
      created('h2', '', '练习小结'),
      created('p', '', `${summary} · 跳过 ${practice.skipped} 道`)
    );
    const again = created('div', 'practice-actions');
    again.append(btn('再来 10 题', 'btn btn-primary', () => newPracticeSession('regular')));
    panel.append(again);
    practiceRoot.append(panel);
  } else if (practice.mode) {
    const empty = created('div', 'empty-box');
    empty.append(created('strong', '', '暂无符合条件的练习题'), created('span', '', '可以点击「开始 10 题训练」从本岗位完整题库抽取。'));
    practiceRoot.append(empty);
  }
}

practiceToggle.onclick = () => setPractice(!practice.active);
