document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href]");
  if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
    return;
  }

  const target = new URL(link.href, window.location.href);
  if (target.origin !== window.location.origin || target.pathname === window.location.pathname) {
    return;
  }

  const status = document.getElementById("navigationStatus");
  if (status) {
    status.textContent = "Loading page...";
    status.classList.add("navigation-status-visible");
  }
});
