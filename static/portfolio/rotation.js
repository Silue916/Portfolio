(() => {
  const illustration = document.querySelector(".hero-art");
  if (!illustration) return;

  const orbitOne = illustration.querySelector('[data-rotation="orbit-one"]');
  const orbitTwo = illustration.querySelector('[data-rotation="orbit-two"]');
  const core = illustration.querySelector(".art-core");
  if (!orbitOne || !orbitTwo || !core) return;

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const orbitLabels = [...illustration.querySelectorAll("[data-orbit-label]")].map((element) => ({
    element,
    start: Number(element.dataset.orbitLabel),
  })).filter(({ start }) => Number.isFinite(start));
  const rotations = [
    { element: orbitOne, start: -28, speed: 3.6 },
    { element: orbitTwo, start: 38, speed: -2.4 },
  ];

  let frame = null;
  let previousTime = null;
  let elapsed = 0;

  const draw = (time) => {
    if (previousTime !== null) elapsed += time - previousTime;
    previousTime = time;

    rotations.forEach(({ element, start, speed }) => {
      element.style.setProperty(
        "--rotation-angle",
        `${start + (elapsed / 1000) * speed}deg`,
      );
    });

    const radiusX = illustration.clientWidth * 0.36;
    const radiusY = illustration.clientHeight * 0.35;
    orbitLabels.forEach(({ element, start }) => {
      const angle = ((start + (elapsed / 1000) * 12) * Math.PI) / 180;
      element.style.setProperty("--label-x", `${Math.cos(angle) * radiusX}px`);
      element.style.setProperty("--label-y", `${Math.sin(angle) * radiusY}px`);
    });

    const coreWobble = Math.sin(elapsed / 1800) * 4;
    core.style.setProperty("--core-delta", `${coreWobble}deg`);
    frame = window.requestAnimationFrame(draw);
  };

  const pause = () => {
    if (frame !== null) window.cancelAnimationFrame(frame);
    frame = null;
    previousTime = null;
  };

  const reset = () => {
    pause();
    rotations.forEach(({ element, start }) => {
      element.style.setProperty("--rotation-angle", `${start}deg`);
    });
    core.style.setProperty("--core-delta", "0deg");
    illustration.classList.remove("is-orbiting");
  };

  const start = () => {
    if (frame !== null || reduceMotion.matches || document.hidden) return;
    previousTime = null;
    frame = window.requestAnimationFrame(draw);
  };

  const updateMotion = () => {
    if (reduceMotion.matches) {
      reset();
    } else if (document.hidden) {
      pause();
    } else {
      illustration.classList.add("is-orbiting");
      start();
    }
  };

  reduceMotion.addEventListener("change", updateMotion);
  document.addEventListener("visibilitychange", updateMotion);
  updateMotion();
})();
