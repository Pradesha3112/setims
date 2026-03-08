/**
 * auth_guard.js
 * 
 * Protects dashboards from session mismatches and handles unauthorized errors.
 */

(async function() {
    // 1. Initial Session Check
    try {
        const response = await fetch('/api/me');
        if (!response.ok) {
            window.location.href = '/login.html';
            return;
        }
        const data = await response.json();
        const currentUser = data.user;
        
        // Get expected role from URL path (e.g. /dashboard/college_admin.html -> college_admin)
        const path = window.location.pathname;
        const expectedRole = path.split('/').pop().replace('.html', '');
        
        if (currentUser.role !== expectedRole) {
            console.warn(`Role mismatch! Session: ${currentUser.role}, Page: ${expectedRole}`);
            window.location.href = `/dashboard/${currentUser.role}.html`;
        }
    } catch (err) {
        console.error("Auth check failed:", err);
    }

    // 2. Global Fetch Interceptor for 403 Errors
    const originalFetch = window.fetch;
    window.fetch = async (...args) => {
        const response = await originalFetch(...args);
        
        if (response.status === 403) {
            const data = await response.clone().json();
            if (data.error && data.error.includes("Unauthorized")) {
                alert(data.error + "\n\nRedirecting to login...");
                window.location.href = '/login.html';
            }
        }
        
        return response;
    };
})();
