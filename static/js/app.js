const menuToggle = document.getElementById("menuToggle");
const sidebar = document.getElementById("sidebar");

if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => sidebar.classList.toggle("open"));
}

const todayDate = document.getElementById("todayDate");
if (todayDate) {
    todayDate.textContent = new Intl.DateTimeFormat("tr-TR", {
        day: "2-digit", month: "long", year: "numeric"
    }).format(new Date());
}
