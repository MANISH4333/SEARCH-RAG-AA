/**
 * Upload Module
 * Handles drag and drop file uploads for PDFs, document management,
 * and chat with uploaded documents.
 */

// ──────────────────────────────────────────────
// State Management
// ──────────────────────────────────────────────

const uploadedDocuments = [];
let currentDocument = null;
let documentChatHistory = [];

// ──────────────────────────────────────────────
// DOM Elements
// ──────────────────────────────────────────────

const dropzone = document.getElementById('uploadDropzone');
const fileInput = document.getElementById('fileInput');
const uploadProgress = document.getElementById('uploadProgress');
const documentList = document.getElementById('documentList');
const docStatus = document.getElementById('docStatus');
const chatDocMessages = document.getElementById('chatDocMessages');
const chatDocInputArea = document.getElementById('chatDocInputArea');
const chatDocInput = document.getElementById('chatDocInput');
const chatDocSendBtn = document.getElementById('chatDocSendBtn');

// ──────────────────────────────────────────────
// Drag and Drop Events
// ──────────────────────────────────────────────

if (dropzone) {
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, preventDefaults, false);
    });

    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, highlight, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, unhighlight, false);
    });

    dropzone.addEventListener('drop', handleDrop, false);

    // Click to upload
    dropzone.addEventListener('click', (e) => {
        if (e.target.tagName !== 'BUTTON') {
            fileInput.click();
        }
    });

    fileInput.addEventListener('change', function () {
        handleFiles(this.files);
    });
}

// Chat send button
if (chatDocSendBtn) {
    chatDocSendBtn.addEventListener('click', sendDocumentChatMessage);
}

if (chatDocInput) {
    chatDocInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendDocumentChatMessage();
        }
    });

    // Auto-resize textarea
    chatDocInput.addEventListener('input', function () {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 120) + 'px';
    });
}

function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}

function highlight(e) {
    dropzone.classList.add('dragover');
}

function unhighlight(e) {
    dropzone.classList.remove('dragover');
}

function handleDrop(e) {
    unhighlight(e);
    const dt = e.dataTransfer;
    const files = dt.files;
    handleFiles(files);
}

// ──────────────────────────────────────────────
// File Upload Logic
// ──────────────────────────────────────────────

function handleFiles(files) {
    if (files.length === 0) return;

    const file = files[0];

    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
        showToast('Only PDF files are supported', 'error');
        return;
    }

    uploadFile(file);
}

async function uploadFile(file) {
    // Show progress UI
    const dropzoneContent = dropzone.querySelector('.upload-icon, .dropzone-text, .dropzone-subtext, .btn-secondary');
    if (dropzoneContent) dropzoneContent.style.display = 'none';
    uploadProgress.style.display = 'block';

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || 'Upload failed');
        }

        // Add to documents list
        const docEntry = {
            id: Date.now(),
            name: file.name,
            size: formatFileSize(file.size),
            chunks: data.chunks_added || 0,
            uploadedAt: new Date().toLocaleDateString()
        };

        uploadedDocuments.push(docEntry);
        renderDocumentList();
        selectDocument(docEntry);

        // Success UI
        uploadProgress.style.display = 'none';
        showToast('Document successfully processed and indexed', 'success');

        // Reset dropzone
        resetDropzone();

    } catch (error) {
        console.error('Upload Error:', error);

        uploadProgress.style.display = 'none';
        showToast('Failed to upload document: ' + (error.message || 'Unknown error'), 'error');

        // Reset dropzone
        resetDropzone();
    }
}

function resetDropzone() {
    const dropzoneContent = dropzone.querySelectorAll('.upload-icon, .dropzone-text, .dropzone-subtext, .btn-secondary');
    dropzoneContent.forEach(el => el.style.display = '');
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// ──────────────────────────────────────────────
// Document List Management
// ──────────────────────────────────────────────

function renderDocumentList() {
    if (uploadedDocuments.length === 0) {
        documentList.innerHTML = `
            <div class="document-item empty-docs">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.4">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                </svg>
                <span>No documents uploaded yet</span>
            </div>
        `;
        return;
    }

    documentList.innerHTML = uploadedDocuments.map(doc => `
        <div class="document-item ${currentDocument && currentDocument.id === doc.id ? 'active' : ''}" 
             data-doc-id="${doc.id}">
            <div class="document-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                    <polyline points="14 2 14 8 20 8"></polyline>
                </svg>
            </div>
            <div class="document-info">
                <div class="document-name">${doc.name}</div>
                <div class="document-meta">${doc.size} • ${doc.chunks} sections</div>
            </div>
            <div class="document-actions">
                <button class="doc-action-btn delete" title="Remove document" data-action="delete" data-doc-id="${doc.id}">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="3 6 5 6 21 6"></polyline>
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                    </svg>
                </button>
            </div>
        </div>
    `).join('');

    // Add click handlers
    documentList.querySelectorAll('.document-item:not(.empty-docs)').forEach(item => {
        item.addEventListener('click', (e) => {
            if (e.target.closest('.doc-action-btn')) return;
            const docId = parseInt(item.dataset.docId);
            const doc = uploadedDocuments.find(d => d.id === docId);
            if (doc) selectDocument(doc);
        });
    });

    // Delete handlers
    documentList.querySelectorAll('.doc-action-btn.delete').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const docId = parseInt(btn.dataset.docId);
            deleteDocument(docId);
        });
    });
}

function selectDocument(doc) {
    currentDocument = doc;
    documentChatHistory = [];

    // Update UI
    docStatus.textContent = doc.name;
    docStatus.style.color = 'var(--success)';
    chatDocInputArea.style.display = 'block';

    // Show chat interface
    chatDocMessages.innerHTML = `
        <div class="chat-message assistant">
            <div class="message-avatar">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                    <path d="M2 17l10 5 10-5"/>
                </svg>
            </div>
            <div class="message-content">
                <p>📄 I've loaded <strong>${doc.name}</strong>. Ask me anything about this document!</p>
                <div class="suggestions">
                    <button class="suggestion-chip" onclick="askDocumentQuestion('Summarize this document')">Summarize</button>
                    <button class="suggestion-chip" onclick="askDocumentQuestion('What are the key points?')">Key points</button>
                    <button class="suggestion-chip" onclick="askDocumentQuestion('What topics are covered?')">Topics</button>
                </div>
            </div>
        </div>
    `;

    renderDocumentList();
}

function deleteDocument(docId) {
    const index = uploadedDocuments.findIndex(d => d.id === docId);
    if (index > -1) {
        uploadedDocuments.splice(index, 1);

        if (currentDocument && currentDocument.id === docId) {
            currentDocument = null;
            documentChatHistory = [];
            docStatus.textContent = 'No document selected';
            docStatus.style.color = '';
            chatDocInputArea.style.display = 'none';
            chatDocMessages.innerHTML = `
                <div class="empty-chat-state">
                    <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.3">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
                    </svg>
                    <p>Upload a document to start chatting</p>
                    <p class="subtext">Ask questions, get summaries, and extract insights from your PDFs</p>
                </div>
            `;
        }

        renderDocumentList();
        showToast('Document removed', 'info');
    }
}

// ──────────────────────────────────────────────
// Document Chat
// ──────────────────────────────────────────────

function sendDocumentChatMessage() {
    const message = chatDocInput.value.trim();
    if (!message || !currentDocument) return;

    // Add user message
    addDocumentChatMessage('user', message);
    chatDocInput.value = '';
    chatDocInput.style.height = 'auto';

    // Call backend API for actual AI response
    callDocumentChatAPI(message);
}

function askDocumentQuestion(question) {
    if (!currentDocument) return;
    chatDocInput.value = question;
    sendDocumentChatMessage();
}

async function callDocumentChatAPI(question) {
    // Show loading state
    const loadingId = addLoadingIndicator();

    try {
        // Use the backend chat endpoint with document context
        const response = await fetch(`${API_BASE}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                query: question,
                session_id: `doc_${currentDocument.id}`,
                top_k: 5
            })
        });

        // Remove loading indicator
        removeLoadingIndicator(loadingId);

        if (!response.ok) {
            throw new Error(`API error: ${response.status}`);
        }

        const data = await response.json();

        // Format and display the response
        let formattedResponse = formatChatResponse(data);

        // Add citations if available
        if (data.citations && data.citations.length > 0) {
            formattedResponse += '\n\n**Sources:**\n' + data.citations.map((cite, i) =>
                `${i + 1}. [${cite.title}](${cite.url})`
            ).join('\n');
        }

        addDocumentChatMessage('assistant', formattedResponse);

    } catch (error) {
        console.error('Chat Error:', error);
        removeLoadingIndicator(loadingId);
        addDocumentChatMessage('assistant',
            `I apologize, but I encountered an error processing your question: ${error.message}. Please try again.`
        );
    }
}

function formatChatResponse(data) {
    // Render markdown in the response
    if (typeof marked !== 'undefined') {
        return marked.parse(data.answer || data.response || 'No response generated.');
    }

    // Basic markdown fallback
    let text = data.answer || data.response || 'No response generated.';
    text = text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/`(.*?)`/g, '<code>$1</code>')
        .replace(/\n/g, '<br>');
    return text;
}

function addLoadingIndicator() {
    const id = 'loading-' + Date.now();
    const loadingDiv = document.createElement('div');
    loadingDiv.id = id;
    loadingDiv.className = 'chat-message assistant loading';
    loadingDiv.innerHTML = `
        <div class="message-avatar">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M12 2L2 7l10 5 10-5-10-5z"/>
                <path d="M2 17l10 5 10-5"/>
            </svg>
        </div>
        <div class="message-content">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    chatDocMessages.appendChild(loadingDiv);
    chatDocMessages.scrollTop = chatDocMessages.scrollHeight;
    return id;
}

function removeLoadingIndicator(id) {
    const loading = document.getElementById(id);
    if (loading) loading.remove();
}

function addDocumentChatMessage(role, content) {
    documentChatHistory.push({ role, content });

    // Remove empty state if present
    const emptyState = chatDocMessages.querySelector('.empty-chat-state');
    if (emptyState) emptyState.remove();

    const messageDiv = document.createElement('div');
    messageDiv.className = `chat-message ${role}`;
    messageDiv.innerHTML = `
        <div class="message-avatar">
            ${role === 'assistant' ?
            '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/></svg>' :
            '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
        }
        </div>
        <div class="message-content">
            <div class="message-text">${content}</div>
        </div>
    `;

    chatDocMessages.appendChild(messageDiv);
    chatDocMessages.scrollTop = chatDocMessages.scrollHeight;
}

// ──────────────────────────────────────────────
// Initialize
// ──────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    renderDocumentList();
});