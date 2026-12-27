(() => {
  const stack = document.querySelector('.stack');
  const caption = stack.querySelector('figcaption');
  const overview = caption.textContent;
  const descriptions = {
    front: 'Reviewers check extracted fields and fix mistakes in React.',
    engine: 'The API turns corrections into updates to the AI’s instructions.',
    cloud: 'Azure virtual machines host the deployed pilots.'
  };

  stack.querySelector('.layers').hidden = false;
  const layers = stack.querySelectorAll('[data-tier]');
  for (const button of layers) {
    button.addEventListener('click', () => {
      const selected = button.dataset.tier;
      const active = stack.dataset.layer === selected ? 'all' : selected;
      stack.dataset.layer = active;
      layers.forEach(item => item.setAttribute('aria-pressed', item.dataset.tier === active));
      caption.textContent = descriptions[active] || overview;
    });
  }

  const motion = stack.querySelector('.motion');
  motion.hidden = false;
  motion.addEventListener('click', () => {
    const paused = stack.classList.toggle('paused');
    motion.setAttribute('aria-label', paused ? 'Play animation' : 'Pause animation');
    motion.setAttribute('aria-pressed', paused);
    motion.querySelector('path').setAttribute('d', paused ? 'M4 3L12 8 4 13Z' : 'M4 2v12m8-12v12');
  });

  const review = document.querySelector('.review');
  const correct = document.querySelector('#correct');
  const feedback = review.querySelector('figcaption');
  const initial = feedback.textContent;
  correct.hidden = false;
  correct.addEventListener('click', () => {
    const fixed = review.classList.toggle('fixed');
    document.querySelector('#amount').textContent = fixed ? '$1,240.00' : '$124.00';
    correct.textContent = fixed ? 'Reset example ↺' : 'Apply correction ↗';
    feedback.textContent = fixed
      ? 'Corrected to $1,240.00. The API uses the correction to update the extraction prompt.'
      : initial;
  });

  const cost = document.querySelector('.cost');
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        cost.classList.add('visible');
        observer.disconnect();
      }
    }, { threshold: 0.35 });
    observer.observe(cost);
  }

  const diagram = document.querySelector('.partitions');
  diagram.querySelector('.switch').hidden = false;
  const scope = diagram.querySelectorAll('button');
  const scopeLabel = diagram.querySelector('figcaption');
  const partitioned = scopeLabel.textContent;
  scope.forEach(button => button.addEventListener('click', () => {
    const full = button === scope[0];
    diagram.classList.toggle('all', full);
    scope.forEach(item => item.setAttribute('aria-pressed', item === button));
    scopeLabel.textContent = full
      ? 'Search across the entire catalog. Indexing took 12+ hours.'
      : partitioned;
  }));

  const next = document.querySelector('#next');
  const tokens = document.querySelector('#tokens');
  const examples = [
    Array.from(tokens.children, token => token.textContent),
    ['open', 'source', 'software'],
    ['inteligência', 'artificial'],
    ['machine', 'learning']
  ];
  let index = 0;
  next.hidden = false;
  next.addEventListener('click', () => {
    index = (index + 1) % examples.length;
    document.querySelector('#hashtag').textContent = '#' + examples[index].join('');
    tokens.replaceChildren(...examples[index].map(word => {
      const span = document.createElement('span');
      span.textContent = word;
      return span;
    }));
  });
})();
