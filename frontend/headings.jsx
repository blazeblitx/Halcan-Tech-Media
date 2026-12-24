import { createRoot } from 'react-dom/client';
import StrokeText from './StrokeText';
import './headings.css';

const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const hover = matchMedia('(hover: hover) and (pointer: fine)');
const headings = document.querySelectorAll('[data-stroke-heading]');

// Preserve Django's copy as the accessible name and layout reference. The SVG
// lives in an aria-hidden sibling and only replaces the paint after measurement.
function prepare(heading) {
  const runs = [];
  for (const child of Array.from(heading.childNodes)) {
    const text = child.textContent.trim();
    if (!text) continue;
    const accent = child.nodeName === 'EM';
    const run = document.createElement('span');
    run.className = 'heading-run';
    const copy = document.createElement(accent ? 'em' : 'span');
    copy.textContent = text;
    const layer = document.createElement('span');
    layer.className = 'heading-layer';
    layer.setAttribute('aria-hidden', 'true');
    run.append(copy, layer);
    child.replaceWith(run);
    if (/\s$/.test(child.textContent)) run.after(' ');
    runs.push({ text, accent, root: createRoot(layer) });
  }
  return runs;
}

function watchHeadings() {
  function show(heading) {
    const parts = prepare(heading);
    function draw() {
      for (const { root, text, accent } of parts) {
        root.render(<StrokeText
          text={text}
          fontSize={128}
          fontWeight={600}
          letterSpacing={-0.066 * 128}
          strokeColor={accent ? '#539dff' : '#edf4ff'}
          fillColor={accent ? 'url(#halcan-heading-blue)' : '#f7f9ff'}
          strokeWidth={1.5}
          drawDuration={0.95}
          stagger={0.035}
          fillDelay={0.05}
          fillMode="wipe"
          wipeFrom="left"
          hoverRedraw={hover.matches}
        />);
      }
    }
    const slide = heading.closest('.slide');
    if (!slide?.hidden) draw();
    if (slide) {
      new MutationObserver(() => {
        if (slide.hidden) parts.forEach(({ root }) => root.render(null));
        else draw();
      }).observe(slide, { attributes: true, attributeFilter: ['hidden'] });
    }
  }

  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      observer.unobserve(entry.target);
      show(entry.target);
    }
  });
  headings.forEach(heading => {
    if (heading.closest('.slide')) show(heading);
    else observer.observe(heading);
  });
}

if ('IntersectionObserver' in window && CSS.supports('selector(:has(*))') && !reduced.matches) watchHeadings();
