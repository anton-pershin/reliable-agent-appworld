(() => {
  "use strict";

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const motionButton = document.querySelector('[data-action="toggle-motion"]');

  function setMotionState(paused) {
    document.body.classList.toggle("motion-paused", paused);
    motionButton.setAttribute("aria-pressed", String(paused));
    motionButton.textContent = paused ? "Resume motion" : "Pause motion";
  }

  if (reducedMotion.matches) {
    document.body.classList.add("motion-paused");
    motionButton.textContent = "Reduced motion";
    motionButton.disabled = true;
  } else {
    motionButton.addEventListener("click", () => {
      setMotionState(!document.body.classList.contains("motion-paused"));
    });
  }

  function animateCounter(element) {
    const target = Number(element.dataset.counter);
    const decimals = Number(element.dataset.decimals || 0);
    const suffix = element.dataset.suffix || "";
    if (!Number.isFinite(target) || reducedMotion.matches) {
      element.textContent = `${target.toFixed(decimals)}${suffix}`;
      return;
    }
    const started = performance.now();
    const duration = 1050;
    function frame(now) {
      const progress = Math.min(1, (now - started) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = `${(target * eased).toFixed(decimals)}${suffix}`;
      if (progress < 1) window.requestAnimationFrame(frame);
    }
    window.requestAnimationFrame(frame);
  }

  function reveal(element) {
    element.classList.add("is-visible");
    element.querySelectorAll("[data-width]").forEach((bar) => {
      const width = Number(bar.dataset.width);
      if (Number.isFinite(width)) bar.style.width = `${Math.max(0, Math.min(100, width))}%`;
    });
    element.querySelectorAll("[data-counter]").forEach(animateCounter);
  }

  const revealElements = document.querySelectorAll(".reveal");
  if (reducedMotion.matches || !("IntersectionObserver" in window)) {
    revealElements.forEach(reveal);
  } else {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        reveal(entry.target);
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.12 });
    revealElements.forEach((element) => observer.observe(element));
  }

  function positionTargets() {
    const comparison = document.querySelector(".comparison-card");
    if (comparison) {
      const track = comparison.querySelector(".bar-track");
      const marker = comparison.querySelector(".target-marker");
      if (track && marker) {
        const cardBox = comparison.getBoundingClientRect();
        const trackBox = track.getBoundingClientRect();
        marker.style.left = `${trackBox.left - cardBox.left + trackBox.width * 0.3}px`;
      }
    }
    const chart = document.querySelector(".experiment-chart");
    if (chart) {
      const track = chart.querySelector(".bar-track");
      const marker = chart.querySelector(".experiment-target");
      if (track && marker) {
        const chartBox = chart.getBoundingClientRect();
        const trackBox = track.getBoundingClientRect();
        marker.style.left = `${trackBox.left - chartBox.left + trackBox.width * 0.3}px`;
      }
    }
  }

  let resizeFrame = null;
  window.addEventListener("resize", () => {
    if (resizeFrame) window.cancelAnimationFrame(resizeFrame);
    resizeFrame = window.requestAnimationFrame(() => {
      positionTargets();
      resizeFrame = null;
    });
  });
  window.addEventListener("load", positionTargets, { once: true });
  positionTargets();
})();
