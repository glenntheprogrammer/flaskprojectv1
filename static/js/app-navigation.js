(() => {
  let activeRequest;

  const status = document.getElementById("navigationStatus");
  const content = document.getElementById("app-content");
  const pageScripts = document.getElementById("pageScripts");

  if (!content || !pageScripts) {
    return;
  }

  function setStatus(message) {
    if (!status) {
      return;
    }

    status.textContent = message;
    status.classList.toggle("navigation-status-visible", Boolean(message));
  }

  function updateActiveLink() {
    document.querySelectorAll("#mainSidebar a.nav-link[href]").forEach((link) => {
      const isActive = new URL(link.href, window.location.href).pathname === window.location.pathname;
      link.classList.toggle("active", isActive);

      if (isActive) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    });
  }

  function replacePageScripts(nextScripts) {
    pageScripts.replaceChildren();

    nextScripts.forEach((source) => {
      const script = document.createElement("script");
      Array.from(source.attributes).forEach((attribute) => {
        script.setAttribute(attribute.name, attribute.value);
      });
      script.textContent = source.textContent;
      pageScripts.appendChild(script);
    });
  }

  function destroyPageWidgets() {
    if (
      window.jQuery &&
      window.jQuery.fn.DataTable &&
      window.jQuery.fn.DataTable.isDataTable("#usersTable")
    ) {
      window.jQuery("#usersTable").DataTable().destroy();
    }
  }

  async function navigate(url, addHistoryEntry) {
    if (activeRequest) {
      activeRequest.abort();
    }

    const request = new AbortController();
    activeRequest = request;
    setStatus("Loading page...");

    try {
      const response = await fetch(url.href, {
        credentials: "same-origin",
        headers: { Accept: "text/html", "X-Requested-With": "XMLHttpRequest" },
        signal: request.signal,
      });

      if (request !== activeRequest) {
        return;
      }

      if (response.redirected || !response.ok || !response.headers.get("content-type")?.includes("text/html")) {
        window.location.assign(response.url || url.href);
        return;
      }

      const documentText = await response.text();
      const nextDocument = new DOMParser().parseFromString(documentText, "text/html");
      const nextContent = nextDocument.getElementById("app-content");
      const nextPageScripts = nextDocument.querySelectorAll("#pageScripts script");

      if (!nextContent || !nextDocument.getElementById("pageScripts")) {
        window.location.assign(response.url || url.href);
        return;
      }

      if (addHistoryEntry) {
        window.history.pushState({}, "", url.href);
      }

      destroyPageWidgets();
      content.innerHTML = nextContent.innerHTML;
      document.title = nextDocument.title;
      replacePageScripts(nextPageScripts);

      if (addHistoryEntry) {
        window.scrollTo(0, 0);
      }

      updateActiveLink();
      window.dispatchEvent(new CustomEvent("app:navigate", { detail: { url: window.location.href } }));
      setStatus("");
    } catch (error) {
      if (error.name === "AbortError") {
        return;
      }

      if (request === activeRequest) {
        window.location.assign(url.href);
      }
    } finally {
      if (request === activeRequest) {
        activeRequest = null;
        setStatus("");
      }
    }
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");

    if (
      !link ||
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      link.hasAttribute("download") ||
      (link.target && link.target !== "_self")
    ) {
      return;
    }

    const target = new URL(link.href, window.location.href);

    if (
      target.origin !== window.location.origin ||
      !["http:", "https:"].includes(target.protocol) ||
      (target.pathname === window.location.pathname && target.search === window.location.search)
    ) {
      return;
    }

    event.preventDefault();
    navigate(target, true);
  });

  window.addEventListener("popstate", () => {
    navigate(new URL(window.location.href), false);
  });

  updateActiveLink();
})();
