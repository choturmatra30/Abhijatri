(function () {
  var theme = 'light', lang = 'bn';
  try {
    theme = localStorage.getItem('abhijatri_theme') === 'dark' ? 'dark' : 'light';
    lang = localStorage.getItem('abhijatri_lang') === 'en' ? 'en' : 'bn';
  } catch (e) {}
  var root = document.documentElement;
  root.classList.remove('light', 'dark');
  root.classList.add(theme);
  root.lang = lang;

  // #233: a guide opened directly asks for its data now, while the app's code downloads; the guide page takes
  // this answer once instead of asking again (src/api/earlyGuide.ts). Same public request the app sends.
  try {
    var guide = /^\/destinations\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\/?$/i.exec(location.pathname);
    if (guide && window.fetch && navigator.onLine !== false) {
      window.__abjEarlyGuide = {
        id: guide[1],
        at: Date.now(),
        response: fetch('/api/v1/destinations/' + guide[1], { headers: { Accept: 'application/json', 'Accept-Language': lang } }),
      };
      // An unused early answer must not show up as an unhandled rejection.
      window.__abjEarlyGuide.response.catch(function () {});
    }
  } catch (e) {}

  // #262: the cost planner opened directly asks for its destination list now, while the app's code downloads; the
  // planner takes this answer once instead of asking again (src/api/earlyPlanner.ts). Same public request the app sends.
  try {
    if (/^\/planner\/?$/.test(location.pathname) && window.fetch && navigator.onLine !== false) {
      window.__abjEarlyPlanner = {
        at: Date.now(),
        response: fetch('/api/v1/planner/destinations', { cache: 'no-cache', headers: { Accept: 'application/json', 'Accept-Language': lang } }),
      };
      window.__abjEarlyPlanner.response.catch(function () {});
    }
  } catch (e) {}

  // #292: every page asks who is signed in once the app has started (GET /auth/session). Ask now instead, so the answer
  // is not stuck behind the app's code and a page's own downloads on a slow link; the app takes it once
  // (src/api/earlySession.ts). The site's own cookies go with it, as with the app's own request.
  try {
    if (window.fetch && navigator.onLine !== false) {
      window.__abjEarlySession = {
        at: Date.now(),
        response: fetch('/api/v1/auth/session', { credentials: 'include', headers: { Accept: 'application/json', 'Accept-Language': lang } }),
      };
      window.__abjEarlySession.response.catch(function () {});

      // #295: on /ledgers, once that answer says a member is signed in, ask for their open ledgers at once instead of
      // after the app's code and the page have loaded. Guests never send it. The ledger list takes the answer once,
      // and only for the same member (src/api/earlyLedgers.ts).
      if (/^\/ledgers\/?$/.test(location.pathname)) {
        window.__abjEarlyLedgers = {
          at: Date.now(),
          answer: window.__abjEarlySession.response
            .then(function (r) { return r.ok ? r.clone().json() : null; })
            .then(function (s) {
              if (!s || !s.authenticated || !s.user) return null;
              var response = fetch('/api/v1/ledgers?state=OPEN', { credentials: 'include', headers: { Accept: 'application/json', 'Accept-Language': lang } });
              response.catch(function () {});
              return { userId: s.user.id, response: response };
            })
            .catch(function () { return null; }),
        };
      }
    }
  } catch (e) {}

  // #233: an address whose page loads on demand fetches that page's code now, beside the app's first file,
  // instead of after it. The build lists the files (vite.config.ts, routePreloads).
  try {
    var path = location.pathname.replace(/\/+$/, '') || '/';
    var lists = document.querySelectorAll('meta[name="abj-preload"]');
    for (var i = 0; i < lists.length; i++) {
      if ((' ' + lists[i].getAttribute('data-paths') + ' ').indexOf(' ' + path + ' ') < 0) continue;
      var files = lists[i].content.split(' ');
      for (var j = 0; j < files.length; j++) {
        var link = document.createElement('link');
        link.rel = 'modulepreload';
        link.crossOrigin = '';
        link.href = files[j];
        document.head.appendChild(link);
      }
    }
  } catch (e) {}
})();
