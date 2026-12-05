#!/usr/bin/env python3
"""
Clean supermarket CSVs, deduplicate Wah Nam Hong bilingual SKUs,
run zero-cost local cross-store SKU matching, and generate web/public/data/catalog.json.
"""

import argparse
import csv
import datetime
import hashlib
import html
import json
import os
import re
from collections import Counter, defaultdict

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
HISTORY_PATH = os.path.join(DATA_DIR, "price_history.json")
AI_CACHE_PATH = os.path.join(DATA_DIR, "ai_cache.json")
VISION_ORIGIN_CACHE_PATH = os.path.join(DATA_DIR, "vision_origin_cache.json")
OUT_PATH = os.path.join(ROOT_DIR, "web", "public", "data", "catalog.json")

MVP_CAT_SET = {
    "packet_noodles",
    "cup_noodles",
    "chips_snacks",
    "drinks",
    "hotpot",
    "soup_dried",
    "sauces",
}

STORE_FILES = [
    ("Wah Nam Hong", "wanahong_products.csv"),
    ("Oriental Mart", "orientalmart_products.csv"),
    ("Waso", "waso_products.csv"),
    ("Starry Mart", "starrymart_products.csv"),
    ("HiYou", "hiyou_products.csv"),
    ("Fabulous Store", "fabulous_products.csv"),
    ("Korea Foods", "koreafoods_products.csv"),
]

# Compact Traditional -> Simplified Chinese character mapping for search & matching normalization
TRAD_TO_SIMP = str.maketrans({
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
    "麩": "麸", "婦": "妇", "雜": "杂", "糧": "粮", "產": "产", "品": "品", "味": "味",
    "辣": "辣", "椒": "椒", "油": "油", "醋": "醋", "糖": "糖", "茶": "茶", "奶": "奶",
    "蛋": "蛋", "肉": "肉", "牛": "牛", "羊": "羊", "豆": "豆", "腐": "腐", "菜": "菜",
    "菇": "菇", "筍": "笋", "瓜": "瓜", "果": "果", "汁": "汁", "酒": "酒", "水": "水",
    "米": "米", "粉": "粉", "條": "条", "絲": "丝", "皮": "皮", "丸": "丸", "腸": "肠",
    "鳳": "凤", "爪": "爪", "翅": "翅", "排": "排", "骨": "骨", "腩": "腩", "片": "片",
    "粒": "粒", "塊": "块", "盒": "盒", "袋": "袋", "罐": "罐", "瓶": "瓶", "樽": "樽",
    "支": "支", "包": "包", "箱": "箱", "組": "组", "套": "套", "贈": "赠", "送": "送",
    "買": "买", "特": "特", "惠": "惠", "折": "折", "減": "减", "清": "清", "倉": "仓",
    "臨": "临", "期": "期", "最": "最", "佳": "佳", "食": "食", "用": "用", "日": "日",
    "經": "经", "典": "典", "原": "原", "香": "香", "濃": "浓", "醇": "醇", "滑": "滑",
    "脆": "脆", "酥": "酥", "鬆": "松", "軟": "软", "甜": "甜", "酸": "酸", "苦": "苦",
    "麻": "麻", "鮮": "鲜", "清": "清", "淡": "淡", "重": "重", "黑": "黑", "白": "白",
    "青": "青", "藍": "蓝", "紫": "紫", "金": "金", "銀": "银", "五": "五", "香": "香",
    "八": "八", "角": "角", "桂": "桂", "皮": "皮", "花": "花", "芝": "芝", "麻": "麻",
    "花": "花", "生": "生", "核": "核", "桃": "桃", "杏": "杏", "仁": "仁", "腰": "腰",
    "果": "果", "松": "松", "子": "子", "瓜": "瓜", "子": "子", "紫": "紫", "菜": "菜",
    "海": "海", "帶": "带", "昆": "昆", "布": "布", "苔": "苔", "木": "木", "耳": "耳",
    "銀": "银", "耳": "耳", "冬": "冬", "菇": "菇", "香": "香", "菇": "菇", "草": "草",
    "菇": "菇", "金": "金", "針": "针", "菇": "菇", "蟹": "蟹", "柳": "柳", "棒": "棒",
    "帶": "带", "子": "子", "扇": "扇", "貝": "贝", "墨": "墨", "魚": "鱼", "章": "章",
    "魚": "鱼", "三": "三", "文": "文", "魚": "鱼", "吞": "吞", "拿": "拿", "魚": "鱼",
    "秋": "秋", "刀": "刀", "魚": "鱼", "多": "多", "春": "春", "魚": "鱼", "銀": "银",
    "鱈": "鳕", "魚": "鱼", "鰻": "鳗", "魚": "鱼", "海": "海", "鮮": "鲜", "貝": "贝",
    "柱": "柱", "乾": "干", "貝": "贝", "蝦": "虾", "米": "米", "蝦": "虾", "仁": "仁",
    "龍": "龙", "蝦": "虾", "蟹": "蟹", "膏": "膏", "蟹": "蟹", "黃": "黄", "鹹": "咸",
    "蛋": "蛋", "皮": "皮", "蛋": "蛋", "滷": "卤", "蛋": "蛋", "鐵": "铁", "蛋": "蛋",
    "鶉": "鹑", "蛋": "蛋", "牛": "牛", "奶": "奶", "豆": "豆", "漿": "浆", "豆": "豆",
    "奶": "奶", "椰": "椰", "汁": "汁", "椰": "椰", "漿": "浆", "蘆": "芦", "薈": "荟",
    "蜂": "蜂", "蜜": "蜜", "柚": "柚", "子": "子", "烏": "乌", "龍": "龙", "綠": "绿",
    "茶": "茶", "紅": "红", "茶": "茶", "普": "普", "洱": "洱", "茉": "茉", "莉": "莉",
    "鐵": "铁", "觀": "观", "音": "音", "玄": "玄", "米": "米", "麥": "麦", "茶": "茶",
    "焙": "焙", "茶": "茶", "抹": "抹", "茶": "茶", "咖": "咖", "啡": "啡", "可": "可",
    "可": "可", "朱": "朱", "古": "古", "力": "力", "巧": "巧", "克": "克", "力": "力",
    "軟": "软", "糖": "糖", "硬": "硬", "糖": "糖", "奶": "奶", "糖": "糖", "薄": "薄",
    "荷": "荷", "話": "话", "梅": "梅", "山": "山", "楂": "楂", "陳": "陈", "皮": "皮",
    "乾": "干", "芒": "芒", "果": "果", "乾": "干", "草": "草", "莓": "莓", "藍": "蓝",
    "莓": "莓", "蔓": "蔓", "越": "越", "莓": "莓", "葡": "葡", "萄": "萄", "提": "提",
    "子": "子", "無": "无", "花": "花", "果": "果", "榴": "榴", "蓮": "莲", "波": "波",
    "羅": "罗", "蜜": "蜜", "荔": "荔", "枝": "枝", "龍": "龙", "眼": "眼", "楊": "杨",
    "梅": "梅", "琵": "琵", "琶": "琶", "水": "水", "蜜": "蜜", "桃": "桃", "白": "白",
    "桃": "桃", "哈": "哈", "密": "密", "瓜": "瓜", "西": "西", "瓜": "瓜", "百": "百",
    "香": "香", "果": "果", "芭": "芭", "樂": "乐", "番": "番", "石": "石", "榴": "榴",
    "棗": "枣", "子": "子", "紅": "红", "棗": "枣", "黑": "黑", "棗": "枣", "蜜": "蜜",
    "棗": "枣", "枸": "枸", "杞": "杞", "桂": "桂", "圓": "圆", "蓮": "莲", "子": "子",
    "百": "百", "合": "合", "銀": "银", "杏": "杏", "薏": "薏", "米": "米", "紅": "红",
    "豆": "豆", "綠": "绿", "豆": "豆", "黑": "黑", "豆": "豆", "黃": "黄", "豆": "豆",
    "眉": "眉", "豆": "豆", "扁": "扁", "豆": "豆", "鷹": "鹰", "嘴": "嘴", "豆": "豆",
    "糯": "糯", "米": "米", "黑": "黑", "米": "米", "紫": "紫", "米": "米", "糙": "糙",
    "米": "米", "胚": "胚", "芽": "芽", "米": "米", "珍": "珍", "珠": "珠", "米": "米",
    "壽": "寿", "司": "司", "米": "米", "絲": "丝", "苗": "苗", "米": "米", "香": "香",
    "米": "米", "粘": "粘", "米": "米", "粉": "粉", "澱": "淀", "粉": "粉", "生": "生",
    "粉": "粉", "木": "木", "薯": "薯", "粉": "粉", "番": "番", "薯": "薯", "粉": "粉",
    "粟": "粟", "米": "米", "粉": "粉", "太": "太", "白": "白", "粉": "粉", "澄": "澄",
    "麵": "面", "筋": "筋", "粉": "粉", "低": "低", "筋": "筋", "中": "中", "筋": "筋",
    "高": "高", "筋": "筋", "發": "发", "酵": "酵", "粉": "粉", "泡": "泡", "打": "打",
    "粉": "粉", "吉": "吉", "士": "士", "粉": "粉", "鷹": "鹰", "粟": "粟", "粉": "粉",
    "鬆": "松", "餅": "饼", "粉": "粉", "炸": "炸", "雞": "鸡", "粉": "粉", "天": "天",
    "婦": "妇", "羅": "罗", "粉": "粉", "章": "章", "魚": "鱼", "燒": "烧", "粉": "粉",
    "韓": "韩", "式": "式", "煎": "煎", "餅": "饼", "粉": "粉", "腸": "肠", "粉": "粉",
    "河": "河", "粉": "粉", "貴": "贵", "刁": "刁", "米": "米", "線": "线", "米": "米",
    "粉": "粉", "米": "米", "干": "干", "冬": "冬", "粉": "粉", "粉": "粉", "絲": "丝",
    "寬": "宽", "粉": "粉", "紅": "红", "薯": "薯", "粉": "粉", "酸": "酸", "辣": "辣",
    "粉": "粉", "螺": "螺", "螄": "蛳", "粉": "粉", "過": "过", "橋": "桥", "米": "米",
    "線": "线", "雲": "云", "吞": "吞", "麵": "面", "蝦": "虾", "子": "子", "麵": "面",
    "菠": "菠", "菜": "菜", "麵": "面", "瑤": "瑶", "柱": "柱", "麵": "面", "伊": "伊",
    "麵": "面", "壽": "寿", "桃": "桃", "麵": "面", "公": "公", "仔": "仔", "麵": "面",
    "出": "出", "前": "前", "一": "一", "丁": "丁", "合": "合", "味": "味", "道": "道",
    "杯": "杯", "麵": "面", "碗": "碗", "麵": "面", "撈": "捞", "麵": "面", "拌": "拌",
    "麵": "面", "炒": "炒", "麵": "面", "湯": "汤", "麵": "面", "烏": "乌", "冬": "冬",
    "拉": "拉", "麵": "面", "蕎": "荞", "麥": "麦", "麵": "面", "素": "素", "麵": "面",
    "刀": "刀", "削": "削", "麵": "面", "擔": "担", "擔": "担", "麵": "面", "陽": "阳",
    "春": "春", "麵": "面", "關": "关", "廟": "庙", "麵": "面", "讚": "赞", "岐": "岐",
    "稻": "稻", "庭": "庭", "素": "素", "麵": "面", "冷": "冷", "麵": "面", "炸": "炸",
    "醬": "酱", "麵": "面", "麻": "麻", "醬": "酱", "麵": "面", "蔥": "葱", "油": "油",
    "拌": "拌", "麵": "面", "火": "火", "雞": "鸡", "麵": "面", "辛": "辛", "拉": "拉",
    "麵": "面", "泡": "泡", "菜": "菜", "麵": "面", "芝": "芝", "士": "士", "麵": "面",
    "咖": "咖", "哩": "哩", "麵": "面", "冬": "冬", "蔭": "荫", "功": "功", "麵": "面",
    "喇": "喇", "沙": "沙", "麵": "面", "肉": "肉", "骨": "骨", "茶": "茶", "老": "老",
    "抽": "抽", "生": "生", "抽": "抽", "頭": "头", "抽": "抽", "豉": "豉", "油": "油",
    "醬": "酱", "油": "油", "薄": "薄", "鹽": "盐", "蒸": "蒸", "魚": "鱼", "豉": "豉",
    "油": "油", "美": "美", "極": "极", "鮮": "鲜", "醬": "酱", "汁": "汁", "蠔": "蚝",
    "油": "油", "鮑": "鲍", "魚": "鱼", "汁": "汁", "雞": "鸡", "粉": "粉", "雞": "鸡",
    "汁": "汁", "味": "味", "精": "精", "鰹": "鲣", "魚": "鱼", "粉": "粉", "昆": "昆",
    "布": "布", "湯": "汤", "底": "底", "火": "火", "鍋": "锅", "湯": "汤", "底": "底",
    "麻": "麻", "辣": "辣", "醬": "酱", "豆": "豆", "瓣": "瓣", "醬": "酱", "甜": "甜",
    "麵": "面", "醬": "酱", "柱": "柱", "侯": "侯", "醬": "酱", "海": "海", "鮮": "鲜",
    "醬": "酱", "叉": "叉", "燒": "烧", "醬": "酱", "排": "排", "骨": "骨", "醬": "酱",
    "沙": "沙", "茶": "茶", "醬": "酱", "沙": "沙", "嗲": "嗲", "醬": "酱", "咖": "咖",
    "哩": "哩", "醬": "酱", "X": "X", "O": "O", "醬": "酱", "蒜": "蒜", "蓉": "蓉",
    "辣": "辣", "椒": "椒", "醬": "酱", "指": "指", "天": "天", "椒": "椒", "油": "油",
    "辣": "辣", "椒": "椒", "花": "花", "椒": "椒", "油": "油", "芝": "芝", "麻": "麻",
    "油": "油", "香": "香", "油": "油", "麻": "麻", "油": "油", "花": "花", "生": "生",
    "油": "油", "粟": "粟", "米": "米", "油": "油", "菜": "菜", "籽": "籽", "油": "油",
    "芥": "芥", "花": "花", "籽": "籽", "油": "油", "橄": "橄", "欖": "榄", "油": "油",
    "米": "米", "醋": "醋", "鎮": "镇", "江": "江", "香": "香", "醋": "醋", "黑": "黑",
    "醋": "醋", "白": "白", "醋": "醋", "浙": "浙", "醋": "醋", "壽": "寿", "司": "司",
    "醋": "醋", "味": "味", "醂": "醂", "料": "料", "理": "理", "酒": "酒", "米": "米",
    "酒": "酒", "紹": "绍", "興": "兴", "酒": "酒", "花": "花", "雕": "雕", "酒": "酒",
    "清": "清", "酒": "酒", "燒": "烧", "酒": "酒", "梅": "梅", "酒": "酒", "腐": "腐",
    "乳": "乳", "南": "南", "乳": "乳", "豆": "豆", "豉": "豉", "麵": "面", "豉": "豉",
    "味": "味", "噌": "噌", "納": "纳", "豆": "豆", "泡": "泡", "菜": "菜", "榨": "榨",
    "菜": "菜", "梅": "梅", "菜": "菜", "雪": "雪", "菜": "菜", "酸": "酸", "菜": "菜",
    "冬": "冬", "菜": "菜", "芽": "芽", "菜": "菜", "欖": "榄", "菜": "菜", "蘿": "萝",
    "蔔": "卜", "乾": "干", "腐": "腐", "竹": "竹", "腐": "腐", "皮": "皮", "響": "响",
    "鈴": "铃", "卷": "卷", "豆": "豆", "乾": "干", "素": "素", "雞": "鸡", "麵": "面",
    "筋": "筋", "魚": "鱼", "蛋": "蛋", "牛": "牛", "肉": "肉", "丸": "丸", "貢": "贡",
    "丸": "丸", "墨": "墨", "魚": "鱼", "丸": "丸", "魚": "鱼", "腐": "腐", "蟹": "蟹",
    "籽": "籽", "包": "包", "餃": "饺", "子": "子", "水": "水", "餃": "饺", "煎": "煎",
    "餃": "饺", "鍋": "锅", "貼": "贴", "小": "小", "籠": "笼", "包": "包", "叉": "叉",
    "燒": "烧", "包": "包", "奶": "奶", "黃": "黄", "包": "包", "流": "流", "沙": "沙",
    "包": "包", "蓮": "莲", "蓉": "蓉", "包": "包", "豆": "豆", "沙": "沙", "包": "包",
    "菜": "菜", "肉": "肉", "包": "包", "燒": "烧", "賣": "卖", "蝦": "虾", "餃": "饺",
    "粉": "粉", "果": "果", "腸": "肠", "粉": "粉", "蘿": "萝", "蔔": "卜", "糕": "糕",
    "芋": "芋", "頭": "头", "糕": "糕", "馬": "马", "蹄": "蹄", "糕": "糕", "年": "年",
    "糕": "糕", "湯": "汤", "圓": "圆", "麻": "麻", "糬": "薯", "大": "大", "福": "福",
    "銅": "铜", "鑼": "锣", "燒": "烧", "鯛": "鲷", "魚": "鱼", "燒": "烧", "蛋": "蛋",
    "撻": "挞", "雞": "鸡", "蛋": "蛋", "捲": "卷", "鳳": "凤", "梨": "梨", "酥": "酥",
    "太": "太", "陽": "阳", "餅": "饼", "老": "老", "婆": "婆", "餅": "饼", "月": "月",
    "餅": "饼", "杏": "杏", "仁": "仁", "餅": "饼", "核": "核", "桃": "桃", "酥": "酥",
    "薯": "薯", "片": "片", "蝦": "虾", "條": "条", "蝦": "虾", "餅": "饼", "米": "米",
    "餅": "饼", "雪": "雪", "餅": "饼", "仙": "仙", "貝": "贝", "海": "海", "苔": "苔",
    "百": "百", "力": "力", "滋": "滋", "餅": "饼", "乾": "干", "威": "威", "化": "化",
    "餅": "饼", "蘇": "苏", "打": "打", "餅": "饼", "沙": "沙", "琪": "琪", "瑪": "玛",
    "麻": "麻", "花": "花", "肉": "肉", "鬆": "松", "肉": "肉", "乾": "干", "牛": "牛",
    "肉": "肉", "乾": "干", "豬": "猪", "肉": "肉", "乾": "干", "魷": "鱿", "魚": "鱼",
    "絲": "丝", "辣": "辣", "條": "条", "魔": "魔", "芋": "芋", "爽": "爽", "鳳": "凤",
    "爪": "爪", "鴨": "鸭", "舌": "舌", "鴨": "鸭", "脖": "脖", "滷": "卤", "味": "味",
    "衛": "卫", "龍": "龙", "旺": "旺", "旺": "旺", "康": "康", "師": "师", "傅": "傅",
    "統": "统", "一": "一", "今": "今", "麥": "麦", "郎": "郎", "白": "白", "象": "象",
    "日": "日", "清": "清", "公": "公", "仔": "仔", "壽": "寿", "桃": "桃", "四": "四",
    "洲": "洲", "維": "维", "他": "他", "楊": "杨", "協": "协", "成": "成", "李": "李",
    "錦": "锦", "記": "记", "淘": "淘", "大": "大", "珠": "珠", "江": "江", "橋": "桥",
    "海": "海", "天": "天", "王": "王", "致": "致", "和": "和", "老": "老", "乾": "干",
    "媽": "妈", "海": "海", "底": "底", "撈": "捞", "小": "小", "肥": "肥", "羊": "羊",
    "農": "农", "夫": "夫", "山": "山", "泉": "泉", "元": "元", "氣": "气", "森": "森",
    "林": "林", "三": "三", "得": "得", "利": "利", "伊": "伊", "藤": "藤", "園": "园",
    "龜": "龟", "甲": "甲", "萬": "万", "萬": "万", "字": "字", "味": "味", "好": "好",
    "美": "美", "丘": "丘", "比": "比", "牛": "牛", "頭": "头", "牌": "牌", "金": "金",
    "梅": "梅", "花": "花", "皇": "皇", "族": "族", "義": "义", "美": "美", "盛": "盛",
    "香": "香", "珍": "珍", "黑": "黑", "橋": "桥", "牌": "牌", "金": "金", "蘭": "兰",
    "味": "味", "全": "全", "愛": "爱", "之": "之", "味": "味", "工": "工", "研": "研",
    "統": "统", "一": "一", "東": "东", "遠": "远", "大": "大", "同": "同",
})

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
CLEARANCE_RE = re.compile(
    r"(?:\bbest\s*before\b|\bpast\s*best\b|\bbbe\b|\bshort\s*date\b|\bclearance\b"
    r"|已過最佳|最佳食用日期|臨期|临期|清貨|清货|即期特惠|即期良品)",
    re.I,
)
EXPIRED_RE = re.compile(r"(?:\bpast\s*best\b|已過最佳)", re.I)

# Multi-word brand and flavor normalization before tokenizing English strings
BRAND_PHRASES = [
    (r"\blao\s*gan\s*ma\b", "laoganma"),
    (r"\blee\s*kum\s*kee\b", "leekumkee"),
    (r"\bnong\s*shim\b", "nongshim"),
    (r"\bsam\s*yang\b", "samyang"),
    (r"\bhai\s*di\s*lao\b", "haidilao"),
    (r"\bwang\s*zhi\s*he\b", "wangzhihe"),
    (r"\bpearl\s*river\s*bridge\b", "pearlriverbridge"),
    (r"\bflying\s*goose\b", "flyinggoose"),
    (r"\bmae\s*ploy\b", "maeploy"),
    (r"\bwant\s*want\b", "wantwant"),
    (r"\bhi[\s-]*chew\b", "hichew"),
    (r"\bito\s*en\b", "itoen"),
    (r"\bkang\s*shi\s*fu\b", "kangshifu"),
    (r"\bmaster\s*kong\b", "kangshifu"),
    (r"\bdemae\s*(?:iccho|ramen)\b", "demae"),
    (r"\bmi\s*goreng\b", "migoreng"),
    (r"\bbull\s*head\b", "bullhead"),
    (r"\bcock\s*brand\b", "cockbrand"),
    (r"\baroy[\s-]*d\b", "aroyd"),
    (r"\byum\s*yum\b", "yumyum"),
    (r"\bhaday\b", "haitian"),
    (r"\bs\s*&\s*b\b", "sb"),
    (r"\bs\s+b\b", "sb"),
    (r"\byeo'?s\b", "yeos"),
    (r"\bamoy\b", "amoy"),
    (r"\bkikkoman\b", "kikkoman"),
    (r"\bjinmailang\b", "jinmailang"),
    (r"\bjin\s*mai\s*lang\b", "jinmailang"),
    (r"\bnongfu\s*spring\b", "nongfuspring"),
    (r"\bgenki\s*forest\b", "genkiforest"),
    (r"\bchi\s*forest\b", "genkiforest"),
    (r"\bwai\s*wai\b", "waiwai"),
    (r"\bj[\s-]*basket\b", "jbasket"),
    (r"\bblack\s*bean\b", "blackbean"),
    (r"\bfermented\s*soy\s*beans?\b", "blackbean"),
    (r"\bfive\s*spices?\b", "fivespice"),
    (r"\bstir[\s-]*fry\b", "stirfry"),
    (r"\bhot[\s-]*pot\b", "hotpot"),
    (r"\bsugar[\s-]*free\b", "sugarfree"),
    (r"\bgluten[\s-]*free\b", "glutenfree"),
    (r"\bblack\s*garlic\b", "blackgarlic"),
    (r"\bsavoury\b", "savory"),
    (r"\btopokki\b", "tteokbokki"),
    (r"\bramyun\b|\bramyeon\b", "ramen"),
    (r"\bmogu\s*mogu\b", "mogumogu"),
    (r"\btao\s*ti\b", "taoti"),
    (r"\bkoala'?s?\s*march\b", "koalamarch"),
    (r"\bcup\s*noodles?\b", "cup"),
    (r"\bbig\s*bowl\b", "bowl"),
    (r"\bchilli\b", "chili"),
    (r"\bflavour\b", "flavor"),
    (r"\bflavoured\b", "flavored"),
    (r"\bgreentea\b", "green tea"),
    (r"\bmilktea\b", "milk tea"),
    (r"\bsoysauce\b", "soy sauce"),
    (r"\bsesameseed\b", "sesame"),
    (r"\bcrispy\b", "crispy"),
    (r"\bsalted\s*egg\b", "saltedegg"),
]

STEM_MAP = {
    "noodles": "noodle",
    "spices": "spice",
    "curds": "curd",
    "peanuts": "peanut",
    "beans": "bean",
    "biscuits": "biscuit",
    "snacks": "snack",
    "sauces": "sauce",
    "chips": "chip",
    "crisps": "crisp",
    "dumplings": "dumpling",
    "cakes": "cake",
    "chillies": "chili",
    "chilies": "chili",
    "peppers": "pepper",
    "mushrooms": "mushroom",
    "prawns": "prawn",
    "shrimps": "shrimp",
    "oysters": "oyster",
    "onions": "onion",
    "shallots": "shallot",
    "vegetables": "vegetable",
    "candies": "candy",
    "cookies": "cookie",
    "crackers": "cracker",
    "wafers": "wafer",
    "drinks": "drink",
    "teas": "tea",
    "juices": "juice",
    "pickles": "pickle",
    "olives": "olive",
    "sticks": "stick",
    "balls": "ball",
    "buns": "bun",
    "rolls": "roll",
    "slices": "slice",
    "strips": "strip",
    "rings": "ring",
    "figs": "fig",
    "dates": "date",
    "jujubes": "jujube",
    "longans": "longan",
    "scallops": "scallop",
    "almonds": "almond",
    "walnuts": "walnut",
    "chestnuts": "chestnut",
    "seeds": "seed",
    "bulbs": "bulb",
    "berries": "berry",
    "peels": "peel",
    "roots": "root",
}

ZH_TO_EN_BRANDS = [
    ("出前一丁", ["demae", "nissin"]),
    ("棒丁面", ["demae", "nissin", "bar"]),
    ("日清", ["nissin"]),
    ("合味道", ["nissin", "cup"]),
    ("农心", ["nongshim"]),
    ("辛拉面", ["shin", "nongshim"]),
    ("三养", ["samyang"]),
    ("火鸡面", ["buldak", "samyang"]),
    ("老干妈", ["laoganma"]),
    ("李锦记", ["leekumkee"]),
    ("营多", ["indomie", "migoreng"]),
    ("维他", ["vita"]),
    ("海底捞", ["haidilao"]),
    ("康师傅", ["kangshifu"]),
    ("旺旺", ["wantwant"]),
    ("乐天", ["lotte"]),
    ("卡乐b", ["calbee"]),
    ("公仔面", ["doll"]),
    ("味露", ["tiparos"]),
    ("康乐", ["honor"]),
    ("玫瑰牌", ["rose"]),
    ("妈妈牌", ["mama"]),
    ("妈妈面", ["mama"]),
    ("大红袍", ["dahongpao"]),
    ("好侍", ["house"]),
    ("百梦多", ["house"]),
    ("道地", ["taoti"]),
    ("蜡笔小新", ["shinchan"]),
    ("味好美", ["mccormick"]),
    ("工研", ["kongyen"]),
    ("爱之味", ["agv"]),
    ("安记", ["onkee"]),
    ("正丰", ["zhengfeng"]),
    ("安琪", ["angel"]),
    ("饭扫光", ["fansaoguang"]),
    ("葱伴侣", ["cbl"]),
    ("春日井", ["kasugai"]),
    ("森永", ["morinaga"]),
]

# Always-injected ingredient nouns so Chinese-only soup/dried goods never cross-match different items (e.g. 無花果 vs 百合)
ZH_TO_EN_INGREDIENTS = [
    ("无花果", ["fig"]),
    ("百合", ["lily"]),
    ("桂圆", ["longan"]),
    ("龙眼", ["longan"]),
    ("红枣", ["jujube", "date"]),
    ("南枣", ["jujube", "date"]),
    ("蜜枣", ["date", "honey"]),
    ("枸杞", ["goji"]),
    ("杞子", ["goji"]),
    ("莲子", ["lotus"]),
    ("淮山", ["yam"]),
    ("山药", ["yam"]),
    ("南北杏", ["apricot", "almond"]),
    ("北杏", ["apricot"]),
    ("南杏", ["almond"]),
    ("杏仁", ["almond"]),
    ("雪耳", ["snow", "fungus"]),
    ("银耳", ["snow", "fungus"]),
    ("木耳", ["woodear", "fungus"]),
    ("冬菇", ["shiitake", "mushroom"]),
    ("花菇", ["shiitake", "mushroom"]),
    ("香菇", ["shiitake", "mushroom"]),
    ("茶树菇", ["mushroom"]),
    ("虫草", ["cordyceps"]),
    ("瑶柱", ["scallop"]),
    ("干贝", ["scallop"]),
    ("元贝", ["scallop"]),
    ("玉竹", ["polygonatum"]),
    ("沙参", ["ginseng"]),
    ("党参", ["codonopsis"]),
    ("花旗参", ["ginseng"]),
    ("北芪", ["astragalus"]),
    ("茯苓", ["poria"]),
    ("茨实", ["gorgon"]),
    ("薏米", ["barley"]),
    ("陈皮", ["tangerine", "peel"]),
    ("罗汉果", ["monkfruit"]),
    ("腐竹", ["beancurd"]),
    ("枝竹", ["beancurd"]),
    ("海带", ["kelp"]),
    ("昆布", ["kombu"]),
    ("核桃", ["walnut"]),
    ("栗子", ["chestnut"]),
    ("白果", ["ginkgo"]),
    ("菊花", ["chrysanthemum"]),
    ("山楂", ["hawthorn"]),
    ("八角", ["anise"]),
    ("桂皮", ["cinnamon"]),
    ("毛豆", ["edamame"]),
    ("清真", ["halal"]),
]

ZH_TO_EN_FLAVORS = [
    ("杯面", ["cup"]),
    ("杯装", ["cup"]),
    ("碗面", ["bowl"]),
    ("碗装", ["bowl"]),
    ("拌面", ["stirfry"]),
    ("捞面", ["stirfry"]),
    ("炒面", ["stirfry"]),
    ("麻油", ["sesame", "oil"]),
    ("黑蒜", ["blackgarlic"]),
    ("猪骨", ["tonkotsu"]),
    ("九州", ["kyushu"]),
    ("北海道", ["hokkaido"]),
    ("东京", ["tokyo"]),
    ("五香", ["fivespice"]),
    ("红烧", ["roast"]),
    ("牛肉", ["beef"]),
    ("鸡蓉", ["chicken"]),
    ("鸡肉", ["chicken"]),
    ("鸡油", ["chicken"]),
    ("海鲜", ["seafood"]),
    ("味噌", ["miso"]),
    ("咖喱", ["curry"]),
    ("咖哩", ["curry"]),
    ("芝士", ["cheese"]),
    ("卡邦尼", ["carbonara"]),
    ("泡菜", ["kimchi"]),
    ("豆豉", ["blackbean"]),
    ("花生", ["peanut"]),
    ("香辣", ["spicy"]),
    ("麻辣", ["mala"]),
    ("双倍辣", ["2x", "spicy"]),
    ("特辣", ["2x", "spicy"]),
    ("素食", ["vegetarian"]),
    ("鸭肉", ["duck"]),
    ("酱油", ["soy"]),
    ("蚝油", ["oyster"]),
    ("老抽", ["dark", "soy"]),
    ("生抽", ["light", "soy"]),
    ("草莓", ["strawberry"]),
    ("巧克力", ["chocolate"]),
    ("朱古力", ["chocolate"]),
    ("抹茶", ["matcha"]),
    ("水蜜桃", ["peach"]),
    ("蜜桃", ["peach"]),
    ("芒果", ["mango"]),
]

BRAND_TOKENS = {
    "laoganma", "leekumkee", "nongshim", "samyang", "nissin", "haidilao",
    "indomie", "mama", "waiwai", "sb", "house", "glico", "kikkoman", "knorr",
    "maggi", "ajinomoto", "otafuku", "bullhead", "haitian", "pearlriverbridge",
    "amoy", "flyinggoose", "maeploy", "aroyd", "tiparos", "honor", "rose",
    "wantwant", "lotte", "calbee", "morinaga", "meiji", "kasugai", "itoen",
    "kirin", "asahi", "sapporo", "suntory", "kewpie", "taoti", "mogumogu",
    "nongfuspring", "genkiforest", "vita", "yeos", "wangzhihe", "cbl",
    "kangshifu", "unif", "jinmailang", "acecook", "doll", "kongyen", "agv",
    "onkee", "zhengfeng", "kopiko", "ryukakusan", "tantanxiang", "dahongpao",
    "angel", "hbs", "tsuboichi", "fansaoguang", "shinchan", "mccormick",
    "ottogi", "paldo", "bibigo", "koka", "myojo", "maruchan", "yamasa",
    "mizkan", "jbasket",
}

STOPWORDS = {
    "the", "and", "of", "in", "for", "with", "by", "to", "a", "an", "or",
    "flavor", "flavored", "flavoured", "flavour", "style", "brand", "pack", "packs",
    "single", "bag", "bottle", "jar", "can", "tin", "box", "pouch", "packet",
    "instant", "ramen", "noodle", "soup",
    "uk", "eu", "version", "new", "product", "food", "foods", "best", "before",
    "past", "date", "bbe", "item", "items", "x", "pcs", "pc", "g", "kg", "ml", "l",
}

# Mutually distinguishing variant/flavor keywords: if one offer specifies one and the other doesn't, do not merge
VARIANT_TOKENS = {
    "light", "dark", "spicy", "hot", "mild", "sweet", "sour", "salted", "unsalted",
    "carbonara", "cheese", "kimchi", "beef", "chicken", "pork", "duck",
    "seafood", "shrimp", "prawn", "crab", "fish", "mushroom", "tomato", "garlic",
    "ginger", "sesame", "peanut", "blackbean", "curry", "teriyaki", "wasabi",
    "matcha", "chocolate", "vanilla", "strawberry", "mango", "peach", "lychee",
    "taro", "melon", "grape", "lemon", "yuzu", "orange", "apple", "banana",
    "coconut", "zero", "sugarfree", "vegan", "glutenfree", "2x", "3x", "double",
    "triple", "crispy", "smooth", "crunchy", "coarse", "fine", "chili", "pepper",
    "sichuan", "mala", "satay", "xo", "hoisin", "plum", "bbq", "vegetarian",
    "dried", "fresh", "frozen", "pickled", "roasted", "fried", "steamed",
    "udon", "vermicelli", "rice", "glutinous", "jasmine", "brown", "white",
    "black", "red", "green", "yellow", "premium", "extra", "supreme", "gold",
    "panda", "dumpling", "bun", "cake", "mochi", "soda", "sparkling",
    "oolong", "honey", "milk", "soy", "oyster", "ponzu", "mirin", "sake",
    "miso", "tofu", "natto", "wakame", "nori", "seaweed",
    "flour", "starch", "stick", "juice", "paste", "sauce", "vinegar", "oil",
    "cup", "bowl", "bar", "stirfry", "fivespice", "blackgarlic", "tonkotsu",
    "kyushu", "hokkaido", "roast", "jjajang", "stew", "cream", "rose",
    "habanero", "corn", "shoyu", "tokyo", "toomba", "tumbao",
    # Soup / dried goods & distinct ingredients (prevents e.g. Dried Fig matching Dried Lily)
    "fig", "lily", "longan", "jujube", "date", "goji", "wolfberry", "lotus",
    "yam", "almond", "apricot", "scallop", "shiitake", "fungus", "snow",
    "woodear", "cordyceps", "ginseng", "astragalus", "codonopsis", "polygonatum",
    "poria", "gorgon", "barley", "coix", "tangerine", "peel", "monkfruit",
    "beancurd", "kelp", "kombu", "walnut", "chestnut", "ginkgo", "chrysanthemum",
    "hawthorn", "cinnamon", "anise", "clove", "cumin", "cardamom", "edamame",
    "abalone", "clam", "anchovy", "bonito", "bamboo", "radish", "mung", "adzuki",
    # Snack / crisp / seasoning flavors so distinct flavors never cross-match
    "original", "okonomiyaki", "consomme", "pizza", "butter", "salt", "scallion",
    "onion", "lime", "mayo", "mayonnaise", "takoyaki", "barbecue", "nori",
    "truffle", "saltedegg", "lobster", "squid", "cuttlefish", "halal",
}

ORIGIN_PATTERNS = [
    ("hk", re.compile(
        r"香港版|香港製|香港制|香港製造|香港制造|港版|港製|港制"
        r"|\bhk\s*(?:ver|version|edition|made)\b"
        r"|\bmade\s*in\s*(?:hk|hong\s*kong)\b"
        r"|\bhong\s*kong\s*(?:ver|version|edition)\b"
        r"|\(香港\)|（香港）",
        re.I,
    )),
    ("jp", re.compile(
        r"日本版|日本製|日本制|日本製造|日本制造|日版|日本進口|日本进口|日本原裝|日本原装"
        r"|\b(?:jp|jpn)\s*(?:ver|version|edition|made)\b"
        r"|\bmade\s*in\s*japan\b"
        r"|\bjapan(?:ese)?\s*(?:ver|version|edition|import)\b"
        r"|\(日本\)|（日本）",
        re.I,
    )),
    ("eu", re.compile(
        r"歐盟版|欧盟版|歐洲版|欧洲版|德國版|德国版|匈牙利"
        r"|\(eu\)"
        r"|\beu\s*(?:ver|version|edition)\b"
        r"|\beurope(?:an)?\s*(?:ver|version|edition)\b"
        r"|\bmade\s*in\s*(?:eu|hungary|germany)\b",
        re.I,
    )),
    ("tw", re.compile(
        r"台灣版|台湾版|台灣製|台湾制|台灣製造|台湾制造|台版|台灣原裝|台湾原装"
        r"|\bmade\s*in\s*taiwan\b"
        r"|\btaiwan\s*(?:ver|version|edition)\b",
        re.I,
    )),
    ("kr", re.compile(
        r"韓國版|韩国版|韓國製|韩国制|韓國製造|韩国制造|韓版|韓國原裝|韩国原装"
        r"|\bmade\s*in\s*korea\b"
        r"|\bkorea(?:n)?\s*(?:ver|version|edition)\b",
        re.I,
    )),
    ("id", re.compile(
        r"印尼原裝|印尼原装|印尼版|印尼製|印尼制"
        r"|\bmade\s*in\s*indonesia\b"
        r"|\bindonesia\s*(?:ver|version|edition)\b",
        re.I,
    )),
    ("cn", re.compile(
        r"內地版|内地版|大陸版|大陆版|中國版|中国版|中國製|中国制|中國製造|中国制造"
        r"|\bmade\s*in\s*china\b"
        r"|\bchina\s*(?:ver|version|edition)\b",
        re.I,
    )),
]

ORIGIN_SEARCH_TERMS = {
    "hk": "香港製 港版 made in hong kong",
    "jp": "日本製 日版 made in japan",
    "eu": "歐盟版 eu version",
    "tw": "台灣製 台版 made in taiwan",
    "kr": "韓國製 韓版 made in korea",
    "id": "印尼原裝 印尼版 made in indonesia",
    "cn": "中國製 內地版 made in china",
}


def detect_origin(text):
    if not text:
        return ""
    for code, pat in ORIGIN_PATTERNS:
        if pat.search(text):
            return code
    return ""


def origins_compatible(oa, ob):
    """Prevent matching conflicting origins or mixing HK/JP editions with unlabelled UK/EU stock."""
    if oa == ob:
        return True
    if oa and ob:
        return False
    if oa in ("hk", "jp") or ob in ("hk", "jp"):
        return False
    return True


def to_simplified(text):
    if not text:
        return ""
    return text.translate(TRAD_TO_SIMP)


def clean_text(text):
    if not text:
        return ""
    s = html.unescape(str(text))
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_float(val):
    if val is None or val == "":
        return None
    try:
        v = float(val)
        return round(v, 2) if v > 0 else None
    except (ValueError, TypeError):
        return None


def parse_bool(val):
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("true", "1", "yes")


def detect_clearance(text):
    return bool(CLEARANCE_RE.search(text or ""))


def extract_bbe_label(text, is_expired=False):
    if not text:
        return "已過最佳食用期" if is_expired else ""
    m = re.search(
        r"(?:best\s*before|bbe|bb)\s*[:：\-]?\s*(\d{1,4}[/\-.]\d{1,2}(?:[/\-.]\d{2,4})?)",
        text,
        re.I,
    )
    if m:
        return m.group(1).strip()
    m_zh = re.search(
        r"(?:賞味期|赏味期)\s*[:：\-]?\s*([0-9A-Za-z\s/\-.]{3,20}?)(?=[）\)\],，]|$)",
        text,
    )
    if m_zh:
        return m_zh.group(1).strip()
    if is_expired:
        return "已過最佳食用期"
    return ""


def extract_size_and_pack(name_zh, name_en, cats_text):
    combined = f"{name_zh} {name_en}"
    low = combined.lower()

    # Flag bundles / multi-item sets / boxes that shouldn't match singles
    is_bundle = bool(re.search(
        r"(?:\bgift\s*box\b|\bbundle\b|\bcombo\b|\bset\b|套裝|禮盒|買:|送:|\[買)",
        low,
    ))
    if "box sale" in (cats_text or "").lower():
        if re.search(r"\b(?:box|case)\s*of\s*\d+\b", low):
            is_bundle = True

    pack_count = 1
    zh_num_map = {"二": 2, "兩": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    zh_num_matched = False
    # e.g., "80g x 5" (but not "1.5g x 20 T/B") or "5 x 140g" or "Box of 12" or "5包裝" or "五連包"
    m_mult_after = re.search(r"(?:g|kg|ml|l)\s*[x×*]\s*(\d+)\b(?!\s*(?:t\s*/\s*b|tea\s*bags?|tb)\b)", low)
    m_mult_before = re.search(r"\b(\d+)\s*[x×*]\s*\d+(?:\.\d+)?\s*(?:g|kg|ml|l)\b", low)
    m_box_of = re.search(r"\b(?:box|case|pack|carton)\s*of\s*(\d+)\b", low)
    m_zh_pack = re.search(
        r"(?:一箱|一份|每箱|每份|共)?\s*(\d+)\s*(?:包裝|袋裝|杯裝|碗裝|罐裝|樽裝|支裝|枝裝|盒裝|瓶裝|入|包|杯|碗|罐|枝|支|盒|瓶|樽)",
        combined,
    )
    m_en_pack = re.search(r"\b(\d+)\s*(?:packs?|pk|bags?|cans?|bottles?|multipack)\b", low)
    m_zh_num_pack = re.search(
        r"([二兩两三四五六七八九十])\s*(?:連包|连包|包裝|包装|連裝|连装|入裝|入装|袋裝|袋装|杯裝|杯装|罐裝|罐装|支裝|支装|枝裝|枝装)",
        combined,
    )

    for m in (m_mult_after, m_mult_before, m_box_of, m_zh_pack, m_en_pack):
        if m:
            cnt = int(m.group(1))
            if 2 <= cnt <= 100:
                pack_count = cnt
                break
    if pack_count == 1 and m_zh_num_pack:
        pack_count = zh_num_map.get(m_zh_num_pack.group(1), 1)
        if pack_count > 1:
            zh_num_matched = True
    if pack_count == 1 and re.search(r"\bmultipack\b|多包裝", low):
        pack_count = 5  # conservative signal for multipack when count omitted

    # Unit weight / volume (prefer first clear g/kg/ml/l measurement)
    size_val = None
    size_unit = ""
    size_label = ""
    m_unit = re.search(r"(\d+(?:\.\d+)?)\s*(kg|g|ml|l|ltr|litre|litres|oz)\b", low)
    if m_unit:
        raw_num = float(m_unit.group(1))
        u = m_unit.group(2)
        if u == "kg":
            size_val = raw_num * 1000.0
            size_unit = "g"
            disp_u = "kg"
        elif u in ("l", "ltr", "litre", "litres"):
            size_val = raw_num * 1000.0
            size_unit = "ml"
            disp_u = "L"
        elif u == "oz":
            size_val = raw_num * 28.3495
            size_unit = "g"
            disp_u = "oz"
        else:
            size_val = raw_num
            size_unit = u
            disp_u = u

        num_str = str(int(raw_num)) if raw_num.is_integer() else f"{raw_num:g}"
        size_label = f"{num_str}{disp_u}"
        if pack_count > 1 and not (zh_num_matched and size_val >= 250):
            size_label = f"{size_label} × {pack_count}"
    elif pack_count > 1:
        size_label = f"{pack_count}入/裝"

    return {
        "size_label": size_label,
        "size_val": size_val,
        "size_unit": size_unit,
        "pack_count": pack_count,
        "is_bundle": is_bundle,
    }


def classify_categories(name_zh, name_en, raw_cats):
    text = f"{name_zh} {name_en} {raw_cats}".lower()
    simp = to_simplified(text)
    cats = []

    if re.search(r"\bnoodle|ramen|ramyun|udon|soba|vermicelli|pasta|spaghetti|pho|laksa|tteokbokki|topokki|面|粉|乌冬|拉面|米线|螺蛳粉|河粉|炒年糕", simp):
        cats.append("noodles")
    if re.search(r"\bsauce|seasoning|condiment|spice|paste|vinegar|soy\s*sauce|oyster|chili|chilli|oil|soup\s*base|hot\s*pot|curry|miso|broth|stock|dressing|marinade|salt|sugar|pepper|酱|油|醋|调味|汤底|火锅|咖喱|味噌|香料|胡椒|腐乳|豆豉", simp):
        cats.append("sauces")
    if re.search(r"\bsnack|chip|crisp|biscuit|cookie|cracker|wafer|candy|chocolate|gummy|jelly|mochi|cake|pastry|nut|seed|seaweed|nori|confectionery|jerky|popcorn|零食|饼干|薯片|糖|巧克力|朱古力|蛋糕|麻薯|海苔|紫菜|威化|糕点|辣条|瓜子|坚果|肉干", simp):
        cats.append("snacks")
    if re.search(r"\bdrink|beverage|tea|coffee|juice|soda|water|milk|beer|sake|soju|wine|alcohol|liquor|baijiu|makgeolli|bubble\s*tea|boba|matcha|飲|饮|茶|咖啡|汁|汽水|水|奶|酒|啤酒|清酒|烧酒|梅酒|奶茶|乌龙", simp):
        cats.append("drinks")
    if re.search(r"\bfrozen|fresh|dumpling|gyoza|dim\s*sum|bao|bun|sashimi|sushi|fish|shrimp|prawn|meat|beef|pork|chicken|duck|tofu|natto|kimchi|vegetable|mushroom|chilled|急冻|冷冻|冰鲜|生鲜|饺子|水饺|包子|点心|烧卖|虾饺|刺身|寿司|魚|鱼|虾|肉|豆腐|纳豆|泡菜|汤圆|年糕", simp):
        cats.append("frozen")
    if re.search(r"\brice|flour|grain|bean|lentil|dried|mushroom|kelp|konbu|starch|canned|pickle|preserv|米|面粉|淀粉|豆|干货|香菇|木耳|紫菜|昆布|罐头|腌|榨菜|海带", simp):
        cats.append("staples")

    return cats


def classify_mvp_category(o):
    """Classify an offer into one of the 7 curated MVP categories, or return None."""
    nm = to_simplified(f"{o['name_zh']} {o['name_en']}").lower()
    rc = to_simplified(o["raw_cats"]).lower()
    combined = f"{nm} {rc}"

    # Hard exclusions: non-food / cosmetics / appliances / kitchenware / frozen goods (dry-goods focus; frozen clearance stays via clearance_other)
    if re.search(
        r"\b(kitchen|appliance|tableware|stationery|beauty|skincare|cosmetics|non[\s-]*food|household|personal\s*care|plush|toy|figure|vape|pet|cooker|chopstick|spoon|mug|thermos|bottle\s*opener)\b"
        r"|家庭电器|厨房设备|烹饪用具|生活杂货|文具|护肤|玩具|冷冻食品|冷冻蔬菜",
        rc,
    ) or re.search(r"❄️|\b(rice\s*cooker|electric\s*pot|saucepan|frying\s*pan|wok|chopstick|spoon|mask\s*sheet|sheet\s*mask|serum|heat\s*pack)\b|电锅|汤锅|炒锅|餐具|厨具|冷冻食品|冷冻蔬菜", nm):
        return None

    # Exclude drinking alcohol (allow mirin / cooking wine in sauces)
    is_cooking_wine = bool(re.search(r"\b(cooking\s*wine|mirin)\b|料酒|味醂", nm))
    if not is_cooking_wine and re.search(
        r"\b(soju|sake|beer|wine|whisky|whiskey|vodka|gin|baijiu|makgeolli|liquor|alcohol|abv|cider|shochu|umeshu|plum\s*wine)\b"
        r"|烧酒|清酒|啤酒|梅酒|白酒|酒精|花雕|绍兴",
        combined,
    ):
        return None

    # 1. Hotpot Soup Bases & Dipping (打邊爐湯底)
    if (
        re.search(
            r"\b(hot\s*pot|hotpot|soup\s*base|malatang|shabu\s*shabu|sukiyaki\s*(?:soup|sauce|base)|suancai\s*fish)\b"
            r"|火锅|打边炉|汤底|麻辣烫|酸菜鱼|冒菜|底料",
            nm,
        )
        and not re.search(r"\b(noodle|ramen|rice\s*cake|tteokbokki|chip|crisp|snack|edamame)\b|即食面|杯面|碗面|薯片|年糕|毛豆", nm)
    ):
        return "hotpot"

    # 2. Soup & Dried Goods (煲湯乾料：桂圓、紅棗、冬菇、雪耳、腐竹等)
    if (
        re.search(
            r"\b(dried\s*(?:longan|red\s*date|date|jujube|mushroom|shiitake|fungus|lotus|lily|goji|wolfberry|scallop|kelp|beancurd|bean\s*curd|tofu\s*skin)|goji\s*berr|red\s*dates?|jujube|lotus\s*seed|lily\s*bulb|snow\s*fungus|white\s*fungus|black\s*fungus|wood\s*ear|cordyceps|soup\s*(?:mix|pack|ingredient|herb))\b"
            r"|红枣|南枣|蜜枣|桂圆|龙眼干|枸杞|淮山|莲子|百合|雪耳|银耳|木耳|冬菇|花菇|香菇|茶树菇|南北杏|玉竹|沙参|党参|茯苓|茨实|北芪|虫草|竹笙|瑶柱|干贝|海带|昆布|腐竹|枝竹|响铃|汤料|汤包|煲汤",
            combined,
        )
        and not re.search(
            r"\b(drink|tea|beverage|juice|candy|biscuit|cookie|cake|chip|crisp|noodle|ramen|ice\s*cream|mochi)\b"
            r"|饮品|饮料|茶|汁|糖|饼干|蛋糕|薯片|拉面|即食面|杯面|麻薯|雪糕",
            nm,
        )
    ):
        return "soup_dried"

    # 3 & 4. Packet / Cup Instant Noodles
    not_sauce = not re.search(
        r"(?:stir[\s-]*fry\s*)?(?:sauce|paste|seasoning|soup\s*base|oil|vinegar|marinade|powder)\b"
        r"|酱|汤底|底料|调味|油|醋|粉圆",
        nm,
    )
    is_noodle_cat = bool(re.search(r"\b(noodle|ramen|instant)\b|面|即食|泡面|杯面|碗面", rc))
    is_instant_noodle = not_sauce and (
        bool(
            re.search(
                r"\b(demae|ramen|ramyun|indomie|migoreng|buldak|shin\s*ram|doll\s*instant|cup\s*noodle|instant\s*noodle|instant\s*ramen|big\s*bowl|yakisoba|mama\b|waiwai|kangshifu|unif|nongshim|samyang|nissin|koka|myojo|acecook|ottogi|paldo)\b"
                r"|出前一丁|公仔面|辛拉面|火鸡面|营多|合味道|杯面|碗面|泡面|即食面|快熟面|捞面|拌面|螺蛳粉|酸辣粉|炒面王|咚兵卫",
                nm,
            )
        )
        or (is_noodle_cat and bool(re.search(r"\b(instant|cup|bowl|multipack|ramen|ramyun)\b|即食|快熟|杯|碗|泡|拉面", nm)))
    )
    if is_instant_noodle and not re.search(r"\b(snack|cracker|biscuit|chip|crisp|candy)\b|零食|饼干|薯片|糖", nm):
        is_cup = bool(re.search(r"\b(cup|bowl|pot)\b|杯面|杯装|碗面|碗装|合味道|桶面|桶装|炒面王", nm))
        return "cup_noodles" if is_cup else "packet_noodles"

    # 5. Sauces, Soy Sauce & Seasonings (調味料・豉油)
    is_sauce_kw = bool(
        re.search(
            r"\b(soy\s*sauce|oyster\s*sauce|sesame\s*oil|chili\s*oil|chilli\s*oil|chili\s*sauce|chilli\s*sauce|fish\s*sauce|bean\s*paste|hoisin|teriyaki|ponzu|vinegar|mirin|miso|curry\s*(?:sauce|paste|mix|block|roux)|laoganma|lao\s*gan\s*ma|leekumkee|lee\s*kum\s*kee|cooking\s*wine|satay\s*sauce|xo\s*sauce|black\s*bean\s*sauce|plum\s*sauce|char\s*siu\s*sauce|fermented\s*bean\s*curd|tofu\s*curd|five\s*spice|pepper\s*salt|chicken\s*powder|dashi|seasoning|marinade|dressing|ketchup|mayonnaise|kewpie)\b"
            r"|豉油|酱油|生抽|老抽|头抽|蚝油|麻油|芝麻油|花椒油|辣椒油|辣椒酱|豆瓣酱|沙茶酱|柱侯|海鲜酱|叉烧酱|甜面酱|腐乳|豆豉|鱼露|味醂|味噌|咖喱|咖哩|醋|料酒|老干妈|椒盐|五香粉|鸡粉|味精|鲣鱼粉|调味|鲜露",
            nm,
        )
    )
    is_sauce_cat = bool(re.search(r"\b(sauce|condiment|seasoning|spice|oil|vinegar)\b|酱油|调味|酱料", rc)) and bool(
        re.search(r"\b(sauce|oil|paste|powder|salt|pepper|sugar|spice|soy)\b|酱|油|粉|盐|椒|糖", nm)
    )
    if (is_sauce_kw or is_sauce_cat) and not re.search(
        r"\b(noodle|ramen|snack|chip|crisp|biscuit|cookie|cake|candy|chocolate|drink|beverage|tea|juice|soda|ice\s*cream|dumpling)\b"
        r"|即食面|杯面|碗面|薯片|饼干|蛋糕|糖|巧克力|朱古力|饮品|饮料|汽水|饺",
        nm,
    ):
        return "sauces"

    # 6. Chips / Crisps / Prawn Crackers / Seaweed & Crunchy Snacks
    is_chip = bool(
        re.search(
            r"\b(potato\s*chip|potato\s*crisp|corn\s*chip|tortilla\s*chip|shrimp\s*chip|prawn\s*cracker|shrimp\s*cracker|calbee|pringles|lay'?s|jagabee|koikeya|crispy\s*seaweed|seaweed\s*snack|tempura\s*seaweed|popcorn|rice\s*cracker|senbei|chips|crisps|prawn\s*strips|shrimp\s*strips|super\s*ring|want\s*want|koala|pocky|pretz)\b"
            r"|薯片|薯条|虾条|虾片|脆片|卡乐b|乐事|品客|即食紫菜|海苔脆|烤海苔|仙贝|米饼|雪饼|芝士圈|辣条|魔芋爽|熊仔饼|百力滋",
            nm,
        )
    )
    if is_chip and not re.search(
        r"\b(flour|starch|sauce|oil|soup|powder|seasoning|shallot|onion|sushi\s*nori|kelp|wakame|kombu)\b"
        r"|面粉|淀粉|酱|汤|昆布|海带|油葱酥|薯条粉|调味",
        nm,
    ):
        return "chips_snacks"

    # 7. Ready-to-Drink Beverages / Vita / Tea / Milk Tea / Soda / Juice
    is_drink_cat = bool(re.search(r"\b(drink|beverage|soft\s*drink|tea|coffee|juice|soda|milk\s*tea)\b|饮品|饮料|茶|汽水|果汁", rc))
    not_non_drink = not re.search(
        r"\b(tea\s*bags?|t\s*/\s*b|loose\s*leaf|tea\s*leaves|syrup|powder|mix|pearl|tapioca|coconut\s*milk|condensed\s*milk|evaporated\s*milk|biscuit|cookie|cake|candy|chocolate|mochi|gummy|ice\s*cream|noodle|sauce|oil|vinegar|dumpling|soup|jelly|pudding)\b"
        r"|茶包|茶叶|糖浆|冲剂|粉|珍珠粉圆|椰浆|炼乳|饼干|蛋糕|糖|巧克力|朱古力|麻薯|雪糕|雪条|面|酱|饺|包|糕|汤",
        nm,
    )
    has_drink_kw = bool(
        re.search(
            r"\b(vita|vitasoy|yeo'?s|calpis|ramune|pocari|ito\s*en|itoen|suntory|genki\s*forest|genkiforest|chi\s*forest|nongfu\s*spring|nongfuspring|mogu\s*mogu|mogumogu|tao\s*ti|taoti|sangaria|ucc|boss\s*coffee|oishi|foco|cocomax|aloe\s*vera|lemon\s*tea|milk\s*tea|green\s*tea|oolong\s*tea|jasmine\s*tea|bubble\s*tea|soda|sparkling|juice|soy\s*milk|soya\s*milk|melon\s*milk|banana\s*milk|coconut\s*water|herbal\s*tea|winter\s*melon|chrysanthemum|lychee\s*drink|peach\s*drink|mango\s*drink|cream\s*soda|cola|schweppes)\b"
            r"|维他|柠檬茶|奶茶|汽水|豆奶|豆浆|果汁|绿茶|乌龙茶|茉莉|凉茶|菊花茶|冬瓜茶|椰子水|椰汁|可尔必思|波子汽水|饮品|饮料|咖啡|玉露|忌廉|梨汁|苹果红茶",
            nm,
        )
    )
    if not_non_drink and ((is_drink_cat and o.get("size_unit") == "ml") or has_drink_kw):
        return "drinks"

    return None


def extract_mvp_brand(text):
    """Map item text to a canonical brand filter tag for the MVP UI."""
    s = to_simplified(text or "").lower()
    if re.search(r"\bdemae\b|出前一丁|棒丁面", s):
        return "demae"
    if re.search(r"\bsamyang\b|\bbuldak\b|三养|火鸡面", s):
        return "samyang"
    if re.search(r"\bnong\s*shim\b|\bshin\s*ram|农心|辛拉面", s):
        return "nongshim"
    if re.search(r"\bindomie\b|\bmi\s*goreng\b|营多", s):
        return "indomie"
    if re.search(r"\bdoll\b|公仔面|公仔碗面|公仔米粉|炒面王", s):
        return "doll"
    if re.search(r"\bcup\s*noodles?\b|合味道", s):
        return "cupnoodles"
    if re.search(r"\bmama\b|妈妈牌|妈妈面", s):
        return "mama"
    if re.search(r"\bcalbee\b|\bjagabee\b|卡乐b", s):
        return "calbee"
    if re.search(r"\blay'?s\b|\bpringles\b|乐事|品客", s):
        return "lays_pringles"
    if re.search(r"\blotte\b|\bkoala\b|乐天|熊仔饼", s):
        return "lotte"
    if re.search(r"\bvita\b|\bvitasoy\b|维他", s):
        return "vita"
    if re.search(r"\btao\s*ti\b|\bito\s*en\b|\bsuntory\b|\bsangaria\b|\bgenki\s*forest\b|\bnongfu\s*spring\b|道地|伊藤园|三得利|农夫山泉|元气森林", s):
        return "tea_drinks"
    if re.search(r"\blee\s*kum\s*kee\b|\bleekumkee\b|李锦记", s):
        return "leekumkee"
    if re.search(r"\blao\s*gan\s*ma\b|\blaoganma\b|老干妈", s):
        return "laoganma"
    if re.search(r"\bhai\s*di\s*lao\b|\bhaidilao\b|海底捞", s):
        return "haidilao"
    if re.search(r"\bkikkoman\b|\bpearl\s*river\s*bridge\b|\bhaday\b|\bhaitian\b|\bamoy\b|龟甲万|万字|珠江桥|海天|淘大", s):
        return "kikkoman_soy"
    return ""


def slug_to_text(url):
    if not url:
        return ""
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    slug = re.sub(r"\.html$", "", slug, flags=re.I)
    slug = re.sub(r"-zh$", "", slug, flags=re.I)
    return slug.replace("-", " ")


def extract_en_tokens(name_zh, name_en, url, store):
    raw_en = (name_en or "").lower()
    # Clean BBE annotations from English text first so token counting is accurate
    raw_en = re.sub(r"[\*\[\(【][^\]\)】]*(?:best\s*before|past\s*best|bbe)[^\]\)】]*[\*\]\)】]", " ", raw_en)
    raw_en = re.sub(r"best\s*before[:\s]*[\d/\-.]+", " ", raw_en)

    for pat, repl in BRAND_PHRASES:
        raw_en = re.sub(pat, repl, raw_en)

    raw_en = re.sub(r"\b\d+(?:\.\d+)?\s*(?:kg|g|ml|l|ltr|litre|litres|oz|pcs|pk|packs?)\b", " ", raw_en)
    raw_en = re.sub(r"\b\d+\s*[x×*]\s*\d+\b", " ", raw_en)

    def _clean_words(text_in):
        out = []
        for t in re.findall(r"[a-z0-9]+", text_in):
            t = STEM_MAP.get(t, t)
            if t in STOPWORDS:
                continue
            if t.isdigit():
                continue
            if len(t) <= 1 and t not in ("2",):
                continue
            out.append(t)
        return out

    cleaned = _clean_words(raw_en)
    had_short_en = len(cleaned) < 3

    # For Oriental Mart, only append URL slug if English name has fewer than 3 tokens
    if store == "Oriental Mart" and had_short_en:
        slug_raw = slug_to_text(url).lower()
        for pat, repl in BRAND_PHRASES:
            slug_raw = re.sub(pat, repl, slug_raw)
        slug_raw = re.sub(r"\b\d+(?:\.\d+)?\s*(?:kg|g|ml|l|ltr|litre|litres|oz|pcs|pk|packs?)\b", " ", slug_raw)
        cleaned.extend(_clean_words(slug_raw))

    # Always inject canonical brands & distinct ingredients from Chinese title; only inject flavors when English name is short/absent
    if name_zh:
        zh_simp = to_simplified(name_zh).lower()
        for zh_phrase, en_toks in ZH_TO_EN_BRANDS:
            if zh_phrase in zh_simp:
                for tok in en_toks:
                    if tok not in STOPWORDS:
                        cleaned.append(tok)
        for zh_phrase, en_toks in ZH_TO_EN_INGREDIENTS:
            if zh_phrase in zh_simp:
                for tok in en_toks:
                    if tok not in STOPWORDS:
                        cleaned.append(tok)
        if had_short_en:
            for zh_phrase, en_toks in ZH_TO_EN_FLAVORS:
                if zh_phrase in zh_simp:
                    for tok in en_toks:
                        if tok not in STOPWORDS:
                            cleaned.append(tok)

    return set(cleaned)


def extract_cjk_chars(text):
    simp = to_simplified(text or "")
    # Remove clearance words before extracting CJK characters
    simp = re.sub(r"已过最佳食用日期|最佳食用日期|临期|清货", "", simp)
    return set(CJK_RE.findall(simp))


def load_wanahong():
    path = os.path.join(DATA_DIR, "wanahong_products.csv")
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    groups = defaultdict(list)
    for r in rows:
        sku = (r.get("sku") or "").strip()
        key = f"SKU:{sku}" if sku else f"ID:{r.get('id', '')}"
        groups[key].append(r)

    offers = []
    for key, grp in groups.items():
        zh_row = None
        en_row = None
        for r in grp:
            nm = clean_text(r.get("name", ""))
            if CJK_RE.search(nm):
                if zh_row is None:
                    zh_row = r
            else:
                if en_row is None:
                    en_row = r

        primary = zh_row or en_row or grp[0]
        cur_p = parse_float(primary.get("current_price"))
        if cur_p is None:
            continue
        reg_p = parse_float(primary.get("regular_price"))
        if reg_p is None or reg_p < cur_p:
            reg_p = cur_p

        name_zh = clean_text(zh_row["name"]) if zh_row else ""
        name_en = clean_text(en_row["name"]) if en_row else ""
        if not name_zh and name_en:
            name_zh = ""
        display_name = name_zh or name_en

        cats_merged = []
        for r in grp:
            for c in clean_text(r.get("categories", "")).split(","):
                c = c.strip()
                if c and c not in cats_merged:
                    cats_merged.append(c)

        image_url = ""
        for r in grp:
            if (r.get("image_url") or "").strip():
                image_url = r["image_url"].strip()
                break

        in_stock = any(parse_bool(r.get("in_stock")) for r in grp)
        url = (primary.get("url") or "").strip()
        sku = (primary.get("sku") or "").strip()
        pid = (primary.get("id") or "").strip()

        offers.append({
            "store": "Wah Nam Hong",
            "id": pid,
            "sku": sku,
            "name": display_name,
            "name_zh": name_zh,
            "name_en": name_en,
            "price": cur_p,
            "regular_price": reg_p,
            "in_stock": in_stock,
            "raw_cats": ", ".join(cats_merged),
            "url": url,
            "image": image_url,
        })
    return offers


def load_generic_store(store_name, filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        print(f"[警告] 找不到 {path}，略過 {store_name}")
        return []
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    offers = []
    for r in rows:
        cur_p = parse_float(r.get("current_price"))
        if cur_p is None:
            continue
        reg_p = parse_float(r.get("regular_price"))
        if reg_p is None or reg_p < cur_p:
            reg_p = cur_p

        raw_name = clean_text(r.get("name", ""))
        if not raw_name:
            continue

        # Split bilingual names cleanly (e.g. HiYou uses "English Title ~ 中文標題")
        has_cjk = bool(CJK_RE.search(raw_name))
        if has_cjk and " ~ " in raw_name:
            left, right = raw_name.split(" ~ ", 1)
            if CJK_RE.search(right) and not CJK_RE.search(left):
                name_en = left.strip()
                name_zh = right.strip()
            elif CJK_RE.search(left) and not CJK_RE.search(right):
                name_zh = left.strip()
                name_en = right.strip()
            else:
                name_zh = raw_name
                name_en = re.sub(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+", " ", raw_name).strip()
            display_name = name_zh or raw_name
        else:
            name_zh = raw_name if has_cjk else ""
            name_en = raw_name if not has_cjk else re.sub(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+", " ", raw_name).strip()
            name_en = re.sub(r"\s+", " ", name_en).strip(" -/|()")
            display_name = raw_name

        offers.append({
            "store": store_name,
            "id": (r.get("id") or "").strip(),
            "sku": (r.get("sku") or "").strip(),
            "name": display_name,
            "name_zh": name_zh,
            "name_en": name_en,
            "price": cur_p,
            "regular_price": reg_p,
            "in_stock": parse_bool(r.get("in_stock")),
            "raw_cats": clean_text(r.get("categories", "")),
            "url": (r.get("url") or "").strip(),
            "image": (r.get("image_url") or "").strip(),
        })
    return offers


def load_ai_cache():
    if not os.path.exists(AI_CACHE_PATH):
        return {}
    try:
        with open(AI_CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def make_ai_key(store, raw_name):
    raw = f"{(store or '').strip()}::{(raw_name or '').strip().lower()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def load_vision_origin_cache():
    if not os.path.exists(VISION_ORIGIN_CACHE_PATH):
        return {}
    try:
        with open(VISION_ORIGIN_CACHE_PATH, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def make_img_key(image_url):
    return hashlib.sha1((image_url or "").strip().encode("utf-8")).hexdigest()[:12]


def enrich_offers(offers, ai_cache=None, vision_origin_cache=None):
    for idx, o in enumerate(offers):
        o["_idx"] = idx
        o["_ai"] = ai_cache.get(make_ai_key(o["store"], o["name"])) if ai_cache else None
        sale = o["price"] < o["regular_price"]
        o["sale"] = sale
        o["savings"] = round(o["regular_price"] - o["price"], 2) if sale else 0.0
        o["discount_pct"] = round((o["regular_price"] - o["price"]) / o["regular_price"] * 100) if sale else 0

        full_text = f"{o['name_zh']} {o['name_en']} {o['raw_cats']}"
        o["clearance"] = detect_clearance(full_text)
        o["is_expired"] = bool(EXPIRED_RE.search(full_text))
        o["bbe"] = extract_bbe_label(f"{o['name_zh']} {o['name_en']}", o["is_expired"]) if o["clearance"] else ""
        text_orig = detect_origin(f"{o['name']} {o['name_zh']} {o['name_en']}")
        if text_orig:
            o["origin"] = text_orig
            o["origin_src"] = "text"
        elif vision_origin_cache and o.get("image"):
            v_entry = vision_origin_cache.get(make_img_key(o["image"])) or {}
            v_orig = (v_entry.get("orig") or "").strip().lower()
            if v_orig in ("hk", "jp", "eu"):
                o["origin"] = v_orig
                o["origin_src"] = "img"
            else:
                o["origin"] = ""
                o["origin_src"] = ""
        else:
            o["origin"] = ""
            o["origin_src"] = ""

        sz = extract_size_and_pack(o["name_zh"], o["name_en"], o["raw_cats"])
        o.update(sz)

        o["cats"] = classify_categories(o["name_zh"], o["name_en"], o["raw_cats"])
        o["_en_tokens"] = extract_en_tokens(o["name_zh"], o["name_en"] or o["name"], o["url"], o["store"])
        o["_cjk_chars"] = extract_cjk_chars(o["name_zh"] or o["name"])
        o["_variants"] = o["_en_tokens"] & VARIANT_TOKENS
        o["_brands"] = o["_en_tokens"] & BRAND_TOKENS
    return offers


def match_products(offers):
    """
    Zero-cost local cross-store matching with strict pack/size/variant/price guardrails
    and greedy 1-offer-per-store clustering.
    """
    eligible = [
        o for o in offers
        if not o["is_expired"] and not o["is_bundle"] and len(o["_en_tokens"]) >= 2
    ]

    # Build inverted index on English tokens (skip overly common tokens)
    token_freq = Counter()
    for o in eligible:
        for t in o["_en_tokens"]:
            token_freq[t] += 1

    inv = defaultdict(list)
    for o in eligible:
        for t in o["_en_tokens"]:
            if 2 <= token_freq[t] <= 600:
                inv[t].append(o["_idx"])

    # Count shared rare/medium tokens between cross-store pairs
    pair_shared = defaultdict(int)
    by_idx = {o["_idx"]: o for o in offers}

    for t, idxs in inv.items():
        if len(idxs) < 2:
            continue
        # Sort by idx to iterate unique pairs cleanly
        idxs_sorted = sorted(idxs)
        n = len(idxs_sorted)
        for i in range(n):
            a_idx = idxs_sorted[i]
            a_store = by_idx[a_idx]["store"]
            for j in range(i + 1, n):
                b_idx = idxs_sorted[j]
                if by_idx[b_idx]["store"] == a_store:
                    continue
                pair_shared[(a_idx, b_idx)] += 1

    # Score valid pairs
    scored_pairs = []
    for (a_idx, b_idx), shared_cnt in pair_shared.items():
        if shared_cnt < 2:
            continue
        a = by_idx[a_idx]
        b = by_idx[b_idx]

        # Pack count must match
        if a["pack_count"] != b["pack_count"]:
            continue

        # Brand, Variant / flavor, and Origin conflict check
        if a["_brands"] != b["_brands"]:
            continue
        if a["_variants"] != b["_variants"]:
            continue
        if not origins_compatible(a.get("origin", ""), b.get("origin", "")):
            continue

        # Price ratio check
        p_min = min(a["price"], b["price"])
        p_max = max(a["price"], b["price"])
        price_ratio = p_max / p_min if p_min > 0 else 99.0
        if price_ratio > 2.2:
            continue

        # Token similarity (Dice coefficient)
        ta = a["_en_tokens"]
        tb = b["_en_tokens"]
        inter = ta & tb
        if len(inter) < 2:
            continue
        dice = (2.0 * len(inter)) / (len(ta) + len(tb))

        # Size guardrail
        sa, ua = a["size_val"], a["size_unit"]
        sb, ub = b["size_val"], b["size_unit"]
        if sa is not None and sb is not None:
            if ua != ub:
                continue
            diff = abs(sa - sb) / max(sa, sb)
            if diff > 0.105:
                continue
            min_dice = 0.65 if len(inter) >= 3 else 0.75
        elif (sa is not None) or (sb is not None):
            if price_ratio > 1.45 or len(inter) < 3:
                continue
            min_dice = 0.65
        else:
            if price_ratio > 1.5 or len(inter) < 3:
                continue
            min_dice = 0.72

        if dice < min_dice:
            continue

        # Require at least 3 overlapping tokens unless high dice + exact size match
        if len(inter) < 3 and not (sa is not None and sb is not None and dice >= 0.75):
            continue

        # Small bonus if CJK characters also overlap
        cjk_bonus = 0.0
        if a["_cjk_chars"] and b["_cjk_chars"]:
            cjk_inter = len(a["_cjk_chars"] & b["_cjk_chars"])
            if cjk_inter >= 2:
                cjk_bonus = min(0.10, cjk_inter * 0.02)

        score = dice + cjk_bonus
        scored_pairs.append((score, a_idx, b_idx))

    # Greedy clustering enforcing <= 1 offer per store per group
    scored_pairs.sort(key=lambda x: x[0], reverse=True)
    parent = {o["_idx"]: o["_idx"] for o in offers}
    group_members = {o["_idx"]: [o["_idx"]] for o in offers}
    group_stores = {o["_idx"]: {o["store"]} for o in offers}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for score, a_idx, b_idx in scored_pairs:
        ra = find(a_idx)
        rb = find(b_idx)
        if ra == rb:
            continue
        # Ensure at most 1 offer per store in merged group
        if group_stores[ra] & group_stores[rb]:
            continue
        # Ensure all members across merged groups remain mutually compatible (prevent transitive drift)
        compatible = True
        for ma_id in group_members[ra]:
            ma = by_idx[ma_id]
            for mb_id in group_members[rb]:
                mb = by_idx[mb_id]
                if (
                    ma["pack_count"] != mb["pack_count"]
                    or ma["_brands"] != mb["_brands"]
                    or ma["_variants"] != mb["_variants"]
                    or not origins_compatible(ma.get("origin", ""), mb.get("origin", ""))
                ):
                    compatible = False
                    break
                sa, ua = ma["size_val"], ma["size_unit"]
                sb, ub = mb["size_val"], mb["size_unit"]
                if sa is not None and sb is not None:
                    if ua != ub or abs(sa - sb) / max(sa, sb) > 0.105:
                        compatible = False
                        break
            if not compatible:
                break
        if not compatible:
            continue
        # Merge smaller into larger
        if len(group_members[ra]) < len(group_members[rb]):
            ra, rb = rb, ra
        parent[rb] = ra
        group_members[ra].extend(group_members[rb])
        group_stores[ra].update(group_stores[rb])
        del group_members[rb]
        del group_stores[rb]

    clusters = []
    for root_id, member_ids in group_members.items():
        clusters.append([by_idx[i] for i in member_ids])
    return clusters


def make_offer_key(o):
    """Generate a deterministic 8-char hex ID from stable store + product identifier."""
    ident = o.get("sku") or o.get("id") or o.get("url") or o.get("name") or ""
    raw = f"{o.get('store', '')}::{ident}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]


def build_catalog_entries(clusters):
    entries = []
    matched_count = 0
    used_ids = set()

    for cid, grp in enumerate(clusters):
        # Sort offers: in-stock first, then lowest price
        grp_sorted = sorted(grp, key=lambda o: (not o["in_stock"], o["price"]))
        is_matched = len(grp_sorted) >= 2
        if is_matched:
            matched_count += 1

        # Pick display Chinese name (prefer AI-cleaned HK name, then WNH/OM ZH name) and English subtitle
        ai_zh_candidates = [o["_ai"]["zh"] for o in grp_sorted if o.get("_ai") and o["_ai"].get("zh")]
        zh_candidates = [o["name_zh"] for o in grp_sorted if o["name_zh"]]
        en_candidates = [o["name_en"] for o in grp_sorted if o["name_en"]]

        primary_name = (
            ai_zh_candidates[0]
            if ai_zh_candidates
            else (zh_candidates[0] if zh_candidates else grp_sorted[0]["name"])
        )
        secondary_en = en_candidates[0] if en_candidates else ""
        if secondary_en and secondary_en.lower() == primary_name.lower():
            secondary_en = ""

        image = ""
        for o in grp_sorted:
            if o["image"]:
                image = o["image"]
                break

        size_label = ""
        for o in grp_sorted:
            if o["size_label"]:
                size_label = o["size_label"]
                break

        cats_union = []
        for o in grp_sorted:
            for c in o["cats"]:
                if c not in cats_union:
                    cats_union.append(c)

        all_clearance = all(o["clearance"] for o in grp_sorted)

        # Build bilingual search text (original + simplified + slug + SKUs)
        search_parts = [primary_name, secondary_en]
        for o in grp_sorted:
            search_parts.append(o["name"])
            if o.get("_ai") and o["_ai"].get("zh"):
                search_parts.append(o["_ai"]["zh"])
            if o["name_zh"]:
                search_parts.append(o["name_zh"])
            if o["name_en"]:
                search_parts.append(o["name_en"])
            if o["sku"]:
                search_parts.append(o["sku"])
            if o.get("origin") and o["origin"] in ORIGIN_SEARCH_TERMS:
                search_parts.append(ORIGIN_SEARCH_TERMS[o["origin"]])
            if o["store"] == "Oriental Mart" and o["url"]:
                search_parts.append(slug_to_text(o["url"]))
        raw_search = " ".join(dict.fromkeys(p for p in search_parts if p))
        search_norm = f"{raw_search} {to_simplified(raw_search)}".lower()
        # Deduplicate words in search field to keep JSON compact
        search_tokens = " ".join(dict.fromkeys(search_norm.split()))

        compact_offers = []
        for o in grp_sorted:
            pk = max(1, int(o.get("pack_count") or 1))
            up = round(o["price"] / pk, 2)
            offer_obj = {
                "ok": make_offer_key(o),
                "s": o["store"],
                "p": o["price"],
                "rp": o["regular_price"],
                "sale": o["sale"],
                "pct": o["discount_pct"],
                "sav": o["savings"],
                "st": o["in_stock"],
                "clr": o["clearance"],
                "pk": pk,
                "up": up,
                "u": o["url"],
                "n": o["name"],
            }
            if o.get("bbe"):
                offer_obj["bbe"] = o["bbe"]
            if o.get("origin"):
                offer_obj["orig"] = o["origin"]
                if o.get("origin_src") == "img":
                    offer_obj["orig_img"] = True
            if o.get("is_expired"):
                offer_obj["exp"] = True
            if o.get("low30"):
                offer_obj["low30"] = True
            if o.get("drop", 0) > 0:
                offer_obj["drop"] = o["drop"]
            compact_offers.append(offer_obj)

        primary_pk = compact_offers[0]["pk"] if compact_offers else 1
        if primary_pk > 10:
            pack_type = "case"
        elif primary_pk >= 2:
            pack_type = "multi"
        else:
            pack_type = "single"

        brand_tag = extract_mvp_brand(f"{primary_name} {secondary_en} {search_tokens}")

        offer_origins = [o.get("origin", "") for o in grp_sorted if o.get("origin")]
        unique_origins = set(offer_origins)
        card_origin = offer_origins[0] if len(unique_origins) == 1 and len(offer_origins) == len(grp_sorted) else ""
        card_orig_img = bool(
            card_origin
            and all(o.get("origin_src") == "img" for o in grp_sorted if o.get("origin"))
        )

        base_id = min(co["ok"] for co in compact_offers) if compact_offers else f"item{cid + 1}"
        entry_id = base_id
        suffix = 2
        while entry_id in used_ids:
            entry_id = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(entry_id)

        entry_obj = {
            "id": entry_id,
            "name": primary_name,
            "name_en": secondary_en,
            "img": image,
            "cats": cats_union,
            "size": size_label,
            "pk": primary_pk,
            "pt": pack_type,
            "brand": brand_tag,
            "matched": is_matched,
            "clr": all_clearance,
            "q": search_tokens,
            "offers": compact_offers,
        }
        if card_origin:
            entry_obj["orig"] = card_origin
            if card_orig_img:
                entry_obj["orig_img"] = True
        entries.append(entry_obj)

    # Sort entries: matched multi-store items first (by store count desc), then in-stock, then id
    entries.sort(key=lambda e: (
        not e["matched"],
        -len(e["offers"]),
        not any(o["st"] for o in e["offers"]),
        e["offers"][0]["p"],
    ))
    return entries, matched_count


def update_price_history(offers, today_str):
    """
    Maintain lightweight 30-day change-only price history in data/price_history.json
    and annotate each offer with `drop` and `low30` flags.
    """
    cutoff_str = (
        datetime.date.fromisoformat(today_str) - datetime.timedelta(days=30)
    ).isoformat()

    if os.path.exists(HISTORY_PATH):
        try:
            with open(HISTORY_PATH, encoding="utf-8") as f:
                store_data = json.load(f)
        except Exception:
            store_data = {"updated_days": [], "history": {}}
    else:
        store_data = {"updated_days": [], "history": {}}

    updated_days = [d for d in store_data.get("updated_days", []) if d >= cutoff_str]
    if today_str not in updated_days:
        updated_days.append(today_str)
    updated_days.sort()

    history = store_data.get("history", {})

    for o in offers:
        o["drop"] = 0.0
        o["low30"] = False
        if not o["in_stock"]:
            continue

        ident = o.get("sku") or o.get("id") or o.get("url")
        if not ident:
            continue
        key = f"{o['store']}::{ident}"

        pts = [pt for pt in history.get(key, []) if pt[0] >= cutoff_str]
        price_now = o["price"]

        if pts and pts[-1][0] == today_str:
            pts[-1][1] = price_now
        elif not pts or pts[-1][1] != price_now:
            pts.append([today_str, price_now])

        history[key] = pts

        if len(pts) >= 2:
            if pts[-1][0] == today_str and pts[-1][1] < pts[-2][1]:
                o["drop"] = round(pts[-2][1] - pts[-1][1], 2)
            prices = [p for _, p in pts]
            if price_now <= min(prices) and price_now < max(prices):
                o["low30"] = True

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {"updated_days": updated_days, "history": history},
            f,
            ensure_ascii=False,
            separators=(",", ":"),
        )

    return len(updated_days)


def main():
    parser = argparse.ArgumentParser(description="清洗商品資料並生成前端 catalog.json")
    parser.add_argument(
        "--scope",
        default="mvp",
        choices=["mvp", "all"],
        help="資料範圍：mvp（4 大精選類：袋裝麵、杯麵、薯片零食、飲品）或 all（全店商品）",
    )
    args = parser.parse_args()

    ai_cache = load_ai_cache()
    if ai_cache:
        print(f"[AI] 已載入 {len(ai_cache)} 筆 AI 商品整理緩存 ({AI_CACHE_PATH})")

    vision_origin_cache = load_vision_origin_cache()
    if vision_origin_cache:
        print(f"[Vision] 已載入 {len(vision_origin_cache)} 筆包裝圖片產地緩存 ({VISION_ORIGIN_CACHE_PATH})")

    all_offers = []
    store_stats = {}

    for store_name, fn in STORE_FILES:
        if store_name == "Wah Nam Hong":
            offers = load_wanahong()
        else:
            offers = load_generic_store(store_name, fn)
        enrich_offers(offers, ai_cache=ai_cache, vision_origin_cache=vision_origin_cache)

        if args.scope == "mvp":
            filtered = []
            for o in offers:
                ai_info = o.get("_ai") or {}
                ai_cat = ai_info.get("cat") or ""
                if ai_cat in MVP_CAT_SET:
                    o["cats"] = [ai_cat]
                    filtered.append(o)
                elif ai_cat == "other":
                    if o["clearance"] and o["in_stock"]:
                        o["cats"] = ["clearance_other"]
                        filtered.append(o)
                else:
                    m_cat = classify_mvp_category(o)
                    if m_cat:
                        o["cats"] = [m_cat]
                        filtered.append(o)
                    elif o["clearance"] and o["in_stock"]:
                        o["cats"] = ["clearance_other"]
                        filtered.append(o)
            offers = filtered

        all_offers.extend(offers)

        in_stock_cnt = sum(1 for o in offers if o["in_stock"])
        sale_in_stock = sum(1 for o in offers if o["in_stock"] and o["sale"])
        clearance_cnt = sum(1 for o in offers if o["clearance"])
        store_stats[store_name] = {
            "total": len(offers),
            "in_stock": in_stock_cnt,
            "on_sale_in_stock": sale_in_stock,
            "clearance": clearance_cnt,
        }
        print(
            f"[{store_name}] ({args.scope}) 獨立商品={len(offers)}, 有貨={in_stock_cnt}, "
            f"有貨減價={sale_in_stock}, 臨期/清貨={clearance_cnt}"
        )

    # Re-assign global _idx cleanly
    for idx, o in enumerate(all_offers):
        o["_idx"] = idx

    today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    history_days = update_price_history(all_offers, today_str)

    clusters = match_products(all_offers)
    entries, matched_count = build_catalog_entries(clusters)

    cat_counts = Counter()
    clearance_in_stock_cnt = 0
    for e in entries:
        for c in e["cats"]:
            cat_counts[c] += 1
        if any(o["clr"] and o["st"] for o in e["offers"]):
            clearance_in_stock_cnt += 1

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    payload = {
        "meta": {
            "scope": args.scope,
            "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "history_days": history_days,
            "total_entries": len(entries),
            "total_offers": len(all_offers),
            "matched_groups": matched_count,
            "clearance_in_stock": clearance_in_stock_cnt,
            "cat_counts": dict(cat_counts),
            "stores": store_stats,
        },
        "items": entries,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    size_mb = os.path.getsize(OUT_PATH) / (1024 * 1024)
    print(f"\n成功輸出 {OUT_PATH} ({size_mb:.2f} MB)")
    print(f"總計條目: {len(entries)} | 總報價數: {len(all_offers)} | 跨店成功配對組數: {matched_count}")

    # Print 20 sample matched groups for verification
    matched_samples = [e for e in entries if e["matched"]]
    # Mix multi-store (3-4 stores) and 2-store samples
    three_plus = [e for e in matched_samples if len(e["offers"]) >= 3][:10]
    two_store = [e for e in matched_samples if len(e["offers"]) == 2][:10]
    print("\n--- 跨店配對抽樣檢查 (3-4 間店) ---")
    for e in three_plus:
        offers_str = " | ".join(f"{o['s']}: £{o['p']} ({'有貨' if o['st'] else '缺貨'}) [{o['n'][:32]}]" for o in e["offers"])
        print(f"  * {e['name']} ({e['size']}) -> {offers_str}")
    print("\n--- 跨店配對抽樣檢查 (2 間店) ---")
    for e in two_store:
        offers_str = " | ".join(f"{o['s']}: £{o['p']} ({'有貨' if o['st'] else '缺貨'}) [{o['n'][:32]}]" for o in e["offers"])
        print(f"  * {e['name']} ({e['size']}) -> {offers_str}")


if __name__ == "__main__":
    main()
