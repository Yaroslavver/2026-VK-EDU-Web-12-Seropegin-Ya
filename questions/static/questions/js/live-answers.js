(() => {
  const section = document.getElementById('answers');
  const list = section.querySelector('[data-answer-list]');
  const notice = section.querySelector('[data-new-answer-alert]');
  const latest = new Set();
  let request;

  async function refreshAnswers() {
    request?.abort();
    const controller = new AbortController();
    request = controller;
    const url = new URL(section.dataset.answersUrl, location.origin);
    for (const id of latest) url.searchParams.append('new', id);

    try {
      const result = await fetch(url, { signal: controller.signal });
      if (!result.ok) throw new Error('Unable to refresh answers');
      const html = await result.text();
      if (!controller.signal.aborted) {
        list.innerHTML = html;
        notice.hidden = true;
      }
    } catch (error) {
      if (error.name !== 'AbortError') notice.hidden = false;
    }
  }

  const client = new Centrifuge(section.dataset.wsUrl, {
    async getToken() {
      const result = await fetch(section.dataset.tokenUrl);
      if (!result.ok) throw new Error('Unable to get a connection token');
      return (await result.json()).token;
    },
  });
  const subscription = client.newSubscription(section.dataset.channel);
  subscription.on('publication', ({ data }) => {
    if (section.dataset.page !== '1') {
      notice.hidden = false;
      return;
    }
    if (latest.has(data.answer_id)) return;
    latest.add(data.answer_id);
    if (latest.size > 10) latest.delete(latest.values().next().value);
    refreshAnswers();
  });
  let alreadySubscribed = false;
  subscription.on('subscribed', ({ recovered }) => {
    if (alreadySubscribed && !recovered && section.dataset.page === '1') refreshAnswers();
    alreadySubscribed = true;
  });
  subscription.subscribe();
  client.connect();
})();
