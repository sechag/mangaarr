/* mobile.js — menu tiroir et confort tactile sur téléphone */
(function () {
  const sidebar = document.getElementById('sidebar');
  if (!sidebar) return;

  const bar = document.createElement('header');
  bar.id = 'mobile-bar';
  bar.innerHTML = '<button type="button" id="mobile-menu-btn" aria-label="Menu" aria-expanded="false">☰</button><span>MangaArr</span>';
  const backdrop = document.createElement('div');
  backdrop.id = 'mobile-backdrop';
  document.body.prepend(bar, backdrop);

  const btn = bar.querySelector('button');
  const setMenu = open => {
    document.body.classList.toggle('menu-open', open);
    btn.setAttribute('aria-expanded', String(open));
  };
  btn.addEventListener('click', () => setMenu(!document.body.classList.contains('menu-open')));
  backdrop.addEventListener('click', () => setMenu(false));
  document.addEventListener('keydown', e => { if (e.key === 'Escape') setMenu(false); });
  sidebar.addEventListener('click', e => {
    if (e.target.closest('.nav-item')) { setMenu(false); window.scrollTo(0, 0); }
  });

  // Libellés des cellules des files d'attente (affichage en cartes)
  const label = () => document.querySelectorAll('.queue-table').forEach(table => {
    const heads = [...table.querySelectorAll('thead th')].map(th => th.textContent.replace(/[↕↑↓▲▼]/g, '').trim());
    table.querySelectorAll('tbody tr').forEach(tr => [...tr.children].forEach((td, i) => {
      if (heads[i] && td.colSpan === 1 && td.dataset.label !== heads[i]) td.dataset.label = heads[i];
    }));
  });
  new MutationObserver(label).observe(document.body, { childList: true, subtree: true });
  label();

  // Découverte : après le choix d'une série, affiche ses releases
  document.addEventListener('click', e => {
    if (!matchMedia('(max-width: 768px)').matches) return;
    if (e.target.closest('.series-list-item:not(.scanning)') && !e.target.closest('input,button,a')) {
      setTimeout(() => document.querySelector('.discover-right')?.scrollIntoView({ behavior: 'smooth' }), 80);
    }
  });
})();
