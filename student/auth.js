/**
 * LearnTrack Authentication and local state helpers
 */

const Auth = {
    API_BASE_URL: localStorage.getItem('learntrack_api_base') || (window.location.origin && window.location.origin.startsWith('http') ? `${window.location.origin}/api` : 'http://localhost:5000/api'),

    init() {
        this.updateNavbar();
        this.checkAccess();
    },

    setApiBaseUrl(url) {
        if (url) {
            this.API_BASE_URL = url.replace(/\/$/, '');
            localStorage.setItem('learntrack_api_base', this.API_BASE_URL);
        }
    },

    login(email, password, role) {
        if (!email || !password) return false;

        sessionStorage.setItem('edu_user', JSON.stringify({
            name: email.split('@')[0],
            email: email,
            role: role,
            isLoggedIn: true,
            loginTime: Date.now()
        }));
        return true;
    },

    async apiLoginAdmin(email, password) {
        const response = await fetch(`${this.API_BASE_URL}/login`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ email, password })
        });

        const body = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(body?.error || 'Login failed');
        }

        const token = body?.data?.token;
        if (!token) {
            throw new Error('Missing token in login response');
        }

        const user = {
            name: email.split('@')[0],
            email,
            role: 'admin',
            isLoggedIn: true,
            token,
            loginTime: Date.now()
        };
        sessionStorage.setItem('edu_user', JSON.stringify(user));
        return user;
    },

    logout() {
        sessionStorage.removeItem('edu_user');
        window.location.href = 'login.html';
    },

    getUser() {
        const user = sessionStorage.getItem('edu_user');
        return user ? JSON.parse(user) : null;
    },

    getToken() {
        const user = this.getUser();
        return user?.token || null;
    },

    getAuthHeaders() {
        const headers = {
            'Content-Type': 'application/json'
        };

        const token = this.getToken();
        if (token) {
            headers.Authorization = `Bearer ${token}`;
        }

        return headers;
    },

    checkAccess() {
        const user = this.getUser();
        const path = window.location.pathname;

        if (path.includes('student-dashboard.html')) {
            if (!user || !user.isLoggedIn || user.role !== 'student') {
                window.location.href = 'login.html';
                return;
            }
        }

        if (path.includes('admin-dashboard.html')) {
            if (!user || !user.isLoggedIn || user.role !== 'admin' || !user.token) {
                window.location.href = 'admin-login.html';
            }
        }
    },

    updateNavbar() {
        const user = this.getUser();
        const navContainer = document.querySelector('.nav-container');
        if (!navContainer) return;

        let navUserSection = document.querySelector('.nav-user');
        if (!navUserSection) {
            navUserSection = document.createElement('div');
            navUserSection.className = 'nav-user';
            navContainer.appendChild(navUserSection);
        }

        if (user && user.isLoggedIn) {
            const dashboardLink = user.role === 'admin' ? 'admin-dashboard.html' : 'student-dashboard.html';
            navUserSection.innerHTML = `
                <div style="display: flex; align-items: center; gap: 0.8rem;">
                    <span style="font-size: 0.8rem; color: var(--text-muted); display: inline;">${user.name}</span>
                    <a href="${dashboardLink}" class="user-btn" title="${user.name}"><i data-lucide="user"></i></a>
                    <button onclick="Auth.logout()" class="btn-secondary" style="padding: 0.5rem 1rem; font-size: 0.8rem; border-color: rgba(239, 68, 68, 0.3); color: #ff6b6b; display: flex; align-items: center; gap: 0.5rem;">
                        <i data-lucide="log-out" style="width: 14px; height: 14px;"></i> Logout
                    </button>
                </div>
            `;
        } else {
            const isLoginPage = window.location.pathname.includes('login.html');
            navUserSection.innerHTML = isLoginPage
                ? ''
                : '<a href="login.html" class="btn-primary" style="padding: 0.6rem 1.5rem; text-decoration: none; font-size: 0.9rem;">Sign In</a>';
        }
    },

    savePrediction(data) {
        const timestamp = data.timestamp || Date.now();
        const email = data.email || 'guest@example.com';
        const uniqueId = `${email}_${timestamp}`;

        const record = {
            id: uniqueId,
            studentName: data.studentName || 'Anonymous User',
            email: email,
            predicted_result: data.predicted_result || data.tier || 'Unknown',
            confidence_score: Number(data.confidence_score ?? data.score ?? 0),
            score: Number(data.score ?? Math.round((data.confidence_score ?? 0) * 100)),
            tier: data.tier || data.predicted_result || 'Unknown',
            result: data.result || data.predicted_result || data.tier || 'Unknown',
            inputs: data.inputs || {},
            date: new Date(timestamp).toLocaleDateString(),
            time: new Date(timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
            timestamp: timestamp
        };

        const globalLog = this.getGlobalLog();
        if (!globalLog.some(item => item.id === uniqueId)) {
            globalLog.unshift(record);
            localStorage.setItem('predictions', JSON.stringify(globalLog));
            window.dispatchEvent(new CustomEvent('predictionUpdated'));
        }

        const user = this.getUser();
        if (user && user.role === 'student') {
            const historyKey = `edu_history_${user.email}`;
            const history = this.getHistory();
            if (!history.some(item => item.id === uniqueId)) {
                history.unshift(record);
                localStorage.setItem(historyKey, JSON.stringify(history));
            }
        }
    },

    getHistory() {
        const user = this.getUser();
        if (!user) return [];
        const historyKey = `edu_history_${user.email}`;
        const data = localStorage.getItem(historyKey);
        return data ? JSON.parse(data) : [];
    },

    getGlobalLog() {
        const data = localStorage.getItem('predictions');
        const log = data ? JSON.parse(data) : [];
        return log.sort((a, b) => b.timestamp - a.timestamp);
    },

    async fetchAdminPredictions() {
        const response = await fetch(`${this.API_BASE_URL}/predictions`, {
            headers: this.getAuthHeaders()
        });

        const body = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(body?.error || 'Unable to load predictions');
        }

        return body?.data?.predictions || [];
    },

    deleteRecord(timestamp) {
        const log = this.getGlobalLog();
        const updated = log.filter(record => record.timestamp !== timestamp);
        localStorage.setItem('predictions', JSON.stringify(updated));
        return true;
    },

    clearGlobalLogs() {
        if (confirm('This will delete the locally cached log. The backend database remains intact. Proceed?')) {
            localStorage.removeItem('predictions');
            window.location.reload();
        }
    },

    clearHistory() {
        const user = this.getUser();
        if (!user) return;
        const historyKey = `edu_history_${user.email}`;
        localStorage.removeItem(historyKey);
        window.location.reload();
    }
};

document.addEventListener('DOMContentLoaded', () => {
    Auth.init();

    if (typeof lucide !== 'undefined') {
        lucide.createIcons();
    }

    const revealOptions = {
        threshold: 0.15,
        rootMargin: '0px 0px -50px 0px'
    };

    const revealObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('revealed');
                revealObserver.unobserve(entry.target);
            }
        });
    }, revealOptions);

    const elementsToReveal = document.querySelectorAll('.glass-card, .feature-card, .table-card, .auth-card, .stat-item, .feature-grid > div');
    elementsToReveal.forEach(el => revealObserver.observe(el));
});
