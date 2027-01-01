async function loadStorefront() {
  const response = await fetch("/api/public/summary");
  if (!response.ok) throw new Error("تعذر تحميل بيانات الموقع");
  const data = await response.json();
  document.querySelector("#trust-count").dataset.count = data.trust_count;
  document.querySelector("#box-count").dataset.count = data.active_boxes;
  document.querySelector("#dish-count").dataset.count = data.dish_count;
  document.querySelector("#year").textContent = new Date().getFullYear();
  document.querySelector("#plans-grid").innerHTML = data.plans.length ? data.plans.map((plan, index) => `
    <article class="plan-card ${index === 1 ? "plan-featured" : ""}">
      ${plan.badge ? `<span class="plan-badge">${escapeHtml(plan.badge)}</span>` : ""}
      <span class="plan-speed">${escapeHtml(plan.speed)}</span><h3>${escapeHtml(plan.name)}</h3>
      <p>${escapeHtml(plan.description || "")}</p><div class="plan-price">${Number(plan.price).toLocaleString("ar")} <small>ل.س / شهرياً</small></div>
      <a class="button ${index === 1 ? "button-primary" : "button-outline"} button-full" href="https://wa.me/963987223297?text=${encodeURIComponent("مرحباً، أود الاستفسار عن باقة " + plan.name)}" target="_blank" rel="noopener">اطلب هذه الباقة</a>
    </article>`).join("") : '<p class="empty-state">لا توجد باقات متاحة حالياً.</p>';
  document.querySelector("#routers-grid").innerHTML = data.routers.length ? data.routers.map(router => `
    <article class="router-card"><div class="router-visual"><span>⌁</span>${router.tag ? `<b>${escapeHtml(router.tag)}</b>` : ""}</div>
      <div class="router-info"><h3>${escapeHtml(router.name)}</h3><p>${escapeHtml(router.specs || "")}</p>
      <div class="router-buy"><strong>${Number(router.price).toLocaleString("ar")} <small>ل.س</small></strong>
      <a href="https://wa.me/963987223297?text=${encodeURIComponent("مرحباً، أود طلب " + router.name)}" target="_blank" rel="noopener" aria-label="اطلب ${escapeHtml(router.name)} عبر واتساب">واتساب ↗</a></div></div></article>`).join("") : '<p class="empty-state">لا توجد منتجات متاحة حالياً.</p>';
  const counters = [...document.querySelectorAll("#trust-count, #box-count, #dish-count, #coverage-count, .trust-counter")];
  const animateCounter = counter => {
    const target = Number(counter.dataset.count);
    if (!Number.isFinite(target)) return;
    const duration = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 1250;
    const start = performance.now();
    const tick = now => {
      const progress = duration ? Math.min((now - start) / duration, 1) : 1;
      const eased = 1 - Math.pow(1 - progress, 4);
      const decimals = Number(counter.dataset.decimals || 0);
      const value = (target * eased).toLocaleString("ar", {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
      counter.textContent = (counter.dataset.prefix || "") + value + (counter.dataset.suffix || "");
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };
  if ("IntersectionObserver" in window) {
    const counterObserver = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) {
        animateCounter(entry.target);
        counterObserver.unobserve(entry.target);
      }
    }), {threshold: 0.35});
    counters.forEach(counter => counterObserver.observe(counter));
  } else {
    counters.forEach(animateCounter);
  }
  const revealObserver = new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add("is-visible");
      revealObserver.unobserve(entry.target);
    }
  }), {threshold: 0.12});
  document.querySelectorAll(".plan-card, .router-card, .trust-metric, .stats > div").forEach((card, index) => {
    card.classList.add("reveal-item");
    card.style.setProperty("--reveal-delay", `${Math.min(index % 4, 3) * 90}ms`);
    revealObserver.observe(card);
  });
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
}
loadStorefront().catch(error => {
  console.error(error);
  document.querySelectorAll(".loading-card").forEach(card => card.textContent = "تعذر تحميل البيانات. يرجى إعادة المحاولة لاحقاً.");
});
