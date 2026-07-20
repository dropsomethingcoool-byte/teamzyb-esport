/* ============================================
   ZYB ESPORT - Main JavaScript
   ============================================ */

document.addEventListener('DOMContentLoaded', () => {

  // ---- Mobile Navigation ----
  const hamburger = document.querySelector('.hamburger');
  const navLinks = document.querySelector('.nav-links');

  if (hamburger && navLinks) {
    hamburger.addEventListener('click', () => {
      hamburger.classList.toggle('active');
      navLinks.classList.toggle('active');
    });
    navLinks.querySelectorAll('a').forEach(link => {
      link.addEventListener('click', () => {
        hamburger.classList.remove('active');
        navLinks.classList.remove('active');
      });
    });
  }

  // ---- Scroll Fade-in Animations ----
  const fadeElements = document.querySelectorAll('.fade-in');
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry, index) => {
      if (entry.isIntersecting) {
        setTimeout(() => { entry.target.classList.add('visible'); }, index * 80);
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });
  fadeElements.forEach(el => observer.observe(el));

  // ---- Tab System ----
  const tabBtns = document.querySelectorAll('.tab-btn[data-tab]');
  const tabContents = document.querySelectorAll('.tab-content');
  tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab;
      tabBtns.forEach(b => b.classList.remove('active'));
      tabContents.forEach(c => c.classList.remove('active'));
      btn.classList.add('active');
      const target = document.getElementById('tab-' + tab);
      if (target) {
        target.classList.add('active');
        target.querySelectorAll('.fade-in:not(.visible)').forEach(el => observer.observe(el));
      }
    });
  });

  // ---- Blog Category Filter ----
  const filterBtns = document.querySelectorAll('.tab-btn[data-filter]');
  const blogCards = document.querySelectorAll('.blog-card[data-category]');
  filterBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const filter = btn.dataset.filter;
      filterBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      blogCards.forEach(card => {
        if (filter === 'all' || card.dataset.category === filter) {
          card.style.display = '';
          card.classList.remove('visible');
          requestAnimationFrame(() => observer.observe(card));
        } else {
          card.style.display = 'none';
        }
      });
    });
  });

  // ---- Navbar scroll effect ----
  const navbar = document.querySelector('.navbar');
  window.addEventListener('scroll', () => {
    if (window.pageYOffset > 50) {
      navbar.style.background = 'rgba(10, 10, 15, 0.98)';
      navbar.style.boxShadow = '0 2px 20px rgba(0, 0, 0, 0.3)';
    } else {
      navbar.style.background = 'rgba(10, 10, 15, 0.92)';
      navbar.style.boxShadow = 'none';
    }
  });

  // ---- Team Data ----
  window.ZYB_DATA = {
    team: { name: 'ZYB Esport', tag: 'ZYB', league: 'LFL Summer 2026', wins: 0, losses: 0 },
    players: [
      { ign: 'Adam', name: 'Adam Maanane', role: 'Top', twitch: 'ricadam_lol', nationality: 'FR' },
      { ign: 'Manaty', name: 'Stéphane Dimier', role: 'Jungle', twitch: 'manatylol', nationality: 'FR' },
      { ign: 'Saken', name: 'Lucas Fayard', role: 'Mid', twitch: 'saken_lol', nationality: 'FR' },
      { ign: 'Jezu', name: 'Jean Massol', role: 'ADC', twitch: 'jezu_lol', twitter: 'Jezu_lol', nationality: 'FR' },
      { ign: 'Riippp', name: 'Arnaud Mesmin', role: 'Support', twitter: 'Riippp3', nationality: 'FR' },
      { ign: 'Nisqy', name: 'Yasin Dincer', role: 'Coach', twitch: 'nisqyy', twitter: 'Nisqy', nationality: 'BE' }
    ],
    socials: { twitter: 'https://x.com/ZYB_Esport', twitch: 'https://twitch.tv/zyblol' },
    broadcast: { channel: 'otplol_', url: 'https://www.twitch.tv/otplol_' }
  };

  // ---- Live Twitch : détection (decapi.me), bandeau site-wide + modale de visionnage ----
  (function () {
    var PARENT = 'teamzyb-esport.lol';
    var TTL = 180000; // cache 3 min par session
    var STREAMERS = [
      { name: 'Nisqy', ch: 'nisqyy' },
      { name: 'Adam', ch: 'ricadam_lol' },
      { name: 'Manaty', ch: 'manatylol' },
      { name: 'Saken', ch: 'saken_lol' },
      { name: 'Jezu', ch: 'jezu_lol' },
      { name: 'ZYB', ch: 'zyblol' },
      { name: 'LFL (OTP)', ch: 'otplol_' }
    ];

    function closeWatch() {
      var ov = document.getElementById('zyb-watch');
      if (ov) { ov.classList.remove('open'); ov.querySelector('.watch-frame').innerHTML = ''; }
      document.body.style.overflow = '';
    }
    function openWatch(ch, name) {
      var ov = document.getElementById('zyb-watch');
      if (!ov) {
        ov = document.createElement('div');
        ov.id = 'zyb-watch';
        ov.className = 'watch-overlay';
        ov.innerHTML = '<div class="watch-box"><div class="watch-head"><span class="watch-title"></span><button class="watch-close" aria-label="Fermer le lecteur">✕</button></div><div class="watch-frame"></div></div>';
        document.body.appendChild(ov);
        ov.addEventListener('click', function (e) { if (e.target === ov) closeWatch(); });
        ov.querySelector('.watch-close').addEventListener('click', closeWatch);
        document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeWatch(); });
      }
      ov.querySelector('.watch-title').innerHTML = '<span class="live-bar-dot"></span>' + name + ' — en direct';
      ov.querySelector('.watch-frame').innerHTML = '<iframe src="https://player.twitch.tv/?channel=' + ch + '&parent=' + PARENT + '&autoplay=true" allowfullscreen frameborder="0" scrolling="no"></iframe>';
      ov.classList.add('open');
      document.body.style.overflow = 'hidden';
    }
    window.zybOpenWatch = openWatch;

    function isLive(text) {
      return /(second|minute|hour|day)/i.test(text) && !/(offline|error|unable|not found|no user|banned|invalid)/i.test(text);
    }
    function checkOne(s) {
      var key = 'zyblive_' + s.ch;
      try {
        var cached = JSON.parse(sessionStorage.getItem(key) || 'null');
        if (cached && (Date.now() - cached.t) < TTL) return Promise.resolve(cached.live ? s : null);
      } catch (e) {}
      return fetch('https://decapi.me/twitch/uptime/' + s.ch, { cache: 'no-store' })
        .then(function (r) { return r.text(); })
        .then(function (t) {
          var live = isLive(t);
          try { sessionStorage.setItem(key, JSON.stringify({ t: Date.now(), live: live })); } catch (e) {}
          return live ? s : null;
        })
        .catch(function () { return null; });
    }
    function renderBanner(live) {
      if (!live.length || document.querySelector('.live-bar')) return;
      var bar = document.createElement('div');
      bar.className = 'live-bar';
      var chips = live.map(function (s) {
        return '<button class="live-chip" data-ch="' + s.ch + '" data-name="' + s.name + '">▶ ' + s.name + '</button>';
      }).join('');
      bar.innerHTML = '<div class="live-bar-inner"><span class="live-bar-dot"></span><strong>EN DIRECT</strong>' + chips + '</div><button class="live-bar-close" aria-label="Fermer le bandeau">✕</button>';
      document.body.appendChild(bar);
      document.body.classList.add('has-live-bar');
      bar.querySelectorAll('.live-chip').forEach(function (b) {
        b.addEventListener('click', function () { openWatch(b.getAttribute('data-ch'), b.getAttribute('data-name')); });
      });
      bar.querySelector('.live-bar-close').addEventListener('click', function () {
        bar.remove(); document.body.classList.remove('has-live-bar');
      });
    }

    // Boutons "regarder sur le site" présents dans le HTML (embeds de page) : data-watch="channel|Nom"
    document.querySelectorAll('[data-watch]').forEach(function (el) {
      el.addEventListener('click', function (e) {
        e.preventDefault();
        var parts = (el.getAttribute('data-watch') || '').split('|');
        openWatch(parts[0], parts[1] || 'ZYB');
      });
    });

    Promise.all(STREAMERS.map(checkOne)).then(function (res) {
      renderBanner(res.filter(Boolean));
    });
  })();

});
