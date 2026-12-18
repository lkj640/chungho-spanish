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
  const esStress = text => String(text ?? "").split(/([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+)/).map((p, i) => i % 2 ? esStressWord(p) : esc(p)).join("");
  const loadIndex = () => fetch("lessons.json", { cache: "no-cache" }).then(r => r.json());
  return { LANGS, esc, fmtDate, store, say, loadIndex, fixId, esStress, esSyllables };
})();
