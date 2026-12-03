const byId = (id) => document.getElementById(id);
const {products, questions} = archiveData;
let activeProduct = 0;
let activeScene = '标题';

function markPressed(attribute, value) {
  document.querySelectorAll(`[${attribute}]`).forEach(button => {
    button.setAttribute('aria-pressed', String(button.getAttribute(attribute) === String(value)));
  });
}

function displayCopy() {
  const record = products[activeProduct].outputs[activeScene];
  const paragraphs = record.copy.split(/\n\s*\n/);
  const expandable = activeScene === '详情' && paragraphs.length > 1;
  byId('copy').textContent = expandable ? paragraphs[0] : record.copy;
  byId('more-copy').open = false;
  byId('more-copy').hidden = !expandable;
  byId('rest').textContent = expandable ? paragraphs.slice(1).join('\n\n') : '';
  byId('grade').textContent = `终判 · ${record.grade}`;
  byId('grade').classList.toggle('warn', record.grade !== '直接用');
  byId('record').textContent = `样本 #${record.n}`;
  const explanation = record.grade === '不可用' && products[activeProduct].code === 'CO-2603'
    ? '商品表要求干洗，生成文案出现机洗描述，洗护建议与商品事实冲突。'
    : record.note;
  byId('note').textContent = explanation;
  markPressed('data-scene', activeScene);
}

function displayProduct(index) {
  activeProduct = index;
  activeScene = '标题';
  const product = products[index];
  byId('product-name').textContent = product.name;
  byId('product-code').textContent = product.code;
  byId('product-img').src = `img/${product.code}.webp`;
  byId('product-img').alt = product.name + '自建商品样图';
  const fields = Object.entries(product.facts).map(([key, value]) => {
    const row = document.createElement('div');
    const label = document.createElement('dt');
    const content = document.createElement('dd');
    label.textContent = key;
    content.textContent = key === '克重' ? `${value} g/m²` : value.replaceAll(';', '、');
    row.append(label, content);
    return row;
  });
  byId('facts').replaceChildren(...fields);
  markPressed('data-product', index);
  displayCopy();
}

const explanations = [
  '依据为商品政策 P8「运费与偏远地区」。精排将相应条款排在首位。',
  '最高精排分低于本地标定阈值 0.20，系统走拒答分支。',
  '检索命中了语料里的“拒答示范”，精排给出高分。虽然回答说查不到物流，系统没有触发拒答分支，因此本题判失败。'
];
function displayQuestion(index) {
  const row = questions[index];
  byId('question').textContent = row.question;
  byId('qa-status').textContent = `回归 #${row.id} · ${row.pass_ === 'PASS' ? '通过' : '失败'} · 精排分 ${row.confidence}`;
  const clipped = row.answer.length >= 90;
  byId('answer').textContent = row.answer.replaceAll('**', '').trimEnd() + (clipped ? '…' : '');
  byId('reason').textContent = explanations[index];
  const prefix = row.refused === 'True' ? '未采用的候选' : '首条候选';
  byId('qa-source').textContent = prefix + ' · ' + row.source.replace(/^\[|\]$/g, '');
  markPressed('data-q', index);
}

document.querySelectorAll('[data-product]').forEach(button => {
  button.addEventListener('click', () => displayProduct(Number(button.dataset.product)));
});
document.querySelectorAll('[data-scene]').forEach(button => {
  button.addEventListener('click', () => {activeScene = button.dataset.scene; displayCopy();});
});
document.querySelectorAll('[data-q]').forEach(button => {
  button.addEventListener('click', () => displayQuestion(Number(button.dataset.q)));
});
displayProduct(0);
displayQuestion(0);

const screenCards = [...document.querySelectorAll('[data-screen-panel]')];
const screenChoices = [...document.querySelectorAll('[data-screen-choice]')];
function selectScreen(key) {
  if (!screenCards.some(card => card.dataset.screenPanel === key)) return;
  for (const card of screenCards) card.hidden = card.dataset.screenPanel !== key;
  for (const choice of screenChoices) {
    choice.setAttribute('aria-current', String(choice.dataset.screenChoice === key));
  }
}
selectScreen(location.hash.startsWith('#screen-') ? location.hash.slice(8) : 'query');
for (const choice of screenChoices) {
  choice.addEventListener('click', event => {
    event.preventDefault();
    selectScreen(choice.dataset.screenChoice);
  });
}
for (const link of document.querySelectorAll('[data-open-screen]')) {
  link.addEventListener('click', () => selectScreen(link.dataset.openScreen));
}
const imageViewer = byId('image-viewer');
for (const zoom of document.querySelectorAll('[data-zoom]')) {
  zoom.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || typeof imageViewer.showModal !== 'function') return;
    event.preventDefault();
    const card = zoom.closest('[data-screen-panel]');
    const img = card.querySelector('figure img');
    byId('viewer-title').textContent = card.querySelector('h3').textContent;
    byId('viewer-image').src = img.src;
    byId('viewer-image').alt = img.alt;
    imageViewer.showModal();
  });
}
imageViewer.addEventListener('click', event => {
  if (event.target === imageViewer) imageViewer.close();
});

