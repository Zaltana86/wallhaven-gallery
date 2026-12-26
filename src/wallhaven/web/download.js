// Loaded only by the local service. All interpolated markup below is static.
// Paths, search text, errors and download events are assigned as values or text.
(() => {
  'use strict';
  const serve = window.__SERVE__;
  if (!serve || !document.getElementById('srcBtn')) return;
  const $ = id => document.getElementById('dl-' + id);
  const t = (zh, en) => document.documentElement.lang === 'en' ? en : zh;
  const tr = (zh, en) => `<span class="zh">${zh}</span><span class="en">${en}</span>`;
  const btn = (id, zh, en, cls='') =>
    `<button id="dl-${id}" type="button" class="${cls}">${tr(zh,en)}</button>`;
  const field = (name, zh, en, type='text', attrs='') =>
    `<label>${tr(zh,en)}<input name="${name}" type="${type}" ${attrs}></label>`;
  const select = (name, zh, en, items) =>
    `<label>${tr(zh,en)}<select name="${name}">${items.map(([v,z,e]) =>
      `<option value="${v}" data-zh="${z}" data-en="${e||z}"></option>`).join('')}</select></label>`;
  const check = (name, zh, en) =>
    `<label class="dl-check"><input name="${name}" type="checkbox">${tr(zh,en)}</label>`;
  const bits = (name, zh, en, items) =>
    `<fieldset><legend>${tr(zh,en)}</legend><div class="dl-row">${items.map(([z,e]) =>
       check(name,z,e)).join('')}</div></fieldset>`;
  const ratios = '16x9 16x10 21x9 32x9 9x16 10x16 3x4 2x3 4x3 5x4 3x2 2x1 1x1'.split(' ');
  const tabs = [['account','账号管理','Account'],['net','网络设置','Network'],
                ['storage','存储设置','Storage'],['other','高级设置','Advanced'],
                ['updates','关于与更新','About & updates']];

  document.getElementById('srcBtn').insertAdjacentHTML('afterend',
    btn('show','↓ 下载中心','↓ Downloads','tbtn'));
  document.getElementById('langBtn').insertAdjacentHTML('beforebegin',
    btn('settings','⚙ 设置','⚙ Settings','tbtn'));
  document.querySelector('.bar').insertAdjacentHTML('afterend',
    '<button type="button" class="tbtn" id="dl-refresh" hidden></button>');
  if (!window.__TREE__?.total) {
    document.querySelector('.grid').insertAdjacentHTML('beforebegin',`
      <section id="dl-empty">
        <h2>${tr('图库里还没有图片','Your gallery is empty')}</h2>
        <div class="dl-row">${btn('first','↓ 开始下载壁纸','↓ Download wallpapers','dl-main')}
          ${btn('local','添加本地图库','Add local library')}</div>
      </section>`);
    $('local').onclick = () => document.getElementById('srcBtn').click();
  }
  document.body.insertAdjacentHTML('beforeend', `
  <dialog id="dl-center" class="dl" aria-labelledby="dl-title">
    <header>
      ${btn('back','← 返回图库','← Gallery')}
      <h2 id="dl-title">${tr('下载中心','Downloads')}</h2>
      ${btn('prefs','⚙ 设置','⚙ Settings')}
    </header>
    <div class="dl-layout">
      <form id="dl-search" class="dl-card" autocomplete="off">
        <div class="dl-row"><h3>${tr('下载条件','Search filters')}</h3>
          ${btn('match','匹配屏幕','Use display','dl-link')}</div>
        <div id="dl-tags" hidden>
          <div class="dl-row"><h4>${tr('分类标签','Category tags')}</h4>
            ${btn('browse','浏览标签 →','Browse tags →','dl-link')}</div>
          <div id="dl-picks"></div>
          <div id="dl-combine" hidden>
            ${check('include_keywords','同时下载关键词（单独分组）','Also download keywords as separate groups')}
          </div>
        </div>
        <div id="dl-manual">
          <div class="dl-row"><label for="dl-firstQuery">${tr('搜索关键词','Search query')}</label>
            ${btn('add','＋ 添加关键词','＋ Add query','dl-link')}</div>
          <div id="dl-queries"></div>
        </div>
        <div class="dl-pair">
          ${field('count','每组数量','Images per group','number','min="1" required')}
          <div class="dl-target">${tr('下载上限','Total target')} <strong id="dl-total"></strong></div>
        </div>
        ${bits('categories','图片分类','Categories',[['通用','General'],['动漫','Anime'],['人物','People']])}
        ${bits('purity','内容分级','Rating',[['全年龄','SFW'],['擦边','Sketchy'],['成人','NSFW']])}
        ${btn('warn','成人内容需要登录，前往账号管理 →','NSFW requires sign-in. Open account →','dl-link')}
        <div class="dl-pair">
          ${field('atleast','最低分辨率','Minimum size','text','list="dl-sizes" pattern="[1-9][0-9]*x[1-9][0-9]*" title="1920x1080"')}
          <datalist id="dl-sizes">${['1280x720','1920x1080','2560x1440','3440x1440','3840x2160','7680x4320']
            .map(v=>`<option value="${v}"></option>`).join('')}</datalist>
          ${select('ratios','图片比例','Aspect ratio',[['','不限','Any'],...ratios.map(r=>[r,r.replace('x',':')])])}
          ${select('sorting','排序方式','Sort by',[['toplist','高分榜','Toplist'],['favorites','收藏最多','Favorites'],
             ['views','浏览最多','Views'],['date_added','最新上传','Newest'],['random','随机','Random'],
             ['relevance','相关性','Relevance']])}
          ${select('top_range','榜单范围','Time range',[['','站点默认','Site default'],['1d','最近一天','1 day'],
            ['3d','最近三天','3 days'],['1w','最近一周','1 week'],['1M','最近一月','1 month'],
            ['3M','最近三月','3 months'],['6M','最近半年','6 months'],['1y','最近一年','1 year']])}
        </div>
        <details><summary>${tr('高级下载选项','More download options')}</summary>
          <small>${tr('连续多页没有新图时，按下方设置切换到随机排序或结束当前关键词。','After this many pages without new images, switch to random order or finish the query.')}</small>
          ${field('empty_limit','连续无新增时的页数上限','Page limit without new results','number','min="1" required')}
          ${check('random_fallback','榜单用尽后自动切换随机','Switch to random when rankings run out')}
        </details>
        <footer>
          <div id="dl-msg" role="status"></div>
          <div class="dl-row">${btn('save','保存配置','Save filters')}
            ${btn('start','↓ 开始下载','↓ Start download','dl-main')}</div>
        </footer>
      </form>
      <section class="dl-card" id="dl-task">
        <div class="dl-row"><h3>${tr('下载任务','Download task')}</h3>
           <span id="dl-state" role="status"></span></div>
        <div id="dl-detail"></div>
        <div><div class="dl-row"><span id="dl-numbers"></span><strong id="dl-percent"></strong></div>
          <progress id="dl-progress" max="100" value="0"></progress></div>
        <div class="dl-stats">${[['saved','成功','Saved'],['failed','失败','Failed'],['duplicates','重复','Duplicate'],
            ['mismatched','比例不符','Wrong ratio']].map(([key,z,e])=>
             `<div><b id="dl-${key}">0</b>${tr(z,e)}</div>`).join('')}</div>
        <div id="dl-error" role="alert"></div>
        <div class="dl-row" id="dl-controls">
          ${btn('pause','暂停','Pause')}${btn('resume','继续','Resume')}${btn('stop','停止','Stop','dl-danger')}
          ${btn('view','查看更新后的图库 →','View updated gallery →','dl-main')}
        </div>
        <h4>${tr('最近下载','Recent downloads')}</h4>
        <div id="dl-recent"></div>
        <details><summary>${tr('运行日志','Activity log')}</summary>
          <pre id="dl-log" tabindex="0"></pre>${btn('copy','复制日志','Copy log')}</details>
      </section>
    </div>
  </dialog>
  <dialog id="dl-options" class="dl" aria-labelledby="dl-optTitle">
    <header><h2 id="dl-optTitle">${tr('系统设置','Settings')}</h2>
      ${btn('close','关闭 ×','Close ×')}</header>
    <form id="dl-config" autocomplete="off">
      <nav>${tabs.map(([k,z,e])=>btn('tab-'+k,z,e)).join('')}</nav>
      <div>
        <section id="dl-account">
          <h3>Wallhaven</h3>
          <div id="dl-key"></div>
          <small>${tr('浏览器登录会自动获取 API Key，密钥仅保存在本机。','Sign in to get an API key automatically. It stays on this computer.')}</small>
          <div class="dl-row">${btn('login','浏览器登录','Sign in','dl-main')}${btn('check','检查登录状态','Check sign-in')}</div>
          <div class="dl-key-entry">
            <label for="dl-api-key">${tr('或手动填写 API Key','Or enter an API key manually')}</label>
            <input id="dl-api-key" type="password" autocomplete="off" spellcheck="false"
                   autocapitalize="none" aria-describedby="dl-key-hint">
            <small id="dl-key-hint">${tr('从 Wallhaven 网站的 Settings → Account 复制密钥。验证通过后才会替换本机密钥。','Copy your key from Settings → Account on Wallhaven. Only a verified key replaces the saved one.')}</small>
          </div>
        </section>
        <section id="dl-net">
          <small>${tr('自动检测会检查系统代理和常用端口。测试连接后请保存设置。','Auto-detect checks system settings and common ports. Save settings after testing.')}</small>
          ${select('mode','代理方式','Proxy',[['auto','自动检测','Auto-detect'],['manual','手动指定','Manual'],['direct','直连','Direct']])}
          ${field('proxy','代理地址','Proxy address','text','placeholder="http://127.0.0.1:7890"')}
          ${btn('network','测试连接','Test connection')}
        </section>
        <section id="dl-storage">
          ${field('out_root','下载目录','Download folder','text','required')}
          <div class="dl-row">${btn('pick','选择目录','Choose folder')}${btn('open','打开目录','Open folder')}</div>
          <small>${tr('更改下载目录后，请重启图库再下载。已有图片不会搬迁。','Restart the gallery after changing folders. Existing files stay in place.')}</small>
          ${select('split_by_purity','分级归档','Rating folders',[['off','关闭','Off'],['search','按搜索条件','By search'],['image','按每张图片','By image']])}
          ${check('split_by_ratio','按比例归档','Group by aspect ratio')}
          ${check('split_by_resolution','按分辨率归档','Group by resolution')}
        </section>
        <section id="dl-other">
          ${field('sleep','请求间隔（秒）','Request interval (seconds)','number','min="0.3" max="86400" step="any" required')}
          <small>${tr('建议至少 1 秒。遇到 HTTP 429 时，请稍后再试并增大间隔。','Use at least one second. For HTTP 429, wait before retrying and increase this interval.')}</small>
          ${field('retries','最大尝试次数','Max attempts','number','min="1" required')}
          ${select('log_level','日志级别','Log level',['DEBUG','INFO','WARNING','ERROR'].map(v=>[v,v]))}
          ${check('dedup','跳过已下载图片','Skip previous downloads')}
        </section>
        <section id="dl-updates" hidden></section>
      </div>
    </form>
    <footer><div id="dl-notice" role="status"></div>
      <div class="dl-row">${btn('cancel','取消','Cancel')}${btn('apply','保存设置','Save settings','dl-main')}
        ${btn('save-key','验证并保存 API Key','Verify & save API key','dl-main')}</div>
    </footer>
  </dialog>`);

  const search = $('search'), config = $('config'), options = $('options'), center = $('center');
  const q = search.elements, c = config.elements;
  const keyInput = $('api-key');
  let verifyingKey = false;
  const browse = window.createTagBrowser({t,tr});
  let selectedTags = [];
  function setTags(items) {
    selectedTags = items;
    $('picks').replaceChildren();
    for (const tag of selectedTags) {
      const chip = document.createElement('button');
      chip.type = 'button';
      const label = t(tag.name_zh || tag.name,tag.name);
      chip.textContent = label + ' · ' + tag.query + ' ×';
      chip.title = tag.query;
      chip.setAttribute('aria-label', t('移除标签 ','Remove tag ') + label);
      chip.onclick = () => {
        setTags(selectedTags.filter(other => other.query !== tag.query));
        $('browse').focus();
      };
      $('picks').append(chip);
    }
    if (!selectedTags.length) q.include_keywords.checked = false;
    update();
  }
  $('browse').onclick = () => browse(saved.tagCatalog, selectedTags, setTags);
  let saved, status = {state:'idle'}, pending = false, polling = false;
  const active = () => ['preparing','running','paused','stopping','indexing'].includes(status.state);
  async function api(action, data = {}) {
    const response = await fetch('/api/download/' + action, {
      method:'POST', headers:{'X-Token':serve.token, 'Content-Type':'application/json'},
      body: JSON.stringify(data)
    });
    if (response.ok && action === 'preview') return response.blob();
    const result = await response.json();
    if (!response.ok || result.error && !result.state) throw Error(result.error || response.statusText);
    return result;
  }

  function message(text='', error=false) {
    const target = options.open ? $('notice') : $('msg');
    target.classList.toggle('dl-danger', error);
    target.textContent = text;
  }
  // Serialize mutations. Don't let an older status poll undo a pause or start.
  let generation = 0;
  async function run(action) {
    if (pending) return;
    generation++;
    pending = true;
    message();
    render();
    try { await action(); }
    catch (e) { message(e.message, true); }
    finally { pending = false; render(); }
  }

  function language() {
    if (selectedTags.length) setTags(selectedTags);
    document.querySelectorAll('.dl option').forEach(o => o.textContent = t(o.dataset.zh,o.dataset.en));
    q.atleast.placeholder = t('留空不限','Any');
    renameQueries();
    render();
  }
  document.getElementById('langBtn').addEventListener('click', language);

  function renameQueries() {
    Array.from($('queries').children).forEach((row,i,rows) => {
      const field = row.firstElementChild, remove = row.lastElementChild;
      field.id = i ? 'dl-query-' + i : 'dl-firstQuery';
      field.placeholder = t('留空不限，如 anime girl','Any, e.g. anime girl');
      field.setAttribute('aria-label', t('搜索关键词 ','Query ') + (i+1));
      remove.hidden = rows.length === 1;
      remove.setAttribute('aria-label', t('移除关键词 ','Remove query ') + (i+1));
    });
  }
  function addQuery(value='') {
    const row = document.createElement('div');
    row.className = 'dl-row';
    row.innerHTML = '<input type="text"><button type="button">×</button>';
    row.firstElementChild.value = value;
    row.lastElementChild.onclick = () => {
      row.remove();
      renameQueries();
      update();
      $('firstQuery').focus();
    };
    $('queries').append(row);
    renameQueries();
    update();
    return row.firstElementChild;
  }
  const queries = () => Array.from($('queries').querySelectorAll('input'), f=>f.value.trim()).filter(Boolean);
  function update() {
    const manual = !selectedTags.length || q.include_keywords.checked;
    $('manual').hidden = !manual;
    $('combine').hidden = !selectedTags.length;
    const terms = manual ? queries() : [];
    const groups = selectedTags.length
      ? new Set(terms.concat(selectedTags.map(tag => tag.query))).size : terms.length || 1;
    $('total').textContent = (groups * Math.max(0,+q.count.value)).toLocaleString();
    q.top_range.parentElement.hidden = !['toplist','views','favorites'].includes(q.sorting.value);
    $('warn').hidden = !q.purity[2].checked || !!status.account;
    c.proxy.parentElement.hidden = c.mode.value !== 'manual';
    c.proxy.required = c.mode.value === 'manual';
  }
  function fill(form) {
    const v = saved.values;
    for (const input of form.elements) {
      const name = input.name;
      if (!name || !(name in v)) continue;
      if (['purity','categories'].includes(name)) {
        const pos = Array.from(form.elements[name]).indexOf(input);
        input.checked = v[name][pos] === '1';
      } else if (input.type === 'checkbox') input.checked = v[name];
      else input.value = v[name] ?? '';
    }
    if (form === search) {
      $('queries').replaceChildren();
      (v.queries?.length ? v.queries : [v.query]).forEach(addQuery);
      $('tags').hidden = !saved.supportsTags;
      const children = saved.tagCatalog.flatMap(p => p.children);
      setTags(saved.supportsTags ? [
        ...v.selected_categories.map(id => children.find(c => c.id === id)),
        ...v.selected_tags.map(tag => ({...tag, legacy:true, query:'id:' + tag.id}))
      ] : []);
      $('match').hidden = !saved.screen;
      $('match').title = saved.screen || '';
    } else {
      c.mode.value = v.proxy === 'auto' ? 'auto' : v.proxy ? 'manual' : 'direct';
      if (c.mode.value !== 'manual') c.proxy.value = '';
    }
    update();
  }
  function proxy() {
    if (c.mode.value === 'auto') return 'auto';
    if (c.mode.value === 'direct') return '';
    if (!c.proxy.value.trim()) throw Error(t('请输入代理地址','Enter a proxy address'));
    return c.proxy.value.trim();
  }
  // Settings and filters have separate save buttons. Preserve pending filter edits
  // when saving network or storage settings, and don't apply cancelled changes.
  function payload(form) {
    if (!form.checkValidity()) {
      const bad = form.querySelector(':invalid');
      if (form === config) tab(bad.closest('section').id.slice(3));
      const detail = bad.closest('details');
      if (detail) detail.open = true;
      bad.reportValidity();
      throw Error(t('请检查输入项','Check the highlighted field'));
    }
    const values = {};
    for (const el of form.elements) {
      const key = el.name;
      if (!key || !(key in saved.values)) continue;
      if (['purity','categories'].includes(key)) {
        values[key] = Array.from(q[key],v=>+v.checked).join('');
        if (values[key] === '000') {
          q[key][0].focus();
          throw Error(t('图片分类和内容分级都至少选择一项','Select at least one category and one rating'));
        }
      } else values[key] = el.type === 'number' ? el.valueAsNumber :
                           el.type === 'checkbox' ? el.checked : el.value.trim();
    }
    if (form === search) {
      if (saved.supportsTags) {
        values.selected_categories = selectedTags.filter(c => !c.legacy).map(c => c.id);
        values.selected_tags = selectedTags.filter(c => c.legacy).map(({id,name}) => ({id,name}));
      } else delete values.include_keywords;
      // Tag-only jobs leave the existing single and batch keyword settings intact.
      if (selectedTags.length && !q.include_keywords.checked) return {revision:saved.revision, values};
      const list = queries();
      // The CLI ignores query while queries is populated. Don't overwrite a
      // manually stored single-query fallback when changing a batch.
      if (list.length > 1 || (saved.values.queries.length && list.length === 1)) {
        values.queries = list;
      } else {
        values.query = list[0] || '';
        values.queries = [];
      }
    } else values.proxy = proxy();
    return {revision:saved.revision, values};
  }
  async function load() {
    if (saved) return;
    saved = await api('read');
    status.account = saved.account;
    fill(search);
    fill(config);
  }
  function tab(name) {
    // Update preferences are saved separately, without applying pending config edits.
    $('options').querySelector('footer').hidden = name === 'updates';
    $('apply').hidden = name === 'account';
    $('save-key').hidden = name !== 'account';
    if (name !== 'account' && keyInput.value) {
      keyInput.value = '';
      render();
    }
    $('notice').textContent = '';
    tabs.forEach(([key]) => {
      $('tab-'+key).setAttribute('aria-pressed', String(key === name));
      $(key).hidden = key !== name;
    });
  }
  tabs.forEach(([key]) => $('tab-'+key).onclick = () => tab(key));
  $('show').onclick = () => {
    center.showModal();
    run(load);
  };
  if ($('first')) $('first').onclick = $('show').onclick;
  $('settings').onclick = $('prefs').onclick = $('warn').onclick = () => {
    tab('account');
    options.showModal();
    run(async () => { await load(); fill(config); });
  };
  // The dialog's close event may run after the next open. Clear this edit synchronously.
  function closeSettings() {
    if (verifyingKey) return;
    keyInput.value = '';
    $('notice').textContent = '';
    options.close();
  }
  $('close').onclick = $('cancel').onclick = closeSettings;
  options.addEventListener('cancel', e => { e.preventDefault(); closeSettings(); });
  keyInput.oninput = () => { message(); render(); };
  keyInput.onkeydown = e => {
    if (e.key === 'Enter' && !e.isComposing) {
      e.preventDefault();
      $('save-key').click();
    }
  };
  $('save-key').onclick = () => run(async () => {
    const key = keyInput.value.trim();
    if (!key) return;
    const route = proxy();
    verifyingKey = true;
    render();
    message(t('正在验证 API Key…','Verifying API key…'));
    try {
      await api('save-key', {key, proxy:route});
      keyInput.value = '';
      status.account = true;
      status.login = 'completed';
      message(t('API Key 已验证并保存','API key verified and saved'));
    } catch (e) {
      const english = {
        '请粘贴完整的 API Key':'Paste the complete API key.',
        'API Key 无效，请检查密钥或重新登录':'Invalid API key. Check the key or sign in again.',
        '请等待当前账号操作结束':'Wait for the current sign-in or verification to finish.',
        '账号状态已变化，请重新打开设置':'Account changed. Reopen Settings and try again.',
        '无法访问文件，请检查路径和读写权限':'Cannot save the key. Check folder permissions.',
      };
      message(t(e.message, english[e.message] || 'Could not verify the key. Check the connection and try again.'), true);
    } finally { verifyingKey = false; }
  });
  $('back').onclick = () => center.close();
  search.oninput = config.oninput = update;
  search.onsubmit = config.onsubmit = e => e.preventDefault();
  $('add').onclick = () => addQuery().focus();
  $('match').onclick = () => {
    q.atleast.value = saved.screen;
    const ratio = r => { const [x,y] = r.split('x'); return x/y; };
    q.ratios.value = ratios.find(r=> Math.abs(ratio(r)/ratio(saved.screen)-1) < .012) || '';
  };
  function save(form) {
    return run(async () => {
      const old = saved.values.out_root;
      saved = await api('save', payload(form));
      fill(form);
      message(old === saved.values.out_root ? t('已保存','Saved') :
        t('已保存，请重启图库后下载','Saved. Restart the gallery before downloading.'));
    });
  }
  $('save').onclick = () => save(search);
  $('apply').onclick = () => save(config);
  $('pick').onclick = () => run(async () => {
    const result = await api('pick', {lang:document.documentElement.lang});
    if (result.path) c.out_root.value = result.path;
  });
  $('open').onclick = () => run(() => api('open',{path:c.out_root.value}));
  $('login').onclick = () => run(async () => {
    await api('login');
    status.login = 'running';
  });
  for (const key of ['check','network']) $(key).onclick = () => run(async () => {
    message(t('正在检查…','Checking…'));
    await api(key, {proxy:proxy()});
    message(key === 'check' ? t('登录有效','Sign-in verified') : t('连接正常','Connected'));
  });
  $('start').onclick = () => run(async () => {
    accept(await api('start', payload(search)));
    $('task').scrollIntoView({block:'nearest'});
  });
  for (const key of ['pause','resume','stop']) $(key).onclick = () =>
    run(async () => accept(await api(key)));
  $('copy').onclick = () => run(async () => {
    await navigator.clipboard.writeText($('log').textContent);
    message(t('日志已复制','Log copied'));
  });
  $('refresh').onclick = $('view').onclick = () => location.assign('/wall.html');

  let previewKey = '', urls = [];
  function previews(paths, id) {
    const key = JSON.stringify([id,paths]);
    if (previewKey === key) return;
    previewKey = key;
    urls.forEach(url=>URL.revokeObjectURL(url));
    urls = [];
    $('recent').replaceChildren();
    for (let i=0; i<3; i++) {
      const tile = document.createElement('div');
      $('recent').append(tile);
      if (!paths[i]) continue;
      api('preview',{id,path:paths[i]}).then(blob => {
        if (key !== previewKey) return;
        const img = document.createElement('img');
        img.alt = paths[i];
        img.src = URL.createObjectURL(blob);
        urls.push(img.src);
        tile.append(img);
      }).catch(() => { tile.textContent = t('预览不可用','Unavailable'); });
    }
  }

  const states = {
    idle:['等待开始','Ready'], preparing:['准备中','Preparing'], running:['下载中','Downloading'],
    paused:['已暂停','Paused'], stopping:['正在停止','Stopping'], indexing:['生成索引中','Indexing'],
    completed:['已完成','Completed'], stopped:['已停止','Stopped'], failed:['任务失败','Failed']
  };
  function render() {
    const s = status, label = t(...states[s.state]);
    const processed = (s.saved||0) + (s.failed||0);
    const total = s.total || 0;
    const percent = total ? Math.floor(100 * processed / total) : 0;
    const busy = active();
    $('show').textContent = '↓ ' + (busy ? label + ' ' + processed + '/' + total : t('下载中心','Downloads'));
    $('state').textContent = label;
    $('state').classList.toggle('dl-danger',s.state==='failed');
    $('detail').textContent = !s.group ? t('等待下载任务','Waiting for a download') :
      (s.tag ? s.tag + ' (' + s.query + ')' : s.query || t('不限','Any')) +
      ' · ' + t('组 ','Group ') + s.group + '/' + s.groups +
      (s.page ? ' · ' + t('页 ','Page ') + s.page : '');
    if (s.state === 'completed' && processed < total)
      $('detail').textContent += t(' · 结果已用尽，可换关键词或放宽筛选',' · No more matches. Try a broader search.');
    $('numbers').textContent = t('已处理 ','Processed ') + processed + ' / ' + total;
    $('percent').textContent = percent + '%';
    $('progress').value = percent;
    for (const k of ['saved','failed','duplicates','mismatched']) $(k).textContent = s[k] || 0;
    $('error').textContent = s.error || '';
    $('pause').hidden = !['preparing','running'].includes(s.state);
    $('resume').hidden = s.state !== 'paused';
    $('stop').hidden = !busy || ['indexing','stopping'].includes(s.state);
    $('view').hidden = !s.indexed || busy;
    $('controls').hidden = !Array.from($('controls').children).some(x=>!x.hidden);
    const log = $('log'), lines = (s.logs||[]).join('\n');
    if (log.textContent !== lines) {
      const follow = log.scrollTop + log.clientHeight >= log.scrollHeight - 12;
      log.textContent = lines;
      if (follow) log.scrollTop = log.scrollHeight;
    }
    if (center.open) previews((s.recent||[]).slice(0,3),s.id);
    for (const key of ['start','save','apply','login','check','network','pick','open','pause','resume','stop','match','add','prefs','warn','browse'])
      $(key).disabled = pending || !saved;
    $('start').disabled ||= busy;
    const enteringKey = !!keyInput.value.trim();
    keyInput.disabled = verifyingKey || s.login === 'running';
    $('save-key').disabled = pending || !saved || keyInput.disabled || !enteringKey;
    $('login').disabled ||= s.login === 'running' || enteringKey;
    $('check').disabled ||= !s.account || s.login === 'running' || enteringKey;
    $('close').disabled = $('cancel').disabled = verifyingKey;
    for (const [name] of tabs) $('tab-'+name).disabled = verifyingKey;
    $('key').textContent = s.login === 'running' ? t('请在浏览器中完成登录…','Finish signing in in the browser…') :
      s.login === 'failed' ? t('登录失败，请重试','Sign-in failed. Try again.') :
      s.account ? t('API Key 已配置','API key configured') : t('尚未登录','Signed out');
    update();
  }
  function accept(next) {
    const finished = active() && next.indexed && next.saved > 0;
    status = {account:status.account, login:status.login, ...next};
    if (active()) $('refresh').hidden = true;
    if (finished) {
      $('refresh').hidden = false;
      $('refresh').textContent = t('新增 ' + next.saved + ' 张 · 查看更新后的图库 →',
                                   next.saved + ' saved · View updated gallery →');
    }
    render();
  }
  async function poll() {
    if (pending || polling) return;
    polling = true;
    const version = generation;
    try {
      const next = await api('status');
      if (version === generation) accept(next);
    } catch (e) {
      if (version === generation) $('error').textContent = e.message;
    } finally { polling = false; }
  }
  window.addEventListener('beforeunload', e => {
    if (!active() || serve.switchingLibrary) return;
    e.stopImmediatePropagation();
    e.preventDefault();
    e.returnValue = true;
  },true);
  language();
  poll();
  setInterval(() => {
    if (active() || center.open || options.open || status.login === 'running') poll();
  },1000);
})();
