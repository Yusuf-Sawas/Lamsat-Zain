(() => {
  const hero = document.querySelector(".hero");
  const canvas = document.querySelector(".fiber-canvas");
  if (!hero || !canvas) return;

  const context = canvas.getContext("2d", { alpha: true });
  if (!context) return;

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const colors = ["#00F5A0", "#00D9F5", "#A855F7"];
  let width = 0;
  let height = 0;
  let particles = [];
  let frame = 0;
  let pointer = { x: -1000, y: -1000 };
  let running = false;
  let resizeFrame = 0;

  function resize() {
    const bounds = hero.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
    width = bounds.width;
    height = bounds.height;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);

    const count = Math.min(92, Math.max(34, Math.round(width / 13)));
    particles = Array.from({ length: count }, () => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - .5) * .32,
      vy: (Math.random() - .5) * .32,
      radius: Math.random() * 1.5 + .55,
      color: colors[Math.floor(Math.random() * colors.length)],
    }));

    if (reducedMotion) draw();
  }

  function draw() {
    context.clearRect(0, 0, width, height);
    const maxDistance = Math.min(150, Math.max(92, width * .12));

    for (let index = 0; index < particles.length; index += 1) {
      const particle = particles[index];
      if (!reducedMotion) {
        const dx = pointer.x - particle.x;
        const dy = pointer.y - particle.y;
        const distanceToPointer = Math.hypot(dx, dy);
        if (distanceToPointer < 145 && distanceToPointer > 0) {
          const force = (145 - distanceToPointer) / 145 * .012;
          particle.vx += dx * force;
          particle.vy += dy * force;
        }
        particle.vx = Math.max(-.55, Math.min(.55, particle.vx * .992));
        particle.vy = Math.max(-.55, Math.min(.55, particle.vy * .992));
        particle.x += particle.vx;
        particle.y += particle.vy;
        if (particle.x < -5) particle.x = width + 5;
        if (particle.x > width + 5) particle.x = -5;
        if (particle.y < -5) particle.y = height + 5;
        if (particle.y > height + 5) particle.y = -5;
      }

      for (let otherIndex = index + 1; otherIndex < particles.length; otherIndex += 1) {
        const other = particles[otherIndex];
        const dx = particle.x - other.x;
        const dy = particle.y - other.y;
        const distance = Math.hypot(dx, dy);
        if (distance < maxDistance) {
          context.beginPath();
          context.strokeStyle = particle.color;
          context.globalAlpha = (1 - distance / maxDistance) * .18;
          context.lineWidth = .7;
          context.moveTo(particle.x, particle.y);
          context.lineTo(other.x, other.y);
          context.stroke();
        }
      }

      const mouseDistance = Math.hypot(pointer.x - particle.x, pointer.y - particle.y);
      if (mouseDistance < 170) {
        context.beginPath();
        context.strokeStyle = particle.color;
        context.globalAlpha = (1 - mouseDistance / 170) * .32;
        context.lineWidth = .9;
        context.moveTo(particle.x, particle.y);
        context.lineTo(pointer.x, pointer.y);
        context.stroke();
      }
      context.globalAlpha = 1;
      context.beginPath();
      context.fillStyle = particle.color;
      context.globalAlpha = .64;
      context.shadowBlur = 12;
      context.shadowColor = particle.color;
      context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
      context.fill();
      context.shadowBlur = 0;
      context.globalAlpha = 1;
    }

    if (!reducedMotion && running) frame = requestAnimationFrame(draw);
  }

  function start() {
    if (running || reducedMotion) return;
    running = true;
    frame = requestAnimationFrame(draw);
  }

  function stop() {
    running = false;
    cancelAnimationFrame(frame);
  }

  hero.addEventListener("pointermove", event => {
    const bounds = canvas.getBoundingClientRect();
    pointer = { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
  }, { passive: true });
  hero.addEventListener("pointerleave", () => { pointer = { x: -1000, y: -1000 }; }, { passive: true });
  window.addEventListener("resize", () => {
    cancelAnimationFrame(resizeFrame);
    resizeFrame = requestAnimationFrame(resize);
  }, { passive: true });

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(entries => {
      if (entries[0].isIntersecting) start();
      else stop();
    }).observe(hero);
  } else {
    start();
  }

  resize();
  start();
})();
