(function () {
  var doc = document, root = doc.documentElement;

  // phone menu
  var menu = doc.querySelector('.menu'), nav = doc.getElementById('nav');
  function setMenu(open) {
    menu.setAttribute('aria-expanded', open);
    nav.classList.toggle('open', open);
  }
  menu.addEventListener('click', function () {
    setMenu(menu.getAttribute('aria-expanded') !== 'true');
  });
  doc.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && menu.getAttribute('aria-expanded') === 'true') { setMenu(false); menu.focus(); }
  });

  // light picker on the home page
  var pick = doc.querySelector('.pick fieldset');
  if (pick) {
    var say = doc.getElementById('say');
    var show = function (light, speak) {
      doc.querySelectorAll('.room').forEach(function (room) {
        var on = room.dataset.light === light;
        room.classList.toggle('on', on);
        if (on && speak) {
          var names = Array.from(room.querySelectorAll('li strong'), function (s) { return s.textContent; });
          say.textContent = room.querySelector('h3').textContent + ': ' + names.join(', ') + '.';
        }
      });
    };
    pick.addEventListener('change', function (e) { show(e.target.value, true); });
    show(pick.querySelector('input:checked').value, false);
  }

  // quote form on the contact page: checks the fields, sends nothing
  var form = doc.getElementById('quote');
  if (form) {
    form.noValidate = true;
    form.querySelector('button').disabled = false;
    var light = new URLSearchParams(location.search).get('light');
    if (['window', 'middle', 'none'].indexOf(light) > -1) form.elements.light.value = light;

    var check = function (el) {
      var v = el.value.trim(), msg = '';
      if (el.required && !v) msg = el.dataset.empty;
      else if (el.type === 'email' && !/^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(v)) msg = 'Check the e-mail address. It should look like name@example.com.';
      doc.getElementById(el.id + '-err').textContent = msg;
      el.setAttribute('aria-invalid', msg ? 'true' : 'false');
      return !msg;
    };
    var fields = Array.from(form.querySelectorAll('[required]'));
    fields.forEach(function (el) {
      el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', function () {
        if (el.getAttribute('aria-invalid') === 'true') check(el);
      });
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var wrong = fields.filter(function (el) { return !check(el); });
      if (wrong.length) { wrong[0].focus(); return; }
      var done = doc.getElementById('done');
      form.hidden = true;
      done.hidden = false;
      done.focus();
    });
  }
}());
