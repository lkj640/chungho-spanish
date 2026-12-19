#!/usr/bin/env python3
"""lessons/<언어>-<날짜>/script.txt + meta.json  →  data.json, 그리고 전체 목록 lessons.json

폴더 이름: <언어>-YYYY-MM-DD (같은 날 같은 언어가 또 있으면 -2, -3…)
언어 코드: en 영어 · ja 일본어 · zh 중국어 · es 스페인어 (meta.json의 "lang")
중국어(zh)는 pypinyin이 있으면 문장마다 병음(py)을 자동으로 달아요.
일본어(ja)는 pykakasi가 있으면 한자 위에 후리가나(rb)를 자동으로 달아요.
유튜브가 없는 강의는 meta.json에 "audio": "audio.m4a"처럼 같은 폴더의 오디오 파일을 적어요.

script.txt 형식
  END mm:ss                 영상 끝 시각
  [mm:ss]                   유튜브 transcript의 구간 시작 시각 (문장별로 [mm:ss.ss]도 돼요)
  ## 섹션 제목               (다음 줄부터 새 섹션)
  !img 파일이름.svg           (## 바로 다음 줄: 섹션 첫머리 그림, 강의 폴더 기준 경로)
  S | 원문 | 한국어            화자 코드는 meta.json의 speakers 참고
구간 안의 각 줄 시작 시각은 글자 수 비율로 나눠서 계산해요.

사용법:  python3 tools/build.py
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LESSONS = ROOT / "lessons"


def secs(s):
    m, s = s.split(":")
    return int(m) * 60 + float(s)


def parse_script(path):
    end = None
    chunks = []  # [start, [(section_or_None, speaker, es, ko), ...]]
    pending_sec = None
    pending_img = None
    imgs = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("END "):
            end = secs(line[4:].strip())
        elif m := re.fullmatch(r"\[(\d+:\d\d(?:\.\d+)?)\]", line):
            chunks.append([secs(m.group(1)), []])
        elif line.startswith("## "):
            pending_sec = line[3:].strip()
        elif line.startswith("!img "):
            pending_img = line[5:].strip()
        else:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) != 3 or not chunks:
                sys.exit(f"{path}:{n}: 형식 오류 → {raw}")
            chunks[-1][1].append((pending_sec, *parts))
            if pending_img:
                imgs[(len(chunks) - 1, len(chunks[-1][1]) - 1)] = pending_img
            pending_sec = None
            pending_img = None
    if end is None:
        sys.exit(f"{path}: END mm:ss 줄이 필요해요")

    sections = []
    for i, (start, rows) in enumerate(chunks):
        stop = chunks[i + 1][0] if i + 1 < len(chunks) else end
        total = sum(len(r[2]) for r in rows) or 1
        acc = 0
        for j, (sec, spk, es, ko) in enumerate(rows):
            t = round(start + (stop - start) * acc / total, 1)
            acc += len(es)
            if sec or not sections:
                sections.append({"title": sec or "대본", "lines": []})
                if (i, j) in imgs:
                    sections[-1]["img"] = imgs[(i, j)]
            sections[-1]["lines"].append({"t": t, "s": spk, "es": es, "ko": ko})
    return sections


PUNCT = str.maketrans({"，": ",", "。": ".", "！": "!", "？": "?", "；": ";", "：": ":", "、": ",",
                       "“": '"', "”": '"', "《": "«", "》": "»", "（": "(", "）": ")", "—": "—"})


# 여러 소리가 나는 글자(多音字)를 바로잡는 구절 — 틀린 병음이 보이면 여기에 추가하세요
PHRASES = {
    "这只": [["zhè"], ["zhī"]], "那只": [["nà"], ["zhī"]], "一只": [["yī"], ["zhī"]], "两只": [["liǎng"], ["zhī"]],
    "长达": [["cháng"], ["dá"]], "可以数": [["kě"], ["yǐ"], ["shǔ"]], "数着": [["shǔ"], ["zhe"]], "来数": [["lái"], ["shǔ"]], "米长": [["mǐ"], ["cháng"]], "要还": [["yào"], ["huán"]], "数不清": [["shǔ"], ["bu"], ["qīng"]], "种出": [["zhòng"], ["chū"]],
    "饱觉": [["bǎo"], ["jiào"]], "好觉": [["hǎo"], ["jiào"]], "觉也": [["jiào"], ["yě"]], "个觉": [["gè"], ["jiào"]],
    "哈喽": [["hā"], ["lou"]], "就得": [["jiù"], ["děi"]], "你得": [["nǐ"], ["děi"]], "大汗": [["dà"], ["hàn"]],
}

# 위 PHRASES는 pypinyin이 단어를 다르게 자르면 안 먹혀요. 그럴 땐 여기에 넣으면 자동 보정 뒤에 무조건 덮어써요 (한자만, 글자 수 = 병음 수)
FORCE = {
    "种东西": "zhòng dōng xī", "种水稻": "zhòng shuǐ dào", "种小麦": "zhòng xiǎo mài", "嚼劲": "jiáo jìn",
    "好好地": "hǎo hǎo de", "真正地": "zhēn zhèng de", "安静地": "ān jìng de", "大胆地": "dà dǎn de", "不说遥远的周末了": "bù shuō yáo yuǎn de zhōu mò le",
    "有点长": "yǒu diǎn cháng", "勇敢地": "yǒng gǎn de",
    "频繁地": "pín fán de", "快速地": "kuài sù de", "字地看": "zì de kàn", "大量地": "dà liàng de", "简单地": "jiǎn dān de", "不长对不对": "bù cháng duì bu duì",
    "盯着": "dīng zhe", "看中文": "kàn zhōng wén", "所以为了": "suǒ yǐ wèi le", "证明了": "zhèng míng le", "这只是": "zhè zhǐ shì", "弹窗": "tán chuāng", "平板当": "píng bǎn dàng", "撇捺": "piě nà", "还是被": "hái shì bèi",
    "不幸地": "bú xìng de", "准确地": "zhǔn què de", "批判性地": "pī pàn xìng de", "完美地": "wán měi de", "真实地": "zhēn shí de", "被动地": "bèi dòng de", "轻松地": "qīng sōng de", "顺畅地": "shùn chàng de",
    "单纯地": "dān chún de", "整齐地": "zhěng qí de", "熟练地": "shú liàn de", "一整只": "yì zhěng zhī", "米饭和面条": "mǐ fàn hé miàn tiáo",
    "最长的": "zuì cháng de", "玩着": "wán zhe", "看着": "kàn zhe",
    "习惯性地": "xí guàn xìng de", "更深地": "gèng shēn de", "猛地": "měng de", "死死地": "sǐ sǐ de", "孤零零地": "gū líng líng de", "避免地": "bì miǎn de", "自然而然地": "zì rán ér rán de", "必须得": "bì xū děi", "得深挖": "děi shēn wā", "不得不": "bù dé bù", "得出": "dé chū",
    "为什么": "wèi shén me", "害怕”得哭": "hài pà ” de kū",
    "长时间": "cháng shí jiān", "太长": "tài cháng", "更长": "gèng cháng", "时间长": "shí jiān cháng",
    "得不到": "dé bu dào", "不动地": "bú dòng de", "很好地": "hěn hǎo de",
    "背了": "bēi le", "睛干": "jing gān", "舒服的觉": "shū fu de jiào",
    "在地里": "zài dì li", "精准地": "jīng zhǔn de", "彻底地": "chè dǐ de", "不觉地": "bù jué de", "机械性地": "jī xiè xìng de",
    "行不通": "xíng bu tōng", "违背": "wéi bèi", "榨干": "zhà gān", "补觉": "bǔ jiào", "运转": "yùn zhuǎn", "床当": "chuáng dàng",
    "欢喜地": "huān xǐ de", "一举两得": "yì jǔ liǎng dé", "闭着": "bì zhe", "不好意思": "bù hǎo yì si", "舒服": "shū fu",
    "变长": "biàn cháng", "极长": "jí cháng", "在地下": "zài dì xià", "重构": "chóng gòu", "重塑": "chóng sù", "理解了": "lǐ jiě le", "估计得": "gū jì děi", "更地道": "gèng dì dao", 
    "慢慢地": "màn màn de", "自然地": "zì rán de", "更好地": "gèng hǎo de", "深入地": "shēn rù de", "极大地": "jí dà de", "大胆地": "dà dǎn de", "自觉地": "zì jué de", "努力地": "nǔ lì de", "小声地": "xiǎo shēng de", "默默地": "mò mò de", "轻轻地": "qīng qīng de", "做得到": "zuò de dào", "肯定都": "kěn dìng dōu", "看得到": "kàn de dào", "用得到": "yòng de dào", "很长": "hěn cháng", "来不长": "lái bù cháng", "分享": "fēn xiǎng",
    "人为什么": "rén wèi shén me", "都会": "dōu huì", "这只能": "zhè zhǐ néng", "落差": "luò chā", "身处": "shēn chǔ", "处在": "chǔ zài","卡在": "qiǎ zài", "打卡": "dǎ kǎ", "翻个": "fān ge", "这个": "zhè ge", 
    # zh-2026-12-07-2
    "藏起来": "cáng qǐ lái", "雪落下": "xuě luò xià", "声音调小": "shēng yīn tiáo xiǎo", "干干的": "gān gān de", "易觉得干": "yì jué de gān", "擦干": "cā gān", "慢地数": "màn de shǔ", "舒服地": "shū fu de", "慢悠悠地": "màn yōu yōu de", "一年分成": "yì nián fēn chéng",
}


DE_BEFORE_DI = "气由在目心静淡稳停慢真细快轻默悄"


def _han(c):
    return "\u4e00" <= c <= "\u9fff" or "\u3400" <= c <= "\u4dbf"


def _tone(syl):
    for ch in syl:
        for t, group in enumerate(("āēīōūǖ", "áéíóúǘ", "ǎěǐǒǔǚ", "àèìòùǜ"), 1):
            if ch in group:
                return t
    return 0


def add_pinyin(sections):
    try:
        from pypinyin import pinyin, load_phrases_dict
    except ImportError:
        print("  (pypinyin이 없어서 병음은 건너뛰어요: pip3 install pypinyin)")
        return
    load_phrases_dict(PHRASES)
    for s in sections:
        for l in s["lines"]:
            text = l["es"]
            # 한자는 한 글자씩, 나머지(문장부호 등)는 묶음으로 → pypinyin 결과와 1:1로 맞춰요
            toks, run = [], ""
            for c in text:
                if _han(c):
                    if run: toks.append(run); run = ""
                    toks.append(c)
                else:
                    run += c
            if run: toks.append(run)
            syls = [x[0] for x in pinyin(text)]
            if len(syls) == len(toks):
                # 一·不 성조 변화 (교재 표기 방식)
                for i, (c, y) in enumerate(zip(toks, syls)):
                    nxt = _tone(syls[i + 1]) if i + 1 < len(syls) and _han(toks[i + 1]) else 0
                    prev = toks[i - 1] if i else ""
                    if c == "一" and y == "yī" and nxt and prev not in ("第", "十") and toks[i + 1] not in "十二三四五六七八九":
                        syls[i] = "yí" if nxt == 4 else "yì"
                    elif c == "不" and y == "bù" and nxt == 4:
                        syls[i] = "bú"
                    # 부사어 표지 地 (安静地, 客气地…) · 보어 표지 得 (分析得太深刻) → 경성 de
                    elif c == "觉" and prev and prev in "睡个好饱午着":
                        syls[i] = "jiào"
                    elif c == "着" and prev == "不" and i + 1 < len(toks) and toks[i + 1] == "觉":
                        syls[i] = "zháo"
                    elif c == "数" and i + 1 < len(toks) and toks[i + 1] == "不":
                        syls[i] = "shǔ"
                    elif c == "地" and y == "dì" and prev and prev in DE_BEFORE_DI and i + 1 < len(toks) and _han(toks[i + 1]):
                        syls[i] = "de"
                    elif c == "得" and y == "dé" and prev and _han(prev) and prev not in "获取赢难记" and i + 1 < len(toks) and toks[i + 1] != "到":
                        syls[i] = "de"
                for key, val in FORCE.items():
                    v = val.split()
                    for i in range(len(toks) - len(key) + 1):
                        if "".join(toks[i:i + len(key)]) == key and all(len(t) == 1 for t in toks[i:i + len(key)]):
                            syls[i:i + len(key)] = v
            # 한자 한 글자마다 병음을 위에 달 수 있게 [[글자, 병음], …] (문장부호 등은 병음 없이)
            if len(syls) == len(toks):
                l["rb"] = [[c, y if _han(c) else ""] for c, y in zip(toks, syls)]
            out = ""
            for syl in syls:
                syl = syl.translate(PUNCT)
                if out and not (syl[:1] in ",.!?;:)»\"'—…" or out[-1] in "(«\"" or not syl.strip()):
                    out += " "
                out += syl
            l["py"] = re.sub(r"\s+", " ", out).strip()


def _kanji(c):
    return "\u4e00" <= c <= "\u9fff" or c in "々〆ヶ"


# pykakasi가 틀리게 읽는 말은 여기에 추가하세요 (원문: 읽기)
JA_FIX = {"八尺": "はっしゃく", "卵麺": "たまごめん", "璞": "ぼく", "真": "しん", "祀": "まつ", "泥": "どろ", "尽": "つ",
          "渇": "かわ", "入って": "はいって", "入っている": "はいっている", "分": "ぶん", "金": "かね", "飯": "はん", "歳": "さい",
          "深掘": "ふかぼ", "通して": "とおして", "間": "かん",
          "今日": "きょう", "日本": "にほん", "笑": "わら", "地道": "じみち", "後": "あと", "通り": "とおり",
          "習": "なら", "養": "やしな", "一人前": "いちにんまえ", "今頃": "いまごろ", "下積み": "したづみ", "根付く": "ねづく", "根っこ": "ねっこ",
          "人": "ひと", "小": "ちい", "頃": "ころ", "幹": "みき", "紐解": "ひもと",
          "頷": "うなず", "歪": "ゆが", "狩": "か", "従": "したが", "怒": "おこ"}
# 여러 토큰에 걸친 말은 여기서 통째로 덮어써요: 구절 → [[원문 조각, 읽기], …] (조각을 이으면 구절과 같아야 해요)
FORCE.update({"高兴地说": "gāo xìng de shuō", "不记得": "bù jì de"})
FORCE.update({"星期一觉得累": "xīng qī yī jué de lèi", "也觉得出去": "yě jué de chū qù"})  # 得出 보다 뒤에 적용
FORCE.update({"又是星期一了": "yòu shì xīng qī yī le", "我还给自己": "wǒ hái gěi zì jǐ", "还有为朋友": "hái yǒu wèi péng yǒu"})  # 2026-11-24 zh
FORCE.update({"紧张地": "jǐn zhāng de"})  # 2026-11-26 zh
FORCE.update({"粗暴地": "cū bào de", "无意识地": "wú yì shí de", "不断地": "bú duàn de", "短暂地": "duǎn zàn de", "诚实地": "chéng shí de", "生动地": "shēng dòng de", "反差": "fǎn chā", "是你得到了": "shì nǐ dé dào le"})  # 2026-11-26-2 zh
FORCE.update({"很多觉还是累": "hěn duō jiào hái shì lèi"})  # 2026-12-04 zh
FORCE.update({"温柔地": "wēn róu de", "做错了事": "zuò cuò le shì", "这种东西": "zhè zhǒng dōng xī"})  # 2026-11-30 zh
FORCE.update({"也不长": "yě bù cháng", "两种东西": "liǎng zhǒng dōng xī", "温和地笑": "wēn hé de xiào", "不停地": "bù tíng de"})  # 2026-12-01 zh
FORCE.update({"躺在地上": "tǎng zài dì shàng", "站着不动": "zhàn zhe bú dòng"})  # 2026-12-05 zh
FORCE.update({"或多或少地": "huò duō huò shǎo de", "犹豫地": "yóu yù de", "真诚地": "zhēn chéng de", "更深": "gèng shēn", "的当然": "de dāng rán"})  # 2026-12-07 zh
FORCE.update({"教我们画": "jiāo wǒ men huà", "步地做": "bù de zuò", "足够长": "zú gòu cháng", "背走": "bēi zǒu", "妻子": "qī zi"})  # 2026-12-10 zh
FORCE.update({"加上声调": "jiā shàng shēng diào", "负责任地": "fù zé rèn de", "那倒是": "nà dào shì", "直直地": "zhí zhí de", "里会教": "lǐ huì jiāo", "清楚地": "qīng chǔ de"})  # 2026-12-12 zh
FORCE.update({"人为了不落后": "rén wèi le bú luò hòu", "着急地": "zháo jí de", "牺牲了当下": "xī shēng le dāng xià", "切换": "qiē huàn", "掉头发": "diào tóu fa"})  # 2026-12-13 zh
FORCE.update({"他种了": "tā zhòng le", "高高兴兴地": "gāo gāo xìng xìng de", "平平安安地": "píng píng ān ān de", "塞翁": "sài wēng", "聪明了一点点": "cōng míng le yì diǎn diǎn"})  # 2026-12-14 zh
FORCE.update({"认为什么": "rèn wéi shén me", "温暖和工作": "wēn nuǎn hé gōng zuò"})  # 2026-12-15 zh
JA_FORCE = {"いつの間にか": [["いつの", ""], ["間", "ま"], ["にか", ""]], "ている間に": [["ている", ""], ["間", "あいだ"], ["に", ""]],
            "種明かし": [["種", "たね"], ["明", "あ"], ["かし", ""]], "3日間": [["3日間", "みっかかん"]], "10分間": [["10分間", "じゅっぷんかん"]],
            "朝10時": [["朝", "あさ"], ["10", ""], ["時", "じ"]], "前を通ると": [["前", "まえ"], ["を", ""], ["通", "とお"], ["ると", ""]], "月に一": [["月", "つき"], ["に", ""], ["一", "いち"]], "一日十分": [["一日", "いちにち"], ["十分", "じゅっぷん"]],
            "行っていきます": [["行", "おこな"], ["っていきます", ""]], "挑んで": [["挑", "いど"], ["んで", ""]], "異性の間の": [["異性", "いせい"], ["の", ""], ["間", "あいだ"], ["の", ""]],
            "厳しすぎる": [["厳", "きび"], ["しすぎる", ""]], "多い方がいい": [["多", "おお"], ["い", ""], ["方", "ほう"], ["がいい", ""]], "分かれました": [["分", "わ"], ["かれました", ""]],
            "進道若退": [["進道若退", "しんどうじゃくたい"]], "大音希声": [["大音希声", "たいおんきせい"]], "道徳経": [["道徳経", "どうとくきょう"]],
            "3ヶ月前": [["3ヶ月前", "さんかげつまえ"]], "3ヶ月目": [["3ヶ月目", "さんかげつめ"]], "1度外": [["1度", "いちど"], ["外", "そと"]],
            "いう風に": [["いう", ""], ["風", "ふう"], ["に", ""]], "通れない": [["通", "とお"], ["れない", ""]], "通して": [["通", "とお"], ["して", ""]],
            "分ける": [["分", "わ"], ["ける", ""]], "筋トレ": [["筋", "きん"], ["トレ", ""]], "弓の弦": [["弓", "ゆみ"], ["の", ""], ["弦", "つる"]],
            "床や": [["床", "ゆか"], ["や", ""]],
            "怒りが": [["怒", "いか"], ["りが", ""]], "床に": [["床", "ゆか"], ["に", ""]], "1分ぐらい": [["1分", "いっぷん"], ["ぐらい", ""]],
            "1日の": [["1日", "いちにち"], ["の", ""]], "後ろ": [["後", "うし"], ["ろ", ""]],
            "分かりません": [["分", "わ"], ["かりません", ""]], "失った": [["失", "うしな"], ["った", ""]], "銀行家": [["銀行家", "ぎんこうか"]],
            "怒れる": [["怒", "いか"], ["れる", ""]], "放たれた": [["放", "はな"], ["たれた", ""]], "365日休": [["365", ""], ["日", "にち"], ["休", "やす"]],
            "狩猟採集民": [["狩猟採集民", "しゅりょうさいしゅうみん"]], "潜って": [["潜", "もぐ"], ["って", ""]], "歴史学者": [["歴史学者", "れきしがくしゃ"]],
            "ウォール街": [["ウォール", ""], ["街", "がい"]], "との間に": [["との", ""], ["間", "あいだ"], ["に", ""]],
            "久坐傷肉": [["久坐傷肉", "きゅうざしょうにく"]], "久臥傷気": [["久臥傷気", "きゅうがしょうき"]],
            "黄帝内経": [["黄帝内経", "こうていだいけい"]], "1日中": [["1日中", "いちにちじゅう"]],
            "歩かずに": [["歩", "ある"], ["かずに", ""]], "1歩も": [["1歩", "いっぽ"], ["も", ""]],
            "全人口": [["全人口", "ぜんじんこう"]], "2日経": [["2日", "ふつか"], ["経", "た"]], "友人の数": [["友人", "ゆうじん"], ["の", ""], ["数", "かず"]],
            "心の傷": [["心", "こころ"], ["の", ""], ["傷", "きず"]], "傷つ": [["傷", "きず"], ["つ", ""]], "通すと": [["通", "とお"], ["すと", ""]],
            "身体中": [["身体中", "からだじゅう"]], "断った": [["断", "ことわ"], ["った", ""]],
            "分かる": [["分", "わ"], ["かる", ""]], "分かっ": [["分", "わ"], ["かっ", ""]], "分かり": [["分", "わ"], ["かり", ""]], "分かん": [["分", "わ"], ["かん", ""]],
            "分けて": [["分", "わ"], ["けて", ""]], "10分": [["10分", "じゅっぷん"]], "20分": [["20分", "にじゅっぷん"]], "30分": [["30分", "さんじゅっぷん"]], "45分": [["45分", "よんじゅうごふん"]],
            "親せき": [["親", "しん"], ["せき", ""]], "2人目": [["2人目", "ふたりめ"]], "何にも": [["何", "なん"], ["にも", ""]],
            "何なんだ": [["何", "なん"], ["なんだ", ""]], "上なんだ": [["上", "うえ"], ["なんだ", ""]]}

JA_FORCE.update({"楔形文字": [["楔形文字", "くさびがたもじ"]], "視覚野": [["視覚野", "しかくや"]], "言語野": [["言語野", "げんごや"]],
                 "側頭葉": [["側頭葉", "そくとうよう"]], "前部島皮質": [["前部島皮質", "ぜんぶとうひしつ"]], "23時59分": [["23時59分", "にじゅうさんじごじゅうきゅうふん"]],
                 "彼の": [["彼", "かれ"], ["の", ""]], "愛し": [["愛", "あい"], ["し", ""]], "秒の間に": [["秒", "びょう"], ["の", ""], ["間", "あいだ"], ["に", ""]],
                 "秒単位の間に": [["秒単位", "びょうたんい"], ["の", ""], ["間", "あいだ"], ["に", ""]], "ある種の": [["ある", ""], ["種", "しゅ"], ["の", ""]],
                 "毎日行って": [["毎日", "まいにち"], ["行", "おこな"], ["って", ""]], "シュメール人": [["シュメール", ""], ["人", "じん"]],
                 "失って": [["失", "うしな"], ["って", ""]], "失おう": [["失", "うしな"], ["おう", ""]]})
# ja-2026-11-20 (節約は我慢ではなく自由を買うこと)
JA_FORCE.update({"行方を": [["行方", "ゆくえ"], ["を", ""]], "語学習者": [["語", "ご"], ["学習者", "がくしゅうしゃ"]], "ある日": [["ある", ""], ["日", "ひ"]],
                 "惨め": [["惨", "みじ"], ["め", ""]], "という日": [["という", ""], ["日", "ひ"]], "月の半ば": [["月", "つき"], ["の", ""], ["半", "なか"], ["ば", ""]],
                 "至難の業": [["至難", "しなん"], ["の", ""], ["業", "わざ"]], "月に100": [["月", "つき"], ["に100", ""]], "優れた": [["優", "すぐ"], ["れた", ""]],
                 "抜け出す日": [["抜け出", "ぬけだ"], ["す", ""], ["日", "ひ"]]})
JA_FORCE.update({"厳しい": [["厳","きび"],["しい",""]], "厳しく": [["厳","きび"],["しく",""]], "受け止め": [["受","う"],["け",""],["止","と"],["め",""]],
  "面の皮": [["面","つら"],["の",""],["皮","かわ"]], "親から": [["親","おや"],["から",""]], "アメリカ人": [["アメリカ",""],["人","じん"]],
  "の源": [["の",""],["源","みなもと"]], "の証": [["の",""],["証","あかし"]], "風変わり": [["風変","ふうが"],["わり",""]],
  "的を射": [["的","まと"],["を",""],["射","い"]], "根付い": [["根付","ねづ"],["い",""]], "辛さ": [["辛","から"],["さ",""]]})
JA_FORCE.update({"人との間の": [["人", "ひと"], ["との", ""], ["間", "あいだ"], ["の", ""]]})  # 2026-11-26 ja
JA_FORCE.update({"扁桃体": [["扁桃体", "へんとうたい"]], "前帯状皮質": [["前帯状皮質", "ぜんたいじょうひしつ"]],
                 "鈍らせ": [["鈍", "にぶ"], ["らせ", ""]], "次がある": [["次", "つぎ"], ["がある", ""]], "の列に": [["の", ""], ["列", "れつ"], ["に", ""]],
                 "だった日の": [["だった", ""], ["日", "ひ"], ["の", ""]], "礼儀の間の": [["礼儀", "れいぎ"], ["の", ""], ["間", "あいだ"], ["の", ""]],
                 "システムの間で": [["システムの", ""], ["間", "あいだ"], ["で", ""]], "追求の間を": [["追求", "ついきゅう"], ["の", ""], ["間", "あいだ"], ["を", ""]]})  # 2026-12-04 ja
JA_FORCE.update({"こんな風に": [["こんな", ""], ["風", "ふう"], ["に", ""]], "最高値": [["最高値", "さいこうち"]], "血肉": [["血肉", "ちにく"]],
                 "脆くて": [["脆", "もろ"], ["くて", ""]], "直面した際": [["直面", "ちょくめん"], ["した", ""], ["際", "さい"]],
                 "しばらくの間": [["しばらくの", ""], ["間", "あいだ"]], "者の名を": [["者", "もの"], ["の", ""], ["名", "な"], ["を", ""]],
                 "紡いで": [["紡", "つむ"], ["いで", ""]], "耐え得る": [["耐", "た"], ["え", ""], ["得", "う"], ["る", ""]],
                 "を抱く": [["を", ""], ["抱", "いだ"], ["く", ""]], "弾き返": [["弾", "はじ"], ["き", ""], ["返", "かえ"]],
                 "を行っていた": [["を", ""], ["行", "おこな"], ["っていた", ""]], "欲しかった": [["欲", "ほ"], ["しかった", ""]],
                 "な物語として": [["な", ""], ["物語", "ものがたり"], ["として", ""]]})  # 2026-11-26-2 ja


JA_FORCE.update({"生と死": [["生", "せい"], ["と", ""], ["死", "し"]], "山中伸弥": [["山中伸弥", "やまなかしんや"]],  # 2026-12-09 ja
                 "山中ファクター": [["山中", "やまなか"], ["ファクター", ""]], "幹細胞": [["幹細胞", "かんさいぼう"]],
                 "一頭立て": [["一頭立", "いっとうだ"], ["て", ""]], "という一日": [["という", ""], ["一日", "いちにち"]],
                 "死の床": [["死", "し"], ["の", ""], ["床", "とこ"]], "生まれる前": [["生", "う"], ["まれる", ""], ["前", "まえ"]],
                 "ネズミの方": [["ネズミの", ""], ["方", "ほう"]], "何なのか": [["何", "なん"], ["なのか", ""]], "生に執着": [["生", "せい"], ["に", ""], ["執着", "しゅうちゃく"]]})
JA_FORCE.update({"あっという間": [["あっという", ""], ["間", "ま"]], "知らない間に": [["知", "し"], ["らない", ""], ["間", "あいだ"], ["に", ""]],  # 2026-12-14 ja
                 "今年": [["今年", "ことし"]], "ご飯食べ": [["ご", ""], ["飯", "はん"], ["食", "た"], ["べ", ""]], "買った日": [["買", "か"], ["った", ""], ["日", "ひ"]],
                 "次の日": [["次", "つぎ"], ["の", ""], ["日", "ひ"]], "電車の中": [["電車", "でんしゃ"], ["の", ""], ["中", "なか"]], "40話": [["40", ""], ["話", "わ"]]})
JA_FORCE.update({"生の日本語": [["生", "なま"], ["の", ""], ["日本語", "にほんご"]], "日が沈": [["日", "ひ"], ["が", ""], ["沈", "しず"]],  # 2026-12-17 ja
                 "に入る大きさ": [["に", ""], ["入", "はい"], ["る", ""], ["大", "おお"], ["きさ", ""]], "も入りやすく": [["も", ""], ["入", "はい"], ["りやすく", ""]],
                 "来た方": [["来", "き"], ["た", ""], ["方", "かた"]]})
JA_FORCE.update({"一日も休": [["一日", "いちにち"], ["も", ""], ["休", "やす"]], "一日に三時間": [["一日", "いちにち"], ["に", ""], ["三時間", "さんじかん"]],  # 2026-12-18 ja
                 "一日五分": [["一日", "いちにち"], ["五分", "ごふん"]], "穴を開け": [["穴", "あな"], ["を", ""], ["開", "あ"], ["け", ""]],
                 "時間が経つ": [["時間", "じかん"], ["が", ""], ["経", "た"], ["つ", ""]], "を淹れ": [["を", ""], ["淹", "い"], ["れ", ""]],
                 "勉強机": [["勉強机", "べんきょうづくえ"]], "したくない日": [["したくない", ""], ["日", "ひ"]]})
JA_FORCE.update({"お腹が空": [["お", ""], ["腹", "なか"], ["が", ""], ["空", "す"]], "お腹": [["お", ""], ["腹", "なか"]],  # 2026-12-19 ja
                 "日本人の間で": [["日本人", "にほんじん"], ["の", ""], ["間", "あいだ"], ["で", ""]], "定番中の定番": [["定番中", "ていばんちゅう"], ["の", ""], ["定番", "ていばん"]],
                 "焼き型": [["焼", "や"], ["き", ""], ["型", "がた"]], "高価すぎ": [["高価", "こうか"], ["すぎ", ""]], "大議論": [["大議論", "だいぎろん"]],
                 "頬張": [["頬張", "ほおば"]], "楽観的": [["楽観的", "らっかんてき"]], "真っ二つに割": [["真", "ま"], ["っ", ""], ["二", "ぷた"], ["つに", ""], ["割", "わ"]],
                 "パカッと割": [["パカッと", ""], ["割", "わ"]], "得をした": [["得", "とく"], ["をした", ""]], "のが粋だ": [["のが", ""], ["粋", "いき"], ["だ", ""]],
                 "香ばし": [["香", "こう"], ["ばし", ""]], "日本語学習": [["日本語学習", "にほんごがくしゅう"]]})

def add_ruby(sections):
    try:
        import pykakasi
    except ImportError:
        print("  (pykakasi가 없어서 후리가나는 건너뛰어요: pip3 install pykakasi)")
        return
    kks = pykakasi.kakasi()
    for s in sections:
        for l in s["lines"]:
            rb = []
            for tok in kks.convert(l["es"]):
                o, r = tok["orig"], tok["hira"]
                if not any(_kanji(c) for c in o):
                    rb.append([o, ""]); continue
                r = JA_FIX.get(o, r)
                # 앞뒤로 겹치는 가나(送り仮名)는 빼고 한자 부분에만 읽기를 달아요
                head = 0
                while head < len(o) and head < len(r) and not _kanji(o[head]) and o[head] == r[head]:
                    head += 1
                tail = 0
                while tail < len(o) - head and tail < len(r) - head and not _kanji(o[-1 - tail]) and o[-1 - tail] == r[-1 - tail]:
                    tail += 1
                ko, kr = o[head:len(o) - tail], r[head:len(r) - tail]
                kr = JA_FIX.get(ko, kr)
                if head: rb.append([o[:head], ""])
                rb.append([ko, kr])
                if tail: rb.append([o[len(o) - tail:], ""])
            # 연속된 가나 조각은 합쳐서 가볍게 · 「ヶ月」은 한 덩어리로
            merged = []
            for o, r in rb:
                if o == "月" and merged and merged[-1][0] == "ヶ":
                    merged[-1] = ["ヶ月", "かげつ"]; continue
                # 동사 연용형 + 方 = かた (炊き方·握り方), 그 밖에는 ほう (教わった方が)
                if o == "方" and r == "ほう" and merged and not merged[-1][1] and merged[-1][0][-1:] in "きしちにひみりぎじびいえけせてねめれげべ":
                    r = "かた"
                if merged and not r and not merged[-1][1]:
                    merged[-1][0] += o
                else:
                    merged.append([o, r])
            # 다음 글자를 봐야 정해지는 읽기: 入っている(はい), 深掘り(ふか)
            for j, (o, r) in enumerate(merged):
                nxt = merged[j + 1][0] if j + 1 < len(merged) else ""
                if o == "入" and nxt.startswith("っ"):
                    merged[j][1] = "はい"
                elif o == "深" and nxt.startswith("掘"):
                    merged[j][1] = "ふか"
            def cut(k):  # 위치 k가 읽기 없는 조각 한가운데면 둘로 나눠요
                i = 0
                for n, (o, r) in enumerate(merged):
                    if i < k < i + len(o) and not r:
                        merged[n:n + 1] = [[o[:k - i], ""], [o[k - i:], ""]]
                        return
                    i += len(o)
            for phrase, rep_rb in JA_FORCE.items():
                text = "".join(o for o, _ in merged)
                at = text.find(phrase)
                while at != -1:
                    cut(at); cut(at + len(phrase))
                    pos, i = [], 0
                    for o, _ in merged:
                        pos.append(i); i += len(o)
                    pos.append(i)
                    if at in pos and at + len(phrase) in pos:
                        a, b = pos.index(at), pos.index(at + len(phrase))
                        merged[a:b] = [list(x) for x in rep_rb]
                        pos, i = [], 0
                        for o, _ in merged:
                            pos.append(i); i += len(o)
                        pos.append(i)
                        text = "".join(o for o, _ in merged)
                    at = text.find(phrase, at + 1)
            l["rb"] = merged


def ja_ruby(text):
    """일본어 문장 하나 → [[원문 조각, 읽기], …]"""
    sec = [{"title": "", "lines": [{"es": text}]}]
    add_ruby(sec)
    return sec[0]["lines"][0].get("rb") or [[text, ""]]


def add_discussion_ruby(d):
    """토론 주제(일본어만)의 모든 문장에 후리가나를 달아요."""
    for k in ("intro", "bonus", "bonusEx"):
        if d.get(k):
            d[k + "Rb"] = ja_ruby(d[k])
    for q in d.get("questions", []):
        q["rb"] = ja_ruby(q["q"])
        q["hintsRb"] = [ja_ruby(h) for h in q.get("hints", [])]
    for e in d.get("expressions", []):
        e.append(ja_ruby(e[1]))


def main():
    index = []
    for d in sorted(p for p in LESSONS.iterdir() if p.is_dir()):
        meta_p, script_p = d / "meta.json", d / "script.txt"
        if not meta_p.exists():
            continue
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        data = {"id": d.name} | meta
        if script_p.exists():
            data["sections"] = parse_script(script_p)
            if meta.get("lang") == "zh":
                add_pinyin(data["sections"])
            elif meta.get("lang") == "ja":
                add_ruby(data["sections"])
        if meta.get("lang") == "ja" and data.get("discussion"):
            add_discussion_ruby(data["discussion"])
        (d / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        nlines = sum(len(s["lines"]) for s in data.get("sections", []))
        index.append({"id": d.name} | {k: meta.get(k) for k in
                      ("lang", "date", "title", "es", "emoji", "level", "channel", "youtube", "duration", "summary", "topics")}
                     | {"vocabCount": len(meta.get("vocab", [])), "lineCount": nlines})
        print(f"✓ {d.name}: 문장 {nlines}개 · 단어 {len(meta.get('vocab', []))}개 · 퀴즈 {len(meta.get('quiz', []))}개")
    # 같은 날 강의가 여럿이면 폴더 이름에 -2, -3…을 붙여요 (예: 2026-10-18-2)
    index.sort(key=lambda x: (x["date"], len(x["id"]), x["id"]), reverse=True)
    (ROOT / "lessons.json").write_text(json.dumps({"lessons": index}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✓ lessons.json: 총 {len(index)}개 강의")
    build_vocab(index)


def build_vocab(index):
    """전체 강의의 단어를 언어별로 모아 vocab/<언어>.json 으로 (통합 단어장·복습용)
    같은 단어가 여러 강의에 나오면 처음 나온 강의 기준으로 하나만 두고, 나온 강의를 모두 적어요.
    여기 없는 새 강의(vocab/를 커밋하지 않은 경우)는 vocab.html이 그 강의의 meta.json을 직접 읽어 채워요.
    스페인어는 wordbook.html(엑셀 단어장 wordbook/es.json)이 vocab/es.json과 새 강의 meta.json을 읽어
    엑셀 단어와 합치고(같은 단어면 예문·강의 연결), 없는 단어는 「강의」 단어로 넣어요 — 새 강의 단어가 자동으로 들어가요."""
    out = {}
    for item in sorted(index, key=lambda x: (x["date"], len(x["id"]), x["id"])):
        meta = json.loads((LESSONS / item["id"] / "meta.json").read_text(encoding="utf-8"))
        lang = meta.get("lang") or "es"
        words = out.setdefault(lang, {})
        for v in meta.get("vocab", []):
            w = (v.get("es") or "").strip()
            if not w:
                continue
            if w in words:
                if item["id"] not in words[w]["l"]:
                    words[w]["l"].append(item["id"])
                continue
            words[w] = {"w": w, "py": v.get("py", ""), "ko": v.get("ko", ""), "ex": v.get("ex", ""),
                        "exKo": v.get("exKo", ""), "l": [item["id"]], "d": item["date"]}
            if meta.get("translation") == "en":  # 영어 번역 강의: 뜻(ko 칸)이 영어예요
                words[w]["tr"] = "en"
    vdir = ROOT / "vocab"
    vdir.mkdir(exist_ok=True)
    titles = {i["id"]: i["title"] for i in index}
    for lang, words in out.items():
        lst = list(words.values())
        ids = [i["id"] for i in index if (i.get("lang") or "es") == lang]
        (vdir / f"{lang}.json").write_text(json.dumps({"lang": lang, "lessons": ids, "titles": {k: titles[k] for w in lst for k in w["l"]},
                                                       "words": lst}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"✓ vocab/{lang}.json: 단어 {len(lst)}개")


FORCE.update({"这倒是": "zhè dào shì", "舒舒服服地": "shū shū fú fú de"})  # 2026-11-27 zh
FORCE.update({"目的": "mù dì", "翻来翻去地找": "fān lái fān qù de zhǎo", "一根长一根短": "yì gēn cháng yì gēn duǎn", "温暖和尊重": "wēn nuǎn hé zūn zhòng", "得太有营养": "de tài yǒu yíng yǎng"})  # 2026-11-29 zh
FORCE.update({"照片": "zhào piàn", "大声地": "dà shēng de", "吃惊地": "chī jīng de", "开始看中国": "kāi shǐ kàn zhōng guó", "一场马拉松": "yì chǎng mǎ lā sōng", "节目的你": "jié mù de nǐ", "一声平": "yī shēng píng"})  # 2026-12-06 zh
FORCE.update({"我们得先": "wǒ men děi xiān", "我得查": "wǒ děi chá", "切开": "qiē kāi", "会计划": "huì jì huà"})  # 2026-12-08 zh
FORCE.update({"教我们合作": "jiāo wǒ men hé zuò", "种了一个": "zhòng le yí gè", "倒在地上": "dǎo zài dì shàng", "不得了": "bù dé liǎo", "弄倒": "nòng dǎo", "高兴地大喊": "gāo xìng de dà hǎn", "又长又软": "yòu cháng yòu ruǎn", "无处不在": "wú chù bú zài"})  # 2026-12-16 zh
FORCE.update({"我倒是": "wǒ dào shì", "弹弹": "tán tán"})  # 2026-12-17 zh
FORCE.update({"那只是": "nà zhǐ shì", "温暖和能量": "wēn nuǎn hé néng liàng", "向左倒了": "xiàng zuǒ dǎo le", "向右倒了": "xiàng yòu dǎo le", "微调": "wēi tiáo"})  # 2026-12-18 zh
FORCE.update({"专注地": "zhuān zhù de", "意地做": "yì de zuò", "有意识地": "yǒu yì shí de", "精确地": "jīng què de", "调成": "tiáo chéng", "一场重要": "yì chǎng zhòng yào", "分钟为一个单位": "fēn zhōng wéi yí gè dān wèi", "偏好": "piān hào", "炸薯条": "zhá shǔ tiáo"})  # 2026-12-19 zh
if __name__ == "__main__":
    main()
