// The catalog arrives with the local settings. Browsing and filtering never request tags.
window.createTagBrowser = function (helpers) {
  'use strict';
  const {t, tr} = helpers;
  const dialog = document.createElement('dialog');
  dialog.className = 'dl';
  dialog.id = 'tag-browser';
  dialog.setAttribute('aria-labelledby', 'tag-title');
  dialog.innerHTML = `
    <header>
      <h2 id="tag-title">${tr('标签浏览器','Tag browser')}</h2>
      <input id="tag-query" type="search" autocomplete="off" autofocus>
    </header>
    <div class="tag-columns">
      <nav id="tag-parent"></nav>
      <section>
        <div class="tag-row"><h3 id="tag-scope"></h3><span id="tag-hits" role="status"></span></div>
        <div id="tag-child" role="group" aria-labelledby="tag-scope"></div>
      </section>
    </div>
    <footer>
      <div class="tag-row">
        <strong id="tag-count" aria-live="polite"></strong>
        <button id="tag-clear" type="button" class="dl-link">${tr('清空','Clear')}</button>
      </div>
      <div id="tag-selected"></div>
      <div id="tag-preview"></div>
      <div class="tag-row tag-actions">
        <small>${tr('每项按所示关键词单独下载，沿用图片分类和分级。','One group per search term. Image categories and ratings still apply.')}</small>
        <button id="tag-cancel" type="button">${tr('取消','Cancel')}</button>
        <button id="tag-apply" type="button" class="dl-main">${tr('应用标签','Apply tags')}</button>
      </div>
    </footer>`;
  document.body.append(dialog);

  const $ = id => dialog.querySelector('#tag-' + id);
  const label = c => t(c.name_zh || c.name, c.name);
  const folder = c => c.query.replace(/[^0-9A-Za-z_-]+/g,'_').replace(/^_+|_+$/g,'');
  let parents, draft, apply, local, current = 0;
  function element(type, text) {
    const node = document.createElement(type);
    node.textContent = text;
    return node;
  }
  function button(text, fn) {
    const b = element('button', text);
    b.type = 'button';
    b.onclick = fn;
    return b;
  }
  function paintParents() {
    const all = {id:0, name:'All categories', name_zh:'全部分类'};
    $('parent').replaceChildren(...[all, ...parents].map(p => {
      const b = button(label(p), () => {
        current = p.id;
        $('query').value = '';
        showResults();
      });
      b.dataset.id = p.id;
      if (p.id && label(p) !== p.name) b.append(element('small', p.name));
      return b;
    }));
  }
  function showResults() {
    const term = $('query').value.trim().toLowerCase();
    const scope = term ? 0 : current;
    for (const b of $('parent').children) b.setAttribute('aria-pressed', Number(b.dataset.id) === scope);
    $('scope').textContent = term ? t('搜索结果','Search results') :
      scope ? label(parents.find(p => p.id === scope)) : t('全部标签','All tags');
    const list = $('child');
    list.replaceChildren();
    list.scrollTop = 0;
    let hits = 0;
    for (const parent of parents) {
      if (scope && scope !== parent.id) continue;
      const matches = parent.children.filter(c =>
        [c.name, c.name_zh, c.query, parent.name, parent.name_zh].some(s => s.toLowerCase().includes(term)));
      if (!matches.length) continue;
      hits += matches.length;
      if (!scope) list.append(element('h4', label(parent)));
      for (const c of matches) {
        const b = button('', () => {
          if (draft.has(c.query)) draft.delete(c.query);
          else draft.set(c.query,c);
          paintSelection();
          $('selected').scrollTop = $('selected').scrollHeight;
        });
        b.dataset.id = c.id;
        b.dataset.query = c.query;
        b.setAttribute('aria-pressed',draft.has(c.query));
        b.append(element('strong',label(c)),element('small',c.query));
        list.append(b);
      }
    }
    $('hits').textContent = t(hits + ' 个二级标签',hits + ' subcategories');
    if (!hits) list.append(element('p',t('没有匹配项，试试“电影”或 movies。','No matches. Try movies or landscape.')));
  }
  function paintSelection() {
    $('count').textContent = t('已选标签','Selected') + ' · ' + draft.size;
    $('clear').disabled = !draft.size;
    const items = Array.from(draft.values());
    $('selected').replaceChildren(...items.map((c,i) => {
      const chip = button(label(c) + ' · ' + c.query + ' ×', () => {
        draft.delete(c.query);
        paintSelection();
        const chips = $('selected').children;
        (chips[i] || chips[i-1] || $('query')).focus();
      });
      chip.setAttribute('aria-label',t('移除 ','Remove ') + label(c));
      return chip;
    }));
    for (const b of $('child').querySelectorAll('button')) {
      b.setAttribute('aria-pressed',draft.has(b.dataset.query));
    }
    const preview = $('preview');
    preview.replaceChildren();
    if (!items.length) {
      preview.textContent = t('点击二级标签，可跨分类多选。','Choose tags from any category.');
      return;
    }
    if (window.__SERVE__.library !== 'default') {
      preview.textContent = t('切回默认图库可预览已下载图片。','Open the default library to preview downloads.');
      return;
    }
    const rows = items.map(c => local.get(folder(c))).filter(Boolean);
    const count = rows.reduce((sum,row) => sum + row.count,0);
    preview.append(element('span', t('本地已收录 ' + count + ' 张','In this library · ' + count)));
    for (const path of rows.flatMap(row => row.thumbs).slice(0,4)) {
      // Only local gallery paths may be used for a preview.
      const url = new URL(encodeURI(path),location.href);
      if (url.origin !== location.origin) continue;
      const img = new Image();
      img.alt = '';
      img.onerror = () => img.remove();
      img.src = url.href;
      preview.append(img);
    }
  }
  $('query').oninput = showResults;
  $('clear').onclick = () => { draft.clear(); paintSelection(); $('query').focus(); };
  $('cancel').onclick = () => dialog.close();
  $('apply').onclick = () => { dialog.close(); apply(Array.from(draft.values())); };
  dialog.addEventListener('keydown', e => e.stopPropagation());
  dialog.onclose = () => { $('preview').replaceChildren(); local = null; };
  return function open(catalog, selected, onApply) {
    if (dialog.open) return;
    parents = catalog;
    draft = new Map(selected.map(c => [c.query,c]));
    apply = onApply;
    const folders = [...catalog.flatMap(p => p.children), ...selected].map(folder);
    local = window.tagLocalResults?.(new Set(folders)) || new Map();
    $('query').value = '';
    $('query').placeholder = t('搜索中英文标签或关键词','Search names or keywords');
    $('query').setAttribute('aria-label',$('query').placeholder);
    $('parent').setAttribute('aria-label',t('一级分类','Categories'));
    paintParents();
    showResults();
    paintSelection();
    dialog.showModal();
  };
};
