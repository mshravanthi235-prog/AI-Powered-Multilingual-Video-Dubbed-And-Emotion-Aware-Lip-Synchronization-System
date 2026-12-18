const form = document.getElementById("processForm");
const button = document.getElementById("processButton");

if (form && button) {
    form.addEventListener("submit", () => {
        button.disabled = true;
        button.textContent = "Processing... Please wait";
    });
}
