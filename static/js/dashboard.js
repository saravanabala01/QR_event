// Admin dashboard charts, fed by /api/admin/dashboard.
(function () {
    function makeChart(id, labels, data, label, color) {
        var el = document.getElementById(id);
        if (!el || typeof Chart === 'undefined') return;
        new Chart(el, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{ label: label, data: data, backgroundColor: color, borderColor: color }]
            },
            options: { responsive: true, scales: { y: { beginAtZero: true } } }
        });
    }
    fetch('/api/admin/dashboard')
        .then(function (r) { return r.json(); })
        .then(function (d) {
            var ev = d.event_stats || [];
            makeChart('eventChart',
                ev.map(function (e) { return e.title; }),
                ev.map(function (e) { return e.verified_registrations; }),
                'Verified registrations', 'rgba(0, 212, 255, 0.6)');
            var dep = d.department_stats || [];
            makeChart('deptChart',
                dep.map(function (x) { return x.department; }),
                dep.map(function (x) { return x.verified_registrations; }),
                'Verified registrations', 'rgba(168, 85, 247, 0.6)');
        })
        .catch(function () { /* charts are decorative; KPIs are server rendered */ });
})();
