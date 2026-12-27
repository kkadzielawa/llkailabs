document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("#post_form");
  if (!form) return;

  let hasUnsavedChanges = false;
  let formSubmitted = false;
  const markDirty = () => {
    hasUnsavedChanges = true;
  };

  form.addEventListener("input", markDirty, true);
  form.addEventListener("change", markDirty, true);
  form.addEventListener("submit", () => {
    formSubmitted = true;
  }, true);

  if (window.jQuery) {
    window.jQuery("#id_body").on("summernote.change", markDirty);
  }

  form.querySelectorAll(".article-admin-preview-link").forEach((link) => {
    link.addEventListener("click", (event) => {
      if (
        hasUnsavedChanges &&
        !window.confirm(
          "Your latest edits are not saved. This preview will show the last saved version. Open it anyway?"
        )
      ) {
        event.preventDefault();
      }
    });
  });

  window.addEventListener("beforeunload", (event) => {
    if (!hasUnsavedChanges || formSubmitted) return;
    event.preventDefault();
    event.returnValue = "";
  });
});
