// 공통 도우미: 언어 목록 · HTML 이스케이프 · 날짜 표시 · 저장소 · 발음 듣기
const U = (() => {
  // 홈 화면에 이 순서대로 보여요
  const LANGS = {
    en: { name: "영어", native: "English", flag: "🇺🇸", tts: "en-US" },
    ja: { name: "일본어", native: "日本語", flag: "🇯🇵", tts: "ja-JP" },
    zh: { name: "중국어", native: "中文", flag: "🇨🇳", tts: "zh-CN" },
    es: { name: "스페인어", native: "Español", flag: "🇪🇸", tts: "es-ES" },
  };
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const WD = ["일", "월", "화", "수", "목", "금", "토"];
  const fmtDate = d => {
    const [y, m, dd] = d.split("-").map(Number);
    return `${y}년 ${m}월 ${dd}일 (${WD[new Date(Date.UTC(y, m - 1, dd)).getUTCDay()]})`;
  };
  const store = {
    get(k, def) { try { const v = localStorage.getItem(k); return v === null ? def : JSON.parse(v); } catch { return def; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} },
  };
  // 예전 주소(?d=2026-10-18)는 스페인어 강의였어요 → es-2026-10-18
  const OLD_ID = /^\d{4}-\d{2}-\d{2}(-\d+)?$/;
  const fixId = id => (OLD_ID.test(id || "") ? "es-" + id : id);
  (function migrate() {
    if (store.get("migrated_v2", false)) return;
    const done = store.get("done", {}), known = store.get("known", {});
    const nd = {}, nk = {};
    for (const k in done) nd[fixId(k)] = done[k];
    for (const k in known) { const [id, ...w] = k.split("|"); nk[fixId(id) + "|" + w.join("|")] = known[k]; }
    store.set("done", nd); store.set("known", nk); store.set("migrated_v2", true);
  })();
  // 브라우저 내장 음성으로 발음 듣기
  function say(text, lang = "es") {
    if (!("speechSynthesis" in window)) return;
    speechSynthesis.cancel();
    const tts = (LANGS[lang] || LANGS.es).tts;
    const u = new SpeechSynthesisUtterance(text.replace(/\s*\/\s*/g, ", "));
    u.lang = tts; u.rate = 0.9;
    const v = speechSynthesis.getVoices().find(v => v.lang.replace("_", "-").startsWith(tts.slice(0, 2)));
    if (v) u.voice = v;
    speechSynthesis.speak(u);
  }
  // 스페인어 강세: 2음절 이상 단어의 강세 음절을 <span class="st">로 감싸요
  // 규칙: 악센트 부호(á é í ó ú)가 있으면 그 음절, 없으면 모음·n·s로 끝나면 끝에서 두 번째, 그 밖은 마지막 음절
  const ES_V = "aeiouáéíóúü", ES_STRONG = "aeoáéíóú", ES_ACC = "áéíóú";
  const ES_INSEP = new Set(["pr", "br", "tr", "dr", "cr", "kr", "gr", "fr", "pl", "bl", "cl", "kl", "gl", "fl", "tl"]);
  function esSyllables(w) {
    const l = w.toLowerCase(), n = l.length, isV = [];
    for (let i = 0; i < n; i++) isV[i] = ES_V.includes(l[i]) || (l[i] === "y" && i === n - 1 && i > 0 && ES_V.includes(l[i - 1]));
    // que·qui·gue·gui의 u는 소리 나지 않아요
    for (let i = 1; i < n; i++) if (l[i] === "u" && (l[i - 1] === "q" || (l[i - 1] === "g" && "eiéí".includes(l[i + 1] || "")))) isV[i] = false;
    const nuc = [];
    for (let i = 0; i < n;) {
      if (!isV[i]) { i++; continue; }
      let e = i + 1;
      while (e < n && isV[e] && !(ES_STRONG.includes(l[e - 1]) && ES_STRONG.includes(l[e]))) e++;
      nuc.push([i, e]); i = e;
    }
    if (nuc.length < 2) return null;
    const cuts = [0];
    for (let k = 0; k < nuc.length - 1; k++) {
      const a = nuc[k][1], b = nuc[k + 1][0], u = [];
      for (let i = a; i < b;) { const d = l.slice(i, i + 2); if (d === "ch" || d === "ll" || d === "rr" || ((d === "qu" || d === "gu") && !isV[i + 1])) { u.push([i, d]); i += 2; } else { u.push([i, l[i]]); i++; } }
      const m = u.length, pair = (x, y) => x[1].length === 1 && y[1].length === 1 && ES_INSEP.has(x[1] + y[1]);
      const keep = m <= 1 ? 0 : m === 2 ? (pair(u[0], u[1]) ? 0 : 1) : m === 3 ? (pair(u[1], u[2]) ? 1 : 2) : m - 2;
      cuts.push(keep < m ? u[keep][0] : b);
    }
    cuts.push(n);
    const syl = [];
    for (let k = 0; k < cuts.length - 1; k++) syl.push([cuts[k], cuts[k + 1]]);
    return syl;
  }
  // 스페인어 문장 속 영어 이름(채널명 등)은 표시하지 않아요
  const ES_SKIP = new Set(["easy", "spanish", "podcast", "learn", "with", "episode", "okay", "spain", "online", "email", "youtube", "instagram", "netflix", "whatsapp", "weekend", "selfie"]);
  function esStressWord(w) {
    const l = w.toLowerCase();
    if (ES_SKIP.has(l)) return esc(w);
    // -mente 부사는 앞부분(형용사)의 강세를 표시해요
    if (l.length > 6 && l.endsWith("mente")) {
      const stem = w.slice(0, -5), syl = esSyllables(stem);
      if (!syl) return `<span class="st">${esc(stem)}</span>${esc(w.slice(-5))}`;
      return esStressWord(stem) + esc(w.slice(-5));
    }
    const syl = esSyllables(w);
    if (!syl) return esc(w);
    let k = syl.findIndex(([a, b]) => [...l.slice(a, b)].some(c => ES_ACC.includes(c)));
    if (k < 0) k = /[aeiouns]$/.test(l) ? syl.length - 2 : syl.length - 1;
    const [a, b] = syl[k];
    return esc(w.slice(0, a)) + `<span class="st">${esc(w.slice(a, b))}</span>` + esc(w.slice(b));
  }
  const esStressPlain = text => String(text ?? "").split(/([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)/).map((p, i) => i % 2 ? esStressWord(p) : esc(p)).join("");
  // 숫자를 스페인어로 읽어요: 20 → veinte
  const ES_U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"];
  const ES_T = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"];
  const ES_H = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos", "ochocientos", "novecientos"];
  const es100 = n => n < 30 ? ES_U[n] : ES_T[Math.floor(n / 10)] + (n % 10 ? " y " + ES_U[n % 10] : "");
  const es1000 = n => n === 100 ? "cien" : n < 100 ? es100(n) : ES_H[Math.floor(n / 100)] + (n % 100 ? " " + es100(n % 100) : "");
  const esApo = w => w.replace(/veintiuno$/, "veintiún").replace(/uno$/, "un");
  function esNum(n) {
    if (!Number.isInteger(n) || n < 0 || n >= 1e9) return null;
    if (n < 1000) return es1000(n);
    if (n < 1e6) { const t = Math.floor(n / 1000), r = n % 1000; return (t === 1 ? "mil" : esApo(es1000(t)) + " mil") + (r ? " " + es1000(r) : ""); }
    const m = Math.floor(n / 1e6), r = n % 1e6;
    return (m === 1 ? "un millón" : esApo(esNum(m)) + " millones") + (r ? " " + esNum(r) : "");
  }
  function esNumWords(tok) {
    let m;
    if ((m = tok.match(/^(\d{1,2}):(\d{2})$/))) {
      const h = +m[1], mm = +m[2];
      if (h > 24 || mm > 59) return null;
      const hw = h === 1 ? "una" : h === 21 ? "veintiuna" : esNum(h);
      return hw + (mm === 0 ? "" : mm === 15 ? " y cuarto" : mm === 30 ? " y media" : " y " + esNum(mm));
    }
    if ((m = tok.match(/^(\d+),(\d{1,2})$/))) {
      if (m[1].length > 1 && m[1][0] === "0") return null;
      const d = m[2][0] === "0" ? m[2].split("").map(c => ES_U[+c]).join(" ") : esNum(+m[2]);
      return esNum(+m[1]) + " coma " + d;
    }
    const v = tok.replace(/\./g, "");
    if (v.length > 1 && v[0] === "0") return null;
    return esNum(+v);
  }
  // 글자에 붙은 숫자(A1, B2, 3er, 1º)는 그대로 둬요
  const ES_NUM_RE = /(?<![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9.,:])(\d{1,2}:\d{2}|\d{1,3}(?:\.\d{3})+|\d+,\d{1,2}(?!\d)|\d+)(%?)(?![A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9ºª°]|[.,:]\d)/g;
  function esStress(text) {
    const s = String(text ?? "");
    let out = "", last = 0;
    for (const m of s.matchAll(ES_NUM_RE)) {
      const w = esNumWords(m[1]);
      if (!w) continue;
      out += esStressPlain(s.slice(last, m.index)) + esc(m[0]) + `<span class="nw">(${esStressPlain(w + (m[2] ? " por ciento" : ""))})</span>`;
      last = m.index + m[0].length;
    }
    return out + esStressPlain(s.slice(last));
  }
  const loadIndex = () => fetch("lessons.json", { cache: "no-cache" }).then(r => r.json());
  return { LANGS, esc, fmtDate, store, say, loadIndex, fixId, esStress, esSyllables, esNum, esNumWords };
})();
