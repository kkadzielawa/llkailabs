# Technical article authoring

Articles use the existing Summernote rich-text editor. An optional Markdown file import converts a UTF-8 `.md` or `.markdown` file into the same stored rich-text format. The public page keeps the article HTML in the server response, then enhances code, formulas, and Mermaid diagrams in the browser.

Markdown imports support fenced code blocks with language names, tables, lists, and footnotes. The article title lives in the admin Title field; start body sections at `##`. A matching first `# Title` is dropped during import. Imported HTML is sanitized by the same public article allowlist.

## Taxonomy and learning paths

- Assign each article to the broad technical domain categories that best describe its subject. The seeded domains are LLM Internals from First Principles; LLM Training and Fine-Tuning; Retrieval-Augmented Generation; Agentic AI Systems Engineering; Production AI Platforms and Distributed Systems; and Classical Machine Learning and Applied Mathematics.
- Use tags for narrower technologies and concepts, such as a model architecture, training method, or database.
- A learning path is an ordered collection of existing articles. In the Learning Paths admin, enter its description, objectives, prerequisites, difficulty, and optional GitHub repository, then add lessons with explicit position numbers.
- An article can appear in more than one learning path. Only articles with Published status and a publication time that has arrived appear in public path pages and lesson navigation.
- Publishing a path controls its visibility; it does not indicate that the path is complete. Do not add lesson rows for articles that have not been written.

## Headings and text

- The article title is the page's `h1`. Start the article body at `h2`, then use `h3` and lower levels in order.
- Use the editor's Inline code style for identifiers and short commands.
- Use the editor's language-specific Code styles for fenced-style blocks. Available styles include Python, JavaScript, TypeScript, SQL, Bash, PowerShell, JSON, YAML, and Mermaid. Common Highlight.js languages can also be entered in Code View with a `language-<name>` class on `pre` or `code`.
- Tables, blockquotes, ordered lists, and unordered lists can be authored with the editor toolbar.

## Mathematics

Use `\( ... \)` or `$ ... $` for inline math. Use `\[ ... \]`, `$$ ... $$`, or a display environment for a block equation. AMS environments such as `equation` and `align` are numbered; starred forms are unnumbered. Escape a literal dollar sign as `\$`.

## Callouts

In Code View, wrap callout content in one of these elements:

```html
<aside class="callout callout-info" aria-label="Information">
  <p>Information for the reader.</p>
</aside>

<aside class="callout callout-warning" aria-label="Warning">
  <p>A warning about an assumption or limitation.</p>
</aside>

<aside class="callout callout-note" aria-label="Note">
  <p>An additional note.</p>
</aside>
```

## Figures and SVG

Use the image editor and provide descriptive alternative text. Add a caption with a `figure` and `figcaption` in Code View when useful:

```html
<figure>
  <img src="/media/diagrams/system.svg" alt="Request flow from client through retrieval to model response">
  <figcaption>Figure 1. Request and retrieval flow.</figcaption>
</figure>
```

SVG files are supported as images. Raw inline SVG markup is removed by the article sanitizer.

## Mermaid diagrams

Use the Mermaid diagram source style and enter diagram syntax, for example:

```mermaid
flowchart LR
  A[Question] --> B[Retrieve context]
  B --> C[Generate response]
```

Do not include Mermaid initialization directives or YAML front matter. They are blocked so article content cannot weaken Mermaid's strict rendering settings. Keep diagram source under 10,000 characters. Add `accTitle` and `accDescr` statements to provide an accessible name and description:

```text
accTitle: Request and retrieval path
accDescr: A question flows through retrieval before the model generates a response.
flowchart LR
  A[Question] --> B[Retrieve context]
  B --> C[Generate response]
```

The plain diagram source stays in the server-rendered page if JavaScript is unavailable.

## Footnotes

Use matching fragment links and IDs in Code View:

```html
<p>A claim with a note <a id="fnref-1" href="#fn-1" role="doc-noteref">[1]</a>.</p>
<section class="footnotes" aria-label="Footnotes">
  <ol>
    <li id="fn-1">The supporting source or explanation. <a href="#fnref-1" role="doc-backlink" aria-label="Back to footnote reference">↩</a></li>
  </ol>
</section>
```

## Rendering and safety

Article HTML is sanitized on every public render with an explicit tag, attribute, class, and URL-scheme allowlist. Script elements, event-handler attributes, inline styles, iframes, unsafe URL schemes, and raw inline SVG are not published. MathJax's `ui/safe` extension also filters URLs and styles written inside TeX. External links receive `noopener noreferrer`. Code, TeX, captions, tables, and article text remain in the initial HTML; JavaScript only adds syntax colors, copy buttons, formula layout, and Mermaid diagrams.
