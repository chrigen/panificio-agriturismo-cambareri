// Passkey (WebAuthn): conversioni tra JSON del server e API del browser. Usato da login e impostazioni.
(function () {
  const b64uToBuf = (s) => { s = s.replace(/-/g, "+").replace(/_/g, "/"); s += "=".repeat((4 - (s.length % 4)) % 4); const b = atob(s); const u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };
  const bufToB64u = (buf) => { const u = new Uint8Array(buf); let s = ""; for (const c of u) s += String.fromCharCode(c); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };

  async function post(path, data) {
    const r = await fetch(path, { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" }, body: JSON.stringify(data || {}) });
    let j = {};
    try { j = await r.json(); } catch { /* risposta vuota */ }
    if (!r.ok) throw new Error(j.detail || j.error || `Errore ${r.status}`);
    return j;
  }

  function friendly(e) {
    if (e && e.name === "NotAllowedError") return "Operazione annullata o scaduta.";
    if (e && e.name === "InvalidStateError") return "Questa passkey è già registrata su questo dispositivo.";
    return (e && e.message) || "Errore";
  }

  async function register(nome) {
    if (!window.PublicKeyCredential) throw new Error("Questo browser non supporta le passkey: usa il codice a 6 cifre.");
    const o = await post("/api/auth/passkey/register/options");
    o.challenge = b64uToBuf(o.challenge);
    o.user.id = b64uToBuf(o.user.id);
    (o.excludeCredentials || []).forEach((c) => (c.id = b64uToBuf(c.id)));
    let cred;
    try { cred = await navigator.credentials.create({ publicKey: o }); } catch (e) { throw new Error(friendly(e)); }
    const r = cred.response;
    return post("/api/auth/passkey/register/verify", {
      nome,
      credential: {
        id: cred.id, rawId: bufToB64u(cred.rawId), type: cred.type,
        response: { clientDataJSON: bufToB64u(r.clientDataJSON), attestationObject: bufToB64u(r.attestationObject), transports: r.getTransports ? r.getTransports() : [] },
        clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {},
        authenticatorAttachment: cred.authenticatorAttachment || undefined,
      },
    });
  }

  async function login() {
    if (!window.PublicKeyCredential) throw new Error("Questo browser non supporta le passkey.");
    const o = await post("/api/auth/passkey/login/options");
    o.challenge = b64uToBuf(o.challenge);
    (o.allowCredentials || []).forEach((c) => (c.id = b64uToBuf(c.id)));
    let cred;
    try { cred = await navigator.credentials.get({ publicKey: o }); } catch (e) { throw new Error(friendly(e)); }
    const r = cred.response;
    return post("/api/auth/passkey/login/verify", {
      credential: {
        id: cred.id, rawId: bufToB64u(cred.rawId), type: cred.type,
        response: { clientDataJSON: bufToB64u(r.clientDataJSON), authenticatorData: bufToB64u(r.authenticatorData), signature: bufToB64u(r.signature), userHandle: r.userHandle ? bufToB64u(r.userHandle) : null },
        clientExtensionResults: cred.getClientExtensionResults ? cred.getClientExtensionResults() : {},
        authenticatorAttachment: cred.authenticatorAttachment || undefined,
      },
    });
  }

  window.Passkey = { register, login, post, supported: () => !!window.PublicKeyCredential };
})();
