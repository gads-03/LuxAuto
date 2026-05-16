(function () {
  const root = document.querySelector('[data-ai-chat]');
  if (!root) return;

  const toggle = root.querySelector('[data-ai-chat-toggle]');
  const panel = root.querySelector('[data-ai-chat-panel]');
  const close = root.querySelector('[data-ai-chat-close]');
  const form = root.querySelector('[data-ai-chat-form]');
  const input = root.querySelector('[data-ai-chat-input]');
  const messages = root.querySelector('[data-ai-chat-messages]');
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';

  function setOpen(isOpen) {
    root.classList.toggle('is-open', isOpen);
    toggle.setAttribute('aria-expanded', String(isOpen));
    panel.setAttribute('aria-hidden', String(!isOpen));
    if (isOpen) setTimeout(() => input.focus(), 80);
  }

  function addMessage(role, text) {
    const bubble = document.createElement('div');
    bubble.className = `ai-chat-message ai-chat-message-${role}`;
    bubble.textContent = text;
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
    return bubble;
  }

  function addLoading() {
    const bubble = addMessage('assistant', 'Thinking...');
    bubble.classList.add('is-loading');
    return bubble;
  }

  async function sendMessage(text) {
    addMessage('user', text);
    const loading = addLoading();

    try {
      const response = await fetch('/ai-chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken
        },
        body: JSON.stringify({ message: text })
      });

      const data = await response.json().catch(() => ({}));
      loading.remove();

      if (!response.ok) {
        addMessage('assistant', data.reply || 'I could not reach the assistant right now. Please try again.');
        return;
      }

      addMessage('assistant', data.reply || 'I did not receive a clear answer. Please try asking another way.');
    } catch (error) {
      loading.remove();
      addMessage('assistant', 'The assistant is not available right now. Please check that Flask and Ollama are running.');
    }
  }

  toggle.addEventListener('click', () => setOpen(!root.classList.contains('is-open')));
  close.addEventListener('click', () => setOpen(false));

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    sendMessage(text);
  });

  root.querySelectorAll('[data-ai-chat-suggestion]').forEach((button) => {
    button.addEventListener('click', () => {
      const text = button.getAttribute('data-ai-chat-suggestion') || button.textContent;
      setOpen(true);
      sendMessage(text.trim());
    });
  });
})();
