// monto: small money formatting for the browser. Formats amounts with a currency's symbol, digit
// grouping and decimals, and parses them back. Published as window.Monto.
(function () {
  'use strict';

  const presets = {
    COP: { symbol: '$', decimals: 0, thousands: '.', decimal: ',', pattern: '%s %v', negative: '-%s %v' },
    USD: { symbol: 'US$', decimals: 2, thousands: ',', decimal: '.', pattern: '%s%v', negative: '-%s%v' },
    EUR: { symbol: '€', decimals: 2, thousands: '.', decimal: ',', pattern: '%v %s', negative: '-%v %s' },
    MXN: { symbol: '$', decimals: 2, thousands: ',', decimal: '.', pattern: '%s%v', negative: '-%s%v' },
    CLP: { symbol: '$', decimals: 0, thousands: '.', decimal: ',', pattern: '%s%v', negative: '-%s%v' },
    PEN: { symbol: 'S/', decimals: 2, thousands: ',', decimal: '.', pattern: '%s %v', negative: '-%s %v' },
  };
  let defaults = Object.assign({ zero: null, empty: '' }, presets.USD);

  function settings(opts) {
    if (!opts) {
      return defaults;
    }
    const base = opts.currency && presets[opts.currency] ? Object.assign({}, defaults, presets[opts.currency]) : defaults;
    return Object.assign({}, base, opts);
  }

  function group(digits, sep) {
    let out = '';
    let i = digits.length;
    while (i > 3) {
      out = sep + digits.slice(i - 3, i) + out;
      i -= 3;
    }
    return digits.slice(0, i) + out;
  }

  function blank(value) {
    return value === null || value === undefined || value === '' || value !== value;
  }

  // The digits of an amount, grouped, with the currency's decimals and no symbol.
  function number(value, opts) {
    const o = settings(opts);
    if (blank(value)) {
      return o.empty;
    }
    const neg = value < 0;
    const fixed = (neg ? -value : value).toFixed(o.decimals);
    const cut = fixed.indexOf('.');
    const whole = group(cut < 0 ? fixed : fixed.slice(0, cut), o.thousands);
    const body = cut < 0 ? whole : whole + o.decimal + fixed.slice(cut + 1);
    return neg ? '-' + body : body;
  }

  function format(value, opts) {
    const o = settings(opts);
    if (blank(value)) {
      return o.empty;
    }
    if (value === 0 && o.zero !== null) {
      return o.zero;
    }
    const neg = value < 0;
    const digits = number(neg ? -value : value, o);
    return (neg ? o.negative : o.pattern).replace('%s', o.symbol).replace('%v', digits);
  }

  function parse(text, opts) {
    const o = settings(opts);
    if (typeof text === 'number') {
      return text;
    }
    const neg = /^\s*-|\(.*\)/.test(String(text));
    let s = String(text).split(o.thousands).join('');
    s = s.split(o.decimal).join('.').replace(/[^\d.]/g, '');
    const n = parseFloat(s);
    if (n !== n) {
      return null;
    }
    return neg ? -n : n;
  }

  function config(opts) {
    defaults = settings(opts);
    return defaults;
  }

  window.Monto = { version: '2.3.0', presets, format, number, parse, config };
})();
