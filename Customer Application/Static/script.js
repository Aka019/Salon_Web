document.addEventListener('DOMContentLoaded', function () {
    // Note: Navigation toggle functionality removed - new layout doesn't use hamburger menu
    
    if (document.getElementById('wait-main')) {
        fetchCurrentWaitTime();
        setInterval(fetchCurrentWaitTime, 15000);
    }
    // Ensure booking form scroll helper is available on DOM ready
    window.scrollToBookingForm = function() {
        const el = document.getElementById('bookingFormStep');
        if (!el) return;
        // Center the form then nudge the viewport so the form sits lower on small screens
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        // Bigger negative offset to ensure full form visible when keyboard opens
        setTimeout(() => {
            // Try a larger offset first; browsers differ so use a safe range
            const extraOffset = window.innerWidth <= 600 ? -140 : -80;
            window.scrollBy({ top: extraOffset, left: 0, behavior: 'smooth' });
        }, 450);
    };

    initGalleryCarousel();
});

function initGalleryCarousel() {
    const carousel = document.querySelector('.gallery-carousel');
    if (!carousel) return;

    const track = carousel.querySelector('.carousel-track');
    const slides = Array.from(carousel.querySelectorAll('.gallery-slide'));
    const prevBtn = carousel.querySelector('.carousel-control.prev');
    const nextBtn = carousel.querySelector('.carousel-control.next');
    const dots = Array.from(carousel.querySelectorAll('.carousel-dot'));
    let currentIndex = 0;
    const slideCount = slides.length;
    const autoAdvance = 6500;
    let timer = null;

    const updateCarousel = (index) => {
        currentIndex = (index + slideCount) % slideCount;
        track.style.transform = `translateX(-${currentIndex * 100}%)`;
        dots.forEach((dot, dotIndex) => dot.classList.toggle('active', dotIndex === currentIndex));
    };

    const resetTimer = () => {
        if (timer) clearInterval(timer);
        timer = setInterval(() => updateCarousel(currentIndex + 1), autoAdvance);
    };

    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            updateCarousel(currentIndex - 1);
            resetTimer();
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            updateCarousel(currentIndex + 1);
            resetTimer();
        });
    }

    dots.forEach((dot) => {
        dot.addEventListener('click', () => {
            const targetIndex = Number(dot.dataset.slide);
            updateCarousel(targetIndex);
            resetTimer();
        });
    });

    updateCarousel(0);
    resetTimer();
}

function fetchCurrentWaitTime() {
    const waitEl = document.getElementById('wait-main');
    const statusEl = document.getElementById('wait-status');

    if (!waitEl || !statusEl) return;

    // Get current time in Eastern timezone parts
    const now = new Date();
    const options = { timeZone: 'America/New_York', hour: '2-digit', minute: '2-digit', hour12: false };
    const timeParts = new Intl.DateTimeFormat('en-US', options).formatToParts(now);
    const hour = parseInt(timeParts.find(part => part.type === 'hour')?.value || '0', 10);
    const minute = parseInt(timeParts.find(part => part.type === 'minute')?.value || '0', 10);
    const totalMinutes = hour * 60 + minute;

    // Salon hours: 10:00 (600) to 23:30 (1410)
    if (totalMinutes < 600 || totalMinutes > 1410) {
        waitEl.textContent = 'Salon Closed';
        statusEl.textContent = '❌ Closed';
        statusEl.className = 'status-chip';
        const suggestion = document.getElementById('wait-suggestion');
        if (suggestion) suggestion.textContent = 'We are currently closed. Please visit during operating hours.';
        return;
    }

    const location = 'Moonlight Hair Salon';
    const today = new Date().toISOString().split('T')[0];
    const service = waitEl.dataset.service || '';

    fetch('/wait_time', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: `location=${encodeURIComponent(location)}&date=${encodeURIComponent(today)}&service=${encodeURIComponent(service)}`
    })
        .then(response => response.json())
        .then(data => {
            const waitMinutes = (typeof data.wait_minutes === 'number') ? data.wait_minutes : (typeof data.wait_minutes_min === 'number' ? data.wait_minutes_min : null);

            if (data.status === 'closed' || waitMinutes === null) {
                waitEl.textContent = 'Salon Closed';
                statusEl.textContent = '❌ Closed';
                statusEl.className = 'status-chip';
                const suggestion = document.getElementById('wait-suggestion');
                if (suggestion) suggestion.textContent = 'We are currently closed. Please visit during operating hours.';
                return;
            }

            if (typeof waitMinutes !== 'number' || Number.isNaN(waitMinutes)) {
                waitEl.textContent = 'Unavailable';
                statusEl.textContent = '⚠️ Try again';
                statusEl.className = 'status-chip';
                return;
            }

            const suggestion = document.getElementById('wait-suggestion');
            const progressFill = document.getElementById('wait-progress-fill');

            waitEl.textContent = `${waitMinutes} min`;

            const usedMinutes = waitMinutes;
            const maxWaitMinutes = 120;
            const progressPercent = Math.min((usedMinutes / maxWaitMinutes) * 100, 100);
            if (progressFill) progressFill.style.width = `${progressPercent}%`;

            let statusText = 'Low wait', statusClass = 'low', suggestionText = 'Great time to book — quick service available.';
            if (usedMinutes <= 30) {
                statusText = '✓ Low wait'; statusClass = 'low'; suggestionText = 'Great time to book — quick service available.';
            } else if (usedMinutes <= 60) {
                statusText = '⏱ Moderate wait'; statusClass = 'moderate'; suggestionText = 'A short wait is expected. Your slot will be ready soon.';
            } else {
                statusText = '⚠ High wait'; statusClass = 'high'; suggestionText = 'Busy now — choose a later slot for the fastest service.';
            }

            statusEl.textContent = statusText;
            statusEl.className = `status-chip ${statusClass}`;
            if (suggestion) suggestion.textContent = suggestionText;
        })
        .catch(() => {
            waitEl.textContent = 'Error';
            statusEl.textContent = '⚠️ Refresh';
            statusEl.className = 'status-chip';
            const suggestion = document.getElementById('wait-suggestion');
            if (suggestion) suggestion.textContent = 'Could not load live wait. Try again in a moment.';
        });
}

function goToQuickBooking() {
    window.location.href = '/booking';
}

// Backwards-compatible function name used in templates
function scrollToBookingForm() { window.scrollToBookingForm(); }
