// Student pages.
function attemptRows(results) {
  return results.map((r) => h('tr', {},
    h('td', {}, r.quiz_title || ('Quiz ' + r.quiz_id)),
    h('td', {}, fmtScore(r.score)),
    h('td', {}, r.correct_answers + ' / ' + r.total_questions),
    h('td', {}, fmtDate(r.submitted_at)),
    h('td', {}, h('a', { href: 'result.html?attempt=' + r.id }, 'View'))));
}

function attemptTable(results) {
  if (!results.length) return h('p', { class: 'muted' }, 'No attempts yet. Take a quiz to see your results here.');
  return h('div', { class: 'table-wrap' }, h('table', {},
    h('thead', {}, h('tr', {}, ['Quiz', 'Score', 'Correct', 'Submitted', ''].map((t) => h('th', {}, t)))),
    h('tbody', {}, attemptRows(results))));
}

async function initDashboard() {
  const user = await requireUser('student');
  await guarded(async () => {
    const { results } = await api('/my-results');
    const best = results.length ? Math.max(...results.map((r) => r.score)) : null;
    const avg = results.length ? results.reduce((s, r) => s + r.score, 0) / results.length : null;
    $('#welcome').textContent = 'Welcome, ' + user.username;
    $('#stat-attempts').textContent = results.length;
    $('#stat-avg').textContent = fmtScore(avg);
    $('#stat-best').textContent = fmtScore(best);
    $('#recent').replaceChildren(attemptTable(results.slice(0, 5)));
  });
}

async function initQuizzes() {
  await requireUser('student');
  await guarded(async () => {
    const { quizzes } = await api('/quizzes');
    const box = $('#quiz-list');
    if (!quizzes.length) return box.replaceChildren(h('p', { class: 'muted' }, 'No quizzes are available yet.'));
    box.replaceChildren(...quizzes.map((q) => h('div', { class: 'card quiz-card' },
      h('h2', {}, q.title),
      h('p', { class: 'muted' }, q.description || 'No description.'),
      h('p', {}, h('span', { class: 'pill' }, q.question_count + ' questions')),
      h('a', { class: 'btn', href: 'quiz-details.html?id=' + q.id }, 'View details'))));
  });
}

async function initQuizDetails() {
  await requireUser('student');
  await guarded(async () => {
    const id = qs('id');
    const [{ quiz }, { results }] = await Promise.all([api('/quizzes/' + encodeURIComponent(id)), api('/my-results')]);
    $('#quiz-title').textContent = quiz.title;
    $('#quiz-desc').textContent = quiz.description || 'No description.';
    $('#quiz-count').textContent = quiz.question_count + ' questions';
    const start = $('#start-btn');
    if (quiz.question_count === 0) { start.classList.add('hidden'); setMessage($('#message'), 'This quiz has no questions yet.', 'info'); }
    else start.href = 'quiz.html?id=' + quiz.id;
    $('#previous').replaceChildren(attemptTable(results.filter((r) => r.quiz_id === quiz.id)));
  });
}

async function initQuiz() {
  await requireUser('student');
  await guarded(async () => {
    const id = qs('id');
    const { quiz } = await api('/quizzes/' + encodeURIComponent(id));
    if (!quiz.questions.length) throw new Error('This quiz has no questions.');
    $('#quiz-title').textContent = quiz.title;
    const answers = {};
    let idx = 0;
    const stage = $('#question-stage'), nav = $('#qnav'), msg = $('#message');
    const submit = $('#submit-btn'), prev = $('#prev-btn'), next = $('#next-btn');

    function draw() {
      const q = quiz.questions[idx];
      $('#progress').textContent = 'Question ' + (idx + 1) + ' of ' + quiz.questions.length +
        ' - answered ' + Object.keys(answers).length;
      stage.replaceChildren(h('h2', {}, q.question_text),
        ...q.choices.map((c) => h('label', { class: 'choice' + (answers[q.id] === c.id ? ' selected' : '') },
          h('input', { type: 'radio', name: 'q' + q.id, value: c.id, checked: answers[q.id] === c.id,
            onchange: () => { answers[q.id] = c.id; draw(); } }),
          h('span', {}, c.choice_text))));
      nav.replaceChildren(...quiz.questions.map((qq, i) => h('button', {
        type: 'button', 'aria-label': 'Go to question ' + (i + 1),
        class: (i === idx ? 'current ' : '') + (answers[qq.id] ? 'answered' : ''),
        onclick: () => { idx = i; draw(); } }, i + 1)));
      prev.disabled = idx === 0;
      next.disabled = idx === quiz.questions.length - 1;
    }
    prev.addEventListener('click', () => { idx--; draw(); });
    next.addEventListener('click', () => { idx++; draw(); });
    submit.addEventListener('click', async () => {
      const missing = quiz.questions.length - Object.keys(answers).length;
      if (missing && !confirm(missing + ' question(s) are unanswered and will count as incorrect. Submit anyway?')) return;
      submit.disabled = true;
      try {
        const body = { answers: Object.entries(answers).map(([qid, cid]) => ({ question_id: Number(qid), choice_id: cid })) };
        if (!body.answers.length) { submit.disabled = false; return setMessage(msg, 'Select at least one answer before submitting.'); }
        const { attempt } = await api('/quizzes/' + quiz.id + '/submit', { method: 'POST', body });
        location.href = 'result.html?attempt=' + attempt.id;
      } catch (e) { submit.disabled = false; setMessage(msg, e.message); }
    });
    draw();
  });
}

async function initResult() {
  await requireUser('student');
  await guarded(async () => {
    const { attempt: a } = await api('/my-results/' + encodeURIComponent(qs('attempt')));
    $('#r-title').textContent = a.quiz_title;
    $('#r-score').textContent = fmtScore(a.score);
    $('#r-total').textContent = a.total_questions;
    $('#r-correct').textContent = a.correct_answers;
    $('#r-incorrect').textContent = a.incorrect_answers;
    $('#r-date').textContent = fmtDate(a.submitted_at);
    $('#review').replaceChildren(...a.review.map((q, i) => h('div', { class: 'card' },
      h('h2', {}, (i + 1) + '. ' + q.question_text),
      h('p', {}, h('span', { class: 'pill ' + (q.is_correct ? 'on' : 'off') },
        q.is_correct ? 'Correct' : (q.selected_choice_id ? 'Incorrect' : 'Not answered'))),
      ...q.choices.map((c) => h('div', { class: 'choice ' + (c.is_correct ? 'right' : (c.id === q.selected_choice_id ? 'wrong' : '')) },
        h('span', {}, c.choice_text + (c.id === q.selected_choice_id ? '  (your answer)' : '') + (c.is_correct ? '  (correct)' : '')))))));
  });
}

async function initHistory() {
  await requireUser('student');
  await guarded(async () => {
    const { results } = await api('/my-results');
    $('#history').replaceChildren(attemptTable(results));
  });
}
