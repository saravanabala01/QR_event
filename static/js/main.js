// QR Code Based Event Check-in System - main client script.
document.addEventListener('DOMContentLoaded', function () {
    // Client-side validation for mobile numbers (server validation is authoritative).
    var mobile = document.querySelector('input[name="mobile"]');
    if (mobile) {
        mobile.addEventListener('input', function () {
            var ok = /^[6-9]\d{9}$/.test(mobile.value.trim());
            mobile.style.borderColor = mobile.value === '' ? '' : (ok ? '' : '#f87171');
        });
    }
});
