/**
 * Analytics Module
 * Handles dashboard data loading, Chart.js rendering, and analytics tables.
 */

let searchVolumeChart = null;
let queryTypesChart = null;
let feedbackChart = null;

// ──────────────────────────────────────────────
// Load Analytics Data
// ──────────────────────────────────────────────

async function loadAnalytics() {
    try {
        const data = await apiCall('/analytics');
        renderMetrics(data);
        renderSearchVolumeChart(data.search_timeline);
        renderQueryTypesChart(data.query_types);
        renderFeedbackChart(data.feedback_positive, data.feedback_negative);
        renderTopQueries(data.top_queries);
        renderFailedQueries(data.failed_queries);
        renderTopicHeatmap(data.topic_heatmap);
        renderTrendingTopics(data.trending_topics);
        renderMissingDocs(data.missing_documentation);
    } catch (error) {
        console.error('Failed to load analytics:', error);
        showToast('Could not load analytics. Is the backend running?', 'error');
    }
}

// ──────────────────────────────────────────────
// Metrics Cards
// ──────────────────────────────────────────────

function renderMetrics(data) {
    animateNumber('metricTotalSearches', data.total_searches || 0);
    animateNumber('metricFailedQueries', data.total_failed || 0);
    animateNumber('metricSessions', data.total_sessions || 0);
}

function animateNumber(elementId, target) {
    const el = document.getElementById(elementId);
    if (!el) return;

    const duration = 800;
    const start = parseInt(el.textContent) || 0;
    const diff = target - start;
    const startTime = performance.now();

    function update(currentTime) {
        const elapsed = currentTime - startTime;
        const progress = Math.min(elapsed / duration, 1);
        // Ease out
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.round(start + diff * eased);
        if (progress < 1) requestAnimationFrame(update);
    }

    requestAnimationFrame(update);
}

// ──────────────────────────────────────────────
// Search Volume Chart (Line)
// ──────────────────────────────────────────────

function renderSearchVolumeChart(timeline) {
    const ctx = document.getElementById('searchVolumeChart');
    if (!ctx) return;

    if (searchVolumeChart) searchVolumeChart.destroy();

    const labels = (timeline || []).map(t => {
        const d = new Date(t.date);
        return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    });
    const values = (timeline || []).map(t => t.count);

    const gradient = ctx.getContext('2d').createLinearGradient(0, 0, 0, 250);
    gradient.addColorStop(0, 'rgba(108, 99, 255, 0.3)');
    gradient.addColorStop(1, 'rgba(108, 99, 255, 0.0)');

    searchVolumeChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'Searches',
                data: values,
                borderColor: '#6C63FF',
                backgroundColor: gradient,
                borderWidth: 2.5,
                fill: true,
                tension: 0.4,
                pointBackgroundColor: '#6C63FF',
                pointBorderColor: '#6C63FF',
                pointRadius: 4,
                pointHoverRadius: 6,
            }]
        },
        options: chartOptions('Searches per Day')
    });
}

// ──────────────────────────────────────────────
// Query Types Chart (Doughnut)
// ──────────────────────────────────────────────

function renderQueryTypesChart(types) {
    const ctx = document.getElementById('queryTypesChart');
    if (!ctx) return;

    if (queryTypesChart) queryTypesChart.destroy();

    const labels = Object.keys(types || {});
    const values = Object.values(types || {});

    if (labels.length === 0) {
        labels.push('No data');
        values.push(1);
    }

    queryTypesChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels.map(l => l.charAt(0).toUpperCase() + l.slice(1)),
            datasets: [{
                data: values,
                backgroundColor: ['#6C63FF', '#10b981', '#f59e0b', '#ef4444'],
                borderColor: 'transparent',
                borderWidth: 0,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        color: getComputedStyle(document.documentElement).getPropertyValue('--text-secondary').trim() || '#94a3b8',
                        padding: 12,
                        font: { size: 11, family: 'Inter' }
                    }
                }
            },
            cutout: '65%',
        }
    });
}

// ──────────────────────────────────────────────
// Feedback Chart (Bar)
// ──────────────────────────────────────────────

function renderFeedbackChart(positive, negative) {
    const ctx = document.getElementById('feedbackChart');
    if (!ctx) return;

    if (feedbackChart) feedbackChart.destroy();

    feedbackChart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: ['Positive 👍', 'Negative 👎'],
            datasets: [{
                data: [positive || 0, negative || 0],
                backgroundColor: ['rgba(16, 185, 129, 0.7)', 'rgba(239, 68, 68, 0.7)'],
                borderColor: ['#10b981', '#ef4444'],
                borderWidth: 1,
                borderRadius: 8,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: { display: false }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: {
                        color: '#64748b',
                        stepSize: 1,
                        font: { size: 11 }
                    },
                    grid: { color: 'rgba(255,255,255,0.04)' }
                },
                x: {
                    ticks: {
                        color: '#64748b',
                        font: { size: 11 }
                    },
                    grid: { display: false }
                }
            }
        }
    });
}

// ──────────────────────────────────────────────
// Shared Chart Options
// ──────────────────────────────────────────────

function chartOptions(title) {
    return {
        responsive: true,
        maintainAspectRatio: true,
        interaction: { intersect: false, mode: 'index' },
        plugins: {
            legend: { display: false },
            tooltip: {
                backgroundColor: '#1a2035',
                titleColor: '#f0f2f5',
                bodyColor: '#94a3b8',
                borderColor: 'rgba(255,255,255,0.1)',
                borderWidth: 1,
                cornerRadius: 8,
                padding: 12,
            }
        },
        scales: {
            y: {
                beginAtZero: true,
                ticks: {
                    color: '#64748b',
                    font: { size: 11, family: 'Inter' },
                    stepSize: 1,
                },
                grid: { color: 'rgba(255,255,255,0.04)' }
            },
            x: {
                ticks: {
                    color: '#64748b',
                    font: { size: 11, family: 'Inter' }
                },
                grid: { display: false }
            }
        }
    };
}

// ──────────────────────────────────────────────
// Tables
// ──────────────────────────────────────────────

function renderTopQueries(queries) {
    const container = document.getElementById('topQueriesTable');
    if (!container) return;

    if (!queries || queries.length === 0) {
        container.innerHTML = '<p class="table-empty">No search data yet. Start searching!</p>';
        return;
    }

    container.innerHTML = queries.map(q => `
        <div class="table-row">
            <span class="query-text">${escapeHtml(q.query)}</span>
            <span class="count-badge">${q.count}</span>
        </div>
    `).join('');
}

function renderFailedQueries(queries) {
    const container = document.getElementById('failedQueriesTable');
    if (!container) return;

    if (!queries || queries.length === 0) {
        container.innerHTML = '<p class="table-empty">No failed queries ✅</p>';
        return;
    }

    container.innerHTML = queries.map(q => `
        <div class="table-row">
            <span class="query-text" style="color: var(--warning);">${escapeHtml(q.query)}</span>
            <span class="count-badge" style="background: rgba(249,158,11,0.1); color: var(--warning);">${q.count}</span>
        </div>
    `).join('');
}

function renderTopicHeatmap(topics) {
    const container = document.getElementById('topicHeatmap');
    if (!container) return;

    if (!topics || topics.length === 0) {
        container.innerHTML = '<p class="table-empty">No topic data yet</p>';
        return;
    }

    const maxCount = Math.max(...topics.map(t => t.count));

    container.innerHTML = topics.map(t => {
        const ratio = t.count / maxCount;
        let heat = 'cold';
        if (ratio > 0.75) heat = 'hot';
        else if (ratio > 0.5) heat = 'warm';
        else if (ratio > 0.25) heat = 'cool';

        return `<span class="heatmap-tag ${heat}">${t.topic} (${t.count})</span>`;
    }).join('');
}

function renderTrendingTopics(topics) {
    const container = document.getElementById('trendingTopics');
    if (!container) return;

    if (!topics || topics.length === 0) {
        container.innerHTML = '<p class="table-empty">No trending data yet</p>';
        return;
    }

    container.innerHTML = topics.map(t => `
        <div class="trending-item">
            <span class="trend-indicator trend-up">📈</span>
            <span class="query-text">${escapeHtml(t.topic)}</span>
            <span class="count-badge">${t.count}</span>
        </div>
    `).join('');
}

function renderMissingDocs(suggestions) {
    const container = document.getElementById('missingDocsContent');
    if (!container) return;

    if (!suggestions || suggestions.length === 0) {
        container.innerHTML = '<p class="table-empty">All queries are being addressed ✅</p>';
        return;
    }

    container.innerHTML = suggestions.map(s =>
        `<div class="missing-doc-item">💡 ${escapeHtml(s)}</div>`
    ).join('');
}

// Escape helper
function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ──────────────────────────────────────────────
// Refresh Button
// ──────────────────────────────────────────────

document.getElementById('analyticsRefreshBtn')?.addEventListener('click', () => {
    loadAnalytics();
    showToast('Analytics refreshed', 'info', 2000);
});

// ──────────────────────────────────────────────
// Insights Page
// ──────────────────────────────────────────────

const insightsInput = document.getElementById('insightsInput');
const insightsSubmit = document.getElementById('insightsSubmit');
const insightsResults = document.getElementById('insightsResults');

async function generateInsights(query) {
    if (!query || !query.trim()) return;

    insightsResults.innerHTML = `
        <div class="loading-state">
            <div class="pulse-loader">
                <div class="pulse-ring"></div>
                <div class="pulse-ring"></div>
                <div class="pulse-ring"></div>
            </div>
            <p>Generating AI insights...</p>
        </div>
    `;

    try {
        const data = await apiCall('/insights', 'POST', {
            query: query.trim(),
            top_k: 5
        });

        renderInsights(data);
    } catch (error) {
        insightsResults.innerHTML = `
            <div class="empty-state">
                <h3>⚠️ Failed to generate insights</h3>
                <p>Make sure the backend is running and try again.</p>
            </div>
        `;
        showToast('Insights generation failed', 'error');
    }
}

function renderInsights(data) {
    const insights = data.insights;
    const classification = data.query_classification;

    insightsResults.innerHTML = `
        <div class="insight-panel">
            <!-- Summary Card -->
            <div class="insight-card full-width">
                <h3><span class="icon">💡</span> Smart Summary</h3>
                <div class="insight-summary">${renderMarkdown(insights.summary)}</div>
                <div style="margin-top: 16px; display: flex; align-items: center; gap: 12px;">
                    <div style="flex: 1;">
                        <div class="confidence-bar">
                            <div class="confidence-fill" style="width: ${(insights.confidence * 100)}%"></div>
                        </div>
                        <div class="confidence-text">Confidence: ${(insights.confidence * 100).toFixed(0)}% • Query Type: ${classification?.category || 'informational'} • Sources: ${insights.sources_used}</div>
                    </div>
                </div>
            </div>

            <!-- Steps Card -->
            <div class="insight-card">
                <h3><span class="icon">📋</span> Step-by-Step</h3>
                <ol class="insight-steps">
                    ${(insights.steps || []).map((step, i) => `
                        <li>
                            <span class="step-number">${i + 1}</span>
                            <span>${escapeHtml(step.replace(/^Step \d+:?\s*/i, ''))}</span>
                        </li>
                    `).join('')}
                </ol>
            </div>

            <!-- Key Concepts Card -->
            <div class="insight-card">
                <h3><span class="icon">🏷️</span> Key Concepts</h3>
                <div class="insight-tags">
                    ${(insights.key_concepts || []).map(tag => 
                        `<span class="insight-tag">${escapeHtml(tag)}</span>`
                    ).join('')}
                </div>
            </div>

            <!-- Related Queries Card -->
            <div class="insight-card full-width">
                <h3><span class="icon">🔗</span> Related Queries</h3>
                <div class="suggestions">
                    ${(insights.related_queries || []).map(q => 
                        `<button class="suggestion-chip" onclick="document.getElementById('insightsInput').value='${q.replace(/'/g, "\\'")}'; generateInsights('${q.replace(/'/g, "\\'")}')">${escapeHtml(q)}</button>`
                    ).join('')}
                </div>
            </div>

            <!-- Top Sources Card -->
            ${data.top_sources && data.top_sources.length > 0 ? `
            <div class="insight-card full-width">
                <h3><span class="icon">📚</span> Top Sources</h3>
                ${data.top_sources.map(src => `
                    <div class="source-card" style="cursor: pointer;" onclick="window.open('${src.url}', '_blank')">
                        <div class="source-title">${escapeHtml(src.title)}</div>
                        <div class="source-relevance">Score: ${(src.final_score * 100).toFixed(0)}%</div>
                        <div class="source-snippet">${escapeHtml(src.content?.substring(0, 200))}...</div>
                    </div>
                `).join('')}
            </div>
            ` : ''}
        </div>
    `;
}

insightsInput?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') generateInsights(insightsInput.value);
});

insightsSubmit?.addEventListener('click', () => generateInsights(insightsInput.value));
