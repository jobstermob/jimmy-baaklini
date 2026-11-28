const one = selector => document.querySelector(selector);
const menu = one('#contents');
const openMenu = one('.menu-toggle');
openMenu.hidden = false;
openMenu.onclick = () => menu.showModal();
one('.close').onclick = () => menu.close();
const mode = one('.mode');
mode.hidden = false;
mode.onclick = () => {
  cancelWipe();
  const active = document.body.classList.toggle('reading');
  mode.setAttribute('aria-pressed', String(active));
  mode.textContent = active ? 'Visual view' : 'Reading view';
};
const slides = [...document.querySelectorAll('.shot')];
const next = one('.next-shot');
let current = 0;
next.hidden = false;
next.onclick = () => {
  slides[current].hidden = true;
  current = (current + 1) % slides.length;
  slides[current].hidden = false;
  one('.viewer figcaption span').textContent = slides[current].dataset.caption;
};
const groups = [...document.querySelectorAll('.index details')];
const query = one('#query');
one('.filter').hidden = false;
let original = null;
query.oninput = () => {
  const term = query.value.trim().toLowerCase();
  if (original === null && term) original = groups.map(group => group.open);
  let total = 0;
  groups.forEach((group, index) => {
    const heading = group.querySelector('summary').textContent.toLowerCase();
    let count = 0;
    group.querySelectorAll('article').forEach(article => {
      const match = (heading + ' ' + article.textContent.toLowerCase()).includes(term);
      article.hidden = !match;
      if (match) count++;
    });
    group.hidden = count === 0;
    if (term) group.open = count > 0;
    else if (original) group.open = original[index];
    total += count;
  });
  one('#matches').textContent = term ? total + (total === 1 ? ' match' : ' matches') : '';
  if (!term) original = null;
};

const photo = one('#photo');
const photoImage = photo.querySelector('img');
document.querySelectorAll('.zoom-shot').forEach(trigger => {
  trigger.onclick = () => {
    const image = trigger.querySelector('img');
    photoImage.src = image.src;
    photoImage.alt = image.alt;
    one('#photo-title').textContent = trigger.dataset.caption || 'Emergency Department roster';
    photo.showModal();
    one('.photo-close').focus();
  };
});
one('.photo-close').onclick = () => photo.close();
photo.onclick = event => { if (event.target === photo) photo.close(); };

const experienceNav = one('.experience-title nav');
const experiences = [...document.querySelectorAll('#internships article')];
experiences.forEach(article => {
  const employer = article.querySelector('h3').textContent.split(' · ')[0];
  article.id = employer.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  const link = document.createElement('a');
  link.href = '#' + article.id;
  link.textContent = employer;
  experienceNav.append(link);
});

const tiles = one('.tile-track');
const previousCard = one('.prev-card');
const nextCard = one('.next-card');
one('.gallery-controls').hidden = false;
function updateGallery() {
  previousCard.disabled = tiles.scrollLeft < 2;
  nextCard.disabled = tiles.scrollLeft + tiles.clientWidth >= tiles.scrollWidth - 2;
}
function moveCard(direction) {
  const cards = [...tiles.children];
  const first = cards[0].getBoundingClientRect().left;
  const offsets = cards.map(card => card.getBoundingClientRect().left - first);
  const offset = direction > 0
    ? offsets.find(value => value > tiles.scrollLeft + 5)
    : offsets.reverse().find(value => value < tiles.scrollLeft - 5);
  tiles.scrollTo({left: offset ?? 0, behavior: motionAllowed() ? 'smooth' : 'instant'});
}
previousCard.onclick = () => moveCard(-1);
nextCard.onclick = () => moveCard(1);
tiles.addEventListener('scroll', updateGallery, {passive:true});
new ResizeObserver(updateGallery).observe(tiles);

function revealCase(hash) {
  const entry = document.getElementById(hash.slice(1));
  if (!entry || !entry.closest('#projects details')) return;
  if (query.value) {
    query.value = '';
    query.oninput();
  }
  entry.closest('details').open = true;
  entry.focus({preventScroll:true});
  entry.scrollIntoView({block:'start'});
}
tiles.querySelectorAll('a').forEach(tile => tile.addEventListener('click', event => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (location.hash !== tile.hash) location.hash = tile.hash;
  else revealCase(tile.hash);
}));
window.addEventListener('hashchange', () => revealCase(location.hash));
if (location.hash) revealCase(location.hash);

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
function motionAllowed() {
  return !reducedMotion.matches && !document.body.classList.contains('reading');
}
const sectionLinks = [...document.querySelectorAll('.quick-nav a')];
const employerLinks = [...experienceNav.children];
const chapterSections = sectionLinks.map(link => document.querySelector(link.hash));
function markCurrent(links, targets) {
  let current = -1;
  for (let i = 0; i < targets.length; i++) {
    const box = targets[i].getBoundingClientRect();
    if (box.top <= innerHeight * .45 && box.bottom > 72) current = i;
  }
  links.forEach((link, i) => {
    if (i === current) link.setAttribute('aria-current','location');
    else link.removeAttribute('aria-current');
  });
}
let pendingFrame = false;
function paintPosition() {
  pendingFrame = false;
  const range = document.documentElement.scrollHeight - innerHeight;
  document.documentElement.style.setProperty('--progress', Math.min(1, Math.max(0, scrollY / (range || 1))));
  markCurrent(sectionLinks, chapterSections);
  markCurrent(employerLinks, experiences);
  updateScrollChapter();
}
function queuePosition() {
  if (pendingFrame) return;
  pendingFrame = true;
  requestAnimationFrame(paintPosition);
}
window.addEventListener('scroll', queuePosition, {passive:true});
new ResizeObserver(queuePosition).observe(document.body);
const reveal = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('revealed');
      reveal.unobserve(entry.target);
    }
  });
}, {threshold:.12});
document.querySelectorAll('section h2,.grid article,.viewer,.project-tile').forEach(node => reveal.observe(node));

// Native scrolling remains available. Direct chapter links get a brief two-part curtain.
const curtain = one('.chapter-wipe');
const chapters = [...document.querySelectorAll('main > section')];
chapters.slice(1).forEach((section, index) => {
  const edge = document.createElement('div');
  edge.className = 'chapter-edge';
  edge.style.backgroundColor = getComputedStyle(chapters[index]).backgroundColor;
  edge.setAttribute('aria-hidden','true');
  section.prepend(edge);
});
let sequence = 0;
let navigating = false;
let lastScroll = scrollY;
let activeChapter = chapterAt(innerHeight * .5);

function chapterAt(line) {
  if (scrollY > 0 && Math.ceil(scrollY + innerHeight) >= document.documentElement.scrollHeight - 1) {
    return chapters.length - 1;
  }
  let index = chapters.length - 1;
  while (index > 0 && chapters[index].getBoundingClientRect().top > line) index--;
  return index;
}

function updateScrollChapter() {
  const direction = Math.sign(scrollY - lastScroll);
  lastScroll = scrollY;
  if (!direction || navigating) return;
  // Two thresholds prevent tiny scroll reversals from replaying the same transition.
  const index = chapterAt(innerHeight * (direction > 0 ? .44 : .56));
  if ((index - activeChapter) * direction <= 0) return;
  activeChapter = index;
  if (motionAllowed() && !menu.open && !photo.open) {
    playWipe(chapters[index], direction > 0);
  }
}
function cancelWipe() {
  sequence++;
  navigating = false;
  curtain.getAnimations().forEach(animation => animation.cancel());
  curtain.hidden = true;
}
window.addEventListener('popstate', cancelWipe);
reducedMotion.addEventListener('change', cancelWipe);

async function playWipe(section, forward, onCovered) {
  cancelWipe();
  const id = sequence;
  navigating = Boolean(onCovered);
  const heading = section.querySelector('h1,h2');
  curtain.firstElementChild.textContent = section.id === 'home' ? 'Jimmy Baaklini' : heading.textContent.trim().replace(/\.$/,'');
  const color = getComputedStyle(section).backgroundColor;
  curtain.style.setProperty('--curtain',section.id==='home' ? '#ffabc8' : color);
  curtain.hidden = false;
  const outside = forward ? '100%' : '-100%';
  const away = forward ? '-100%' : '100%';
  const animate = (from,to,duration) => curtain.animate(
    [{transform:'translateY('+from+')'},{transform:'translateY('+to+')'}],
    {duration,easing:'cubic-bezier(.6,.04,.22,1)',fill:'forwards'}
  ).finished;
  try {
    await animate(outside,'0%',235);
    if (id!==sequence) return;
    if (onCovered) onCovered();
    await animate('0%',away,300);
  } catch (error) {
    if (error.name!=='AbortError') throw error;
  } finally {
    if (id === sequence) {
      if (navigating) activeChapter = chapterAt(innerHeight * .5);
      cancelWipe();
    }
  }
}

document.addEventListener('click', event => {
  const link = event.target.closest('a[href^="#"]');
  if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
  const section = document.getElementById(link.hash.slice(1));
  if (!chapters.includes(section)) return;
  if (menu.open) menu.close();
  if (!motionAllowed()) {
    section.tabIndex = -1;
    section.focus({preventScroll:true});
    return;
  }
  event.preventDefault();
  playWipe(section, section.getBoundingClientRect().top >= 0, () => {
    if (location.hash !== link.hash) history.pushState(null,'',link.hash);
    section.scrollIntoView({behavior:'instant',block:'start'});
    section.tabIndex=-1;
    section.focus({preventScroll:true});
    activeChapter = chapters.indexOf(section);
    lastScroll = scrollY;
  });
});
