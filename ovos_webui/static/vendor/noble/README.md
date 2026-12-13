# noble-crypto.js

AES-GCM ([@noble/ciphers](https://github.com/paulmillr/noble-ciphers) 2.4.0) and
PBKDF2-SHA-256 ([@noble/hashes](https://github.com/paulmillr/noble-hashes) 2.4.0),
MIT, by Paul Miller – bundled into one file for the Backup page, which loads it
only when the browser has no WebCrypto (the panel reached as `http://<address>`).
Files it locks open with WebCrypto and the other way round.

Made with:

```js
// entry.js
import { gcm } from "@noble/ciphers/aes.js";
import { pbkdf2Async } from "@noble/hashes/pbkdf2.js";
import { sha256 } from "@noble/hashes/sha2.js";
window.OvosNobleCrypto = { gcm, pbkdf2Async, sha256 };
```

    npm i @noble/ciphers@2.4.0 @noble/hashes@2.4.0 esbuild
    npx esbuild entry.js --bundle --minify --format=iife --legal-comments=inline --outfile=noble-crypto.js
