// Administrator pages.
async function initAdmin() {
  await requireUser('admin');
  const msg = $('#message');
  async function load() {
    await guarded(async () => {
      const { quizzes } = await api('/admin/quizzes');
      $('#stat-quizzes').textContent = quizzes.length;
      $('#stat-attempts').textContent = quizzes.reduce((s, q) => s + q.attempt_count, 0);
      const body = $('#quiz-rows');
      if (!quizzes.length) return body.replaceChildren(h('tr', {}, h('td', { colspan: 5, class: 'muted' }, 'No quizzes yet. Create the first one.')));
      body.replaceChildren(...quizzes.map((q) => h('tr', {},
        h('td', {}, q.title),
        h('td', {}, h('span', { class: 'pill ' + (q.is_active ? 'on' : 'off') }, q.is_active ? 'Active' : 'Hidden')),
        h('td', {}, q.question_count),
        h('td', {}, q.attempt_count),
        h('td', {}, h('div', { class: 'actions', style: 'margin:0' },
          h('a', { class: 'btn small secondary', href: 'admin-quiz.html?id=' + q.id }, 'Edit'),
          h('a', { class: 'btn small secondary', href: 'admin-questions.html?quiz=' + q.id }, 'Questions'),
          h('a', { class: 'btn small secondary', href: 'admin-results.html?quiz=' + q.id }, 'Results'),
          h('button', { class: 'btn small danger', type: 'button', onclick: async () => {
            if (!confirm('Delete "' + q.title + '" with all its questions and student results?')) return;
            try { await api('/admin/quizzes/' + q.id, { method: 'DELETE' }); setMessage(msg, 'Quiz deleted.', 'ok'); load(); }
            catch (e) { setMessage(msg, e.message); }
          } }, 'Delete'))))));
    });
  }
  load();
}

async function initAdminQuiz() {
  await requireUser('admin');
  const id = qs('id'), msg = $('#message');
  if (id) {
    $('#page-title').textContent = 'Edit quiz';
    await guarded(async () => {
      const { quiz } = await api('/admin/quizzes/' + encodeURIComponent(id));
      $('#title').value = quiz.title; $('#description').value = quiz.description; $('#is_active').checked = quiz.is_active;
      $('#manage-link').href = 'admin-questions.html?quiz=' + quiz.id; $('#manage-link').classList.remove('hidden');
    });
  }
  $('#quiz-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const body = { title: $('#title').value.trim(), description: $('#description').value.trim(), is_active: $('#is_active').checked };
    if (!body.title) return setMessage(msg, 'A title is required.');
    try {
      if (id) { await api('/admin/quizzes/' + id, { method: 'PUT', body }); setMessage(msg, 'Quiz saved.', 'ok'); }
      else { const { quiz } = await api('/admin/quizzes', { method: 'POST', body }); location.href = 'admin-questions.html?quiz=' + quiz.id; }
    } catch (err) { setMessage(msg, err.message); }
  });
}

async function initAdminQuestions() {
  await requireUser('admin');
  const quizId = qs('quiz'), msg = $('#message');
  let editingId = null;

  function choiceRow(text = '', correct = false) {
    return h('div', { class: 'choice-row' },
      h('input', { type: 'radio', name: 'correct', 'aria-label': 'Mark as correct', checked: correct }),
      h('input', { type: 'text', class: 'choice-text', maxlength: 500, placeholder: 'Answer choice', value: text }));
  }
  function resetForm() {
    editingId = null;
    $('#form-title').textContent = 'Add a question';
    $('#question_text').value = ''; $('#question_order').value = '';
    $('#choice-rows').replaceChildren(choiceRow(), choiceRow(), choiceRow(), choiceRow());
    $('#cancel-edit').classList.add('hidden');
    $('#save-question').textContent = 'Add question';
  }
  function startEdit(q) {
    editingId = q.id;
    $('#form-title').textContent = 'Edit question';
    $('#question_text').value = q.question_text; $('#question_order').value = q.question_order;
    $('#choice-rows').replaceChildren(...q.choices.map((c) => choiceRow(c.choice_text, c.is_correct)));
    $('#cancel-edit').classList.remove('hidden');
    $('#save-question').textContent = 'Save question';
    $('#question_text').focus();
  }
  async function load() {
    await guarded(async () => {
      const { quiz } = await api('/admin/quizzes/' + encodeURIComponent(quizId));
      $('#quiz-title').textContent = quiz.title;
      const list = $('#question-list');
      if (!quiz.questions.length) return list.replaceChildren(h('p', { class: 'muted' }, 'No questions yet. Add the first one below.'));
      list.replaceChildren(...quiz.questions.map((q) => h('div', { class: 'card question-item' },
        h('strong', {}, q.question_order + '. ' + q.question_text),
        h('ul', {}, q.choices.map((c) => h('li', {}, c.choice_text, c.is_correct ? h('span', { class: 'pill on' }, ' correct') : null))),
        h('div', { class: 'actions' },
          h('button', { class: 'btn small secondary', type: 'button', onclick: () => startEdit(q) }, 'Edit'),
          h('button', { class: 'btn small danger', type: 'button', onclick: async () => {
            if (!confirm('Delete this question?')) return;
            try { await api('/admin/questions/' + q.id, { method: 'DELETE' }); setMessage(msg, 'Question deleted.', 'ok'); resetForm(); load(); }
            catch (e) { setMessage(msg, e.message); }
          } }, 'Delete')))));
    });
  }
  $('#add-choice').addEventListener('click', () => {
    if ($('#choice-rows').children.length < 6) $('#choice-rows').append(choiceRow());
  });
  $('#cancel-edit').addEventListener('click', resetForm);
  $('#question-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const rows = [...$('#choice-rows').children];
    const choices = rows.map((r) => ({ choice_text: r.querySelector('.choice-text').value.trim(), is_correct: r.querySelector('input[type=radio]').checked }))
      .filter((c) => c.choice_text);
    const body = { question_text: $('#question_text').value.trim(), choices };
    const order = parseInt($('#question_order').value, 10);
    if (order) body.question_order = order;
    if (!body.question_text) return setMessage(msg, 'Enter the question text.');
    if (choices.length < 2) return setMessage(msg, 'Provide at least two answer choices.');
    if (choices.filter((c) => c.is_correct).length !== 1) return setMessage(msg, 'Select exactly one correct answer.');
    try {
      if (editingId) await api('/admin/questions/' + editingId, { method: 'PUT', body });
      else await api('/admin/quizzes/' + quizId + '/questions', { method: 'POST', body });
      setMessage(msg, 'Question saved.', 'ok'); resetForm(); load();
    } catch (err) { setMessage(msg, err.message); }
  });
  resetForm(); load();
}

async function initAdminResults() {
  await requireUser('admin');
  const select = $('#quiz-filter');
  async function load() {
    await guarded(async () => {
      const q = select.value;
      const { results } = await api('/admin/results' + (q ? '?quiz_id=' + encodeURIComponent(q) : ''));
      const body = $('#result-rows');
      if (!results.length) return body.replaceChildren(h('tr', {}, h('td', { colspan: 5, class: 'muted' }, 'No attempts recorded.')));
      body.replaceChildren(...results.map((r) => h('tr', {},
        h('td', {}, r.username), h('td', {}, r.quiz_title), h('td', {}, fmtScore(r.score)),
        h('td', {}, r.correct_answers + ' / ' + r.total_questions), h('td', {}, fmtDate(r.submitted_at)))));
    });
  }
  await guarded(async () => {
    const { quizzes } = await api('/admin/quizzes');
    select.append(h('option', { value: '' }, 'All quizzes'), ...quizzes.map((q) => h('option', { value: q.id }, q.title)));
    if (qs('quiz')) select.value = qs('quiz');
  });
  select.addEventListener('change', load);
  load();
}
