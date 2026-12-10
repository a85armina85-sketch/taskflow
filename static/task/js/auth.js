// Password visibility controls for authentication forms.
document.addEventListener("click", function (event) {
    const button = event.target.closest(".toggle-password");
    if (!button) return;

    const inputId = button.dataset.target;
    const passwordInput = inputId
        ? document.getElementById(inputId)
        : document.getElementById("passwordInput");

    if (!passwordInput) return;

    const isVisible = passwordInput.type === "password";
    passwordInput.type = isVisible ? "text" : "password";
    button.classList.toggle("active", isVisible);
    button.setAttribute("aria-label", isVisible ? "پنهان کردن رمز" : "نمایش رمز");
    button.setAttribute("aria-pressed", String(isVisible));
});
