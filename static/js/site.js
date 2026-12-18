// QueueLess site script
// It does only two small jobs that Bootstrap's JavaScript used to do.

// 1. Phone menu: the button with three lines opens and closes the menu.
var menuButton = document.getElementById("nav-toggle");
var menu = document.getElementById("nav-menu");

if (menuButton && menu) {
    menuButton.addEventListener("click", function () {
        // "open" is a class in style.css that makes the menu visible
        menu.classList.toggle("open");
    });
}

// 3. Show / hide password: the eye button next to a password box.
//    Every button has data-target="id_of_the_input" in the HTML.
var eyeButtons = document.querySelectorAll(".password-eye");

for (var j = 0; j < eyeButtons.length; j++) {
    eyeButtons[j].addEventListener("click", function () {
        // Find the password box this button belongs to
        var box = document.getElementById(this.getAttribute("data-target"));
        if (!box) {
            return;
        }

        // Switch between hidden (password) and visible (text)
        if (box.type === "password") {
            box.type = "text";
            this.title = "Hide password";
            this.setAttribute("aria-label", "Hide password");
        } else {
            box.type = "password";
            this.title = "Show password";
            this.setAttribute("aria-label", "Show password");
        }
    });
}

// 2. Flash messages: clicking the X removes that message box.
var closeButtons = document.querySelectorAll(".alert-close");

for (var i = 0; i < closeButtons.length; i++) {
    closeButtons[i].addEventListener("click", function () {
        // "this" is the X button; its parent is the message box
        this.parentElement.remove();
    });
}
