// Simple and reliable theme management for SETIMS

// Apply saved theme immediately
(function() {
    const savedTheme = localStorage.getItem('theme') || 'light';
    if (savedTheme === 'dark') {
        document.documentElement.classList.add('dark');
    } else {
        document.documentElement.classList.remove('dark');
    }
})();

// Wait for DOM to load
document.addEventListener('DOMContentLoaded', function() {
    console.log('Theme manager initialized');
    
    const themeToggle = document.getElementById('theme-toggle');
    
    if (themeToggle) {
        console.log('Theme toggle button found');
        
        // Set initial icon
        updateButtonIcon(themeToggle);
        
        // Add click handler
        themeToggle.addEventListener('click', function(e) {
            e.preventDefault();
            console.log('Theme toggle clicked');
            
            // Toggle dark class
            const html = document.documentElement;
            if (html.classList.contains('dark')) {
                html.classList.remove('dark');
                localStorage.setItem('theme', 'light');
                console.log('Switched to light mode');
            } else {
                html.classList.add('dark');
                localStorage.setItem('theme', 'dark');
                console.log('Switched to dark mode');
            }
            
            // Update button icon
            updateButtonIcon(this);
        });
    } else {
        console.log('Theme toggle button not found');
    }
});

// Function to update button icon based on current theme
function updateButtonIcon(button) {
    const icon = button.querySelector('i');
    if (!icon) return;
    
    // Check current theme
    const isDark = document.documentElement.classList.contains('dark');
    
    if (isDark) {
        // Dark mode - show sun icon (to switch to light)
        icon.className = 'fas fa-sun text-yellow-400';
        button.title = 'Switch to Light Mode';
        console.log('Icon set to sun (dark mode)');
    } else {
        // Light mode - show moon icon (to switch to dark)
        icon.className = 'fas fa-moon text-gray-600';
        button.title = 'Switch to Dark Mode';
        console.log('Icon set to moon (light mode)');
    }
}

// Also update icons when theme changes from other sources
window.addEventListener('storage', function(e) {
    if (e.key === 'theme') {
        const themeToggle = document.getElementById('theme-toggle');
        if (themeToggle) {
            updateButtonIcon(themeToggle);
        }
    }
});