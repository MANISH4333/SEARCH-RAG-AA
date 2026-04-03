/**
 * Chat Module
 * Handles RAG chat interface, message rendering, suggestions, and sources.
 */

const chatMessages = document.getElementById('chatMessages');
const chatInput = document.getElementById('chatInput');
const chatSendBtn = document.getElementById('chatSendBtn');
const chatClearBtn = document.getElementById('chatClearBtn');
const chatSuggestions = document.getElementById('chatSuggestions');
const chatSourcesList = document.getElementById('chatSourcesList');

const sessionId = 'session_' + Date.now();

// ──────────────────────────────────────────────
// Load Suggestions
// ──────────────────────────────────────────────

async function loadChatSuggestions() {
    try {
        const data = await apiCall('/chat/suggestions');
        if (data.suggestions && chatSuggestions) {
            chatSuggestions.innerHTML = data.suggestions.slice(0, 4).map(s =>
                `<button class="suggestion-chip" onclick="sendChatMessage('${s.replace(/'/g, "\\'")}')">${s}</button>`
            ).join('');
        }
    } catch {
        // Use defaults
        const defaults = [
            "What is Automation Anywhere?",
            "How to create a bot?",
            "Explain Control Room",
            "Error handling best practices"
        ];
        if (chatSuggestions) {
            chatSuggestions.innerHTML = defaults.map(s =>
                `<button class="suggestion-chip" onclick="sendChatMessage('${s}')">${s}</button>`
            ).join('');
        }
    }
}

// ──────────────────────────────────────────────
// Send Message
// ──────────────────────────────────────────────

async function sendChatMessage(query) {
    if (!query || !query.trim()) return;

    const message = query.trim();
    chatInput.value = '';
    autoResizeTextarea();

    // Add user message
    appendMessage('user', message);

    // Show typing indicator
    const typingId = showTypingIndicator();

    try {
        const data = await apiCall('/chat', 'POST', {
            query: message,
            session_id: sessionId,
            top_k: 5
        });

        // Remove typing indicator
        removeTypingIndicator(typingId);

        // Add assistant message
        appendMessage('assistant', data.answer, data.follow_up_questions);

        // Update sources panel
        updateSources(data.citations);

    } catch (error) {
        removeTypingIndicator(typingId);
        appendMessage('assistant', '⚠️ Sorry, I encountered an error. Please make sure the backend server is running and try again.');
        showToast('Chat error. Is the backend running?', 'error');
    }
}

// ──────────────────────────────────────────────
// Message Rendering
// ──────────────────────────────────────────────

function appendMessage(role, content, followUps = []) {
    const div = document.createElement('div');
    div.className = `chat-message ${role}`;

    const avatarSvg = role === 'assistant'
        ? '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/></svg>'
        : '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>';

    let messageHtml = '';
    if (role === 'assistant') {
        messageHtml = renderMarkdown(content);
    } else {
        messageHtml = `<p>${escapeHtml(content)}</p>`;
    }

    // Follow-up suggestions
    let followUpHtml = '';
    if (followUps && followUps.length > 0) {
        followUpHtml = `
            <div class="suggestions" style="margin-top: 12px;">
                ${followUps.map(q => 
                    `<button class="suggestion-chip" onclick="sendChatMessage('${q.replace(/'/g, "\\'")}')">${q}</button>`
                ).join('')}
            </div>
        `;
    }

    div.innerHTML = `
        <div class="message-avatar">${avatarSvg}</div>
        <div class="message-content">
            ${messageHtml}
            ${followUpHtml}
        </div>
    `;

    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// ──────────────────────────────────────────────
// Typing Indicator
// ──────────────────────────────────────────────

function showTypingIndicator() {
    const id = 'typing_' + Date.now();
    const div = document.createElement('div');
    div.className = 'chat-message assistant';
    div.id = id;
    div.innerHTML = `
        <div class="message-avatar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/></svg>
        </div>
        <div class="message-content">
            <div class="pulse-loader" style="padding: 8px 0;">
                <div class="pulse-ring"></div>
                <div class="pulse-ring"></div>
                <div class="pulse-ring"></div>
            </div>
        </div>
    `;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

// ──────────────────────────────────────────────
// Sources Panel
// ──────────────────────────────────────────────

function updateSources(citations) {
    if (!citations || citations.length === 0) {
        chatSourcesList.innerHTML = '<div class="sources-empty"><p>No sources for this response</p></div>';
        return;
    }

    chatSourcesList.innerHTML = citations.map(source => `
        <div class="source-card" onclick="${source.url ? `window.open('${source.url}', '_blank')` : ''}">
            <div class="source-title">${escapeHtml(source.title)}</div>
            <div class="source-relevance">Relevance: ${(source.relevance * 100).toFixed(0)}%</div>
            <div class="source-snippet">${escapeHtml(source.snippet)}</div>
        </div>
    `).join('');
}

// ──────────────────────────────────────────────
// Auto-resize Textarea
// ──────────────────────────────────────────────

function autoResizeTextarea() {
    chatInput.style.height = 'auto';
    chatInput.style.height = Math.min(chatInput.scrollHeight, 120) + 'px';
}

chatInput.addEventListener('input', autoResizeTextarea);

// ──────────────────────────────────────────────
// Event Listeners
// ──────────────────────────────────────────────

chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendChatMessage(chatInput.value);
    }
});

chatSendBtn.addEventListener('click', () => sendChatMessage(chatInput.value));

chatClearBtn.addEventListener('click', async () => {
    try {
        await apiCall(`/chat/history/${sessionId}`, 'DELETE');
    } catch { /* ok */ }

    // Clear messages except welcome
    const messages = chatMessages.querySelectorAll('.chat-message');
    messages.forEach((msg, i) => {
        if (i > 0) msg.remove();
    });

    chatSourcesList.innerHTML = '<div class="sources-empty"><p>Sources will appear here when you ask a question</p></div>';
    showToast('Chat history cleared', 'info', 2000);
});

// Escape HTML helper (reusing from search.js but safe to redefine)
function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}
