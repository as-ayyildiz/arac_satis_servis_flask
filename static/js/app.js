const menuToggle = document.getElementById("menuToggle");
const sidebar = document.getElementById("sidebar");

if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", (e) => {
        e.stopPropagation();
        sidebar.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
        if (sidebar.classList.contains("open") && !sidebar.contains(e.target)) {
            sidebar.classList.remove("open");
        }
    });
}

const todayDate = document.getElementById("todayDate");
if (todayDate) {
    todayDate.textContent = new Intl.DateTimeFormat("tr-TR", {
        day: "2-digit", month: "long", year: "numeric"
    }).format(new Date());
}
