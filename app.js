'use strict';

const $ = (selector, parent = document) => parent.querySelector(selector);
const $$ = (selector, parent = document) => [...parent.querySelectorAll(selector)];
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

// Videos load near the viewport; user-paused clips stay paused when revisited.
const userPaused = new WeakSet();
const blockedAutoplay = new WeakSet();
const loadVideo = (video) => {
  let changed = false;
  $$('source[data-src]', video).forEach(source => {
    source.src = source.dataset.src;
    delete source.dataset.src;
    changed = true;
  });
  if (changed) video.load();
};
const playVideo = (video) => {
  // Set the media properties as well as the HTML attributes before loading.
  // This keeps muted inline playback consistent across browsers.
  video.muted = true;
  video.defaultMuted = true;
  video.playsInline = true;
  loadVideo(video);
  const promise = video.play();
  if (promise) promise.then(() => blockedAutoplay.delete(video)).catch(error => {
    if (error.name === 'NotAllowedError') blockedAutoplay.add(video);
    updateVideoButton(video);
  });
};
const updateVideoButton = video => {
  const playing = !video.paused && !video.ended;
  $$(`.video-toggle[data-video="${video.id}"]`).forEach(button => {
    $('use', button).setAttribute('href', playing ? '#pause' : '#play');
    button.setAttribute('aria-label', `${playing ? 'Pause' : 'Play'} video`);
  });
};
const visibleVideos = new Set();
const canResumeVideo = video => !document.hidden && !$('#video-dialog')?.open
  && !userPaused.has(video) && !video.closest('[hidden]');
const resumeVisibleVideos = () => {
  visibleVideos.forEach(video => {
    if (canResumeVideo(video) && video.paused) playVideo(video);
  });
};
const videoObserver = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    const video = entry.target;
    const hidden = Boolean(video.closest('[hidden]'));
    if (entry.isIntersecting && !hidden) {
      visibleVideos.add(video);
      if (canResumeVideo(video)) playVideo(video);
    } else {
      visibleVideos.delete(video);
      video.pause();
    }
  });
}, { threshold: 0.18 });

$$('.observed-video').forEach(video => {
  videoObserver.observe(video);
  video.addEventListener('play', () => updateVideoButton(video));
  video.addEventListener('pause', () => updateVideoButton(video));
  video.addEventListener('error', () => updateVideoButton(video));
});
$$('.video-toggle').forEach(button => button.addEventListener('click', () => {
  const video = document.getElementById(button.dataset.video);
  if (video.paused) {
    userPaused.delete(video);
    playVideo(video);
  } else {
    userPaused.add(video);
    video.pause();
  }
}));
document.addEventListener('visibilitychange', () => {
  if (document.hidden) $$('video').forEach(video => video.pause());
  else resumeVisibleVideos();
});
window.addEventListener('pageshow', resumeVisibleVideos);
// Some browser policies require one user gesture even for muted media.
document.addEventListener('click', () => {
  visibleVideos.forEach(video => {
    if (blockedAutoplay.has(video) && canResumeVideo(video) && video.paused) playVideo(video);
  });
});

const menuButton = $('.menu-toggle');
const closeMenu = () => {
  menuButton.setAttribute('aria-expanded', 'false');
  menuButton.setAttribute('aria-label', 'Open navigation');
  $('#mobile-menu').hidden = true;
};
menuButton.addEventListener('click', () => {
  const expanded = menuButton.getAttribute('aria-expanded') !== 'true';
  menuButton.setAttribute('aria-expanded', String(expanded));
  menuButton.setAttribute('aria-label', expanded ? 'Close navigation' : 'Open navigation');
  $('#mobile-menu').hidden = !expanded;
});
$$('#mobile-menu a').forEach(link => link.addEventListener('click', closeMenu));
document.addEventListener('keydown', event => { if (event.key === 'Escape') closeMenu(); });
document.addEventListener('click', event => { if (!event.target.closest('.nav-shell')) closeMenu(); });
window.matchMedia('(min-width: 761px)').addEventListener('change', closeMenu);

// The full gallery is accessible even with JavaScript disabled.
let galleryFilter = 'all';
let galleryExpanded = false;
const updateGallery = () => {
  const cards = $$('.demo-card');
  let count = 0;
  cards.forEach(card => {
    const matches = galleryFilter === 'all' || galleryFilter === card.dataset.category;
    if (matches) count++;
    const hidden = !matches || (galleryFilter === 'all' && !galleryExpanded && card.classList.contains('extra-demo'));
    card.hidden = hidden;
    const video = $('video', card);
    if (hidden) {
      visibleVideos.delete(video);
      video.pause();
    }
    videoObserver.unobserve(video);
    videoObserver.observe(video);
  });
  $('#gallery-count').textContent = `${count} demonstrations`;
  const showAll = $('#show-all-demos');
  showAll.hidden = galleryFilter !== 'all';
  showAll.setAttribute('aria-expanded', String(galleryExpanded));
  showAll.innerHTML = galleryExpanded ? 'Show fewer demos <span aria-hidden="true">−</span>' : 'Show all 8 demos <span aria-hidden="true">+</span>';
};
$$('[data-filter]').forEach(button => button.addEventListener('click', () => {
  galleryFilter = button.dataset.filter;
  $$('[data-filter]').forEach(item => {
    const active = item === button;
    item.classList.toggle('active', active);
    item.setAttribute('aria-pressed', String(active));
  });
  updateGallery();
}));
$('#show-all-demos').addEventListener('click', () => {
  galleryExpanded = !galleryExpanded;
  const galleryBottom = $('.gallery-bottom');
  const wasBelow = galleryBottom.getBoundingClientRect().top > innerHeight * 0.7;
  updateGallery();
  if (!galleryExpanded && wasBelow) $('.gallery-toolbar').scrollIntoView({ behavior: reducedMotion.matches ? 'instant' : 'smooth', block: 'start' });
});
updateGallery();

// Expanded videos use native controls, keyboard dismissal, and focus restoration.
const dialog = $('#video-dialog');
const dialogVideo = $('#dialog-video');
let dialogTrigger;
$$('.expand-video').forEach(button => button.addEventListener('click', () => {
  const sourceVideo = document.getElementById(button.dataset.video);
  loadVideo(sourceVideo);
  dialogTrigger = button;
  $$('video').forEach(video => video.pause());
  $('#dialog-title').textContent = $('.demo-caption h3', button.closest('.demo-card')).textContent;
  dialogVideo.src = $('source', sourceVideo).src;
  dialogVideo.poster = sourceVideo.poster;
  dialogVideo.muted = true;
  dialog.showModal();
  dialogVideo.play().catch(() => {});
}));
$('#close-dialog').addEventListener('click', () => dialog.close());
dialog.addEventListener('click', event => {
  if (event.target !== dialog) return;
  const rect = dialog.getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
});
dialog.addEventListener('close', () => {
  dialogVideo.pause();
  dialogVideo.removeAttribute('src');
  dialogVideo.load();
  dialogTrigger?.focus({ preventScroll: true });
  resumeVisibleVideos();
});

// Embedded manuscript values also work when index.html is opened via file://.
const terrainResults = [
  ['Flat ground', 95.3125, 95.263671875, 2048],
  ['Stair ascent', 5.419921875, 90.72265625, 2048],
  ['Stair descent', 67.529296875, 94.53125, 2048],
  ['Obstacles', 80.6640625, 95.5078125, 2048],
  ['Random grid', 27.734375, 92.578125, 2048],
  ['Rough terrain', 85.83984375, 94.775390625, 2048],
  ['Slope', 90.4296875, 96.240234375, 2048],
  ['OOD terrains', 43.2108377452507, 85.79881656804734, 6422],
];
terrainResults.forEach(([label, baseline, student], index) => {
  const row = document.createElement('div');
  row.className = `chart-row${index === 7 ? ' ood-row' : ''}`;
  row.setAttribute('role', 'img');
  row.setAttribute('aria-label', `${label}: SONIC ${baseline.toFixed(1)} percent, depth student ${student.toFixed(1)} percent.`);
  row.innerHTML = `<div class="chart-row-label">${label}</div><div class="bar-pair" aria-hidden="true"><div class="chart-bar" style="width:${baseline}%"><span>${baseline.toFixed(1)}</span></div><div class="chart-bar student" style="width:${student}%"><span>${student.toFixed(1)}</span></div></div>`;
  $('#terrain-chart').append(row);
});
for (let index = 0; index < 120; index++) {
  const dot = document.createElement('i');
  if (index >= 117) dot.className = 'miss';
  $('.trial-dots').append(dot);
}

$('#copy-citation').addEventListener('click', async () => {
  const text = $('#citation').textContent;
  let copied = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      copied = true;
    } else {
      const field = document.createElement('textarea');
      field.value = text;
      field.style.cssText = 'position:fixed;left:-9999px;top:0';
      document.body.append(field);
      field.select();
      copied = document.execCommand('copy');
      field.remove();
      $('#copy-citation').focus({ preventScroll: true });
    }
  } catch { /* The status below offers a manual fallback. */ }
  $('#copy-status').textContent = copied ? 'Citation copied to clipboard.' : 'Select the citation text above to copy it manually.';
});

const sectionObserver = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    $$('.desktop-nav a').forEach(link => link.classList.toggle('current', link.hash === `#${entry.target.id}`));
  });
}, { rootMargin: '-15% 0px -65% 0px', threshold: 0 });
$$('section[id]').forEach(section => sectionObserver.observe(section));
