(() => {
  const form = document.querySelector('[data-search-url]');
  const input = form.elements.q;
  const menu = document.getElementById(input.getAttribute('aria-controls'));
  let timer;
  let request;

  function closeMenu() {
    menu.classList.remove('show');
    input.setAttribute('aria-expanded', 'false');
  }

  function cancelSearch() {
    clearTimeout(timer);
    request?.abort();
    closeMenu();
  }

  function showResults(results) {
    const items = results.map(({ title, url }) => {
      const link = document.createElement('a');
      link.className = 'dropdown-item text-wrap';
      link.href = url;
      link.textContent = title;
      return link;
    });
    if (!items.length) {
      const message = document.createElement('span');
      message.className = 'dropdown-item-text';
      message.setAttribute('role', 'status');
      message.textContent = 'Ничего не найдено';
      items.push(message);
    }
    menu.replaceChildren(...items);
    menu.classList.add('show');
    input.setAttribute('aria-expanded', 'true');
  }

  async function loadResults(query) {
    const url = new URL(form.dataset.searchUrl, window.location.origin);
    url.searchParams.set('q', query);
    const controller = new AbortController();
    request = controller;
    try {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) return;
      const { results } = await response.json();
      if (!controller.signal.aborted && form.contains(document.activeElement)) showResults(results);
    } catch (error) {
      if (error.name !== 'AbortError') closeMenu();
    }
  }

  input.addEventListener('input', () => {
    cancelSearch();
    const query = input.value.trim();
    if (query.length >= 2) timer = setTimeout(() => loadResults(query), 300);
  });

  form.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      cancelSearch();
      input.focus();
    } else if (event.key === 'ArrowDown' && event.target === input && menu.classList.contains('show')) {
      event.preventDefault();
      menu.querySelector('a')?.focus();
    }
  });

  form.addEventListener('focusout', (event) => {
    if (!form.contains(event.relatedTarget)) cancelSearch();
  });
})();
