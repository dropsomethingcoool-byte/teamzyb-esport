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
    team: { name: 'ZYB Esport', tag: 'ZYB', league: 'LFL Spring 2026', wins: 0, losses: 0 },
    players: [
      { ign: 'Wao', name: 'Wao Dai', role: 'Top', twitch: 'waolol', twitter: 'Waolol', nationality: 'FR' },
      { ign: 'Manaty', name: 'Stéphane Dimier', role: 'Jungle', twitch: 'manatylol', nationality: 'FR' },
      { ign: 'Nisqy', name: 'Yasin Dincer', role: 'Mid', twitch: 'nisqyy', twitter: 'Nisqy', nationality: 'BE' },
      { ign: 'Jezu', name: 'Jean Massol', role: 'ADC', twitch: 'jezu_lol', twitter: 'Jezu_lol', nationality: 'FR' },
      { ign: 'Riippp', name: 'Arnaud Mesmin', role: 'Support', twitter: 'Riippp3', nationality: 'FR' }
    ],
    socials: { twitter: 'https://x.com/ZYB_Esport', twitch: 'https://twitch.tv/zyblol' },
    broadcast: { channel: 'otplol_', url: 'https://www.twitch.tv/otplol_' }
  };

});
