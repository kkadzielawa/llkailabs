document.addEventListener("DOMContentLoaded", () => {
  const containers = [...document.querySelectorAll(".rich-copy")];
  if (!containers.length) return;

  containers.forEach((container) => {
    container.querySelectorAll("pre").forEach((block) => {
      let code = block.querySelector(":scope > code");
      if (!code) {
        code = document.createElement("code");
        while (block.firstChild) code.appendChild(block.firstChild);
        block.appendChild(code);
      }

      const language = [...block.classList].find((name) => name.startsWith("language-"));
      if (language) code.classList.add(language);
    });
  });

  if (window.hljs) window.hljs.highlightAll();

  if (window.MathJax?.startup?.promise) {
    window.MathJax.startup.promise
      .then(() => window.MathJax.typesetPromise(containers))
      .catch((error) => console.error("MathJax could not typeset blog content.", error));
  }
});
