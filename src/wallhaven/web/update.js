// The service verifies the full signed notes. Localize only the displayed copy.
(() => {
  'use strict';
  const panel = document.getElementById('dl-updates');
  if (!panel || !window.__SERVE__) return;
  const $ = id => document.getElementById('up-' + id);
  const tab = document.getElementById('dl-tab-updates');
  const t = (zh, en) => document.documentElement.lang === 'en' ? en : zh;
  const repository = 'https://github.com/Zaltana86/wallhaven-gallery';
  const releases = repository + '/releases/';
  const mib = bytes => (bytes / 1048576).toFixed(1) + ' MiB';
  panel.innerHTML = `
    <div>
      <div class="dl-row">
        <h3>Wallhaven Gallery</h3>
        <button type="button" class="dl-link" id="up-help"></button>
      </div>
      <small id="up-build"></small>
    </div>
    <div id="up-card">
      <strong id="up-state" role="status"></strong>
      <small id="up-error" role="alert"></small>
      <small id="up-hint"></small>
      <progress id="up-progress" hidden></progress>
      <div id="up-count" hidden></div>
      <div id="up-notes" role="region" tabindex="0" hidden></div>
      <div class="dl-row">
        <button type="button" class="dl-main" id="up-install" hidden></button>
        <button type="button" class="dl-link" id="up-release"></button>
        <button type="button" class="dl-link" id="up-skip" hidden></button>
        <button type="button" id="up-cancel" hidden></button>
      </div>
    </div>
    <label class="dl-check" hidden><input type="checkbox" id="up-auto"><span id="up-label"></span></label>
    <div class="dl-row"><button type="button" id="up-check"></button><small id="up-last"></small></div>`;

  function localizedNotes(raw) {
    const text = raw.replace(/\r\n?/g, '\n').trim();
    // The two level-2 changelog sections are also ordinary GitHub headings.
    const changes = {};
    for (const section of text.split(/^##[ \t]+/m).slice(1)) {
      const [title, ...lines] = section.split('\n');
      const body = lines.join('\n').replace(/\n---\s*$/, '').trim();
      if (title.trim() === '更新内容') changes.zh = body;
      if (/^what['’]s new$/i.test(title.trim())) changes.en = body;
    }
    if (changes.zh || changes.en) return t(changes.zh, changes.en) || changes.en || changes.zh;

    // Legacy releases put Chinese below a divider, sometimes inside <details>.
    const parts = text.split(/^---[ \t]*\n\s*(?:### 中文说明|<details>\s*<summary>中文说明<\/summary>)\s*/m);
    if (parts.length !== 2) return text;
    const selected = t(parts[1], parts[0]).replace(/<\/details>\s*$/, '').trim();
    if (parts[0].startsWith('### Windows x64')) {
      // 0.9.0 starts with a summary, followed by numbered setup instructions.
      return selected.replace(/^### Windows x64\s*/, '').split(/^1\. /m)[0].trim();
    }
    return selected.split(/^### (?:What's new|这版改了什么)[ \t]*$/m).pop().trim();
  }

  // Only create known elements. Neither release HTML nor link labels go through innerHTML.
  function inline(parent, text, depth = 0) {
    if (depth >= 3) return parent.append(text);
    const tokens = /`([^`]+)`|\*\*(.+?)\*\*|\[([^\[\]]+)\]\(([^\s()]+)\)/g;
    let start = 0;
    for (const match of text.matchAll(tokens)) {
      parent.append(text.slice(start, match.index));
      const [token, code, bold, label, href] = match;
      start = match.index + token.length;
      if (code) {
        const node = document.createElement('code');
        node.textContent = code;
        parent.append(node);
      } else if (bold) {
        inline(parent.appendChild(document.createElement('strong')), bold, depth + 1);
      } else {
        let url;
        try { url = new URL(href); } catch { /* Invalid links keep their label. */ }
        if (url?.protocol !== 'https:' || parent.closest('a')) {
          parent.append(label);
          continue;
        }
        const link = document.createElement('a');
        link.href = url.href;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        inline(link, label, depth + 1);
        parent.append(link);
      }
    }
    parent.append(text.slice(start));
  }

  let lastNotes, lastLanguage;
  function renderNotes(raw) {
    const box = $('notes'), language = document.documentElement.lang;
    // Polls with unchanged content should preserve keyboard focus and scroll position.
    if (raw === lastNotes && language === lastLanguage) return;
    lastNotes = raw;
    lastLanguage = language;
    const fragment = document.createDocumentFragment();
    let block;
    for (const line of localizedNotes(raw).split('\n').map(s => s.trim())) {
      if (!line) { block = null; continue; }
      const heading = line.match(/^#{1,6}\s+(.+)/);
      const item = line.match(/^(?:(\d+)\.|[-*+])\s+(.+)/);
      if (heading) {
        inline(fragment.appendChild(document.createElement('h4')), heading[1]);
        block = null;
      } else if (item) {
        const tag = item[1] ? 'ol' : 'ul';
        if (block?.localName !== tag) {
          block = fragment.appendChild(document.createElement(tag));
          if (item[1]) block.start = Number(item[1]);
        }
        inline(block.appendChild(document.createElement('li')), item[2]);
      } else {
        if (block?.localName !== 'p') block = fragment.appendChild(document.createElement('p'));
        else block.append(' ');
        inline(block, line);
      }
    }
    box.setAttribute('aria-label', t('更新内容', "What's new"));
    box.replaceChildren(fragment);
    box.scrollTop = 0;
    box.hidden = !box.childElementCount;
  }

  let state = {}, pending = false, generation = 0, timer, installingVersion = '';
  function render() {
    const s = state, portable = s.kind === 'portable';
    const loading = s.phase === 'checking', downloading = s.phase === 'downloading';
    const ready = s.phase === 'ready', installing = s.phase === 'installing';
    const offer = s.enabled && (s.phase === 'available' || ready);
    const errors = {
      network: t('连接失败，请检查网络和代理后重试。','Connection failed. Check your network and proxy, then retry.'),
      invalid: t('未能验证更新，请稍后重试。','Could not verify the update. Try again later.'),
      disk: t('请检查剩余空间和目录写入权限。','Check free space and folder permissions.'),
      busy: t('请关闭其他图库窗口，等当前任务结束后再安装。','Close other gallery windows and wait for active tasks to finish.'),
      failed: t('更新失败，请重试或手动下载。','Update failed. Retry or download manually.'),
      rollback: t('上次更新未完成，已恢复旧版。','The last update failed. Your previous version was restored.'),
      disabled: ''
    };
    const kind = portable ? t('免安装版','Portable') :
      s.kind === 'slim' ? t('轻量版','Slim') : t('源码版','Source');
    $('build').textContent = s.kind ? [s.current && 'v'+s.current, kind].filter(Boolean).join(' · ') : '';
    $('help').textContent = t('使用帮助 ↗','Help ↗');
    $('state').textContent = !s.kind ? t('读取更新状态','Update status') :
      !s.enabled ? t('此版本需手动更新','Manual updates only') :
      loading ? t('正在检查更新…','Checking for updates…') :
      downloading ? t('正在下载 ','Downloading ') + 'v' + s.version :
      installing ? t('正在安装，图库将重新启动…','Installing. The gallery will restart…') :
      ready ? t('更新已就绪 ','Ready to install ') + 'v' + s.version :
      offer ? (s.skipped ? t('已跳过 ','Skipped ') : t('发现新版本 ','New version ')) +
        'v' + s.version + ' · ' + mib(s.size) :
      s.phase === 'current' ? t('已是最新版本','You’re up to date') : t('软件更新','Software updates');
    $('error').textContent = s.error ? errors[s.error] ?? errors.failed : '';
    $('hint').textContent = offer && portable ?
      t('安装后自动重启，保留图片、收藏和设置。','Restarts after installation. Keeps your pictures, favorites and settings.') :
      offer ? t('请从发布页下载轻量版并手动更新。','Download the slim package from GitHub to update manually.') : '';
    for (const id of ['settings','prefs','tab-updates']) {
      const badge = document.getElementById('dl-' + id);
      badge.classList.toggle('up-dot', !!((offer && !s.skipped) || s.error === 'rollback'));
    }
    $('progress').hidden = $('count').hidden = !downloading;
    if (downloading) {
      $('progress').max = s.size || 1;
      $('progress').value = s.received;
      $('progress').setAttribute('aria-label', $('state').textContent);
      $('count').textContent = Math.floor($('progress').position * 100) + '% · ' +
        mib(s.received) + ' / ' + mib(s.size);
    }
    renderNotes(offer ? s.notes || '' : '');
    $('release').textContent = offer && !portable ? t('下载轻量版 ↗','Get slim build ↗') :
      t('GitHub 发布页 ↗','GitHub releases ↗');
    $('release').hidden = downloading || installing;
    $('cancel').hidden = !downloading;
    $('cancel').textContent = t('取消下载','Cancel download');
    $('install').hidden = !(offer && portable);
    $('install').textContent = ready ? t('安装并重启','Install & restart') : t('立即更新','Update now');
    $('skip').hidden = !offer || ready || s.skipped;
    $('skip').textContent = t('跳过此版本','Skip this version');
    $('auto').parentElement.hidden = !s.enabled;
    $('auto').checked = !!s.auto;
    $('label').textContent = t('启动时自动检查更新（每天一次，立即保存）',
                              'Check on startup once a day. Changes save instantly.');
    $('last').textContent = s.last_check ? t('上次检查 ','Last checked ') +
      new Date(s.last_check * 1000).toLocaleString(document.documentElement.lang,
        {dateStyle:'short', timeStyle:'short'}) : '';
    $('check').textContent = t('检查更新','Check for updates');
    $('check').hidden = s.enabled === false || ready || downloading || installing;
    $('check').disabled = pending || loading;
    $('auto').disabled = pending || installing;
    for (const id of ['skip','install','cancel']) $(id).disabled = pending;
  }

  // A mutation invalidates older polls. Only the page that started this download
  // may request installation, once, and only for the version the user approved.
  async function request(action = 'status', data = {}) {
    if (pending) return;
    clearTimeout(timer);
    const ticket = ++generation;
    pending = action !== 'status';
    if (pending) render();
    try {
      const response = await fetch('/api/update/' + action, {
        method:'POST', headers:{'X-Token':window.__SERVE__.token, 'Content-Type':'application/json'},
        body:JSON.stringify(data)
      });
      const result = await response.json();
      if (ticket !== generation) return;
      // The download can finish between the last poll and a Cancel click.
      // Refresh the actual state without retrying an obsolete mutation.
      if (response.status === 400 && pending) {
        installingVersion = '';
        pending = false;
        return request();
      }
      if (!result.phase) throw Error();
      state = result;
    } catch {
      if (ticket !== generation) return;
      state = {...state, phase:'error', error:'network'};
    }
    pending = false;
    render();
    if (state.phase === 'ready' && !state.error && installingVersion && installingVersion === state.version) {
      installingVersion = '';
      return request('install', {version:state.version});
    }
    if (state.phase !== 'downloading') installingVersion = '';
    if (['checking','downloading'].includes(state.phase)) timer = setTimeout(() => request(), 600);
  }
  $('install').onclick = () => {
    const version = state.version;
    if (state.phase === 'ready') return request('install', {version});
    installingVersion = version;
    request('download', {version});
  };
  $('cancel').onclick = () => { installingVersion = ''; request('cancel'); };
  $('help').onclick = () => window.open(repository + '/blob/master/' + t('README.zh-CN.md','README.md'),
                                         '_blank', 'noopener,noreferrer');
  $('release').onclick = () => window.open(state.url?.startsWith(releases) ? state.url : releases + 'latest',
                                             '_blank', 'noopener,noreferrer');
  $('skip').onclick = () => request('skip', {version:state.version});
  $('check').onclick = () => request(state.kind ? 'check' : 'status');
  $('auto').onchange = () => request('preferences', {auto:$('auto').checked});
  tab.addEventListener('click', () => request());
  document.getElementById('langBtn').addEventListener('click', render);
  render();
  request();
})();
