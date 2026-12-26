/* Ace Math with Me: the lesson page you can try ("Make a 10"), and the lesson video's chapters. */
(() => {
  const lang = (document.documentElement.lang || "en").slice(0, 2);
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  /* ---------- Try a lesson page ---------- */
  const T = {
    en: {
      start: (a, b) => `Here are ${a} and ${b}. Tap the orange counters to fill the first box!`,
      more: (n) => (n === 1 ? "Yes! Just 1 more to make 10." : `Yes! ${n} more to make 10.`),
      full: (r) => `The first box is full. That is 10, and ${r} more. What does that make?`,
      hint: (r) => `Look at the boxes: one full ten, and ${r} more. Try again!`,
      right: (a, b, r) => `Yes! ${a} + ${b} is the same as 10 + ${r}. You made a 10!`,
      move: "Move this counter to the first box", again: "Try another one", ask: (a, b) => `${a} + ${b} = ?`,
    },
    fr: {
      start: (a, b) => `Voici ${a} et ${b}. Touche les jetons orange pour remplir la première boîte\u202f!`,
      more: (n) => `Oui\u202f! Encore ${n} pour faire 10.`,
      full: (r) => `La première boîte est pleine. Ça fait 10, et encore ${r}. Combien en tout\u202f?`,
      hint: (r) => `Regarde les boîtes\u00a0: une dizaine pleine, et encore ${r}. Essaie encore\u202f!`,
      right: (a, b, r) => `Oui\u202f! ${a} + ${b}, c’est pareil que 10 + ${r}. Tu as fait une dizaine\u202f!`,
      move: "Déplacer ce jeton dans la première boîte", again: "Essaie un autre", ask: (a, b) => `${a} + ${b} = ?`,
    },
    es: {
      start: (a, b) => `Aquí hay ${a} y ${b}. ¡Toca las fichas naranjas para llenar la primera caja!`,
      more: (n) => (n === 1 ? "¡Sí! Falta solo 1 para llegar a 10." : `¡Sí! Faltan ${n} para llegar a 10.`),
      full: (r) => `La primera caja está llena. Son 10, y ${r} más. ¿Cuánto es en total?`,
      hint: (r) => `Mira las cajas: una decena completa y ${r} más. ¡Prueba otra vez!`,
      right: (a, b, r) => `¡Sí! ${a} + ${b} es lo mismo que 10 + ${r}. ¡Formaste una decena!`,
      move: "Mover esta ficha a la primera caja", again: "Prueba otra", ask: (a, b) => `${a} + ${b} = ?`,
    },
  };
  const L = T[lang] || T.en;
  const SUMS = [[8, 5], [9, 4], [7, 6], [8, 6], [9, 7], [7, 5]];

  document.querySelectorAll("[data-am-demo]").forEach((demo) => {
    const [first, second] = demo.querySelectorAll(".am-frame");
    const say = demo.querySelector("[data-say]"), eq = demo.querySelector("[data-eq]");
    const choices = demo.querySelector("[data-choices]"), pip = demo.querySelector("[data-pip]");
    const face = (mood) => { pip.src = `${demo.dataset.img}pip-${mood}.webp`; };
    let turn = 0, a = 8, b = 5, moved = 0, started = false;

    const cells = (frame) => [...frame.children];
    const dot = (color) => { const d = document.createElement("span"); d.className = `am-dot am-dot--${color}`; return d; };

    function deal() {
      [a, b] = SUMS[turn % SUMS.length];
      moved = 0;
      first.classList.remove("is-full");
      second.removeAttribute("aria-hidden");
      cells(first).forEach((c, i) => c.replaceChildren(...(i < a ? [dot("b")] : [])));
      cells(second).forEach((c, i) => {
        c.replaceChildren();
        if (i >= b) return;
        const t = document.createElement("button");
        t.type = "button"; t.className = "am-dot am-dot--o"; t.setAttribute("aria-label", L.move);
        t.addEventListener("click", () => move(t));
        c.append(t);
      });
      first.classList.add("is-next");
      eq.textContent = `${a} + ${b}`;
      say.textContent = L.start(a, b);
      choices.replaceChildren();
      face("happy");
    }

    function move(t) {
      if (a + moved >= 10) return;
      if (!started) { started = true; window.favaliaTrack?.("demo_start", { game: "ace-math-with-me" }); }
      const from = t.getBoundingClientRect(), hadFocus = document.activeElement === t;
      const to = cells(first)[a + moved], d = dot("o");
      t.remove();
      to.append(d);
      moved += 1;
      if (!calm.matches && d.animate) {
        const now = d.getBoundingClientRect();
        d.animate([{ transform: `translate(${from.left - now.left}px, ${from.top - now.top}px)` }, { transform: "none" }],
          { duration: 420, easing: "cubic-bezier(.3, .9, .3, 1.15)" });
      }
      const need = 10 - a - moved;
      eq.textContent = `${a + moved} + ${b - moved}`;
      if (need > 0) {
        say.textContent = L.more(need);
        if (hadFocus) second.querySelector("button")?.focus();
      } else ask();
    }

    function ask() {
      const rest = b - moved, sum = a + b;
      first.classList.add("is-full");
      first.classList.remove("is-next");
      // Line the counters that are left up from the first spot, as in the app.
      const left = [...second.querySelectorAll("button")];
      cells(second).forEach((c, i) => c.replaceChildren(...(i < left.length ? [dot("o")] : [])));
      eq.textContent = `10 + ${rest} = ?`;
      say.textContent = L.full(rest);
      choices.replaceChildren(...[sum - 1, sum, sum + 1].map((n) => {
        const c = document.createElement("button");
        c.type = "button"; c.className = "am-choice"; c.textContent = n;
        c.addEventListener("click", () => {
          if (n === sum) return done(rest, sum);
          c.disabled = true;
          face("thinking");
          say.textContent = L.hint(rest);
        });
        return c;
      }));
      choices.querySelector("button").focus({ preventScroll: true });
    }

    function done(rest, sum) {
      face("cheer");
      say.textContent = L.right(a, b, rest);
      eq.textContent = `${a} + ${b} = ${sum}`;
      const again = document.createElement("button");
      again.type = "button"; again.className = "btn"; again.textContent = L.again;
      again.addEventListener("click", () => { turn += 1; deal(); second.querySelector("button")?.focus({ preventScroll: true }); });
      choices.replaceChildren(again);
      again.focus({ preventScroll: true });
      window.favaliaTrack?.("demo_end", { game: "ace-math-with-me", score: turn + 1, reason: "solved" });
    }

    deal();
  });

  /* ---------- Lesson video: chapters, and links like ?t=74 ---------- */
  const video = document.querySelector("[data-am-video]");
  if (!video) return;
  const marks = [...document.querySelectorAll("[data-seek]")];
  const seek = (s, play) => {
    const go = () => { video.currentTime = s; if (play) video.play()?.catch?.(() => {}); };
    if (video.readyState >= 1) return go();
    video.addEventListener("loadedmetadata", go, { once: true });
    video.preload = "metadata";
    video.load();
  };
  marks.forEach((m) => m.addEventListener("click", (e) => {
    e.preventDefault();
    seek(Number(m.dataset.seek), true);
    video.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  }));
  video.addEventListener("timeupdate", () => {
    const now = marks.filter((m) => Number(m.dataset.seek) <= video.currentTime + 0.2).pop();
    marks.forEach((m) => (m === now && video.currentTime > 0 ? m.setAttribute("aria-current", "true") : m.removeAttribute("aria-current")));
  });
  video.addEventListener("play", () => window.favaliaTrack?.("video_start", { game: "ace-math-with-me", language: lang }), { once: true });
  const t = parseInt(new URLSearchParams(location.search).get("t"), 10);
  if (t >= 0) seek(t, false);
})();
