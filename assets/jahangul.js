// 일본어 단어장: 한글로 적은 일본어 발음(사쿠라, 아리가토, 곤니치와…)으로도 찾기
// 가나 읽기와 한글을 똑같은 '느슨한 발음 열쇠'로 바꿔서 비교해요.
//  - 한글 표기는 사람마다 달라서(가/카, 쓰/츠, 자/쟈, 오우/오, 닛폰/니폰) 일부러 느슨하게 맞춰요.
//  - 자음: ㄱㄲㅋ=k, ㄷㄸㅌ=t, ㅂㅃㅍ=p, ㅅㅆㅈㅉㅊ=s, ㄴ=n, ㅁ=m, ㄹ=r, ㅎ=h, ㅇ=없음
//  - 받침 ㄴㅇㅁ = ん(N), 다른 받침(っ)은 무시, 장음(おう·えい·ー)은 하나로
const JH = (() => {
  // 가나 → [자음, 모음]
  const T = {};
  const row = (cons, kana, vowels = "aiueo") => [...kana].forEach((k, i) => { if (k !== "・") T[k] = [cons, vowels[i]]; });
  row("", "あいうえお"); row("k", "かきくけこ"); row("k", "がぎぐげご");
  row("s", "さしすせそ"); row("s", "ざじずぜぞ");
  row("t", "た・・てと"); T["ち"] = ["s", "i"]; T["つ"] = ["s", "u"];
  row("t", "だ・・でど"); T["ぢ"] = ["s", "i"]; T["づ"] = ["s", "u"];
  row("n", "なにぬねの"); row("h", "はひふへほ"); row("p", "ばびぶべぼ"); row("p", "ぱぴぷぺぽ");
  row("m", "まみむめも"); row("r", "らりるれろ");
  T["や"] = ["", "ya"]; T["ゆ"] = ["", "yu"]; T["よ"] = ["", "yo"];
  T["わ"] = ["", "wa"]; T["を"] = ["", "o"]; T["ゔ"] = ["p", "u"];
  const SMALL_Y = { "ゃ": "ya", "ゅ": "yu", "ょ": "yo" }, SMALL_V = { "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o", "ゎ": "wa" };

  const kata2hira = s => s.replace(/[ァ-ヶ]/g, c => String.fromCharCode(c.charCodeAt(0) - 0x60));

  // 가나 문자열 → 토큰 목록
  function fromKana(s) {
    s = kata2hira((s || "").normalize("NFKC"));
    const out = [];
    for (const ch of s) {
      const last = out[out.length - 1];
      if (SMALL_Y[ch] && last && last.v === "i") { last.v = SMALL_Y[ch]; continue; }
      if (SMALL_V[ch] && last) { if (last.c === "h" && last.src === "ふ") last.c = "p"; last.v = SMALL_V[ch]; continue; } // ファ → 파
      if (ch === "っ" || ch === "ー") continue;
      if (ch === "ん") { out.push({ n: true }); continue; }
      const t = T[ch];
      if (t) out.push({ c: t[0], v: t[1], src: ch });
    }
    return out;
  }

  // 한글 → 토큰 목록
  const CHO = ["k", "k", "n", "t", "t", "r", "m", "p", "p", "s", "s", "", "s", "s", "s", "k", "t", "p", "h"];
  const JUNG = ["a", "e", "ya", "ye", "o", "e", "yo", "ye", "o", "wa", "we", "we", "yo", "u", "wo", "we", "wi", "yu", "u", "i", "i"];
  const JONG_N = new Set([4, 21, 16]); // ㄴ ㅇ ㅁ
  function fromHangul(s) {
    const out = [];
    for (const ch of s || "") {
      const code = ch.charCodeAt(0) - 0xac00;
      if (code < 0 || code > 11171) continue;
      const cho = Math.floor(code / 588), jung = Math.floor((code % 588) / 28), jong = code % 28;
      out.push({ c: CHO[cho], v: JUNG[jung] });
      if (JONG_N.has(jong)) out.push({ n: true });
    }
    return out;
  }

  // 토큰 → 느슨한 열쇠 문자열
  function key(tokens) {
    let res = "", prevV = "";
    for (const t of tokens) {
      if (t.n) { res += "N."; prevV = ""; continue; }
      let v = t.v;
      if (t.c === "s" && v[0] === "y") v = v.slice(1);     // しゃ=샤=자=쟈
      if (v === "ye") v = "e"; if (v === "wo") v = "o"; if (v === "we") v = "e";
      const base = v[v.length - 1];
      if (!t.c && v.length === 1 && prevV &&                 // 장음: おう·おお·えい·いい·うう·ああ
        (base === prevV || (prevV === "o" && base === "u") || (prevV === "e" && base === "i"))) continue;
      res += t.c + v + ".";
      prevV = base;
    }
    return res ? "." + res : "";  // 음절마다 점으로 나눠요: .sa.ku.ra. (음절 경계가 맞을 때만 찾아요)
  }

  const hasHangul = s => /[가-힣]/.test(s || "");
  const hangulKey = s => key(fromHangul(s));
  // 가나 읽기의 열쇠 (끝의 조사 は는 わ로도 읽어요: こんにちは → 곤니치와)
  function kanaKeys(s) {
    const k = key(fromKana(s));
    if (!k) return "";
    const h = kata2hira(s || "");
    return h.endsWith("は") ? k + " " + key(fromKana(h.slice(0, -1) + "わ")) : k;
  }
  return { hasHangul, hangulKey, kanaKeys };
})();
if (typeof module !== "undefined") module.exports = JH;
