(function () {
  if (window.__accountAjaxNavBound) return;
  window.__accountAjaxNavBound = true;

  var DURATION = 300;
  var DYNAMIC_STYLE_ATTR = 'data-ajax-dynamic-style';
  var activeController = null;
  var latestRequestId = 0;
  var htmlCache = new Map();

  function hashString(value) {
    var hash = 5381;
    for (var i = 0; i < value.length; i += 1) {
      hash = ((hash << 5) + hash) + value.charCodeAt(i);
      hash = hash & hash;
    }
    return String(hash);
  }

  function shouldHandle(link, event) {
    if (!link) return false;
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return false;
    if (link.target && link.target !== '_self') return false;

    var href = link.getAttribute('href');
    if (!href || href.startsWith('#') || href.startsWith('javascript:')) return false;

    var url;
    try {
      url = new URL(href, window.location.origin);
    } catch (e) {
      return false;
    }

    if (url.origin !== window.location.origin) return false;
    return true;
  }

  function getSkeletonMarkup() {
    return [
      '<div class="loader-wrapper">',
      '  <div class="loader"></div>',
      '</div>',
      '<div class="mt-6 space-y-4 opacity-40">',
      '  <div class="rounded-[24px] border border-slate-200 bg-white p-6 shadow-sm">',
      '    <div class="h-8 w-56 rounded-full bg-slate-100"></div>',
      '    <div class="mt-4 grid gap-4 md:grid-cols-2">',
      '      <div class="h-11 rounded-xl bg-slate-100"></div>',
      '      <div class="h-11 rounded-xl bg-slate-100"></div>',
      '    </div>',
      '    <div class="mt-4 h-11 rounded-xl bg-slate-100"></div>',
      '  </div>',
      '</div>'
    ].join('');
  }

  function setShellLoading(shell, content, isLoading) {
    if (!shell || !content) return;
    shell.classList.toggle('is-loading', !!isLoading);
    shell.classList.toggle('is-transitioning', !!isLoading);
    if (isLoading) {
      content.innerHTML = getSkeletonMarkup();
    }
  }

  function applyHtml(htmlText, url) {
    var parser = new DOMParser();
    var doc = parser.parseFromString(htmlText, 'text/html');
    
    if (doc.title) {
      document.title = doc.title;
    }

    var newShell = doc.querySelector('[data-account-shell]');
    var currentShell = document.querySelector('[data-account-shell]');
    
    if (currentShell && newShell) {
      currentShell.innerHTML = newShell.innerHTML;
    } else {
      window.location.href = url;
    }
  }

  async function loadByAjax(url, pushState) {
    var main = document.querySelector('main.flex-1');
    if (!main) {
      window.location.href = url;
      return;
    }

    var currentShell = document.querySelector('[data-account-shell]');
    var currentContent = currentShell ? currentShell.querySelector('[data-account-content]') : null;

    if (activeController) {
      activeController.abort();
    }

    activeController = new AbortController();
    latestRequestId += 1;
    var requestId = latestRequestId;

    if (htmlCache.has(url)) {
      if (pushState) {
        window.history.pushState(null, '', url);
      }
      applyHtml(htmlCache.get(url), url);
      return;
    }

    main.classList.add('ajax-nav-loading');
    if (currentShell && currentContent) {
      setShellLoading(currentShell, currentContent, true);
    }

    try {
      const [response] = await Promise.all([
        fetch(url, {
          signal: activeController.signal,
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-Ajax-Nav': 'true'
          }
        }),
        new Promise(resolve => setTimeout(resolve, 2000))
      ]);
      if (!response.ok) throw new Error('Network error');
      
      const html = await response.text();
      if (requestId !== latestRequestId) return;
      
      htmlCache.set(url, html);
      
      if (pushState) {
        window.history.pushState(null, '', url);
      }
      applyHtml(html, url);
    } catch(e) {
      if (e.name === 'AbortError') return;
      if (requestId !== latestRequestId) return;
      window.location.href = url;
    } finally {
      if (requestId === latestRequestId) {
        main.classList.remove('ajax-nav-loading');
        if (currentShell && currentContent) {
          setShellLoading(currentShell, currentContent, false);
        }
      }
    }
  }

  document.addEventListener('click', function (event) {
    var link = event.target.closest('a[data-ajax-nav]');
    if (!shouldHandle(link, event)) return;

    event.preventDefault();
    var targetUrl = new URL(link.getAttribute('href'), window.location.origin);
    if (targetUrl.href === window.location.href) return;
    loadByAjax(targetUrl.href, true);
  });

  window.addEventListener('popstate', function (event) {
    if (window.location.hash) return;
    loadByAjax(window.location.href, false);
  });
})();
