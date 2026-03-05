/**
 * charts.js — Chart.js Dashboard Charts
 * Smart AI Study Planner
 */

(function () {
    'use strict';

    // Only run on pages that have chart canvases
    document.addEventListener('DOMContentLoaded', () => {

        // ── Global Chart.js defaults ──────────────────
        Chart.defaults.color = '#a0a0c0';
        Chart.defaults.font.family = 'Inter, sans-serif';

        const donutCanvas = document.getElementById('donutChart');
        const barCanvas = document.getElementById('weeklyBarChart');

        if (!donutCanvas && !barCanvas) return;   // Not on dashboard

        // ── Fetch data from API ───────────────────────
        fetch('/api/dashboard/data')
            .then(res => res.json())
            .then(data => {
                if (donutCanvas) buildDonut(donutCanvas, data.donut);
                if (barCanvas) buildBar(barCanvas, data.weekly);
            })
            .catch(err => console.warn('Chart data fetch failed:', err));
    });

    // ── Donut Chart — Topic Completion ───────────────
    function buildDonut(canvas, donut) {
        if (!donut) return;

        new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: donut.labels,
                datasets: [{
                    data: donut.data,
                    backgroundColor: ['#6c63ff', 'rgba(255,255,255,0.07)'],
                    borderColor: ['#9c95ff', 'rgba(255,255,255,0.08)'],
                    borderWidth: 2,
                    hoverBackgroundColor: ['#8b83ff', 'rgba(255,255,255,0.12)'],
                    hoverBorderColor: ['#b0aaff', 'rgba(255,255,255,0.15)'],
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                cutout: '72%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            padding: 16,
                            font: { size: 12, weight: '600' },
                            usePointStyle: true,
                            pointStyleWidth: 10,
                        }
                    },
                    tooltip: {
                        backgroundColor: 'rgba(13,13,28,0.92)',
                        borderColor: 'rgba(255,255,255,0.12)',
                        borderWidth: 1,
                        titleFont: { family: 'Outfit, sans-serif', size: 13, weight: '700' },
                        bodyFont: { size: 12 },
                        padding: 12,
                        callbacks: {
                            label: ctx => {
                                const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                const pct = total > 0 ? Math.round((ctx.raw / total) * 100) : 0;
                                return `  ${ctx.label}: ${ctx.raw} (${pct}%)`;
                            }
                        }
                    }
                },
                animation: {
                    animateScale: true,
                    duration: 900,
                    easing: 'easeOutQuart',
                }
            }
        });
    }

    // ── Bar Chart — Weekly Study Hours ───────────────
    function buildBar(canvas, weekly) {
        if (!weekly) return;

        // Build last-7-days labels
        const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
        const labels = [];
        const actual = [];
        const planned = [];

        for (let i = 6; i >= 0; i--) {
            const d = new Date();
            d.setDate(d.getDate() - i);
            const key = d.toISOString().split('T')[0];
            labels.push(dayNames[d.getDay()]);
            actual.push(weekly.actual_by_day?.[key] || 0);
            planned.push(weekly.planned_by_day?.[key] || 0);
        }

        new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Actual (hrs)',
                        data: actual,
                        backgroundColor: 'rgba(108,99,255,0.75)',
                        borderColor: '#6c63ff',
                        borderWidth: 1,
                        borderRadius: 6,
                        borderSkipped: false,
                    },
                    {
                        label: 'Planned (hrs)',
                        data: planned,
                        backgroundColor: 'rgba(0,212,255,0.20)',
                        borderColor: '#00d4ff',
                        borderWidth: 1,
                        borderRadius: 6,
                        borderSkipped: false,
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: { font: { size: 11, weight: '600' } }
                    },
                    y: {
                        grid: { color: 'rgba(255,255,255,0.05)' },
                        ticks: {
                            font: { size: 11 },
                            callback: v => v + 'h',
                        },
                        beginAtZero: true,
                    }
                },
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            padding: 16,
                            font: { size: 11, weight: '600' },
                            usePointStyle: true,
                            pointStyleWidth: 10,
                        }
                    },
                    tooltip: {
                        backgroundColor: 'rgba(13,13,28,0.92)',
                        borderColor: 'rgba(255,255,255,0.12)',
                        borderWidth: 1,
                        titleFont: { family: 'Outfit, sans-serif', size: 13, weight: '700' },
                        bodyFont: { size: 12 },
                        padding: 12,
                        callbacks: {
                            label: ctx => `  ${ctx.dataset.label}: ${ctx.raw}h`
                        }
                    }
                },
                animation: { duration: 800, easing: 'easeOutQuart' }
            }
        });
    }

})();
