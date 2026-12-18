// Révélation douce des blocs au scroll (refonte premium 2026-12).
// Sans JavaScript, tout reste visible : la classe .js n'est posée qu'ici.
(() => {
  document.documentElement.classList.add("js");
  const blocks = document.querySelectorAll(".reveal");
  if (!blocks.length) return;

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduceMotion.matches || !("IntersectionObserver" in window)) {
    blocks.forEach((block) => block.classList.add("is-visible"));
    return;
  }

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12, rootMargin: "0px 0px -40px 0px" },
  );
  blocks.forEach((block) => observer.observe(block));
})();
