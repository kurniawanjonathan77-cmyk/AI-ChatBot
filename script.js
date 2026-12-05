import { deteksiIntent } from './src/dialog.js';

document.addEventListener('DOMContentLoaded', () => {
  const chatContainer = document.querySelector('.chat-container');
  const messages = document.querySelector('.messages');
  const inputForm = document.querySelector('.input-form');
  const inputField = document.querySelector('.input-form input');
  const sendBtn = document.querySelector('.input-form button');

  // Load intent list from server for reference
  async function loadIntents() {
    try {
      const res = await fetch('/api/intents');
      if (res.ok) {
        const data = await res.json();
        renderIntentList(data.intents);
      }
    } catch (e) {
      console.error('Gagal load intent list', e);
    }
  }

  // Render daftar intent di sidebar
  function renderIntentList(intents) {
    const sidebar = document.getElementById('intent-sidebar');
    if (!sidebar) return;
    let html = '<h3>Daftar Intent (17)</h3><ul>';
    intents.forEach(i => {
      html += `<li><span class="tag" data-intent="${i.intent_id}">${i.intent_id}</span>: ${i.contoh_kalimat ? i.contoh_kalimat.length + ' contoh' : 'tanpa contoh'}</li>`;
    });
    html += '</ul>';
    sidebar.innerHTML = html;

    // Add click handlers
    document.querySelectorAll('.tag').forEach(tag => {
      tag.addEventListener('click', () => {
        const intentId = tag.getAttribute('data-intent');
        inputField.value = '';
        sendBtn.click();
      });
    });
  }

  // Tampilkan detail intent
  function showIntentDetail(intentId) {
    const detailDiv = document.createElement('div');
    detailDiv.className = 'intent-detail';
    detailDiv.innerHTML = `
      <h3>Intent: ${intentId}</h3>
      <p>Silakan ketik kalimat untuk diuji.</p>
    `;
    const existing = document.querySelector('.intent-detail');
    if (existing) existing.remove();
    messages.appendChild(detailDiv);
    messages.scrollTop = messages.scrollHeight;
  }

  // Buat pesan UI
  function createMessage(text, isUser) {
    const div = document.createElement('div');
    div.className = `message ${isUser ? 'user' : 'bot'}`;
    div.innerHTML = `<div class="message-text">${escapeHtml(text)}</div>`;
    return div;
  }

  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  // Scroll ke bawah
  function scrollToBottom() {
    messages.scrollTop = messages.scrollHeight;
  }

  // Kirim pesan
  async function sendMessage() {
    const text = inputField.value.trim();
    if (!text) return;

    // Tambahkan pesan user
    const userMsg = createMessage(text, true);
    messages.appendChild(userMsg);
    scrollToBottom();

    // Bersihkan input
    inputField.value = '';

    // Kirim ke server
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text })
      });

      if (res.ok) {
        const data = await res.json();
        // Tampilkan jawaban bot
        const botMsg = createMessage(data.response, false);
        messages.appendChild(botMsg);
        scrollToBottom();

        // Jika ada analisis risiko, tampilkan
        if (data.risk_analysis) {
          showRiskAnalysis(data.risk_analysis);
        }

        // Jika ada intent terdeteksi, tampilkan detail
        if (data.intent) {
          showIntentDetail(data.intent);
        }
      } else {
        const err = await res.text();
        messages.appendChild(createMessage(`Error: ${err}`, false));
        scrollToBottom();
      }
    } catch (e) {
      messages.appendChild(createMessage('Error koneksi', false));
      scrollToBottom();
    }
  }

  // Tampilkan analisis risiko
  function showRiskAnalysis(analysis) {
    const div = document.createElement('div');
    div.className = 'risk-analysis';
    div.innerHTML = `
      <h3>🚨 Analisis Risiko</h3>
      <p>${analysis}</p>
    `;
    const existing = document.querySelector('.risk-analysis');
    if (existing) existing.remove();
    messages.appendChild(div);
    scrollToBottom();
  }

  // Event listeners
  sendBtn.addEventListener('click', sendMessage);

  inputField.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
      sendMessage();
    }
  });

  // Load intents saat load
  loadIntents();
});