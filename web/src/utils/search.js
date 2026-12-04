// Traditional -> Simplified Chinese normalization map (aligned with build_data.py)
const TRAD_MAP = {
  "麵": "面", "乾": "干", "醬": "酱", "雞": "鸡", "魚": "鱼", "蝦": "虾", "湯": "汤",
  "飯": "饭", "餅": "饼", "鹽": "盐", "蔥": "葱", "薑": "姜", "豬": "猪", "鴨": "鸭",
  "飲": "饮", "凍": "冻", "鮮": "鲜", "鹹": "咸", "燒": "烧", "滷": "卤", "醃": "腌",
  "條": "条", "餃": "饺", "饅": "馒", "頭": "头", "糰": "团", "圓": "圆", "蘿": "萝",
  "蔔": "卜", "筍": "笋", "蓮": "莲", "棗": "枣", "檸": "柠", "蘋": "苹", "櫻": "樱",
  "紅": "红", "綠": "绿", "黃": "黄", "銀": "银", "記": "记", "錦": "锦", "養": "养",
  "農": "农", "師": "师", "統": "统", "營": "营", "維": "维", "華": "华", "韓": "韩",
  "國": "国", "臺": "台", "灣": "湾", "裝": "装", "塊": "块", "隻": "只", "過": "过",
  "貨": "货", "優": "优", "價": "价", "賣": "卖", "場": "场", "買": "买", "選": "选",
  "級": "级", "濃": "浓", "純": "纯", "雙": "双", "極": "极", "樂": "乐", "寶": "宝",
  "鳳": "凤", "龍": "龙", "獅": "狮", "貓": "猫", "媽": "妈", "廣": "广", "東": "东",
  "閩": "闽", "粵": "粤", "滬": "沪", "蘇": "苏", "蘭": "兰", "廈": "厦", "門": "门",
  "島": "岛", "濱": "滨", "橫": "横", "廠": "厂", "園": "园", "號": "号", "興": "兴",
  "豐": "丰", "順": "顺", "發": "发", "達": "达", "榮": "荣", "陽": "阳", "雲": "云",
  "風": "风", "電": "电", "鍋": "锅", "爐": "炉", "壺": "壶", "盤": "盘", "紙": "纸",
  "濕": "湿", "潔": "洁", "護": "护", "膚": "肤", "髮": "发", "藥": "药", "補": "补",
  "氣": "气", "膠": "胶", "窩": "窝", "參": "参", "當": "当", "歸": "归", "黨": "党",
  "蟲": "虫", "靈": "灵", "瑤": "瑶", "鮑": "鲍", "貝": "贝", "魷": "鱿", "鰻": "鳗",
  "鮭": "鲑", "鯖": "鲭", "鱈": "鳕", "鰹": "鲣", "帶": "带", "壽": "寿", "烏": "乌",
  "蕎": "荞", "麥": "麦", "線": "线", "瀨": "濑", "撈": "捞", "調": "调", "蠔": "蚝",
  "蔭": "荫", "捲": "卷", "銅": "铜", "鑼": "锣", "軟": "软", "煉": "炼", "鐵": "铁",
  "觀": "观", "羅": "罗", "漢": "汉", "話": "话", "陳": "陈", "欖": "榄", "臘": "腊",
  "腸": "肠", "腎": "肾", "鬆": "松", "貢": "贡", "飛": "飞", "絲": "丝", "寬": "宽",
  "螄": "蛳", "橋": "桥", "擔": "担", "關": "关", "廟": "庙", "讚": "赞", "納": "纳",
  "蕃": "番", "櫚": "榈", "實": "实", "無": "无", "樹": "树", "響": "响", "鈴": "铃",
  "麩": "麸", "婦": "妇", "雜": "杂", "糧": "粮", "產": "产", "臨": "临", "經": "经",
  "開": "开", "體": "体", "點": "点", "餅": "饼", "凍": "冻", "雲": "云", "吞": "吞",
  "燒": "烧", "賣": "卖", "圓": "圆", "衛": "卫", "龜": "龟", "萬": "万", "頭": "头",
};

const TRAD_REGEX = new RegExp(`[${Object.keys(TRAD_MAP).join("")}]`, "g");

export function toSimplified(str) {
  if (!str) return "";
  return str.replace(TRAD_REGEX, (ch) => TRAD_MAP[ch] || ch);
}

// Bilingual synonym expansion: when user types Chinese (or English), also match common equivalents
const SYNONYMS = [
  [["老干妈", "老乾媽", "laoganma", "lao gan ma"], ["laoganma", "lao gan ma", "老干妈"]],
  [["李锦记", "李錦記", "leekumkee", "lee kum kee"], ["leekumkee", "lee kum kee", "李锦记"]],
  [["三养", "三養", "samyang"], ["samyang", "三养"]],
  [["火鸡面", "火雞麵", "buldak"], ["buldak", "火鸡面"]],
  [["辛拉面", "辛拉麵", "shin ramyun", "shin noodle"], ["shin", "辛拉面"]],
  [["营多", "營多", "indomie"], ["indomie", "营多"]],
  [["出前一丁", "demae"], ["demae", "出前一丁"]],
  [["维他", "維他", "vita"], ["vita", "维他"]],
  [["卡乐b", "卡樂b", "calbee"], ["calbee", "卡乐b"]],
  [["公仔面", "公仔麵", "doll"], ["doll", "公仔面"]],
  [["蚝油", "蠔油", "oyster sauce"], ["oyster", "蚝油"]],
  [["豉油", "酱油", "醬油", "soy sauce"], ["soy", "豉油", "酱油"]],
  [["麻油", "芝麻油", "sesame oil"], ["sesame", "麻油", "芝麻油"]],
  [["年糕", "topokki", "tteokbokki", "rice cake"], ["rice cake", "topokki", "tteokbokki", "年糕"]],
  [["饺子", "餃子", "水饺", "水餃", "dumpling", "gyoza"], ["dumpling", "gyoza", "饺", "水饺"]],
  [["抹茶", "matcha"], ["matcha", "抹茶"]],
  [["奶茶", "milk tea"], ["milk tea", "奶茶"]],
  [["咖喱", "咖哩", "curry"], ["curry", "咖喱", "咖哩"]],
  [["乌冬", "烏冬", "udon"], ["udon", "乌冬"]],
  [["拉面", "拉麵", "ramen", "ramyun"], ["ramen", "ramyun", "拉面"]],
  [["米线", "米線", "rice noodle", "vermicelli"], ["rice noodle", "vermicelli", "米线"]],
  [["薯片", "chips", "crisps"], ["chips", "crisps", "薯片"]],
  [["紫菜", "海苔", "seaweed", "nori"], ["seaweed", "nori", "紫菜", "海苔"]],
  [["豆腐", "tofu"], ["tofu", "豆腐"]],
  [["泡菜", "kimchi"], ["kimchi", "泡菜"]],
  [["辣椒油", "辣油", "chilli oil", "chili oil"], ["chilli oil", "chili oil", "辣椒油", "辣油"]],
  [["火锅", "火鍋", "hot pot", "hotpot"], ["hot pot", "hotpot", "火锅"]],
  [["烧卖", "燒賣", "siu mai", "shumai"], ["siu mai", "shumai", "烧卖"]],
  [["虾饺", "蝦餃", "har gow"], ["har gow", "虾饺"]],
  [["汤圆", "湯圓", "tang yuan", "rice ball"], ["tang yuan", "rice ball", "汤圆"]],
  [["珍珠奶茶", "boba", "bubble tea"], ["boba", "bubble tea", "珍珠奶茶"]],
  [["农心", "農心", "nongshim"], ["nongshim", "农心"]],
  [["海底捞", "海底撈", "haidilao"], ["haidilao", "海底捞"]],
  [["红枣", "紅棗", "red date", "jujube"], ["red date", "jujube", "红枣"]],
  [["桂圆", "桂圓", "龙眼干", "龍眼乾", "longan"], ["longan", "桂圆", "龙眼"]],
  [["无花果", "無花果", "fig"], ["fig", "无花果"]],
  [["枸杞", "杞子", "goji", "wolfberry"], ["goji", "wolfberry", "枸杞", "杞子"]],
  [["百合", "lily"], ["lily", "百合"]],
  [["冬菇", "花菇", "香菇", "shiitake"], ["shiitake", "mushroom", "冬菇", "花菇", "香菇"]],
  [["雪耳", "银耳", "銀耳", "snow fungus", "white fungus"], ["snow fungus", "white fungus", "雪耳", "银耳"]],
  [["木耳", "black fungus", "wood ear"], ["black fungus", "wood ear", "木耳"]],
  [["腐竹", "枝竹", "beancurd", "bean curd", "tofu skin"], ["beancurd", "bean curd", "tofu skin", "腐竹", "枝竹"]],
  [["莲子", "蓮子", "lotus seed"], ["lotus seed", "莲子"]],
  [["淮山", "山药", "山藥", "yam"], ["yam", "淮山"]],
  [["瑶柱", "瑤柱", "干贝", "乾貝", "元贝", "元貝", "scallop"], ["scallop", "瑶柱", "干贝"]],
  [["陈皮", "陳皮", "tangerine peel", "orange peel"], ["tangerine peel", "orange peel", "陈皮"]],
  [["罗汉果", "羅漢果", "monk fruit", "luo han guo"], ["monk fruit", "luo han guo", "罗汉果"]],
  [["生抽", "light soy"], ["light soy", "生抽"]],
  [["老抽", "dark soy"], ["dark soy", "老抽"]],
  [["豆瓣酱", "豆瓣醬", "bean paste", "doubanjiang", "toban"], ["bean paste", "doubanjiang", "toban", "豆瓣酱"]],
  [["沙茶酱", "沙茶醬", "沙嗲", "satay", "shacha"], ["satay", "shacha", "沙茶", "沙嗲"]],
  [["鱼露", "魚露", "fish sauce"], ["fish sauce", "鱼露"]],
  [["腐乳", "bean curd", "tofu curd"], ["bean curd", "tofu curd", "腐乳"]],
  [["鸡粉", "雞粉", "chicken powder", "chicken bouillon"], ["chicken powder", "chicken bouillon", "鸡粉"]],
  [["酸菜鱼", "酸菜魚", "suancai", "pickled fish"], ["suancai", "pickled fish", "酸菜鱼"]],
  [["汤底", "湯底", "底料", "soup base"], ["soup base", "hot pot", "hotpot", "汤底", "底料"]],
  [["香港制", "香港製", "港版", "港制", "港製"], ["香港制", "港版", "hong kong"]],
  [["日本制", "日本製", "日版", "日本版"], ["日本制", "日版", "japan"]],
  [["欧盟版", "歐盟版", "欧洲版", "歐洲版"], ["欧盟版", "eu version"]],
];

function expandTokenAlternatives(token) {
  const alts = new Set([token]);
  for (const [triggers, expansions] of SYNONYMS) {
    if (triggers.some((t) => token.includes(t) || t === token)) {
      for (const exp of expansions) {
        alts.add(exp);
      }
    }
  }
  return Array.from(alts);
}

/**
 * Parse raw query into array of token-alternative arrays (AND across tokens, OR across alternatives).
 */
export function parseSearchQuery(rawQuery) {
  const norm = toSimplified((rawQuery || "").trim().toLowerCase());
  if (!norm) return [];
  const rawTokens = norm.split(/\s+/).filter(Boolean);
  return rawTokens.map((tok) => expandTokenAlternatives(tok));
}

export function matchesQuery(item, parsedGroups) {
  if (!parsedGroups.length) return true;
  const hay = item.q;
  for (let i = 0; i < parsedGroups.length; i++) {
    const alts = parsedGroups[i];
    let ok = false;
    for (let j = 0; j < alts.length; j++) {
      if (hay.includes(alts[j])) {
        ok = true;
        break;
      }
    }
    if (!ok) return false;
  }
  return true;
}

export function scoreItemRelevance(item, rawQuery, parsedGroups) {
  if (!parsedGroups.length) {
    return (item.matched ? 1000 : 0) + item.offers.length * 50;
  }
  const qNorm = toSimplified(rawQuery.trim().toLowerCase());
  const nameNorm = toSimplified((item.name + " " + item.name_en).toLowerCase());
  let score = 0;
  if (nameNorm.includes(qNorm)) score += 300;
  if (nameNorm.startsWith(qNorm)) score += 200;
  if (item.matched) score += 120 + item.offers.length * 25;
  // Boost in-stock items
  if (item.offers.some((o) => o.st)) score += 60;
  return score;
}
