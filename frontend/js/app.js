/**
 * AI Documentation Intelligence Platform
 * Main Application Controller
 * Handles navigation, theme toggling, API communication, and toast notifications.
 */

const API_BASE = 'http://localhost:7000';

// ──────────────────────────────────────────────
// Navigation
// ──────────────────────────────────────────────

const navItems = document.querySelectorAll('.nav-item[data-page]');
const pages = document.querySelectorAll('.page');

function navigateTo(pageId) {
    pages.forEach(p => p.classList.remove('active'));
    navItems.forEach(n => n.classList.remove('active'));

    const page = document.getElementById(`page-${pageId}`);
    const nav = document.querySelector(`.nav-item[data-page="${pageId}"]`);

    if (page) page.classList.add('active');
    if (nav) nav.classList.add('active');

    // Trigger page-specific init
    if (pageId === 'analytics') loadAnalytics();
    if (pageId === 'chat') loadChatSuggestions();
}

navItems.forEach(item => {
    item.addEventListener('click', (e) => {
        e.preventDefault();
        const pageId = item.dataset.page;
        navigateTo(pageId);
    });
});

// ──────────────────────────────────────────────
// Theme Toggle
// ──────────────────────────────────────────────

const themeToggle = document.getElementById('themeToggle');
const html = document.documentElement;

function toggleTheme() {
    const current = html.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
}

themeToggle.addEventListener('click', toggleTheme);

// Load saved theme
const savedTheme = localStorage.getItem('theme') || 'dark';
html.setAttribute('data-theme', savedTheme);

// ──────────────────────────────────────────────
// API Helper
// ──────────────────────────────────────────────

async function apiCall(endpoint, method = 'GET', body = null) {
    const options = {
        method,
        headers: { 'Content-Type': 'application/json' },
    };

    if (body) options.body = JSON.stringify(body);

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, options);
        if (!response.ok) {
            throw new Error(`API error: ${response.status}`);
        }
        return await response.json();
    } catch (error) {
        console.error(`API call failed: ${endpoint}`, error);
        throw error;
    }
}

// ──────────────────────────────────────────────
// Toast Notifications
// ──────────────────────────────────────────────

const toastContainer = document.getElementById('toastContainer');

function showToast(message, type = 'info', duration = 4000) {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const icons = {
        success: '✅',
        error: '❌',
        info: 'ℹ️',
    };

    toast.innerHTML = `<span>${icons[type] || 'ℹ️'}</span><span>${message}</span>`;
    toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast-exit');
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

// ──────────────────────────────────────────────
// System Status Check
// ──────────────────────────────────────────────

async function checkSystemStatus() {
    try {
        const data = await apiCall('/');
        document.getElementById('systemStatus').textContent = 'System Online';
        document.getElementById('docCount').textContent = data.documents_indexed || 0;

        // Update analytics metric too
        const docsMetric = document.getElementById('metricDocsIndexed');
        if (docsMetric) docsMetric.textContent = data.documents_indexed || 0;
    } catch {
        document.getElementById('systemStatus').textContent = 'Connecting...';
    }
}

// ──────────────────────────────────────────────
// Quick Search Chips
// ──────────────────────────────────────────────

document.querySelectorAll('.quick-search-chip').forEach(chip => {
    chip.addEventListener('click', () => {
        const query = chip.dataset.query;
        document.getElementById('searchInput').value = query;
        performSearch(query);
    });
});

// ──────────────────────────────────────────────
// Markdown Renderer
// ──────────────────────────────────────────────

function renderMarkdown(text) {
    if (typeof marked !== 'undefined') {
        marked.setOptions({
            breaks: true,
            gfm: true,
            sanitize: false,
        });
        return marked.parse(text);
    }
    // Basic fallback
    return text
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
        .replace(/`(.*?)`/g, '<code>$1</code>')
        .replace(/\n/g, '<br>');
}

// ──────────────────────────────────────────────
// Initialize
// ──────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
    checkSystemStatus();
    // Refresh status every 30 seconds
    setInterval(checkSystemStatus, 30000);
});
