"""TXT 字节解码与换行规范化。

解码顺序兼顾 BOM、UTF-8、GB18030、Big5 与西文回退；评分只用来在候选编码之间
选取更接近自然语言的一项，不尝试改写原文。
"""
from __future__ import annotations

import codecs

_HAN_FREQUENT = frozenset(
    "的一是不了在人有我他这个们中来上大为和国地到以说时要就出会可也你对生能而子那得于着下自之年过发后作里用道行所然家种事成方多经么去法学如都同现当没动面起看定天分还进好小部其些主样理心她本前开但因只从想实日军者意无力它与长把机十民第公此已工使情明性知全三又关点正业外将两高间由问很最重并物手应战向头文体政美相见被利什二等产或新己制身果加西斯月话合回特代内信表化老给世位次度门任常先海通教儿原东声提立及比员解水名真论处走义各入几口认条平系气题活尔更别打女变四神总何电数安少报才结反受目太量再感建务做接必场件计管期市直德资命山金指克许统区保至队形社便空决治展马科司五基眼书非则听白却界达光放强即像难且权思王象完设式色路记南品住告类求据程北边死张该交规万取拉格望觉术领共确传师观清今切院让识候带导争运笑飞风步改收根干造言联持组每济车亲极林服快办议往元英士证近失转夫令准布始怎呢存未远叫台单影具罗字爱击流备兵连调深商算质团集百需价花党华城石级整府离况亚请技际约示复病息究线似官火断精满支视消越器容照须九增研写称企八功吗包片史委乎查轻易早曾除农找装广显吧阿李标谈吃图念六引历首医局突专费号尽另周较注语仅考落青随选列武红响虽推势参希古众构房半节土投某案黑维革划敌致陈律足态护七兴派孩验责营星够章音跟志底站严巴例防族供效续施留讲型料终答紧黄绝奇察母京段依批群项故按河米围江织害斗双境客纪采举杀攻父苏密低朝友诉止细愿千值仍男钱破网热助倒育属坐帝限船脸职速刻乐否刚威毛状率甚独球般普怕弹校苦创假久错承印晚兰试股拿脑预谁益阳若哪微尼继送急血惊伤素药适波夜省初喜卫源食险待述陆习置居劳财环排福纳欢雷警获模充负云停木游龙树疑层冷洲冲射略范竟句室异激汉村哈策演简卡罪判担州静退既衣您宗积余痛检差富灵协角占配征修皮挥胜降阶审沉坚善妈刘读啊超免压银买皇养伊怀执副乱抗犯追帮宣佛岁航优怪香著田铁控税左右份穿艺背阵草脚概恶块顿敢守酒岛托央户烈洋哥索胡款靠评版宝座释景顾弟登货互付伯慢欧换闻危忙核暗姐介坏讨丽良序升监临亮露永呼味野架域沙掉括舰鱼杂误湾吉减编楚肯测败屋跑梦散温困剑渐封救贵枪缺楼县尚毫移娘朋画班智亦耳恩短掌恐遗固席松秘谢鲁遇康虑幸均销钟诗藏赶剧票损忽巨炮旧端探湖录叶春乡附吸予礼港雨呀板庭妇归睛饭额含顺输摇招婚脱补谓督毒油疗旅泽材灭逐莫笔亡鲜词圣择寻厂睡博勒烟授诺伦岸奥唐卖俄炸载洛健堂旁宫喝借君禁阴园谋避抓荣姑孙逃牙束跳顶玉镇雪午练迫爷篇肉嘴馆遍凡础洞卷坦牛宁纸诸训私庄祖丝翻暴森塔默握戏隐熟骨访弱蒙歌店鬼软典欲萨伙遭盘爸扩盖弄雄稳忘亿刺拥徒姆杨齐赛趣曲刀床迎冰虚玩析窗醒妻透购替塞努休虎扬途侵刑绿兄迅套贸毕唯谷轮库迹尤竞街促延震弃甲伟麻川申缓潜闪售灯针哲络抵朱埃抱鼓植纯夏忍页杰筑折郑贝尊吴秀混臣雅振染盛怒舞圆搞狂措姓残秋培迷诚宽宇猛摆梅毁伸摩末乃悲拍丁赵硬麦蒋操耶阻订彩抽赞魔奉浪承印"
    "這們來為國說時會過發後裡經麼學現當沒動進還體樣開關實戰點業間問題對與從將應於還讓給與則是為個們這來時說會過發後經麼學現當沒動進還體樣開關實戰點業間問題"
)
_CANDIDATES = ("gb18030", "big5", "utf-16-le", "utf-16-be", "cp1252")


def _readability(sample: str) -> float:
    if not sample:
        return -1e9
    window = sample[:30_000]
    merit = 0.0
    penalty = 0.0
    for unit in window:
        if unit in "\r\n\t":
            merit += 0.2
        elif unit in _HAN_FREQUENT:
            merit += 2.0
        elif "\u4e00" <= unit <= "\u9fff":
            merit += 0.35
        elif unit.isprintable():
            merit += 0.3
        elif ord(unit) < 32 and unit not in "\t\n\r\f":
            penalty += 8.0
    if not any("\u4e00" <= unit <= "\u9fff" for unit in window) and any(unit.isalpha() for unit in window):
        merit += 1.0
    return (merit - penalty) / max(1, len(window))


def _controls_tolerable(candidate: str) -> bool:
    head = candidate[:30_000]
    noise = sum(1 for unit in head if ord(unit) < 32 and unit not in "\r\n\t\f")
    return noise / max(1, len(head)) <= 0.02


def _strict_decode(blob: bytes, codec_name: str) -> tuple[str, float] | None:
    try:
        candidate = blob.decode(codec_name, errors="strict")
    except (UnicodeDecodeError, LookupError):
        return None
    if candidate and not _controls_tolerable(candidate):
        return None
    return candidate, _readability(candidate)


def decode_book_bytes(blob: bytes) -> tuple[str, str]:
    """把 TXT 字节解码成 ``(正文, 实际编解码器名)``，BOM 不进入正文。"""
    if blob.startswith(codecs.BOM_UTF8):
        return blob.decode("utf-8-sig"), "utf-8-sig"
    if blob.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        return blob.decode("utf-32"), "utf-32"
    if blob.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return blob.decode("utf-16"), "utf-16"

    if len(blob) >= 8 and len(blob) % 2 == 0:
        probe = blob[:4096]
        odd_zeros = probe[1::2].count(0) / max(1, len(probe[1::2]))
        even_zeros = probe[0::2].count(0) / max(1, len(probe[0::2]))
        if odd_zeros > 0.2 or even_zeros > 0.2:
            guessed = "utf-16-le" if odd_zeros > even_zeros else "utf-16-be"
            attempt = _strict_decode(blob, guessed)
            if attempt is not None:
                return attempt[0], guessed

    try:
        modern = blob.decode("utf-8", errors="strict")
        if _controls_tolerable(modern):
            return modern, "utf-8"
    except UnicodeDecodeError:
        pass

    ranked: list[tuple[float, int, str, str]] = []
    for rank, codec_name in enumerate(_CANDIDATES):
        attempt = _strict_decode(blob, codec_name)
        if attempt is not None:
            ranked.append((attempt[1], -rank, codec_name, attempt[0]))
    if not ranked:
        return blob.decode("utf-8", errors="replace"), "utf-8-replace"
    ranked.sort(reverse=True)
    _, _, best_name, best_text = ranked[0]
    return best_text, best_name


def canonical_breaks(document: str) -> str:
    """去掉开头的零宽 BOM，并把 CRLF / CR 统一为 LF。"""
    return document.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
