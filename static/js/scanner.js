// Organizer QR scanner using html5-qrcode, with a manual-entry fallback.
(function () {
    var resultEl = document.getElementById('scan-result');
    var tokenInput = document.getElementById('token');
    var form = document.getElementById('scan-form');
    var csrfInput = document.querySelector('input[name="csrf_token"]');

    function showResult(status, message) {
        if (!resultEl) return;
        resultEl.hidden = false;
        resultEl.className = 'alert alert-' + (status === 'valid' ? 'success' : 'error');
        resultEl.textContent = message;
    }

    function checkToken(token) {
        if (!token) {
            showResult('invalid', 'No ticket code.');
            return;
        }
        var csrf = csrfInput ? csrfInput.value : '';
        fetch('/api/scan', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrf
            },
            body: JSON.stringify({ token: token })
        })
        .then(function (r) { return r.json(); })
        .then(function (d) {
            showResult(d.status, d.message || d.status);
        })
        .catch(function () {
            showResult('error', 'Could not reach the server.');
        });
    }

    if (form) {
        form.addEventListener('submit', function (e) {
            e.preventDefault();
            checkToken(tokenInput ? tokenInput.value.trim() : '');
        });
    }

    var reader = document.getElementById('reader');
    if (reader && typeof Html5Qrcode !== 'undefined') {
        var scanner = new Html5Qrcode('reader');
        var config = { fps: 10, qrbox: { width: 250, height: 250 } };
        scanner.start(
            { facingMode: 'environment' },
            config,
            function (decoded) {
                if (tokenInput) tokenInput.value = decoded;
                checkToken(decoded);
                scanner.pause(true);
            },
            function () { /* scanning frame errors are expected noise */ }
        ).catch(function () {
            // Camera unavailable (permissions / insecure context): manual entry still works.
        });
    }
})();
