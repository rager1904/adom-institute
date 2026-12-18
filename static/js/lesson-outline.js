(() => {
    const outline = document.querySelector('.lesson-outline');
    const desktop = window.matchMedia('(min-width: 761px)');
    const adapt = () => { outline.open = desktop.matches; };
    adapt();
    desktop.addEventListener('change', adapt);
})();
