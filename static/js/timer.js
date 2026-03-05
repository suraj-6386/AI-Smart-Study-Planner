/**
 * timer.js — Pomodoro Timer
 * Smart AI Study Planner
 */

(function () {
    'use strict';

    // ── State ────────────────────────────────────────
    let totalSeconds = 25 * 60;
    let remainSeconds = totalSeconds;
    let timerInterval = null;
    let isRunning = false;
    let currentMode = 'focus';  // 'focus' | 'short' | 'long'
    let sessionsCount = 0;

    // ── DOM Refs (grabbed lazily so no errors if not on page) ──
    function el(id) { return document.getElementById(id); }

    // ── Public API (called from base.html inline onclick) ──
    window.setTimer = setTimer;
    window.toggleTimer = toggleTimer;
    window.resetTimer = resetTimer;
    window.skipTimer = skipTimer;

    // ── Helpers ─────────────────────────────────────
    function pad(n) { return String(n).padStart(2, '0'); }

    function updateDisplay() {
        const m = Math.floor(remainSeconds / 60);
        const s = remainSeconds % 60;
        const timeEl = el('pomodoroTime');
        if (timeEl) timeEl.textContent = `${pad(m)}:${pad(s)}`;
        updateRing();
    }

    function updateRing() {
        const ring = el('ringFg');
        if (!ring) return;
        const circumference = 2 * Math.PI * 88; // r=88
        const fraction = remainSeconds / totalSeconds;
        const offset = circumference * (1 - fraction);
        ring.style.strokeDasharray = circumference;
        ring.style.strokeDashoffset = offset;

        // Color ring by mode
        const colors = { focus: '#6c63ff', short: '#00e5a0', long: '#00d4ff' };
        ring.style.stroke = colors[currentMode] || '#6c63ff';
    }

    function updateModeLabel() {
        const labels = { focus: 'Focus Session', short: 'Short Break', long: 'Long Break' };
        const modeEl = el('pomoMode');
        if (modeEl) modeEl.textContent = labels[currentMode] || 'Focus Session';
    }

    function updateSessionDots() {
        for (let i = 1; i <= 4; i++) {
            const dot = el('dot' + i);
            if (!dot) continue;
            if (i <= sessionsCount) {
                dot.style.color = '#6c63ff';
            } else {
                dot.style.color = 'rgba(255,255,255,0.15)';
            }
        }
        const countEl = el('sessionCount');
        if (countEl) countEl.textContent = `Session ${sessionsCount}/4`;
    }

    function updateStartBtn() {
        const iconEl = el('pomoIcon');
        if (!iconEl) return;
        if (isRunning) {
            iconEl.className = 'bi bi-pause-fill';
        } else {
            iconEl.className = 'bi bi-play-fill';
        }
    }

    // ── Soft notification sound using Web Audio API ──
    function playBeep(frequency, duration, type) {
        try {
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            const osc = ctx.createOscillator();
            const gain = ctx.createGain();
            osc.connect(gain);
            gain.connect(ctx.destination);
            osc.type = type || 'sine';
            osc.frequency.setValueAtTime(frequency, ctx.currentTime);
            gain.gain.setValueAtTime(0.3, ctx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);
            osc.start(ctx.currentTime);
            osc.stop(ctx.currentTime + duration);
        } catch (e) { /* AudioContext unavailable — silent */ }
    }

    function playStartSound() { playBeep(660, 0.15, 'sine'); }
    function playEndSound() {
        playBeep(880, 0.2, 'sine');
        setTimeout(() => playBeep(1100, 0.25, 'sine'), 220);
        setTimeout(() => playBeep(880, 0.35, 'sine'), 480);
    }

    // ── Timer Logic ──────────────────────────────────
    function tick() {
        if (remainSeconds <= 0) {
            clearInterval(timerInterval);
            isRunning = false;
            updateStartBtn();
            playEndSound();

            if (currentMode === 'focus') {
                sessionsCount = Math.min(sessionsCount + 1, 4);
                updateSessionDots();
                if (sessionsCount >= 4) {
                    sessionsCount = 0;
                    // Reset dots after a moment
                    setTimeout(updateSessionDots, 800);
                }
                // Auto switch to short break suggestion
                showBrowserNotification('Focus complete! 🎉', 'Time for a short break.');
                setTimer(5, 'short');
            } else {
                // Break over — switch back to focus
                showBrowserNotification('Break over! ⚡', 'Time to focus.');
                setTimer(25, 'focus');
            }
            return;
        }
        remainSeconds--;
        updateDisplay();
    }

    function showBrowserNotification(title, body) {
        if ('Notification' in window && Notification.permission === 'granted') {
            new Notification(title, { body, icon: '/static/favicon.ico' });
        }
    }

    // ── Public Functions ─────────────────────────────
    function setTimer(minutes, mode) {
        clearInterval(timerInterval);
        isRunning = false;
        currentMode = mode;
        totalSeconds = minutes * 60;
        remainSeconds = totalSeconds;

        // Update active tab highlight
        ['focusTab', 'shortTab', 'longTab'].forEach(id => {
            const tab = el(id);
            if (tab) tab.classList.remove('active');
        });
        const tabMap = { focus: 'focusTab', short: 'shortTab', long: 'longTab' };
        const activeTab = el(tabMap[mode]);
        if (activeTab) activeTab.classList.add('active');

        updateModeLabel();
        updateDisplay();
        updateStartBtn();
    }

    function toggleTimer() {
        if (isRunning) {
            // Pause
            clearInterval(timerInterval);
            isRunning = false;
        } else {
            // Start
            playStartSound();
            if ('Notification' in window && Notification.permission === 'default') {
                Notification.requestPermission();
            }
            timerInterval = setInterval(tick, 1000);
            isRunning = true;
        }
        updateStartBtn();
    }

    function resetTimer() {
        clearInterval(timerInterval);
        isRunning = false;
        remainSeconds = totalSeconds;
        updateDisplay();
        updateStartBtn();
    }

    function skipTimer() {
        clearInterval(timerInterval);
        isRunning = false;
        remainSeconds = 0;
        updateDisplay();
        updateStartBtn();
        tick(); // triggers end logic immediately
    }

    // ── Init on DOMContentLoaded ─────────────────────
    document.addEventListener('DOMContentLoaded', () => {
        updateDisplay();
        updateModeLabel();
        updateSessionDots();
        updateStartBtn();
    });

})();
