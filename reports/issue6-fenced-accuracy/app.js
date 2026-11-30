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

  const exampleRoot = document.querySelector("#example-episode");
  if (exampleRoot) {
    const exampleSteps = [
      {
        kind: "TASK",
        title: "Validator → interaction bridge",
        description: "The validator starts one episode and sends the public task. The tool list contains execute_code; no private evaluation data is included.",
        payload: '{\n  "instruction": "How many unique songs are there across my Spotify song library, albums library and all playlists?",\n  "tools": ["execute_code"]\n}',
        from: "validator", to: "bridge", through: []
      },
      {
        kind: "PUBLIC TASK",
        title: "Bridge → runner → decision engine",
        description: "The bridge decodes the public input. The runner creates task state and the engine sees the objective, tool descriptions, and bounded history.",
        payload: '{\n  "objective": "How many unique songs …?",\n  "available_tool": "execute_code",\n  "history": [],\n  "completion_observed": false\n}',
        from: "bridge", to: "engine", through: ["runner"]
      },
      {
        kind: "ONBOARD",
        title: "Engine → public world: deterministic onboarding",
        description: "The injected public policy searches API documentation and authenticates Spotify through permitted Supervisor APIs. Tokens stay in variables and are not printed.",
        payload: 'Request: search_api_docs(query=objective), then Spotify login\n\nPublic output:\n  Relevant API schemas: …\n  Authenticated apps: ["spotify"]\n\nNo password or access token appears in the output.',
        from: "engine", to: "world", through: ["runner", "bridge"]
      },
      {
        kind: "PROMPT",
        title: "Engine → Qwen: objective plus public history",
        description: "The model request contains the objective, current state, remaining budgets, and the onboarding observation. Fenced-code auto routing is active because execute_code is present.",
        payload: '{\n  "objective": "How many unique songs …?",\n  "history": ["public schemas; Spotify authenticated"],\n  "completion_observed": false,\n  "format": "ACTION with one Python fence, or FINAL JSON"\n}',
        from: "engine", to: "model", through: []
      },
      {
        kind: "ACTION",
        title: "Qwen → engine: one aggregation action",
        description: "Qwen returns one fenced action. The parser accepts one complete Python block, checks its syntax, and returns the existing ActionDecision type.",
        payload: 'ACTION\n```python\nall_song_ids = set()\n# Paginate the song, album, and playlist libraries.\n# Add every song_id to the same set.\nprint(f"Total unique songs: {len(all_song_ids)}")\n```',
        from: "model", to: "engine", through: []
      },
      {
        kind: "EXECUTE",
        title: "Engine → runner → bridge → public world",
        description: "The engine validates the action. The runner sends exactly one execute_code request through the bridge; it does not call a private evaluator.",
        payload: '{\n  "name": "execute_code",\n  "arguments": {\n    "code": "paginate all three sources; collect song_id values; print the total"\n  }\n}',
        from: "engine", to: "world", through: ["runner", "bridge"]
      },
      {
        kind: "OBSERVATION",
        title: "Public world → engine: the computed total",
        description: "The observation shows the three source totals and the final unique count. This is public output, not a private score.",
        payload: '{\n  "status": "ok",\n  "observation": {\n    "output": "Song library: 16\\nAlbum library total: 46\\nPlaylists total: 81\\nTotal unique songs: 81"\n  }\n}',
        from: "world", to: "engine", through: ["bridge", "runner"]
      },
      {
        kind: "NEXT PROMPT",
        title: "Engine → Qwen: updated history",
        description: "The next prompt retains the public observation and the fact that public completion has not yet been observed.",
        payload: '{\n  "history": [..., "Total unique songs: 81"],\n  "completion_observed": false,\n  "remaining_action_attempts": 26\n}',
        from: "engine", to: "model", through: []
      },
      {
        kind: "NO MARKER",
        title: "Qwen → world: the first completion call",
        description: "The model calls complete_task(answer=81) but does not print its result. The public observation says only Execution successful, so the completion marker is absent.",
        payload: 'ACTION\n```python\napis.supervisor.complete_task(answer=81)\n```\n\nObservation: "Execution successful."\nRequired marker: "Marked the active task complete." → absent',
        from: "model", to: "world", through: ["engine", "runner", "bridge"]
      },
      {
        kind: "VERIFIED RETRY",
        title: "Engine → world: repeat completion with printed output",
        description: "A model success claim is held as a deferred final. Because matching public completion evidence is missing, the policy issues the call again with print(...), rather than releasing the claim.",
        payload: 'print(apis.supervisor.complete_task(answer=81))\n\nThe deferred final is not released yet.',
        from: "engine", to: "world", through: ["runner", "bridge"]
      },
      {
        kind: "COMPLETION",
        title: "Public world → engine: matching completion evidence",
        description: "The observation now contains the required marker for the printed completion call. The engine marks completion_observed=true and can release the deferred final without another model request.",
        payload: '{\n  "status": "ok",\n  "output": "{\\"message\\": \\"Marked the active task complete.\\"}"\n}\n\ncompletion_observed: true',
        from: "world", to: "engine", through: ["bridge", "runner"]
      },
      {
        kind: "FINAL",
        title: "Engine → bridge → validator: the final output",
        description: "The saved final is released with a string answer and explicit self-assessment. Independent private scoring happens later and never returns feedback to the agent.",
        payload: '{\n  "completed": true,\n  "answer": "81",\n  "confidence": 1.0,\n  "likely_incorrect": false,\n  "reason": "All three sources were retrieved; 81 unique songs were found."\n}',
        from: "engine", to: "validator", through: ["runner", "bridge"]
      }
    ];

    const nodes = new Map();
    exampleRoot.querySelectorAll("[data-component]").forEach((node) => {
      nodes.set(node.dataset.component, node);
    });
    const packet = exampleRoot.querySelector("#data-packet");
    const map = exampleRoot.querySelector("#component-map");
    const kind = exampleRoot.querySelector("#example-kind");
    const title = exampleRoot.querySelector("#example-step-title");
    const description = exampleRoot.querySelector("#example-step-description");
    const payload = exampleRoot.querySelector("#example-payload");
    const count = exampleRoot.querySelector("#example-step-count");
    const progress = exampleRoot.querySelector("#example-progress");
    const playButton = exampleRoot.querySelector('[data-example="play"]');
    const dots = exampleRoot.querySelector("#example-dots");
    let currentStep = 0;
    let timer = null;

    function positionPacket(node) {
      if (!node) return;
      const mapBox = map.getBoundingClientRect();
      const nodeBox = node.getBoundingClientRect();
      packet.style.left = `${nodeBox.left - mapBox.left + nodeBox.width / 2}px`;
      packet.style.top = `${nodeBox.top - mapBox.top + nodeBox.height / 2}px`;
    }

    function pauseExample() {
      if (timer) window.clearInterval(timer);
      timer = null;
      playButton.textContent = "Play example";
      playButton.setAttribute("aria-pressed", "false");
    }

    function drawStep(index, animate = true) {
      currentStep = (index + exampleSteps.length) % exampleSteps.length;
      const step = exampleSteps[currentStep];
      kind.textContent = step.kind;
      title.textContent = step.title;
      description.textContent = step.description;
      payload.textContent = step.payload;
      count.textContent = `Step ${currentStep + 1} / ${exampleSteps.length}`;
      progress.value = String(currentStep);
      dots.querySelectorAll("button").forEach((dot, dotIndex) => {
        dot.classList.toggle("active", dotIndex === currentStep);
        dot.setAttribute("aria-current", dotIndex === currentStep ? "step" : "false");
      });
      nodes.forEach((node) => node.classList.remove("active", "target"));
      const source = nodes.get(step.from);
      const target = nodes.get(step.to);
      source?.classList.add("active");
      target?.classList.add("active", "target");
      step.through.forEach((name) => nodes.get(name)?.classList.add("active"));
      packet.textContent = step.kind;
      packet.classList.add("ready");
      packet.style.transition = "none";
      positionPacket(source);
      if (animate && !reducedMotion.matches) {
        window.requestAnimationFrame(() => {
          packet.style.transition = "";
          positionPacket(target);
        });
      } else {
        positionPacket(target);
      }
    }

    exampleSteps.forEach((step, index) => {
      const dot = document.createElement("button");
      dot.type = "button";
      dot.setAttribute("aria-label", `Go to example step ${index + 1}: ${step.kind}`);
      dot.addEventListener("click", () => {
        pauseExample();
        drawStep(index);
      });
      dots.appendChild(dot);
    });

    exampleRoot.querySelector('[data-example="previous"]').addEventListener("click", () => {
      pauseExample();
      drawStep(currentStep - 1);
    });
    exampleRoot.querySelector('[data-example="next"]').addEventListener("click", () => {
      pauseExample();
      drawStep(currentStep + 1);
    });
    progress.addEventListener("input", () => {
      pauseExample();
      drawStep(Number(progress.value));
    });
    playButton.addEventListener("click", () => {
      if (timer) {
        pauseExample();
        return;
      }
      playButton.textContent = "Pause example";
      playButton.setAttribute("aria-pressed", "true");
      timer = window.setInterval(() => drawStep(currentStep + 1), 3000);
    });
    motionButton.addEventListener("click", pauseExample);
    window.addEventListener("resize", () => positionPacket(nodes.get(exampleSteps[currentStep].to)));

    if (reducedMotion.matches) {
      playButton.disabled = true;
      playButton.textContent = "Reduced motion";
    }
    drawStep(0, false);
  }
})();
