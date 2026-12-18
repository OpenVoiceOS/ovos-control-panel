/* ovos-control-panel — a file locked with a passphrase, in the browser.
 *
 * A described page's download may be locked before it is saved ("lock") and
 * an upload unlocked before it is sent ("unlock"), so the device never sees
 * the passphrase. AES-GCM with a key from the passphrase (PBKDF2-SHA-256,
 * 600 000 rounds); the locked file is JSON, the same the Backup page has
 * always made (#209), so old files open and new ones open on older panels:
 *   {"ovos": "backup", "v": 1, "iter", "salt", "iv", "data", "name", "type"}
 * ("name" and "type", the file as it was, are new; older files have "what").
 *
 * WebCrypto is only there on https or on the device itself (localhost); a
 * panel reached as http://<address> locks the same way with a small library
 * of its own (static/vendor/noble, MIT), loaded only then. */
(function () {
  "use strict";
  var ROUNDS = 600000;
  var ENDING = ".ovosbackup";
  var subtle = window.isSecureContext && window.crypto && window.crypto.subtle;

  function b64(bytes) {
    var a = new Uint8Array(bytes), out = "";
    for (var i = 0; i < a.length; i += 0x8000) { out += String.fromCharCode.apply(null, a.subarray(i, i + 0x8000)); }
    return btoa(out);
  }
  function unb64(str) { return Uint8Array.from(atob(str), function (c) { return c.charCodeAt(0); }); }

  function noble() {
    if (window.OvosNobleCrypto) { return Promise.resolve(window.OvosNobleCrypto); }
    if (!noble.loading) {
      noble.loading = new Promise(function (ok, fail) {
        var sc = document.createElement("script");
        sc.src = "/static/vendor/noble/noble-crypto.js";
        sc.onload = function () { window.OvosNobleCrypto ? ok(window.OvosNobleCrypto) : fail(new Error("no crypto library")); };
        sc.onerror = function () { fail(new Error("no crypto library")); };
        document.head.appendChild(sc);
      });
    }
    return noble.loading;
  }

  /** AES-GCM with a key from the passphrase: {encrypt(bytes), decrypt(bytes)} → Promise<Uint8Array>. */
  function cipherFor(pass, salt, iter, iv) {
    var text = new TextEncoder().encode(pass);
    if (subtle) {
      return subtle.importKey("raw", text, "PBKDF2", false, ["deriveKey"]).then(function (base) {
        return subtle.deriveKey({name: "PBKDF2", hash: "SHA-256", salt: salt, iterations: iter}, base,
          {name: "AES-GCM", length: 256}, false, ["encrypt", "decrypt"]);
      }).then(function (key) {
        return {
          encrypt: function (b) { return subtle.encrypt({name: "AES-GCM", iv: iv}, key, b).then(function (x) { return new Uint8Array(x); }); },
          decrypt: function (b) { return subtle.decrypt({name: "AES-GCM", iv: iv}, key, b).then(function (x) { return new Uint8Array(x); }); }
        };
      });
    }
    return noble().then(function (n) {
      return n.pbkdf2Async(n.sha256, text, salt, {c: iter, dkLen: 32}).then(function (key) {
        return {
          encrypt: function (b) { return Promise.resolve(n.gcm(key, iv).encrypt(new Uint8Array(b))); },
          decrypt: function (b) { return Promise.resolve().then(function () { return n.gcm(key, iv).decrypt(b); }); }
        };
      });
    });
  }

  /** The bytes, locked: the text of the locked file. */
  function lock(bytes, pass, name, type) {
    var salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
    return cipherFor(pass, salt, ROUNDS, iv).then(function (c) { return c.encrypt(bytes); }).then(function (data) {
      return JSON.stringify({ovos: "backup", v: 1, name: name || "", type: type || "",
        iter: ROUNDS, salt: b64(salt), iv: b64(iv), data: b64(data)});
    });
  }

  /** A file's text, read as a locked file: the object, or null when it is not one. */
  function read(text) {
    var f;
    try { f = JSON.parse(text); } catch (e) { return null; }
    return f && f.ovos === "backup" && typeof f.data === "string" && f.salt && f.iv ? f : null;
  }

  /** A locked file opened: {bytes, name, type}; rejects with "wrong" when the passphrase does not open it. */
  function unlock(f, pass, fallbackName) {
    return cipherFor(pass, unb64(f.salt), Number(f.iter) || ROUNDS, unb64(f.iv)).then(function (c) {
      return c.decrypt(unb64(f.data)).then(function (plain) {
        return {bytes: plain, name: plainName(f, fallbackName), type: f.type || "application/gzip"};
      }, function () { throw new Error("wrong"); });
    });
  }

  /** The name of the file as it was: its own, or the locked file's without ".ovosbackup" (a backup: .tar.gz). */
  function plainName(f, lockedName) {
    var own = typeof f.name === "string" ? f.name.replace(/[\\/\x00-\x1f]/g, "_").slice(0, 150) : "";
    if (own) { return own; }
    var base = String(lockedName || "file").replace(/\.ovosbackup$/i, "");
    return /\.[a-z0-9]{1,10}$/i.test(base) ? base : base + ".tar.gz";
  }

  /** The locked file's name for a file: its endings (.tar.gz) replaced by .ovosbackup. */
  function lockedName(name) {
    return String(name || "file").replace(/(\.tar)?\.[a-z0-9]{1,10}$/i, "") + ENDING;
  }

  /** Save bytes or text as a file. */
  function save(data, name, type) {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([data], {type: type || "application/octet-stream"}));
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }

  window.OvosLocked = {lock: lock, read: read, unlock: unlock, lockedName: lockedName, save: save, ENDING: ENDING};
})();
