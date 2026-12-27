document.addEventListener("DOMContentLoaded", async () => {
  const containers = [...document.querySelectorAll(".rich-copy")];
  if (!containers.length) return;

  const mermaidBlocks = [];

  const addCopyControl = (pre, code) => {
    if (pre.parentElement?.classList.contains("code-block-wrapper")) return;

    const wrapper = document.createElement("div");
    wrapper.className = "code-block-wrapper";
    const button = document.createElement("button");
    button.className = "code-copy-button";
    button.type = "button";
    button.textContent = "Copy";
    button.setAttribute("aria-label", "Copy code block");

    const status = document.createElement("span");
    status.className = "visually-hidden";
    status.setAttribute("aria-live", "polite");

    pre.parentNode.insertBefore(wrapper, pre);
    wrapper.append(button, pre, status);
    pre.tabIndex = 0;

    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code.textContent || "");
        button.textContent = "Copied";
        status.textContent = "Code copied to clipboard.";
      } catch {
        button.textContent = "Copy failed";
        status.textContent = "Clipboard access failed. Select the code block and copy it manually.";
      }

      window.setTimeout(() => {
        button.textContent = "Copy";
      }, 1800);
    });
  };

  containers.forEach((container) => {
    container.querySelectorAll("pre").forEach((pre) => {
      let code = pre.querySelector(":scope > code");
      if (!code) {
        code = document.createElement("code");
        while (pre.firstChild) code.appendChild(pre.firstChild);
        pre.appendChild(code);
      }

      const languageClass = [...pre.classList, ...code.classList].find((name) =>
        name.startsWith("language-")
      );
      const language = languageClass?.slice("language-".length) || "";
      if (languageClass) code.classList.add(languageClass);

      if (language === "mermaid") {
        const source = code.textContent || "";
        const isBlockedSource =
          source.length > 10000 ||
          /%%\s*\{/i.test(source) ||
          /^\s*---\s*\r?\n[\s\S]*?\r?\n---\s*(?:\r?\n|$)/m.test(source);

        if (isBlockedSource) {
          const note = document.createElement("p");
          note.className = "diagram-note";
          note.textContent = "This Mermaid diagram is too large or uses disabled configuration directives.";
          pre.insertAdjacentElement("afterend", note);
        } else {
          pre.classList.add("mermaid");
          pre.setAttribute("aria-label", "Mermaid diagram source");
          mermaidBlocks.push(pre);
        }
      } else if (window.hljs) {
        window.hljs.highlightElement(code);
      }

      addCopyControl(pre, code);
    });
  });

  if (mermaidBlocks.length && window.mermaid?.initialize && window.mermaid?.run) {
    window.mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      htmlLabels: false,
      flowchart: { htmlLabels: false },
      theme: "neutral",
      suppressErrorRendering: true,
    });

    try {
      await window.mermaid.run({ nodes: mermaidBlocks });
    } catch (error) {
      console.error("Mermaid could not render a technical diagram.", error);
    }
  }

  if (window.MathJax?.startup?.promise) {
    try {
      await window.MathJax.startup.promise;
      await window.MathJax.typesetPromise(containers);
    } catch (error) {
      console.error("MathJax could not typeset article content.", error);
    }
  }
});
