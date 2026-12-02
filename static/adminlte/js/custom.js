(() => {
  const themeToggle = document.getElementById("themeToggle");
  const navbar = document.getElementById("mainNavbar");
  const sidebar = document.getElementById("mainSidebar");
  const brandLink = document.getElementById("brandLink");

  if (!themeToggle || !navbar || !sidebar || !brandLink) {
    return;
  }

  const setTheme = (theme) => {
    const darkMode = theme === "dark";
    document.body.classList.toggle("dark-mode", darkMode);
    navbar.classList.toggle("navbar-warning", !darkMode);
    navbar.classList.toggle("navbar-dark", darkMode);
    navbar.classList.toggle("bg-dark", darkMode);
    sidebar.classList.toggle("sidebar-light", !darkMode);
    sidebar.classList.toggle("sidebar-dark-primary", darkMode);
    brandLink.classList.toggle("bg-warning", !darkMode);
    brandLink.classList.toggle("bg-dark", darkMode);
    themeToggle.innerHTML = darkMode
      ? '<i class="fas fa-moon"></i>'
      : '<i class="fas fa-sun"></i>';
  };

  setTheme(localStorage.getItem("adminlteTheme") === "dark" ? "dark" : "light");

  themeToggle.addEventListener("click", (event) => {
    event.preventDefault();
    const nextTheme = document.body.classList.contains("dark-mode") ? "light" : "dark";
    setTheme(nextTheme);
    localStorage.setItem("adminlteTheme", nextTheme);
  });
})();
