/**
 * Search Module
 * Handles hybrid search, result rendering, and explainable scoring.
 */

const searchInput = document.getElementById('searchInput');
const searchSubmit = document.getElementById('searchSubmit');
const searchEmptyState = document.getElementById('searchEmptyState');
const resultsContainer = document.getElementById('resultsContainer');
const resultsList = document.getElementById('resultsList');
const resultsCount = document.getElementById('resultsCount');
const resultsTime = document.getElementById('resultsTime');
const searchLoading = document.getElementById('searchLoading');
const filterChips = document.querySelectorAll('.filter-chip');

let currentResults = [];

// ──────────────────────────────────────────────
// Search Execution
// ──────────────────────────────────────────────

async function performSearch(query) {
    if (!query || !query.trim()) return;

    // Show loading
    searchEmptyState.style.display = 'none';
    resultsContainer.style.display = 'none';
    searchLoading.style.display = 'block';

    const startTime = performance.now();

    try {
        const data = await apiCall('/search', 'POST', {
            query: query.trim(),
            top_k: 10,
            semantic_weight: 0.6,
            keyword_weight: 0.4
        });

        const elapsed = Math.round(performance.now() - startTime);

        currentResults = data.results || [];
        renderResults(currentResults, query, elapsed, data.query_classification);

    } catch (error) {
        searchLoading.style.display = 'none';
        showToast('Search failed. Is the backend running?', 'error');
        searchEmptyState.style.display = 'block';
    }
}

// ──────────────────────────────────────────────
// Result Rendering
// ──────────────────────────────────────────────

function renderResults(results, query, elapsed, classification) {
    searchLoading.style.display = 'none';

    if (results.length === 0) {
        resultsContainer.style.display = 'block';
        resultsCount.textContent = 'No results found';
        resultsTime.textContent = `in ${elapsed}ms`;
        resultsList.innerHTML = `
            <div class="empty-state">
                <h3>No matching documentation found</h3>
                <p>Try different keywords or rephrase your query</p>
            </div>`;
        return;
    }

    resultsContainer.style.display = 'block';
    resultsCount.textContent = `${results.length} results`;
    resultsTime.textContent = `in ${elapsed}ms`;

    // Query type badge
    const typeLabel = classification?.category || 'informational';
    const typeColors = {
        informational: '#3b82f6',
        procedural: '#10b981',
        troubleshooting: '#f59e0b'
    };

    resultsList.innerHTML = `
        <div style="margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
            <span style="font-size: 0.75rem; color: var(--text-muted);">Query type:</span>
            <span style="
                padding: 3px 10px;
                border-radius: 20px;
                font-size: 0.72rem;
                font-weight: 600;
                background: ${typeColors[typeLabel]}18;
                color: ${typeColors[typeLabel]};
                text-transform: capitalize;
            ">${typeLabel}</span>
            <span style="font-size: 0.72rem; color: var(--text-muted); margin-left: auto;">
                Confidence: ${((classification?.confidence || 0) * 100).toFixed(0)}%
            </span>
        </div>
    `;

    results.forEach((result, index) => {
        const card = document.createElement('div');
        card.className = 'result-card';
        card.style.animationDelay = `${index * 50}ms`;

        // Highlight query terms in content
        const highlightedContent = highlightTerms(result.content, query);

        card.innerHTML = `
            <div class="result-title">${escapeHtml(result.title)}</div>
            <div class="result-url">${escapeHtml(result.url)}</div>
            <div class="result-content">${highlightedContent}</div>
            <div class="result-scores">
                <span class="score-badge keyword">KW: ${(result.keyword_score * 100).toFixed(0)}%</span>
                <span class="score-badge semantic">SEM: ${(result.semantic_score * 100).toFixed(0)}%</span>
                <span class="score-badge combined">SCORE: ${(result.final_score * 100).toFixed(0)}%</span>
                <div class="result-feedback">
                    <button class="feedback-btn" onclick="sendFeedback('${escapeHtml(query)}', 'up', this)" title="Helpful">👍</button>
                    <button class="feedback-btn" onclick="sendFeedback('${escapeHtml(query)}', 'down', this)" title="Not helpful">👎</button>
                </div>
            </div>
            <div class="result-explanation">${escapeHtml(result.explanation)}</div>
        `;

        // Click to open URL
        card.addEventListener('click', (e) => {
            if (e.target.closest('.feedback-btn')) return;
            if (result.url) {
                window.open(result.url, '_blank');
                trackClick(result.title, result.url);
            }
        });

        resultsList.appendChild(card);
    });
}

// ──────────────────────────────────────────────
// Helpers
// ──────────────────────────────────────────────

function highlightTerms(text, query) {
    if (!text || !query) return escapeHtml(text);

    let escaped = escapeHtml(text);
    const terms = query.toLowerCase().split(/\s+/).filter(t => t.length > 2);

    terms.forEach(term => {
        const regex = new RegExp(`(${escapeRegex(term)})`, 'gi');
        escaped = escaped.replace(regex, '<mark style="background: rgba(108,99,255,0.2); color: inherit; padding: 1px 2px; border-radius: 2px;">$1</mark>');
    });

    return escaped;
}

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

async function sendFeedback(query, rating, btn) {
    try {
        await apiCall('/analytics/feedback', 'POST', { query, rating, response: '' });
        
        // Visual feedback
        const parent = btn.parentElement;
        parent.querySelectorAll('.feedback-btn').forEach(b => {
            b.classList.remove('active-up', 'active-down');
        });
        btn.classList.add(rating === 'up' ? 'active-up' : 'active-down');
        showToast(`Feedback recorded: ${rating === 'up' ? '👍' : '👎'}`, 'success', 2000);
    } catch {
        showToast('Failed to record feedback', 'error');
    }
}

async function trackClick(title, url) {
    try {
        await apiCall('/analytics/click', 'POST', { doc_title: title, doc_url: url });
    } catch { /* silent */ }
}

// ──────────────────────────────────────────────
// Filter Chips
// ──────────────────────────────────────────────

filterChips.forEach(chip => {
    chip.addEventListener('click', () => {
        filterChips.forEach(c => c.classList.remove('active'));
        chip.classList.add('active');

        const filter = chip.dataset.filter;
        if (filter === 'all') {
            renderResults(currentResults, searchInput.value, 0, null);
        } else {
            // Re-filter is cosmetic (all results shown but type highlighted)
            renderResults(currentResults, searchInput.value, 0, { category: filter });
        }
    });
});

// ──────────────────────────────────────────────
// Event Listeners
// ──────────────────────────────────────────────

searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') performSearch(searchInput.value);
});

searchSubmit.addEventListener('click', () => performSearch(searchInput.value));
