/*
  Small shared helpers for QueueLess pages.

  The dashboards have their own polling code inside their templates,
  because they need to know which tokens to watch.
*/

// Read the CSRF token from the cookie, so POST requests from JavaScript work
function getCsrfToken() {
    var cookieValue = null;
    var cookies = document.cookie.split(";");

    for (var i = 0; i < cookies.length; i++) {
        var cookie = cookies[i].trim();
        if (cookie.startsWith("csrftoken=")) {
            cookieValue = cookie.substring("csrftoken=".length);
        }
    }

    return cookieValue;
}

// Stop a form from being submitted twice when the button is clicked fast
function preventDoubleSubmit() {
    var forms = document.querySelectorAll("form");

    for (var i = 0; i < forms.length; i++) {
        var form = forms[i];

        form.addEventListener("submit", function (event) {
            var button = event.target.querySelector("button[type='submit']");

            if (button && button.disabled === false) {
                // Disable after a tiny delay so the browser still sends the form
                setTimeout(function () {
                    button.disabled = true;
                }, 10);
            }
        });
    }
}

document.addEventListener("DOMContentLoaded", preventDoubleSubmit);
