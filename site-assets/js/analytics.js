/* CarStats.ie | Google Analytics 4 for every page: Consent Mode, own-traffic flag and behaviour events.
   Loaded in <head>, before anything that calls gtag().

   Consent: storage is denied until the visitor presses Accept. The choice is kept in localStorage
   (cookie_consent) and applied again on every later page, so a visit is counted as one visit.
   Own traffic: open any page once with ?internal=1 on each device (?internal=0 switches it off).
   Hits are then sent with traffic_type=internal, which the GA4 "Internal traffic" filter removes.

   Events (all with link_area / filter_* / chart_name where they apply):
     internal_click   link to another page of the site: link_url, link_text, link_area
     outbound_click   link to another website from the page itself: link_url, link_domain, link_text, link_area
     social_click     links to our social profiles and YeS Analytics (header, footer)
     contact_click    email links
     scroll_depth     percent_scrolled 25, 50, 75, 100, once each per page
     filter_use       filter_name, filter_value (typed numbers are never sent)
     csv_download, copy_link, embed_copy   chart_name
   Sent elsewhere: search (search.js), cite (share-tools.js), feedback_submitted (feedback form). */
window.dataLayer = window.dataLayer || [];
function gtag() { dataLayer.push(arguments); }

(function () {
  var ID = 'G-FDGVKJFFD3';
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { v === null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch (e) {} }
  };

  gtag('consent', 'default', {
    analytics_storage: store.get('cookie_consent') === 'granted' ? 'granted' : 'denied',
    ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied'
  });

  var flag = new URLSearchParams(location.search).get('internal');
  if (flag === '1') store.set('cs_internal', '1');
  if (flag === '0') store.set('cs_internal', null);

  var GROUPS = [
    [/^\/$/, 'Home'], [/^\/guides\//, 'Guides'], [/^\/insights\//, 'Insights'], [/^\/reports\//, 'Reports'],
    [/^\/(buying-tools|where-to-buy-a-car|car-check-comparison|car-insurance|motor-tax-calculator)\//, 'Buying tools'],
    [/^\/make\//, 'Makes'], [/^\/county\//, 'Counties'], [/^\/explore\//, 'Explore'],
    [/^\/(new-cars|used-imports|new-vs-used|models|electric|commercial|licensing|vehicle-types|registrations-vs-licensing)\//, 'Dashboards']
  ];
  var group = 'Other';
  GROUPS.some(function (g) { if (g[0].test(location.pathname)) { group = g[1]; return true; } });

  var config = { content_group: group };
  if (store.get('cs_internal') === '1') config.traffic_type = 'internal';
  gtag('js', new Date());
  gtag('config', ID, config);
  var tag = document.createElement('script');
  tag.async = true;
  tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID;
  document.head.appendChild(tag);

  function text(el) {
    var b = el.matches('.rel a, .next-step a, .cs-i') && el.querySelector('b');     // cards: title only
    return (el.getAttribute('aria-label') || (b || el).textContent || '').replace(/\s+/g, ' ').trim().slice(0, 100);
  }
  function send(name, params) { try { gtag('event', name, params); } catch (e) {} }

  var AREAS = [
    ['.next-step', 'next_step'], ['.rel', 'related'], ['.cs-i, .cs-empty', 'search'], ['.breadcrumb', 'breadcrumb'],
    ['footer', 'footer'], ['header, nav', 'menu'], ['.cookie-banner', 'cookie_banner'], ['.st-modal', 'dialog'], ['table', 'table']
  ];
  function area(el) {
    for (var i = 0; i < AREAS.length; i++) if (el.closest(AREAS[i][0])) return AREAS[i][1];
    return 'content';
  }
  function chart(el) {
    var card = el.closest('.cv-card, .ex-card'), h = card && card.querySelector('h2');
    return h && h.childNodes[0] ? h.childNodes[0].textContent.trim().slice(0, 100) : '';
  }

  function onLink(a) {
    var href = a.getAttribute('href') || '';
    if (!href || href.charAt(0) === '#' || /^(javascript|blob|data):/i.test(href)) return;
    var where = area(a);
    if (/^mailto:/i.test(href)) { send('contact_click', { link_area: where }); return; }
    var u; try { u = new URL(href, location.href); } catch (e) { return; }
    if (!/^https?:$/.test(u.protocol)) return;
    var p = { link_url: u.origin + u.pathname, link_text: text(a), link_area: where };
    if (u.hostname === location.hostname) {
      if (u.pathname !== location.pathname) send('internal_click', p);
      return;
    }
    p.link_domain = u.hostname.replace(/^www\./, '');
    send(where === 'footer' || where === 'menu' ? 'social_click' : 'outbound_click', p);
  }

  function onButton(b) {
    var t = text(b);
    if (b.matches('.st-btn')) {
      if (/CSV$/.test((b.textContent || '').trim())) send('csv_download', { chart_name: chart(b) || document.title.slice(0, 100) });
      else if (t === 'Copy link') send('copy_link', {});
    } else if (b.matches('.st-primary') && t === 'Copy code') {
      send('embed_copy', {});
    } else if (b.matches('[role=tab], [data-seg], [data-st]')) {
      send('filter_use', { filter_name: 'tab', filter_value: t });
    }
  }

  // capture phase: the page's own handlers may stop or rebuild the element
  document.addEventListener('click', function (e) {
    var el = e.target.closest && e.target.closest('a[href], button');
    if (!el) return;
    if (el.tagName === 'A') onLink(el); else onButton(el);
  }, true);
  document.addEventListener('auxclick', function (e) {          // middle click opens a new tab
    var a = e.button === 1 && e.target.closest && e.target.closest('a[href]');
    if (a) onLink(a);
  }, true);

  document.addEventListener('change', function (e) {
    var el = e.target;
    if (!el.matches || !el.matches('select, input') || el.closest('[class^="cs-"]') || /search/i.test(el.getAttribute('aria-label') || el.type) || el.closest('form.feedback-form, .feedback-section')) return;
    var name = (el.getAttribute('aria-label') || el.id || el.name || el.tagName).toLowerCase().slice(0, 60);
    var value = '(typed)';
    if (el.tagName === 'SELECT') value = el.selectedOptions[0] ? el.selectedOptions[0].textContent.trim().slice(0, 100) : '';
    else if (el.type === 'checkbox' || el.type === 'radio') value = el.checked ? 'on' : 'off';
    send('filter_use', { filter_name: name, filter_value: value });
  }, true);

  var marks = [25, 50, 75, 100], waiting = false;
  function depth() {
    waiting = false;
    var h = document.documentElement.scrollHeight;
    if (h <= innerHeight + 50) return;
    var pct = (scrollY + innerHeight + 5) / h * 100;
    while (marks.length && pct >= marks[0]) send('scroll_depth', { percent_scrolled: marks.shift() });
  }
  addEventListener('scroll', function () { if (!waiting) { waiting = true; setTimeout(depth, 250); } }, { passive: true });
})();
