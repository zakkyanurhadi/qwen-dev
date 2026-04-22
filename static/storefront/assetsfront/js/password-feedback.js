(function () {
  function evaluateRules(value) {
    return {
      minLength: value.length >= 8,
      upper: /[A-Z]/.test(value),
      lower: /[a-z]/.test(value),
      number: /[0-9]/.test(value),
      special: /[^A-Za-z0-9]/.test(value),
    };
  }

  function scoreRules(result) {
    return Object.keys(result).reduce(function (score, key) {
      return score + (result[key] ? 1 : 0);
    }, 0);
  }

  function strengthMeta(score) {
    if (score <= 1) {
      return { label: 'Lemah', tone: 'weak', bars: 1 };
    }

    if (score <= 2) {
      return { label: 'Lemah', tone: 'weak', bars: 2 };
    }

    if (score === 3) {
      return { label: 'Sedang', tone: 'medium', bars: 3 };
    }

    if (score === 4) {
      return { label: 'Kuat', tone: 'strong', bars: 3 };
    }

    return { label: 'Sangat kuat', tone: 'strong', bars: 4 };
  }

  function findHost(input) {
    return input.closest('.fg') || input.closest('.pw-field') || input.closest('.password-field-wrap') || input.parentElement;
  }

  function buildPanel(groupId) {
    var panel = document.createElement('div');
    panel.className = 'auth-pw-feedback is-hidden';
    panel.id = 'auth-pw-feedback-' + groupId;

    panel.innerHTML = [
      '<div class="auth-pw-feedback__bars">',
      '<span class="auth-pw-feedback__bar" data-bar-index="1"></span>',
      '<span class="auth-pw-feedback__bar" data-bar-index="2"></span>',
      '<span class="auth-pw-feedback__bar" data-bar-index="3"></span>',
      '<span class="auth-pw-feedback__bar" data-bar-index="4"></span>',
      '</div>',
      '<div class="auth-pw-feedback__strength"></div>',
      '<div class="auth-pw-feedback__rules">',
      '<div class="auth-pw-feedback__rule" data-rule="minLength"><span class="auth-pw-feedback__check" aria-hidden="true"></span><span>Minimal 8 karakter</span></div>',
      '<div class="auth-pw-feedback__rule" data-rule="upper"><span class="auth-pw-feedback__check" aria-hidden="true"></span><span>Huruf besar (A-Z)</span></div>',
      '<div class="auth-pw-feedback__rule" data-rule="lower"><span class="auth-pw-feedback__check" aria-hidden="true"></span><span>Huruf kecil (a-z)</span></div>',
      '<div class="auth-pw-feedback__rule" data-rule="number"><span class="auth-pw-feedback__check" aria-hidden="true"></span><span>Angka (0-9)</span></div>',
      '<div class="auth-pw-feedback__rule" data-rule="special"><span class="auth-pw-feedback__check" aria-hidden="true"></span><span>Karakter spesial (!@#$%^&*)</span></div>',
      '</div>',
    ].join('');

    return panel;
  }

  function buildMatchRow(groupId) {
    var matchRow = document.createElement('div');
    matchRow.className = 'auth-pw-feedback__match is-neutral';
    matchRow.id = 'auth-pw-match-' + groupId;
    matchRow.hidden = true;
    matchRow.innerHTML =
      '<span class="auth-pw-feedback__check" aria-hidden="true"></span><span data-role="match-label">Password cocok</span>';
    return matchRow;
  }

  function updatePanel(panel, matchRow, value, confirmValue) {
    var rules = evaluateRules(value);
    var score = scoreRules(rules);
    var meta = strengthMeta(score);

    panel.classList.toggle('is-hidden', value.length === 0);

    var strength = panel.querySelector('.auth-pw-feedback__strength');
    if (strength) {
      strength.textContent = meta.label;
      strength.classList.remove('is-weak', 'is-medium', 'is-strong');
      strength.classList.add('is-' + meta.tone);
    }

    panel.querySelectorAll('.auth-pw-feedback__bar').forEach(function (bar, index) {
      bar.classList.remove('is-active', 'is-weak', 'is-medium', 'is-strong');
      if (index < meta.bars) {
        bar.classList.add('is-active', 'is-' + meta.tone);
      }
    });

    panel.querySelectorAll('.auth-pw-feedback__rule').forEach(function (ruleEl) {
      var ruleName = ruleEl.getAttribute('data-rule');
      var passed = !!rules[ruleName];
      ruleEl.classList.toggle('is-pass', passed);
      ruleEl.classList.toggle('is-fail', !passed);
    });

    if (matchRow) {
      matchRow.hidden = value.length === 0;
    }

    if (!matchRow) return;

    var matchLabel = matchRow.querySelector('[data-role="match-label"]');
    if (!confirmValue) {
      matchRow.classList.remove('is-pass', 'is-fail');
      matchRow.classList.add('is-neutral');
      if (matchLabel) matchLabel.textContent = 'Password cocok';
      return;
    }

    var isMatch = value.length > 0 && value === confirmValue;
    matchRow.classList.remove('is-neutral', 'is-pass', 'is-fail');
    matchRow.classList.add(isMatch ? 'is-pass' : 'is-fail');
    if (matchLabel) {
      matchLabel.textContent = isMatch ? 'Password cocok' : 'Password belum cocok';
    }
  }

  function attachFeedback(input) {
    var groupIdRaw = input.getAttribute('data-password-feedback');
    if (!groupIdRaw) return;

    var groupId = groupIdRaw.replace(/[^A-Za-z0-9_-]/g, '-');
    var host = findHost(input);
    if (!host) return;

    var confirmId = input.getAttribute('data-password-confirm');
    var confirmInput = confirmId ? document.getElementById(confirmId) : null;
    var confirmHost = confirmInput ? findHost(confirmInput) : null;

    var existingPanel = document.getElementById('auth-pw-feedback-' + groupId);
    if (existingPanel) {
      existingPanel.remove();
    }

    var existingMatchRow = document.getElementById('auth-pw-match-' + groupId);
    if (existingMatchRow) {
      existingMatchRow.remove();
    }

    var panel = buildPanel(groupId);
    host.insertAdjacentElement('afterend', panel);

    var matchRow = null;
    if (confirmInput) {
      matchRow = buildMatchRow(groupId);
      if (confirmHost) {
        confirmHost.insertAdjacentElement('afterend', matchRow);
      } else {
        panel.insertAdjacentElement('afterend', matchRow);
      }
    }

    var sync = function () {
      var confirmValue = confirmInput ? confirmInput.value : '';
      updatePanel(panel, matchRow, input.value || '', confirmValue);
    };

    input.addEventListener('input', sync);
    input.addEventListener('focus', sync);

    if (confirmInput) {
      confirmInput.addEventListener('input', sync);
      confirmInput.addEventListener('focus', sync);
    }

    sync();
  }

  function initAuthPasswordFeedback() {
    var inputs = document.querySelectorAll('input[data-password-feedback]');
    inputs.forEach(attachFeedback);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAuthPasswordFeedback);
  } else {
    initAuthPasswordFeedback();
  }

  window.initAuthPasswordFeedback = initAuthPasswordFeedback;
})();
