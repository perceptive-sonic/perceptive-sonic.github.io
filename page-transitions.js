'use strict';

(() => {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  if (reduce.matches || !('IntersectionObserver' in window)) return;
  // Content remains visible without JavaScript or when reduced motion is requested.
  const reveal = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-revealed');
        reveal.unobserve(entry.target);
      }
    });
  }, { threshold: 0.08 });
  document.querySelectorAll('.section-heading, .highlight-stat, .demo-card, .terrain-grid figure, .motion-grid figure, .method-intro, .paper-grid').forEach((element, index) => {
    element.classList.add('motion-reveal');
    element.style.setProperty('--reveal-delay', `${Math.min(index % 3, 2) * 65}ms`);
    reveal.observe(element);
  });
  const figure = document.querySelector('#static-method-figure');
  if (!figure) return;
  figure.classList.add('method-fade-ready');
  if (window.CSS?.supports('animation-timeline: view()')) {
    // The browser's scroll timeline handles opacity without scroll-time JavaScript.
    figure.classList.add('method-scroll-native');
    return;
  }
  const covers = [...figure.querySelectorAll('.method-fade-mask i')];
  const clamp = value => Math.max(0, Math.min(1, value));
  let figureTop = 0;
  let distance = 1;
  let viewportHeight = innerHeight;
  let previous = -1;
  let scheduled = false;
  const updateFigure = () => {
    scheduled = false;
    const progress = clamp((viewportHeight * .88 - figureTop + scrollY) / distance);
    if (progress === previous) return;
    previous = progress;
    covers.forEach((cover, index) => {
      const local = clamp((progress - index * .27) / .46);
      cover.style.opacity = String(1 - local * local * (3 - 2 * local));
    });
  };
  const refreshGeometry = () => {
    const bounds = figure.getBoundingClientRect();
    viewportHeight = innerHeight;
    figureTop = bounds.top + scrollY;
    distance = Math.max(1, Math.min(bounds.height * .85, viewportHeight * .55));
    previous = -1;
    updateFigure();
  };
  addEventListener('scroll', () => {
    if (!scheduled) {
      scheduled = true;
      requestAnimationFrame(updateFigure);
    }
  }, { passive: true });
  addEventListener('resize', refreshGeometry, { passive: true });
  figure.querySelector('img')?.addEventListener('load', refreshGeometry, { once: true });
  document.fonts?.ready.then(refreshGeometry);
  refreshGeometry();
})();
