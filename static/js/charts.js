const canvas = document.getElementById("responseChart");

if (canvas) {
    const checks = JSON.parse(canvas.dataset.checks || "[]");
    const labels = checks.map((check) => check.checked_at.slice(11, 19));
    const values = checks.map((check) => check.response_time_ms);

    new Chart(canvas, {
        type: "line",
        data: {
            labels,
            datasets: [
                {
                    label: "Tempo de resposta (ms)",
                    data: values,
                    borderColor: "#2563eb",
                    backgroundColor: "rgba(37, 99, 235, 0.12)",
                    borderWidth: 2,
                    fill: true,
                    tension: 0.25,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "ms",
                    },
                },
            },
        },
    });
}