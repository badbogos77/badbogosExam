const ALGO = { name: "AES-GCM", length: 256 };

async function deriveKey() {
  const fingerprint = [
    navigator.userAgent,
    navigator.language,
    `${screen.width}x${screen.height}`,
    Intl.DateTimeFormat().resolvedOptions().timeZone,
  ].join("|");

  const raw = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(fingerprint),
    { name: "PBKDF2" },
    false,
    ["deriveKey"],
  );
  return crypto.subtle.deriveKey(
    {
      name: "PBKDF2",
      salt: new TextEncoder().encode("exam-salt-v1"),
      iterations: 100_000,
      hash: "SHA-256",
    },
    raw,
    ALGO,
    false,
    ["encrypt", "decrypt"],
  );
}

export async function secureSet(key, value) {
  const ck = await deriveKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const enc = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    ck,
    new TextEncoder().encode(JSON.stringify(value)),
  );
  localStorage.setItem(
    key,
    JSON.stringify({ iv: [...iv], data: [...new Uint8Array(enc)] }),
  );
}

export async function secureGet(key) {
  const raw = localStorage.getItem(key);
  if (!raw) return null;
  try {
    const { iv, data } = JSON.parse(raw);
    const ck = await deriveKey();
    const dec = await crypto.subtle.decrypt(
      { name: "AES-GCM", iv: new Uint8Array(iv) },
      ck,
      new Uint8Array(data),
    );
    return JSON.parse(new TextDecoder().decode(dec));
  } catch {
    localStorage.removeItem(key);
    return null;
  }
}

export function secureClear(key) {
  localStorage.removeItem(key);
}
