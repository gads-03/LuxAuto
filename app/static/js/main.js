// ── NAV TOGGLE (mobile) ──────────────────────────────────────
function toggleNav() {
  document.querySelector('.nav-links').classList.toggle('open');
}

// Close nav when clicking outside
document.addEventListener('click', function(e) {
  const nav = document.querySelector('.nav-links');
  const toggle = document.querySelector('.nav-toggle');
  if (nav && toggle && !nav.contains(e.target) && !toggle.contains(e.target)) {
    nav.classList.remove('open');
  }
});

// ── FILTER SIDEBAR TOGGLE (mobile) ──────────────────────────
function toggleFilter() {
  const sidebar = document.querySelector('.filter-sidebar');
  if (sidebar) sidebar.classList.toggle('open');
}

// ── AUTO-DISMISS FLASH MESSAGES ─────────────────────────────
document.addEventListener('DOMContentLoaded', function() {
  const flashes = document.querySelectorAll('.flash');
  flashes.forEach(function(flash) {
    setTimeout(function() {
      flash.style.opacity = '0';
      flash.style.transition = 'opacity 0.5s ease';
      setTimeout(function() { flash.remove(); }, 500);
    }, 4000);
  });
});

// ── NAVBAR SCROLL EFFECT ─────────────────────────────────────
window.addEventListener('scroll', function() {
  const navbar = document.querySelector('.navbar');
  if (navbar) {
    if (window.scrollY > 50) {
      navbar.style.background = 'rgba(10,10,10,0.98)';
    } else {
      navbar.style.background = 'rgba(10,10,10,0.92)';
    }
  }
});

// ── SMOOTH CARD ENTRANCE ANIMATION ──────────────────────────
document.addEventListener('DOMContentLoaded', function() {
  const cards = document.querySelectorAll('.car-card, .brand-tile, .why-card, .admin-stat-card, .market-panel, .market-stat');
  if (!cards.length) return;

  const observer = new IntersectionObserver(function(entries) {
    entries.forEach(function(entry, i) {
      if (entry.isIntersecting) {
        setTimeout(function() {
          entry.target.style.opacity = '1';
          entry.target.style.transform = 'translateY(0)';
        }, i * 80);
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.1 });

  cards.forEach(function(card) {
    card.style.opacity = '0';
    card.style.transform = 'translateY(20px)';
    card.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
    observer.observe(card);
  });
});

// ── IMAGE PREVIEW BEFORE UPLOAD (admin form) ────────────────
document.addEventListener('DOMContentLoaded', function() {
  if (document.querySelector('.gallery-upload')) return;
  const fileInput = document.querySelector('input[type="file"][multiple]');
  if (!fileInput) return;

  fileInput.addEventListener('change', function() {
    const existing = document.getElementById('upload-preview');
    if (existing) existing.remove();

    const preview = document.createElement('div');
    preview.id = 'upload-preview';
    preview.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;';

    Array.from(this.files).forEach(function(file) {
      if (!file.type.startsWith('image/')) return;
      const reader = new FileReader();
      reader.onload = function(e) {
        const img = document.createElement('img');
        img.src = e.target.result;
        img.style.cssText = 'width:90px;height:65px;object-fit:cover;border-radius:6px;border:1px solid rgba(201,168,76,0.3);';
        preview.appendChild(img);
      };
      reader.readAsDataURL(file);
    });

    fileInput.parentElement.appendChild(preview);
  });
});
