document.addEventListener('DOMContentLoaded', () => {
  // Theme Toggle
  const themeBtn = document.getElementById('theme-toggle');
  const themeLabel = document.getElementById('theme-label');
  const themeIcon = document.getElementById('theme-icon');
  
  const updateThemeUI = (theme) => {
    if(theme === 'dark') {
      themeLabel.textContent = 'Light';
      themeIcon.textContent = '☀️';
    } else {
      themeLabel.textContent = 'Dark';
      themeIcon.textContent = '🌙';
    }
  };

  // Initialize theme based on HTML attribute
  const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';
  updateThemeUI(currentTheme);

  themeBtn.addEventListener('click', () => {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    const newTheme = isDark ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', newTheme);
    updateThemeUI(newTheme);
  });

  // Scroll Progress Bar
  const progressBar = document.getElementById('scroll-progress');
  window.addEventListener('scroll', () => {
    const winScroll = document.body.scrollTop || document.documentElement.scrollTop;
    const height = document.documentElement.scrollHeight - document.documentElement.clientHeight;
    const scrolled = (winScroll / height) * 100;
    progressBar.style.width = scrolled + '%';
  });

  // Copy Button
  const copyBtn = document.querySelector('.copy-btn');
  copyBtn.addEventListener('click', () => {
    const code = document.querySelector('.code-install code').innerText;
    navigator.clipboard.writeText(code).then(() => {
      const originalText = copyBtn.innerText;
      copyBtn.innerText = 'Copied!';
      copyBtn.style.background = 'var(--ui-success)';
      setTimeout(() => {
        copyBtn.innerText = originalText;
        copyBtn.style.background = '';
      }, 2000);
    });
  });

  // Intersection Observer for Scroll Reveals
  const reveals = document.querySelectorAll('.reveal');
  const revealOptions = { threshold: 0.15, rootMargin: "0px 0px -50px 0px" };
  
  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('active');
        observer.unobserve(entry.target);
      }
    });
  }, revealOptions);

  reveals.forEach(reveal => {
    revealObserver.observe(reveal);
  });
  
  // Interactive Glow effect for cards
  const glowCards = document.querySelectorAll('.interactive-glow');
  glowCards.forEach(card => {
    card.addEventListener('mousemove', e => {
      const rect = card.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;
      card.style.setProperty('--mx', `${x}px`);
      card.style.setProperty('--my', `${y}px`);
    });
  });
});
  // OS Toggle
  const osBtns = document.querySelectorAll(".os-btn");
  const installCmd = document.getElementById("install-cmd");
  
  osBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      osBtns.forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      
      if(btn.dataset.os === "windows") {
        installCmd.innerText = "uv tool install git+https://github.com/Harshil-kumar-4/terrakit-iac.git --link-mode copy";
      } else {
        installCmd.innerText = "uv tool install git+https://github.com/Harshil-kumar-4/terrakit-iac.git";
      }
    });
  });

