(() => {
    const reader = document.querySelector('.lesson-reader');
    const toggle = reader.querySelector('.outline-toggle');
    const sidebar = document.getElementById(toggle.getAttribute('aria-controls'));
    const desktop = window.matchMedia('(min-width: 761px)');
    const key = 'adom.courseOutline';

    function show(open) {
        sidebar.hidden = !open;
        reader.classList.toggle('is-collapsed', !open);
        toggle.setAttribute('aria-expanded', String(open));
        toggle.querySelector('span').textContent = open ? 'Hide course outline' : 'Show course outline';
    }

    function adapt() {
        let open = desktop.matches;
        try {
            open = open && localStorage.getItem(key) !== 'closed';
        } catch {
            // Storage may be blocked by the browser.
        }
        show(open);
    }

    toggle.addEventListener('click', () => {
        show(sidebar.hidden);
        if (desktop.matches) {
            try {
                localStorage.setItem(key, sidebar.hidden ? 'closed' : 'open');
            } catch {
                // The control still works for the current page.
            }
        }
    });
    sidebar.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            toggle.click();
            toggle.focus();
        }
    });
    desktop.addEventListener('change', adapt);
    adapt();
    toggle.hidden = false;
})();
