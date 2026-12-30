#!/usr/bin/env python3
"""
Winglet Global & Chinese 103-Airline Registry, Upstream FG Mapper & Official Logo Packager
==========================================================================================
Unifies:
  1. 103 mainstream Chinese & international commercial airlines across 6 global regions
  2. Automatic mapping of all 257 upstream `FlightGear fgdata/AI/Aircraft/<Type>/Textures/*`
     artist-painted livery folders to canonical IATA / ICAO airline entries
  3. High-craft dual-format official airline logo packaging into `assets/logos/`:
       - `assets/logos/icons/<IATA>.png` (or `.svg`): crisp square tail/brand emblem for the
         Left Sidebar Airline Switcher & Fleet Chips
       - `assets/logos/wordmarks/<IATA>.<ext>`: curated full vector brand wordmark from
         `flight-log-generator/public/airline-logos/library` for the Inspector Header
"""

import os
import json
import shutil
import subprocess
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECTS_DIR = os.path.dirname(ROOT_DIR)
ICON_OUT_DIR = os.path.join(ROOT_DIR, "assets", "logos", "icons")
WORDMARK_OUT_DIR = os.path.join(ROOT_DIR, "assets", "logos", "wordmarks")

WINGLET_IOS_LOGOS = os.environ.get(
    "WINGLET_IOS_LOGOS",
    os.path.join(PROJECTS_DIR, "Winglet", "Winglet", "Assets.xcassets", "AirlineLogos"),
)
FLG_PUBLIC_DIR = os.environ.get(
    "FLG_PUBLIC_DIR",
    os.path.join(PROJECTS_DIR, "flight-log-generator", "public"),
)
FLG_LIBRARY_DIR = os.path.join(FLG_PUBLIC_DIR, "airline-logos", "library")
RAW_LOGO_CACHE = "/tmp/winglet_open_logos"

os.makedirs(ICON_OUT_DIR, exist_ok=True)
os.makedirs(WORDMARK_OUT_DIR, exist_ok=True)
os.makedirs(RAW_LOGO_CACHE, exist_ok=True)

# ---------------------------------------------------------------------------
# 103 Global & Chinese Airlines
# Fields:
#   iata, icao, nameZh, nameEn, region, alliance, hub, primary, secondary,
#   tailFill (None = white tail, else RGB tuple),
#   tailEmblemTint (None = keep official icon RGB, else (R,G,B) tint over icon alpha!),
#   wingletFill (None = white winglet, else RGB tuple for vertical winglets/sharklets),
#   titleZh, titleZhRgb, titleEn, titleEnRgb, regPrefix, extraFleet (models to ensure
#   via white-model UV composition when upstream artist PNG doesn't cover 2025-2026 fleet)
# ---------------------------------------------------------------------------
AIRLINES = [
    # ==================== 中国大陆 (16 家) ====================
    {
        "iata": "CA", "icao": "CCA", "nameZh": "中国国际航空", "nameEn": "Air China",
        "region": "中国大陆", "alliance": "Star Alliance", "hub": "PEK / PKX / CTU",
        "primary": "#C4161C", "secondary": "#164488",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (22, 68, 136),
        "titleZh": "中國國際航空公司", "titleZhRgb": (24, 30, 38),
        "titleEn": "AIR CHINA", "titleEnRgb": (22, 62, 132), "regPrefix": "B-",
        "extraFleet": ["B748", "A359", "B789", "C919"], "flagship": "B744",
        "note": "中国唯一载旗航空公司，同时运营 B747-8I / B747-400 双层客机、B777-300ER、A350-900 与延程型 C919。"
    },
    {
        "iata": "MU", "icao": "CES", "nameZh": "中国东方航空", "nameEn": "China Eastern",
        "region": "中国大陆", "alliance": "SkyTeam", "hub": "PVG / SHA / PKX",
        "primary": "#143273", "secondary": "#C61A2A",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (198, 26, 42),
        "titleZh": "中國東方航空", "titleZhRgb": (198, 26, 42),
        "titleEn": "CHINA EASTERN", "titleEnRgb": (20, 50, 115), "regPrefix": "B-",
        "extraFleet": ["C919", "B77W", "A359", "B789", "A321"], "flagship": "C919",
        "note": "全球首家 C919 商业运营航司，洲际主力 B777-300ER、A350-900 与 B787-9 身披现代纯白红蓝凌燕涂装。"
    },
    {
        "iata": "CZ", "icao": "CSN", "nameZh": "中国南方航空", "nameEn": "China Southern",
        "region": "中国大陆", "alliance": "Independent", "hub": "CAN / PKX / SZX",
        "primary": "#1268B3", "secondary": "#D81E28",
        "tailFill": (16, 86, 158), "tailEmblemTint": "kapok", "wingletFill": (18, 104, 179),
        "titleZh": "中国南方航空", "titleZhRgb": (16, 86, 158),
        "titleEn": "CHINA SOUTHERN", "titleEnRgb": (16, 86, 158), "regPrefix": "B-",
        "extraFleet": ["C919", "A321"], "flagship": "A359",
        "note": "天蓝流线腰带配深蓝底朱红木棉花垂尾，机队覆盖 A350、B77W、B789、C919 及经典 A380。"
    },
    {
        "iata": "HU", "icao": "CHH", "nameZh": "海南航空", "nameEn": "Hainan Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "HAK / PEK / CKG",
        "primary": "#C8161E", "secondary": "#E2AF42",
        "tailFill": (196, 22, 30), "tailEmblemTint": (246, 204, 96), "wingletFill": (196, 22, 30),
        "titleZh": "海南航空", "titleZhRgb": (190, 22, 30),
        "titleEn": "HAINAN AIRLINES", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["B789", "A333", "A332", "A320", "B738"], "flagship": "B789",
        "note": "东方大鹏金翅鸟与流金祥云红尾翼，主力远程机队由 B787-9 / B787-8 与 A330 宽体家族构成。"
    },
    {
        "iata": "ZH", "icao": "CSZ", "nameZh": "深圳航空", "nameEn": "Shenzhen Airlines",
        "region": "中国大陆", "alliance": "Star Alliance", "hub": "SZX / CAN",
        "primary": "#CE1620", "secondary": "#D8A438",
        "tailFill": (204, 22, 32), "tailEmblemTint": (255, 255, 255), "wingletFill": (204, 22, 32),
        "titleZh": "深圳航空", "titleZhRgb": (196, 20, 30),
        "titleEn": "SHENZHEN AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["A333", "A321", "A320", "B738"], "flagship": "A333",
        "note": "星空联盟成员，民族红垂尾配纯白展翅「民族之鹏」航徽，主力运营 A330、A321neo、A320 与 B737-800。"
    },
    {
        "iata": "MF", "icao": "CXA", "nameZh": "厦门航空", "nameEn": "XiamenAir",
        "region": "中国大陆", "alliance": "SkyTeam", "hub": "XMN / FOC / HGH",
        "primary": "#005BAC", "secondary": "#38A1DB",
        "tailFill": (0, 91, 172), "tailEmblemTint": (255, 255, 255), "wingletFill": (0, 91, 172),
        "titleZh": "厦门航空", "titleZhRgb": (0, 86, 166),
        "titleEn": "XIAMENAIR", "titleEnRgb": (0, 86, 166), "regPrefix": "B-",
        "extraFleet": ["B789", "B788", "A321", "B738"], "flagship": "B789",
        "note": "天合联盟成员，鹭岛深蓝垂尾配纯白高飞白鹭航徽，运营 B787-9/8、B737-800 与新一代 A321neo 机队。"
    },
    {
        "iata": "3U", "icao": "CSC", "nameZh": "四川航空", "nameEn": "Sichuan Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "CTU / TFU / CKG",
        "primary": "#C81E24", "secondary": "#E2AE40",
        "tailFill": (192, 26, 34), "tailEmblemTint": (248, 208, 102), "wingletFill": (192, 26, 34),
        "titleZh": "四川航空", "titleZhRgb": (192, 26, 34),
        "titleEn": "SICHUAN AIRLINES", "titleEnRgb": (192, 26, 34), "regPrefix": "B-",
        "extraFleet": ["A359", "A333", "A332", "A321", "A320", "A319"], "flagship": "A359",
        "note": "全空客机队航司，红底金环海燕垂尾与高原旗舰 A319、洲际 A350「熊猫之路」宽体机队享誉全球。"
    },
    {
        "iata": "SC", "icao": "CDG", "nameZh": "山东航空", "nameEn": "Shandong Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "TNA / TAO / XMN",
        "primary": "#0D3B82", "secondary": "#E09A2B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (13, 59, 130),
        "titleZh": "山东航空", "titleZhRgb": (13, 59, 130),
        "titleEn": "SHANDONG AIRLINES", "titleEnRgb": (13, 59, 130), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "齐鲁蓝三「S」燕翼垂尾涂装，全波音 B737 系列主力干线机队。"
    },
    {
        "iata": "FM", "icao": "CSH", "nameZh": "上海航空", "nameEn": "Shanghai Airlines",
        "region": "中国大陆", "alliance": "SkyTeam", "hub": "SHA / PVG",
        "primary": "#C81624", "secondary": "#1A3B7A",
        "tailFill": (200, 22, 36), "tailEmblemTint": "csh_white", "wingletFill": (200, 22, 36),
        "titleZh": "上海航空", "titleZhRgb": (200, 22, 36),
        "titleEn": "SHANGHAI AIRLINES", "titleEnRgb": (26, 59, 122), "regPrefix": "B-",
        "extraFleet": ["B789", "A333", "B738"], "flagship": "B789",
        "note": "东航旗下全服务子公司，运营 B787-9 Dreamliner 洲际旗舰与 B737-800 干线机队。"
    },
    {
        "iata": "HO", "icao": "DKH", "nameZh": "吉祥航空", "nameEn": "Juneyao Air",
        "region": "中国大陆", "alliance": "Star Connecting", "hub": "PVG / SHA / NKG",
        "primary": "#8C192B", "secondary": "#D8AA5E",
        "tailFill": (140, 25, 43), "tailEmblemTint": (244, 208, 138), "wingletFill": (140, 25, 43),
        "titleZh": "吉祥航空", "titleZhRgb": (140, 25, 43),
        "titleEn": "JUNEYAO AIR", "titleEnRgb": (140, 25, 43), "regPrefix": "B-",
        "extraFleet": ["B789", "A321", "A320"], "flagship": "B789",
        "note": "星空联盟优连伙伴，暗酒红与香槟金吉祥凤凰垂尾，B787-9「梦旅生花」国风彩绘广受赞誉。"
    },
    {
        "iata": "9C", "icao": "CQH", "nameZh": "春秋航空", "nameEn": "Spring Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "SHA / PVG / SJW",
        "primary": "#008A4B", "secondary": "#5BB85D",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 138, 75),
        "titleZh": "春秋航空", "titleZhRgb": (0, 138, 75),
        "titleEn": "SPRING AIRLINES", "titleEnRgb": (0, 138, 75), "regPrefix": "B-",
        "extraFleet": ["A321", "A320"], "flagship": "A320",
        "note": "中国规模最大的民营低成本航司，翠绿 3S 螺旋尾翼，统一运营空客 A320 / A321neo 系列机队。"
    },
    {
        "iata": "G5", "icao": "HXA", "nameZh": "华夏航空", "nameEn": "China Express",
        "region": "中国大陆", "alliance": "Independent", "hub": "CKG / KWE / TSN",
        "primary": "#164A96", "secondary": "#D8242A",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (22, 74, 150),
        "titleZh": "华夏航空", "titleZhRgb": (22, 74, 150),
        "titleEn": "CHINA EXPRESS", "titleEnRgb": (22, 74, 150), "regPrefix": "B-",
        "extraFleet": ["A320"], "flagship": "CRJ9",
        "note": "中国支线航空领军航司，包含开源原厂手绘 CRJ-900 真机涂装与空客 A320 机队。"
    },
    {
        "iata": "GS", "icao": "GCR", "nameZh": "天津航空", "nameEn": "Tianjin Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "TSN / XIY",
        "primary": "#D41A24", "secondary": "#F2B830",
        "tailFill": (204, 24, 34), "tailEmblemTint": (248, 206, 86), "wingletFill": (204, 24, 34),
        "titleZh": "天津航空", "titleZhRgb": (198, 24, 34),
        "titleEn": "TIANJIN AIRLINES", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["A332", "A320", "E190"], "flagship": "A332",
        "note": "运营空客 A330 宽体机、A320 干线与巴航工业 E190 支线混合机队。"
    },
    {
        "iata": "JD", "icao": "CBJ", "nameZh": "首都航空", "nameEn": "Beijing Capital Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "PKX / HAK / HGH",
        "primary": "#C81822", "secondary": "#E4AC3C",
        "tailFill": (196, 22, 32), "tailEmblemTint": (246, 204, 96), "wingletFill": (196, 22, 32),
        "titleZh": "首都航空", "titleZhRgb": (196, 22, 32),
        "titleEn": "CAPITAL AIRLINES", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["A332", "A321", "A320"], "flagship": "A332",
        "note": "全空客机队运营航司，以大兴国际机场为主基地执飞洲际 A330 与国内 A320/A321 航线。"
    },
    {
        "iata": "8L", "icao": "LKE", "nameZh": "祥鹏航空", "nameEn": "Lucky Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "KMG / CTU",
        "primary": "#D81E28", "secondary": "#F0A824",
        "tailFill": (210, 28, 38), "tailEmblemTint": (248, 212, 108), "wingletFill": (210, 28, 38),
        "titleZh": "祥鹏航空", "titleZhRgb": (204, 26, 36),
        "titleEn": "LUCKY AIR", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["A333", "A320", "B738"], "flagship": "A333",
        "note": "云南主基地航司，运营 A330-300、A320 与 B737-800 高原及东南亚航线网络。"
    },
    {
        "iata": "EU", "icao": "UEA", "nameZh": "成都航空", "nameEn": "Chengdu Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "CTU / TFU",
        "primary": "#C81E28", "secondary": "#E2A22E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 30, 40),
        "titleZh": "成都航空", "titleZhRgb": (196, 26, 36),
        "titleEn": "CHENGDU AIRLINES", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["A320", "A319"], "flagship": "A320",
        "note": "太阳神鸟金沙图腾航徽，国产支线客机全球首家运营商及空客 A320 系列干线机队。"
    },
    {
        "iata": "OQ", "icao": "CQN", "nameZh": "重庆航空", "nameEn": "Chongqing Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "CKG",
        "primary": "#0A74C8", "secondary": "#D8222B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (10, 116, 200),
        "titleZh": "重庆航空", "titleZhRgb": (14, 92, 176),
        "titleEn": "CHONGQING AIRLINES", "titleEnRgb": (14, 92, 176), "regPrefix": "B-",
        "extraFleet": ["A321", "A320", "A319"], "flagship": "A321",
        "note": "南航集团旗下重庆主基地航司，红蓝双飞燕「巴山渝水」航徽，全空客 A321neo / A320 / A319 机队。"
    },
    {
        "iata": "GJ", "icao": "CDC", "nameZh": "长龙航空", "nameEn": "Loong Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "HGH / XIY / CTU",
        "primary": "#C41628", "secondary": "#0E7A68",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (196, 22, 40),
        "titleZh": "长龙航空", "titleZhRgb": (196, 22, 40),
        "titleEn": "LOONG AIR", "titleEnRgb": (36, 42, 50), "regPrefix": "B-",
        "extraFleet": ["A321", "A320", "A319"], "flagship": "A320",
        "note": "浙江首家本土主基地客运航司，腾飞中国红神龙航徽，主力运营空客 A320neo 与 A321neo 机队。"
    },
    {
        "iata": "TV", "icao": "TBA", "nameZh": "西藏航空", "nameEn": "Tibet Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "LXA / CTU",
        "primary": "#C81C24", "secondary": "#0D7CC4",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 28, 36),
        "titleZh": "西藏航空", "titleZhRgb": (196, 26, 36),
        "titleEn": "TIBET AIRLINES", "titleEnRgb": (36, 42, 52), "regPrefix": "B-",
        "extraFleet": ["A332", "A320", "A319"], "flagship": "A332",
        "note": "全球首家高高原主基地航司，五彩经幡哈达羽翼垂尾，运营高原定制 A330-200、A319 与 A320 机队。"
    },
    {
        "iata": "KN", "icao": "CUA", "nameZh": "中国联合航空", "nameEn": "China United Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "PKX / WNZ / FUG",
        "primary": "#D41A24", "secondary": "#1A3E82",
        "tailFill": (212, 26, 36), "tailEmblemTint": (255, 255, 255), "wingletFill": (212, 26, 36),
        "titleZh": "中国联合航空", "titleZhRgb": (204, 24, 34),
        "titleEn": "CHINA UNITED", "titleEnRgb": (26, 62, 130), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "东航旗下北京大兴国际机场主力基地航司，全波音 B737-800 机队与城市主题彩绘机群。"
    },
    {
        "iata": "QW", "icao": "QDA", "nameZh": "青岛航空", "nameEn": "Qingdao Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "TAO / CGQ",
        "primary": "#BE182C", "secondary": "#E2A23B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (190, 24, 44),
        "titleZh": "青岛航空", "titleZhRgb": (190, 24, 44),
        "titleEn": "QINGDAO AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["A321", "A320"], "flagship": "A320",
        "note": "青岛胶东主基地航司，绽放耐冬山茶花航徽，统一运营空客 A320neo 与 A321neo 干线机队。"
    },
    {
        "iata": "PN", "icao": "CHB", "nameZh": "西部航空", "nameEn": "West Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "CKG / CGO",
        "primary": "#641F74", "secondary": "#D41E2C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (100, 31, 116),
        "titleZh": "西部航空", "titleZhRgb": (100, 31, 116),
        "titleEn": "WEST AIR", "titleEnRgb": (100, 31, 116), "regPrefix": "B-",
        "extraFleet": ["A321", "A320", "A319"], "flagship": "A320",
        "note": "重庆江北主基地低成本航司，紫红 W 飞翼标志，运营空客 A321 / A320 / A319 全空客机队。"
    },
    {
        "iata": "KY", "icao": "KNA", "nameZh": "昆明航空", "nameEn": "Kunming Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "KMG",
        "primary": "#C41E24", "secondary": "#D89E32",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (196, 30, 36),
        "titleZh": "昆明航空", "titleZhRgb": (196, 30, 36),
        "titleEn": "KUNMING AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "深航旗下云南长水主基地航司，飞燕孔雀祥云航徽，运营波音 B737-800 高原与干线机队。"
    },
    {
        "iata": "NS", "icao": "HBH", "nameZh": "河北航空", "nameEn": "Hebei Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "SJW / PKX",
        "primary": "#0C5AA6", "secondary": "#D82A24",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (12, 90, 166),
        "titleZh": "河北航空", "titleZhRgb": (12, 90, 166),
        "titleEn": "HEBEI AIRLINES", "titleEnRgb": (12, 90, 166), "regPrefix": "B-",
        "extraFleet": ["B738", "E190"], "flagship": "B738",
        "note": "厦航旗下京津冀主力航司，红蓝腾飞冀鹰航徽，运营波音 B737-800 与 E190 机队。"
    },
    {
        "iata": "DZ", "icao": "EPA", "nameZh": "东海航空", "nameEn": "Donghai Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "SZX / NGB",
        "primary": "#0E6EB8", "secondary": "#F5A623",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (14, 110, 184),
        "titleZh": "东海航空", "titleZhRgb": (14, 92, 162),
        "titleEn": "DONGHAI AIRLINES", "titleEnRgb": (14, 92, 162), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "深圳宝安国际机场主基地航司，九彩阳光海鸥羽翼垂尾，统一运营波音 B737-800 机队。"
    },
    {
        "iata": "AQ", "icao": "JYH", "nameZh": "九元航空", "nameEn": "9 Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "CAN / KWE",
        "primary": "#F27D16", "secondary": "#0E86C8",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (242, 125, 22),
        "titleZh": "九元航空", "titleZhRgb": (232, 112, 16),
        "titleEn": "9 AIR", "titleEnRgb": (232, 112, 16), "regPrefix": "B-",
        "extraFleet": ["B739", "B738"], "flagship": "B738",
        "note": "吉祥航空旗下广州白云主基地低成本航司，活力橙九色圆点涂装，运营 B737-800 与 B737 MAX 机队。"
    },
    {
        "iata": "BK", "icao": "OKA", "nameZh": "奥凯航空", "nameEn": "Okay Airways",
        "region": "中国大陆", "alliance": "Independent", "hub": "TSN / CSX",
        "primary": "#EC6C16", "secondary": "#1A3E7A",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (236, 108, 22),
        "titleZh": "奥凯航空", "titleZhRgb": (224, 96, 16),
        "titleEn": "OKAY AIRWAYS", "titleEnRgb": (32, 54, 98), "regPrefix": "B-",
        "extraFleet": ["B739", "B738"], "flagship": "B738",
        "note": "中国首家投入商业飞行的民营航空公司，橙金祥云飞鸟航徽，主力运营 B737-800 与 B737-900ER。"
    },
    {
        "iata": "DR", "icao": "RLH", "nameZh": "瑞丽航空", "nameEn": "Ruili Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "KMG / WUX",
        "primary": "#D41A24", "secondary": "#E2A436",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (212, 26, 36),
        "titleZh": "瑞丽航空", "titleZhRgb": (204, 24, 34),
        "titleEn": "RUILI AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "苏南瑞丽航空双主基地运营，中国红景颇山鹰犀鸟航徽，全波音 B737-800 机队。"
    },
    {
        "iata": "UQ", "icao": "CUH", "nameZh": "乌鲁木齐航空", "nameEn": "Urumqi Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "URC",
        "primary": "#9E1F7A", "secondary": "#F0A818",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (158, 31, 122),
        "titleZh": "乌鲁木齐航空", "titleZhRgb": (146, 28, 112),
        "titleEn": "URUMQI AIR", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "新疆本土主基地航司，丝绸之路艾德莱斯绸三色飞翼航徽，主力运营波音 B737-800 机队。"
    },
    {
        "iata": "FU", "icao": "FZA", "nameZh": "福州航空", "nameEn": "Fuzhou Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "FOC / HRB",
        "primary": "#D41620", "secondary": "#E2A83C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (212, 22, 32),
        "titleZh": "福州航空", "titleZhRgb": (204, 20, 30),
        "titleEn": "FUZHOU AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "福州长乐主基地航司，海上丝路中国红「福」字龙纹印章航徽，全波音 B737-800 机队。"
    },
    {
        "iata": "GX", "icao": "CBG", "nameZh": "北部湾航空", "nameEn": "GX Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "NNG",
        "primary": "#C81A26", "secondary": "#0E6EB8",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 26, 38),
        "titleZh": "北部湾航空", "titleZhRgb": (196, 24, 36),
        "titleEn": "GX AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["A320", "E190"], "flagship": "A320",
        "note": "广西本土主基地面向东盟门户航司，运营空客 A320 与巴航工业 E190 双机型机队。"
    },
    {
        "iata": "GT", "icao": "CGH", "nameZh": "桂林航空", "nameEn": "Guilin Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "KWL",
        "primary": "#D82820", "secondary": "#1A8C78",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (216, 40, 32),
        "titleZh": "桂林航空", "titleZhRgb": (204, 34, 28),
        "titleEn": "GUILIN AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["A320", "A319"], "flagship": "A320",
        "note": "桂林山水文化旅游主题航司，象鼻山与漓江彩带航徽，全空客 A320 / A319 机队。"
    },
    {
        "iata": "Y8", "icao": "YZR", "nameZh": "金鹏航空", "nameEn": "Suparna Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "PVG / SZX",
        "primary": "#D41A22", "secondary": "#E2A434",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (212, 26, 34),
        "titleZh": "金鹏航空", "titleZhRgb": (204, 24, 32),
        "titleEn": "SUPARNA AIRLINES", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["B789", "B744", "B738"], "flagship": "B789",
        "note": "上海浦东与深圳双基地运营，赤红鎏金金翅羽翼航徽，运营 B787-9、B737-800 及 B747 机队。"
    },
    {
        "iata": "A6", "icao": "OTC", "nameZh": "湖南航空", "nameEn": "Air Travel",
        "region": "中国大陆", "alliance": "Independent", "hub": "CSX / KMG",
        "primary": "#C81628", "secondary": "#6E7680",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 22, 40),
        "titleZh": "湖南航空", "titleZhRgb": (196, 22, 38),
        "titleEn": "AIR TRAVEL", "titleEnRgb": (42, 46, 54), "regPrefix": "B-",
        "extraFleet": ["A320", "A319"], "flagship": "A320",
        "note": "湖南首家本土主基地航司（原红土航空），红灰鸿雁展翅航徽，统一运营空客 A320 / A319 机队。"
    },
    {
        "iata": "RY", "icao": "CJX", "nameZh": "江西航空", "nameEn": "Jiangxi Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "KHN",
        "primary": "#0F4C9C", "secondary": "#3892D6",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (15, 76, 156),
        "titleZh": "江西航空", "titleZhRgb": (15, 76, 156),
        "titleEn": "JIANGXI AIR", "titleEnRgb": (15, 76, 156), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "厦航旗下南昌昌北主基地航司，景德镇青花瓷白鹤圆环航徽，运营波音 B737-800 干线机队。"
    },
    {
        "iata": "GY", "icao": "CGZ", "nameZh": "多彩贵州航空", "nameEn": "Colorful Guizhou Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "KWE",
        "primary": "#0E74B8", "secondary": "#E24628",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (14, 116, 184),
        "titleZh": "多彩贵州航空", "titleZhRgb": (18, 72, 136),
        "titleEn": "COLORFUL GUIZHOU", "titleEnRgb": (18, 72, 136), "regPrefix": "B-",
        "extraFleet": ["A320", "E190"], "flagship": "A320",
        "note": "贵州本土干支结合主基地航司，多彩山水飘带航徽，运营空客 A320neo 与巴航工业 E190 机队。"
    },
    {
        "iata": "CD", "icao": "CCD", "nameZh": "大连航空", "nameEn": "Dalian Airlines",
        "region": "中国大陆", "alliance": "Independent", "hub": "DLC",
        "primary": "#C4161C", "secondary": "#164488",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (22, 68, 136),
        "titleZh": "大连航空", "titleZhRgb": (196, 22, 28),
        "titleEn": "DALIAN AIRLINES", "titleEnRgb": (22, 62, 132), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "国航旗下东北重要基地航司，传承国航红凤凰垂尾并镌刻大连航空专属书法字标，全波音 B737-800 机队。"
    },
    {
        "iata": "CN", "icao": "GDC", "nameZh": "大新华航空", "nameEn": "Grand China Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "HAK / PEK",
        "primary": "#C8161E", "secondary": "#E2AF42",
        "tailFill": (196, 22, 30), "tailEmblemTint": (246, 204, 96), "wingletFill": (196, 22, 30),
        "titleZh": "大新华航空", "titleZhRgb": (190, 22, 30),
        "titleEn": "GRAND CHINA AIR", "titleEnRgb": (48, 52, 60), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "海航体系经典干线客运品牌，金鹏祥云中国红垂尾，运营波音 B737-800 机队。"
    },
    {
        "iata": "JR", "icao": "JOY", "nameZh": "幸福航空", "nameEn": "Joy Air",
        "region": "中国大陆", "alliance": "Independent", "hub": "XIY / HRB",
        "primary": "#D89A1E", "secondary": "#144A8C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (216, 154, 30),
        "titleZh": "幸福航空", "titleZhRgb": (20, 74, 140),
        "titleEn": "JOY AIR", "titleEnRgb": (20, 74, 140), "regPrefix": "B-",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "金色盛放莲花航徽，运营波音 B737-800 干线与区域支线网络。"
    },

    # ==================== 港澳台 (12 家) ====================
    {
        "iata": "CX", "icao": "CPA", "nameZh": "国泰航空", "nameEn": "Cathay Pacific",
        "region": "港澳台", "alliance": "oneworld", "hub": "HKG",
        "primary": "#006564", "secondary": "#8EA8A4",
        "tailFill": (0, 96, 95), "tailEmblemTint": "brushwing", "wingletFill": (0, 96, 95),
        "titleZh": None, "titleZhRgb": (0, 96, 95),
        "titleEn": "CATHAY PACIFIC", "titleEnRgb": (0, 96, 95), "regPrefix": "B-L",
        "extraFleet": ["A35K", "A321"], "flagship": "A359",
        "note": "翡翠松绿「翘首振翅」Brushwing 真机涂装，覆盖 A350-900、2048px 精合旗舰 A350-1000、B777-300ER、A330 与 A321neo。"
    },
    {
        "iata": "KA", "icao": "HDA", "nameZh": "港龙航空 (典藏)", "nameEn": "Cathay Dragon",
        "region": "港澳台", "alliance": "oneworld", "hub": "HKG",
        "primary": "#C41624", "secondary": "#8A121C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (196, 22, 36),
        "titleZh": "港龍航空", "titleZhRgb": (196, 22, 36),
        "titleEn": "DRAGONAIR", "titleEnRgb": (196, 22, 36), "regPrefix": "B-H",
        "extraFleet": [], "flagship": "A333",
        "note": "收录开源原厂手绘红龙垂尾经典港龙航空 A330-300、A321 与 A320 真机 UV 典藏涂装。"
    },
    {
        "iata": "HX", "icao": "CRK", "nameZh": "香港航空", "nameEn": "Hong Kong Airlines",
        "region": "港澳台", "alliance": "Independent", "hub": "HKG",
        "primary": "#C81622", "secondary": "#D9A438",
        "tailFill": (196, 22, 34), "tailEmblemTint": (246, 204, 96), "wingletFill": (196, 22, 34),
        "titleZh": "香港航空", "titleZhRgb": (196, 22, 34),
        "titleEn": "HONG KONG AIRLINES", "titleEnRgb": (48, 52, 60), "regPrefix": "B-L",
        "extraFleet": ["A333", "A321", "A320"], "flagship": "A333",
        "note": "紫荆花红金垂尾，运营空客 A330-300 区域宽体与 A320/A321 机队。"
    },
    {
        "iata": "UO", "icao": "HKE", "nameZh": "香港快运航空", "nameEn": "HK Express",
        "region": "港澳台", "alliance": "Independent", "hub": "HKG",
        "primary": "#5F259F", "secondary": "#00A3E0",
        "tailFill": (95, 37, 159), "tailEmblemTint": (255, 255, 255), "wingletFill": (95, 37, 159),
        "titleZh": None, "titleZhRgb": (95, 37, 159),
        "titleEn": "hkexpress", "titleEnRgb": (95, 37, 159), "regPrefix": "B-U",
        "extraFleet": ["A321", "A320"], "flagship": "A321",
        "note": "国泰集团旗下精品低成本航司，活力紫蓝「e」字垂尾，运营 A321neo 与 A320neo 机队。"
    },
    {
        "iata": "CI", "icao": "CAL", "nameZh": "中华航空", "nameEn": "China Airlines",
        "region": "港澳台", "alliance": "SkyTeam", "hub": "TPE / KHH",
        "primary": "#1D3B8B", "secondary": "#E26286",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (29, 59, 139),
        "titleZh": None, "titleZhRgb": (29, 59, 139),
        "titleEn": "CHINA AIRLINES", "titleEnRgb": (29, 59, 139), "regPrefix": "B-18",
        "extraFleet": ["A321"], "flagship": "A359",
        "note": "水墨粉红梅花「红梅扬姿」原厂手绘真机涂装，覆盖 A350-900、B777-300ER、A330、B747 与 B738。"
    },
    {
        "iata": "BR", "icao": "EVA", "nameZh": "长荣航空", "nameEn": "EVA Air",
        "region": "港澳台", "alliance": "Star Alliance", "hub": "TPE",
        "primary": "#0A6847", "secondary": "#E36F1E",
        "tailFill": (10, 96, 65), "tailEmblemTint": "eva_compass", "wingletFill": (10, 96, 65),
        "titleZh": None, "titleZhRgb": (10, 96, 65),
        "titleEn": "EVA AIR", "titleEnRgb": (10, 96, 65), "regPrefix": "B-16",
        "extraFleet": ["B789", "B78X"], "flagship": "B77W",
        "note": "深翡翠绿与橘金罗盘流线涂装，主力远程机队由 B777-300ER 与 B787-9 / B787-10 构成。"
    },
    {
        "iata": "JX", "icao": "SJX", "nameZh": "星宇航空", "nameEn": "STARLUX Airlines",
        "region": "港澳台", "alliance": "Independent", "hub": "TPE",
        "primary": "#262523", "secondary": "#B99768",
        "tailFill": (34, 33, 31), "tailEmblemTint": "jx_star", "wingletFill": (34, 33, 31),
        "titleZh": None, "titleZhRgb": (34, 33, 31),
        "titleEn": "STARLUX", "titleEnRgb": (96, 78, 52), "regPrefix": "B-58",
        "extraFleet": ["A359", "A35K", "A339", "A321"], "flagship": "A359",
        "note": "曜石黑灰垂尾配北极星与香槟金弧线，全系新一代 A350-900/1000、A330-900neo 与 A321neo。"
    },
    {
        "iata": "B7", "icao": "UIA", "nameZh": "立荣航空", "nameEn": "UNI Air",
        "region": "港澳台", "alliance": "Independent", "hub": "TSA / KHH",
        "primary": "#0B7A4B", "secondary": "#EC6C1F",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (236, 108, 31),
        "titleZh": None, "titleZhRgb": (11, 122, 75),
        "titleEn": "UNI AIR", "titleEnRgb": (11, 122, 75), "regPrefix": "B-17",
        "extraFleet": [], "flagship": "AT72",
        "note": "长荣集团旗下区域航司，收录原厂手绘 A321 与 ATR 72-600 螺旋桨支线真机涂装。"
    },
    {
        "iata": "NX", "icao": "AMU", "nameZh": "澳门航空", "nameEn": "Air Macau",
        "region": "港澳台", "alliance": "Independent", "hub": "MFM",
        "primary": "#183878", "secondary": "#D41A2A",
        "tailFill": (204, 24, 40), "tailEmblemTint": (255, 255, 255), "wingletFill": (24, 56, 120),
        "titleZh": "澳門航空", "titleZhRgb": (24, 56, 120),
        "titleEn": "AIR MACAU", "titleEnRgb": (204, 24, 40), "regPrefix": "B-M",
        "extraFleet": ["A333", "A321", "A320"], "flagship": "A321",
        "note": "澳门特别行政区基地载旗航司，红底白莲花和平鸽展翅垂尾，运营空客 A321neo、A320 与 A330 机队。"
    },
    {
        "iata": "HB", "icao": "HGB", "nameZh": "大湾区航空", "nameEn": "Greater Bay Airlines",
        "region": "港澳台", "alliance": "Independent", "hub": "HKG",
        "primary": "#0C3C78", "secondary": "#16B5B0",
        "tailFill": (12, 60, 120), "tailEmblemTint": (255, 255, 255), "wingletFill": (22, 181, 176),
        "titleZh": "大灣區航空", "titleZhRgb": (12, 60, 120),
        "titleEn": "GREATER BAY", "titleEnRgb": (12, 60, 120), "regPrefix": "B-K",
        "extraFleet": ["B739", "B738"], "flagship": "B738",
        "note": "香港新兴国际客运航司，深海蓝与翠青流线连环标志，运营波音 B737-800 与 B737-9 机队。"
    },
    {
        "iata": "AE", "icao": "MDA", "nameZh": "华信航空", "nameEn": "Mandarin Airlines",
        "region": "港澳台", "alliance": "Independent", "hub": "TSA / RMQ / KHH",
        "primary": "#0F468C", "secondary": "#E5A428",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (15, 70, 140),
        "titleZh": "華信航空", "titleZhRgb": (15, 70, 140),
        "titleEn": "MANDARIN AIRLINES", "titleEnRgb": (15, 70, 140), "regPrefix": "B-16",
        "extraFleet": ["B738", "E190", "AT72"], "flagship": "B738",
        "note": "中华航空旗下区域与海岛干支线航司，「金色昂扬」飞鸟航徽，覆盖 B737-800、E190 与 ATR 72-600。"
    },
    {
        "iata": "IT", "icao": "TTW", "nameZh": "台湾虎航", "nameEn": "Tigerair Taiwan",
        "region": "港澳台", "alliance": "Independent", "hub": "TPE / KHH",
        "primary": "#F5A000", "secondary": "#1E2024",
        "tailFill": (245, 160, 0), "tailEmblemTint": None, "wingletFill": (30, 32, 36),
        "titleZh": None, "titleZhRgb": (30, 32, 36),
        "titleEn": "tigerair", "titleEnRgb": (30, 32, 36), "regPrefix": "B-50",
        "extraFleet": ["A320"], "flagship": "A320",
        "note": "华航集团旗下低成本航司，琥珀金黑虎斑条纹垂尾，统一运营空客 A320 / A320neo 机队。"
    },

    # ==================== 亚太 (24 家) ====================
    {
        "iata": "NH", "icao": "ANA", "nameZh": "全日空", "nameEn": "All Nippon Airways",
        "region": "亚太", "alliance": "Star Alliance", "hub": "HND / NRT",
        "primary": "#0B318F", "secondary": "#00A0E9",
        "tailFill": (11, 49, 143), "tailEmblemTint": "nh_ana", "wingletFill": (11, 49, 143),
        "titleZh": None, "titleZhRgb": (11, 49, 143),
        "titleEn": "ANA   Inspiration of JAPAN", "titleEnRgb": (11, 49, 143), "regPrefix": "JA",
        "extraFleet": ["A388"], "flagship": "B789",
        "note": "全球最大 B787 运营商，涵盖 B788/789/78X、B77W、B763、A321/320 原厂真机 UV 与 FLYING HONU 海龟 A380。"
    },
    {
        "iata": "JL", "icao": "JAL", "nameZh": "日本航空", "nameEn": "Japan Airlines",
        "region": "亚太", "alliance": "oneworld", "hub": "HND / NRT",
        "primary": "#C8102E", "secondary": "#1E2226",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 16, 46),
        "titleZh": None, "titleZhRgb": (30, 34, 38),
        "titleEn": "JAPAN AIRLINES", "titleEnRgb": (30, 34, 38), "regPrefix": "JA",
        "extraFleet": ["A35K", "A359"], "flagship": "A35K",
        "note": "极简白机身与赤红「鹤丸 Tsurumaru」尾翼，2024–2026 以 A350-1000 与 A350-900 构成旗舰双核。"
    },
    {
        "iata": "MM", "icao": "APJ", "nameZh": "乐桃航空", "nameEn": "Peach Aviation",
        "region": "亚太", "alliance": "Independent", "hub": "KIX / NRT",
        "primary": "#B61F84", "secondary": "#F266A7",
        "tailFill": (182, 31, 132), "tailEmblemTint": (255, 255, 255), "wingletFill": (182, 31, 132),
        "titleZh": None, "titleZhRgb": (182, 31, 132),
        "titleEn": "peach", "titleEnRgb": (182, 31, 132), "regPrefix": "JA",
        "extraFleet": [], "flagship": "A320",
        "note": "日本代表性精品低成本航司，收录开源原厂紫粉渐变 A320 真机 UV 涂装。"
    },
    {
        "iata": "KE", "icao": "KAL", "nameZh": "大韩航空", "nameEn": "Korean Air",
        "region": "亚太", "alliance": "SkyTeam", "hub": "ICN",
        "primary": "#14477E", "secondary": "#48A9D8",
        "tailFill": (58, 138, 204), "tailEmblemTint": None, "wingletFill": (58, 138, 204),
        "titleZh": None, "titleZhRgb": (20, 71, 126),
        "titleEn": "KOREAN", "titleEnRgb": (20, 71, 126), "regPrefix": "HL",
        "extraFleet": ["B78X"], "flagship": "B77W",
        "note": "同时收录经典天蓝太极原厂真机 UV（A380/748/744/77W/333/223/738）与 2025 全新金属钴蓝 KOREAN 787-10。"
    },
    {
        "iata": "OZ", "icao": "AAR", "nameZh": "韩亚航空", "nameEn": "Asiana Airlines",
        "region": "亚太", "alliance": "Star Alliance", "hub": "ICN",
        "primary": "#7A6A5E", "secondary": "#C8102E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 16, 46),
        "titleZh": None, "titleZhRgb": (86, 76, 68),
        "titleEn": "ASIANA AIRLINES", "titleEnRgb": (86, 76, 68), "regPrefix": "HL",
        "extraFleet": [], "flagship": "A359",
        "note": "收录暖灰机身与韩国传统五方色几何垂尾全系原厂真机 UV（A350、A380、B77W、B744、A333、A321/320）。"
    },
    {
        "iata": "7C", "icao": "JJA", "nameZh": "济州航空", "nameEn": "Jeju Air",
        "region": "亚太", "alliance": "Value Alliance", "hub": "ICN / CJU",
        "primary": "#FF5000", "secondary": "#2E3338",
        "tailFill": (255, 80, 0), "tailEmblemTint": (255, 255, 255), "wingletFill": (255, 80, 0),
        "titleZh": None, "titleZhRgb": (255, 80, 0),
        "titleEn": "JEJU air", "titleEnRgb": (255, 80, 0), "regPrefix": "HL",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "韩国最大低成本航司，鲜亮柑橘橙垂尾，主力运营波音 B737-800 机队。"
    },
    {
        "iata": "SQ", "icao": "SIA", "nameZh": "新加坡航空", "nameEn": "Singapore Airlines",
        "region": "亚太", "alliance": "Star Alliance", "hub": "SIN",
        "primary": "#102857", "secondary": "#E2A42B",
        "tailFill": (14, 34, 76), "tailEmblemTint": None, "wingletFill": (14, 34, 76),
        "titleZh": None, "titleZhRgb": (16, 40, 87),
        "titleEn": "SINGAPORE AIRLINES", "titleEnRgb": (16, 40, 87), "regPrefix": "9V-S",
        "extraFleet": ["B78X"], "flagship": "A359",
        "note": "深海蓝金双腰线与金色 Kris 神鸟垂尾，涵盖 A380、A350、B77W、A333 原厂真机 UV 及 B787-10。"
    },
    {
        "iata": "TR", "icao": "TGW", "nameZh": "酷航", "nameEn": "Scoot",
        "region": "亚太", "alliance": "Value Alliance", "hub": "SIN",
        "primary": "#F7D117", "secondary": "#1D1E20",
        "tailFill": (247, 209, 23), "tailEmblemTint": None, "wingletFill": (247, 209, 23),
        "titleZh": None, "titleZhRgb": (29, 30, 32),
        "titleEn": "scoot", "titleEnRgb": (29, 30, 32), "regPrefix": "9V-O",
        "extraFleet": ["A320"], "flagship": "B788",
        "note": "新航集团旗下远程低成本航司，明黄活力垂尾，收录原厂手绘 B787 Dreamliner 真机涂装。"
    },
    {
        "iata": "MH", "icao": "MAS", "nameZh": "马来西亚航空", "nameEn": "Malaysia Airlines",
        "region": "亚太", "alliance": "oneworld", "hub": "KUL",
        "primary": "#002E6D", "secondary": "#C8102E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 46, 109),
        "titleZh": None, "titleZhRgb": (0, 46, 109),
        "titleEn": "malaysia", "titleEnRgb": (0, 46, 109), "regPrefix": "9M-M",
        "extraFleet": [], "flagship": "A359",
        "note": "马来传统月亮风筝 Wau 航徽，全量收录 A350、A380、A333、A332、B744 与 B738 原厂真机 UV。"
    },
    {
        "iata": "AK", "icao": "AXM", "nameZh": "亚洲航空", "nameEn": "AirAsia",
        "region": "亚太", "alliance": "Independent", "hub": "KUL / DMK",
        "primary": "#E11B22", "secondary": "#FFFFFF",
        "tailFill": (225, 27, 34), "tailEmblemTint": (255, 255, 255), "wingletFill": (225, 27, 34),
        "titleZh": None, "titleZhRgb": (225, 27, 34),
        "titleEn": "AirAsia", "titleEnRgb": (225, 27, 34), "regPrefix": "9M-A",
        "extraFleet": [], "flagship": "A320",
        "note": "东南亚最大低成本航空集团，收录原厂手绘 AirAsia A320、A321 与 AirAsia X A330-300 真机 UV。"
    },
    {
        "iata": "TG", "icao": "THA", "nameZh": "泰国国际航空", "nameEn": "Thai Airways",
        "region": "亚太", "alliance": "Star Alliance", "hub": "BKK",
        "primary": "#511B73", "secondary": "#E5A124",
        "tailFill": (81, 27, 115), "tailEmblemTint": None, "wingletFill": (81, 27, 115),
        "titleZh": None, "titleZhRgb": (81, 27, 115),
        "titleEn": "THAI", "titleEnRgb": (81, 27, 115), "regPrefix": "HS-T",
        "extraFleet": [], "flagship": "A359",
        "note": "皇家丝绸紫金兰花垂尾，全量收录 A350、A380、B77W、B788、B744、A346 与 A333 原厂手绘真机 UV。"
    },
    {
        "iata": "VN", "icao": "HVN", "nameZh": "越南航空", "nameEn": "Vietnam Airlines",
        "region": "亚太", "alliance": "SkyTeam", "hub": "HAN / SGN",
        "primary": "#005978", "secondary": "#E1A93C",
        "tailFill": (0, 89, 120), "tailEmblemTint": None, "wingletFill": (0, 89, 120),
        "titleZh": None, "titleZhRgb": (225, 169, 60),
        "titleEn": "Vietnam Airlines", "titleEnRgb": (225, 169, 60), "regPrefix": "VN-A",
        "extraFleet": [], "flagship": "A359",
        "note": "孔雀石深青机身配金色莲花垂尾，全系原厂手绘真机 UV（A350、B787、A332、A321、ATR 72）。"
    },
    {
        "iata": "VJ", "icao": "VJC", "nameZh": "越捷航空", "nameEn": "VietJet Air",
        "region": "亚太", "alliance": "Independent", "hub": "SGN / HAN",
        "primary": "#D81E24", "secondary": "#F8D117",
        "tailFill": (216, 30, 36), "tailEmblemTint": (248, 209, 23), "wingletFill": (216, 30, 36),
        "titleZh": None, "titleZhRgb": (216, 30, 36),
        "titleEn": "VietjetAir.com", "titleEnRgb": (216, 30, 36), "regPrefix": "VN-A",
        "extraFleet": ["A333", "A321", "A320"], "flagship": "A321",
        "note": "越南高增长低成本航司，鲜红明黄活力涂装，主力运营 A321neo、A320 与 A330-300。"
    },
    {
        "iata": "GA", "icao": "GIA", "nameZh": "印尼鹰航", "nameEn": "Garuda Indonesia",
        "region": "亚太", "alliance": "SkyTeam", "hub": "CGK / DPS",
        "primary": "#005E7C", "secondary": "#0097A9",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 94, 124),
        "titleZh": None, "titleZhRgb": (0, 94, 124),
        "titleEn": "Garuda Indonesia", "titleEnRgb": (0, 94, 124), "regPrefix": "PK-G",
        "extraFleet": [], "flagship": "A333",
        "note": "收录原厂手绘海洋青碧水波羽翼垂尾 A330-300、A330-200、B747-400 与 B737-800 真机 UV。"
    },
    {
        "iata": "PR", "icao": "PAL", "nameZh": "菲律宾航空", "nameEn": "Philippine Airlines",
        "region": "亚太", "alliance": "Independent", "hub": "MNL",
        "primary": "#0C327A", "secondary": "#CE1126",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (12, 50, 122),
        "titleZh": None, "titleZhRgb": (12, 50, 122),
        "titleEn": "Philippine Airlines", "titleEnRgb": (12, 50, 122), "regPrefix": "RP-C",
        "extraFleet": ["A359"], "flagship": "B77W",
        "note": "亚洲历史最悠久的商业航司，红蓝双帆太阳尾翼，涵盖 B777-300ER、A350、A333 与 A321。"
    },
    {
        "iata": "5J", "icao": "CEB", "nameZh": "宿务太平洋航空", "nameEn": "Cebu Pacific",
        "region": "亚太", "alliance": "Value Alliance", "hub": "MNL / CEB",
        "primary": "#0092D0", "secondary": "#FDB913",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (253, 185, 19),
        "titleZh": None, "titleZhRgb": (0, 146, 208),
        "titleEn": "cebu pacific", "titleEnRgb": (0, 146, 208), "regPrefix": "RP-C",
        "extraFleet": [], "flagship": "A320",
        "note": "收录原厂手绘热带海岛蓝黄涂装 A320 与 ATR 72-600 真机 UV。"
    },
    {
        "iata": "AI", "icao": "AIC", "nameZh": "印度航空", "nameEn": "Air India",
        "region": "亚太", "alliance": "Star Alliance", "hub": "DEL / BOM",
        "primary": "#C41624", "secondary": "#D89E36",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (196, 22, 36),
        "titleZh": None, "titleZhRgb": (196, 22, 36),
        "titleEn": "AIR INDIA", "titleEnRgb": (196, 22, 36), "regPrefix": "VT-A",
        "extraFleet": ["A359"], "flagship": "B788",
        "note": "收录原厂拉贾斯坦宫殿拱窗舷窗彩绘 B787-8、B77W、B744、A332、A321、A320、A319 及 A350。"
    },
    {
        "iata": "6E", "icao": "IGO", "nameZh": "靛蓝航空", "nameEn": "IndiGo",
        "region": "亚太", "alliance": "Independent", "hub": "DEL / BLR / BOM",
        "primary": "#1A328A", "secondary": "#00A1DE",
        "tailFill": (26, 50, 138), "tailEmblemTint": (255, 255, 255), "wingletFill": (26, 50, 138),
        "titleZh": None, "titleZhRgb": (26, 50, 138),
        "titleEn": "IndiGo", "titleEnRgb": (26, 50, 138), "regPrefix": "VT-I",
        "extraFleet": ["A321", "A320"], "flagship": "A321",
        "note": "南亚规模最大的低成本干线航司，主力运营超大规模 A320neo 与 A321neo 机队。"
    },
    {
        "iata": "QF", "icao": "QFA", "nameZh": "澳洲航空", "nameEn": "Qantas",
        "region": "亚太", "alliance": "oneworld", "hub": "SYD / MEL",
        "primary": "#E40000", "secondary": "#32363C",
        "tailFill": (224, 0, 0), "tailEmblemTint": (255, 255, 255), "wingletFill": (224, 0, 0),
        "titleZh": None, "titleZhRgb": (42, 46, 52),
        "titleEn": "QANTAS", "titleEnRgb": (42, 46, 52), "regPrefix": "VH-O",
        "extraFleet": [], "flagship": "A388",
        "note": "经典袋鼠红尾翼「Flying Kangaroo」原厂手绘真机 UV，覆盖 A380、B787-9、B744、A333、A332、B763 与 B738。"
    },
    {
        "iata": "VA", "icao": "VOZ", "nameZh": "维珍澳洲航空", "nameEn": "Virgin Australia",
        "region": "亚太", "alliance": "Independent", "hub": "BNE / SYD / MEL",
        "primary": "#D60B28", "secondary": "#5E2784",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (214, 11, 40),
        "titleZh": None, "titleZhRgb": (214, 11, 40),
        "titleEn": "Virgin australia", "titleEnRgb": (214, 11, 40), "regPrefix": "VH-Y",
        "extraFleet": [], "flagship": "B738",
        "note": "收录原厂手绘 B777-300ER、A330-200、B737-800 与 ATR 72 真机 UV。"
    },
    {
        "iata": "NZ", "icao": "ANZ", "nameZh": "新西兰航空", "nameEn": "Air New Zealand",
        "region": "亚太", "alliance": "Star Alliance", "hub": "AKL",
        "primary": "#111316", "secondary": "#00839B",
        "tailFill": (18, 20, 24), "tailEmblemTint": (255, 255, 255), "wingletFill": (18, 20, 24),
        "titleZh": None, "titleZhRgb": (18, 20, 24),
        "titleEn": "AIR NEW ZEALAND", "titleEnRgb": (18, 20, 24), "regPrefix": "ZK-N",
        "extraFleet": [], "flagship": "B788",
        "note": "毛利银蕨 Koru 黑白涂装原厂真机 UV，覆盖 B777-300ER、B787 Dreamliner、A320 与 ATR 72。"
    },
    {
        "iata": "FJ", "icao": "FJI", "nameZh": "斐济航空", "nameEn": "Fiji Airways",
        "region": "亚太", "alliance": "oneworld", "hub": "NAN",
        "primary": "#382218", "secondary": "#C6934B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (56, 34, 24),
        "titleZh": None, "titleZhRgb": (56, 34, 24),
        "titleEn": "FIJI AIRWAYS", "titleEnRgb": (56, 34, 24), "regPrefix": "DQ-F",
        "extraFleet": ["A359"], "flagship": "A333",
        "note": "南太平洋树皮布艺 Masi 图腾垂尾原厂手绘真机 UV（A333、A332、B738、ATR 72 及 A350）。"
    },
    {
        "iata": "KC", "icao": "KZR", "nameZh": "阿斯塔纳航空", "nameEn": "Air Astana",
        "region": "亚太", "alliance": "Independent", "hub": "ALA / NQZ",
        "primary": "#1A3268", "secondary": "#C8A252",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (26, 50, 104),
        "titleZh": None, "titleZhRgb": (26, 50, 104),
        "titleEn": "air astana", "titleEnRgb": (26, 50, 104), "regPrefix": "P4-K",
        "extraFleet": [], "flagship": "B763",
        "note": "中亚旗舰航司，收录原厂手绘深蓝游牧金鹰垂尾 B767、B757、A321、A320 与 E190 真机 UV。"
    },
    {
        "iata": "UL", "icao": "ALK", "nameZh": "斯里兰卡航空", "nameEn": "SriLankan Airlines",
        "region": "亚太", "alliance": "oneworld", "hub": "CMB",
        "primary": "#006980", "secondary": "#E35225",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (227, 82, 37),
        "titleZh": None, "titleZhRgb": (0, 105, 128),
        "titleEn": "SriLankan Airlines", "titleEnRgb": (0, 105, 128), "regPrefix": "4R-A",
        "extraFleet": [], "flagship": "A333",
        "note": "寰宇一家成员，收录锡兰孔雀三色垂尾 A330-300、A330-200 与 A321 原厂手绘真机 UV。"
    },

    # ==================== 中东与非洲 (14 家) ====================
    {
        "iata": "EK", "icao": "UAE", "nameZh": "阿联酋航空", "nameEn": "Emirates",
        "region": "中东与非洲", "alliance": "Independent", "hub": "DXB",
        "primary": "#D71920", "secondary": "#B99450",
        "tailFill": None, "tailEmblemTint": "uae_flag", "wingletFill": (215, 25, 32),
        "titleZh": None, "titleZhRgb": (184, 145, 70),
        "titleEn": "Emirates", "titleEnRgb": (184, 145, 70), "regPrefix": "A6-E",
        "extraFleet": ["A359"], "flagship": "A388",
        "note": "全球最大 A380 与 B77W 运营商，涵盖原厂真机 UV 及 2025 全新入列 A350-900（A6-EXA）。"
    },
    {
        "iata": "EY", "icao": "ETD", "nameZh": "阿提哈德航空", "nameEn": "Etihad Airways",
        "region": "中东与非洲", "alliance": "Independent", "hub": "AUH",
        "primary": "#BD8B13", "secondary": "#4D2B18",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (145, 104, 38),
        "titleZh": None, "titleZhRgb": (92, 62, 28),
        "titleEn": "ETIHAD", "titleEnRgb": (92, 62, 28), "regPrefix": "A6-A",
        "extraFleet": ["A35K"], "flagship": "A388",
        "note": "阿布扎比沙漠切面「Facets of Abu Dhabi」原厂手绘真机 UV（A380、B787、B77W、A346、A333、A320）。"
    },
    {
        "iata": "QR", "icao": "QTR", "nameZh": "卡塔尔航空", "nameEn": "Qatar Airways",
        "region": "中东与非洲", "alliance": "oneworld", "hub": "DOH",
        "primary": "#5C0632", "secondary": "#8E9399",
        "tailFill": (224, 226, 230), "tailEmblemTint": None, "wingletFill": (92, 6, 50),
        "titleZh": None, "titleZhRgb": (92, 6, 50),
        "titleEn": "QATAR", "titleEnRgb": (92, 6, 50), "regPrefix": "A7-A",
        "extraFleet": [], "flagship": "A359",
        "note": "勃艮第酒红剑羚 Oryx 全系原厂手绘真机 UV（A350-900/1000、A380、B77W、B787、A346、A333、A321/320）。"
    },
    {
        "iata": "SV", "icao": "SVA", "nameZh": "沙特阿拉伯航空", "nameEn": "Saudia",
        "region": "中东与非洲", "alliance": "SkyTeam", "hub": "JED / RUH",
        "primary": "#006847", "secondary": "#C59B27",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 104, 71),
        "titleZh": None, "titleZhRgb": (16, 48, 86),
        "titleEn": "SAUDIA", "titleEnRgb": (16, 48, 86), "regPrefix": "HZ-A",
        "extraFleet": [], "flagship": "B789",
        "note": "沙漠暖金机身配椰枣双剑徽章原厂手绘真机 UV（B77W、B787、B744、A333、A321、A319）。"
    },
    {
        "iata": "FZ", "icao": "FDB", "nameZh": "迪拜航空", "nameEn": "flydubai",
        "region": "中东与非洲", "alliance": "Independent", "hub": "DXB",
        "primary": "#00629B", "secondary": "#F37021",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (243, 112, 33),
        "titleZh": None, "titleZhRgb": (0, 98, 155),
        "titleEn": "flydubai", "titleEnRgb": (0, 98, 155), "regPrefix": "A6-F",
        "extraFleet": [], "flagship": "B738",
        "note": "收录迪拜航空蓝橙流线原厂手绘 B737-800 真机 UV。"
    },
    {
        "iata": "WY", "icao": "OMA", "nameZh": "阿曼航空", "nameEn": "Oman Air",
        "region": "中东与非洲", "alliance": "oneworld", "hub": "MCT",
        "primary": "#005E86", "secondary": "#B9944C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 94, 134),
        "titleZh": None, "titleZhRgb": (0, 94, 134),
        "titleEn": "OMAN AIR", "titleEnRgb": (0, 94, 134), "regPrefix": "A4O-",
        "extraFleet": [], "flagship": "B788",
        "note": "乳香金烟纹与绿松石蓝垂尾原厂手绘真机 UV（B787 Dreamliner、A333、A332、B738）。"
    },
    {
        "iata": "GF", "icao": "GFA", "nameZh": "海湾航空", "nameEn": "Gulf Air",
        "region": "中东与非洲", "alliance": "Independent", "hub": "BAH",
        "primary": "#9D7B36", "secondary": "#1A2B4C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (157, 123, 54),
        "titleZh": None, "titleZhRgb": (26, 43, 76),
        "titleEn": "GULF AIR", "titleEnRgb": (26, 43, 76), "regPrefix": "A9C-",
        "extraFleet": [], "flagship": "B789",
        "note": "巴林皇家金猎鹰垂尾原厂手绘真机 UV（B787、A332、A321、A320）。"
    },
    {
        "iata": "RJ", "icao": "RJA", "nameZh": "皇家约旦航空", "nameEn": "Royal Jordanian",
        "region": "中东与非洲", "alliance": "oneworld", "hub": "AMM",
        "primary": "#26282C", "secondary": "#C81E28",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 30, 40),
        "titleZh": None, "titleZhRgb": (200, 30, 40),
        "titleEn": "ROYAL JORDANIAN", "titleEnRgb": (220, 180, 90), "regPrefix": "JY-B",
        "extraFleet": [], "flagship": "B788",
        "note": "炭黑皇冠金红机身原厂手绘真机 UV（B787-8、A332、A321、A320、A319）。"
    },
    {
        "iata": "LY", "icao": "ELY", "nameZh": "以色列航空", "nameEn": "El Al",
        "region": "中东与非洲", "alliance": "Independent", "hub": "TLV",
        "primary": "#0C3888", "secondary": "#7DA4D8",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (12, 56, 136),
        "titleZh": None, "titleZhRgb": (12, 56, 136),
        "titleEn": "EL AL", "titleEnRgb": (12, 56, 136), "regPrefix": "4X-E",
        "extraFleet": [], "flagship": "B789",
        "note": "全波音机队航司，收录原厂手绘 B787、B77W、B744、B763 与 B739 真机 UV。"
    },
    {
        "iata": "ET", "icao": "ETH", "nameZh": "埃塞俄比亚航空", "nameEn": "Ethiopian Airlines",
        "region": "中东与非洲", "alliance": "Star Alliance", "hub": "ADD",
        "primary": "#0A7A3E", "secondary": "#E01F26",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (224, 31, 38),
        "titleZh": None, "titleZhRgb": (10, 122, 62),
        "titleEn": "Ethiopian", "titleEnRgb": (224, 31, 38), "regPrefix": "ET-A",
        "extraFleet": [], "flagship": "A359",
        "note": "非洲最大航司，绿黄红三色垂尾原厂手绘 A350-900 与 B787 Dreamliner 真机 UV。"
    },
    {
        "iata": "MS", "icao": "MSR", "nameZh": "埃及航空", "nameEn": "EgyptAir",
        "region": "中东与非洲", "alliance": "Star Alliance", "hub": "CAI",
        "primary": "#0D2B6B", "secondary": "#C69C48",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (13, 43, 107),
        "titleZh": None, "titleZhRgb": (13, 43, 107),
        "titleEn": "EGYPTAIR", "titleEnRgb": (13, 43, 107), "regPrefix": "SU-G",
        "extraFleet": [], "flagship": "B77W",
        "note": "古埃及天空之神荷鲁斯 Horus 鹰头垂尾原厂手绘真机 UV（B77W、A333、A332、A321、A320、B738）。"
    },
    {
        "iata": "AT", "icao": "RAM", "nameZh": "摩洛哥皇家航空", "nameEn": "Royal Air Maroc",
        "region": "中东与非洲", "alliance": "oneworld", "hub": "CMN",
        "primary": "#C11F2A", "secondary": "#006847",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (193, 31, 42),
        "titleZh": None, "titleZhRgb": (193, 31, 42),
        "titleEn": "royal air maroc", "titleEnRgb": (193, 31, 42), "regPrefix": "CN-R",
        "extraFleet": [], "flagship": "B788",
        "note": "寰宇一家非洲成员，收录原厂手绘 B787-8、B744、B763、B738、E190 与 ATR 72 真机 UV。"
    },
    {
        "iata": "KQ", "icao": "KQA", "nameZh": "肯尼亚航空", "nameEn": "Kenya Airways",
        "region": "中东与非洲", "alliance": "SkyTeam", "hub": "NBO",
        "primary": "#C8102E", "secondary": "#1A1E24",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 16, 46),
        "titleZh": None, "titleZhRgb": (200, 16, 46),
        "titleEn": "Kenya Airways", "titleEnRgb": (200, 16, 46), "regPrefix": "5Y-K",
        "extraFleet": [], "flagship": "B788",
        "note": "「非洲之傲」红底金矛 K 徽标垂尾原厂手绘 B787-8、B738 与 E190 真机 UV。"
    },
    {
        "iata": "SA", "icao": "SAA", "nameZh": "南非航空", "nameEn": "South African Airways",
        "region": "中东与非洲", "alliance": "Star Alliance", "hub": "JNB",
        "primary": "#003B73", "secondary": "#E03C31",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 59, 115),
        "titleZh": None, "titleZhRgb": (26, 30, 36),
        "titleEn": "SOUTH AFRICAN", "titleEnRgb": (26, 30, 36), "regPrefix": "ZS-S",
        "extraFleet": [], "flagship": "A346",
        "note": "彩虹国旗太阳几何垂尾原厂手绘 A340-600、A333、A332、A319 与 B738 真机 UV。"
    },

    # ==================== 欧洲 (27 家) ====================
    {
        "iata": "LH", "icao": "DLH", "nameZh": "汉莎航空", "nameEn": "Lufthansa",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "FRA / MUC",
        "primary": "#05164D", "secondary": "#FFAD00",
        "tailFill": (5, 22, 77), "tailEmblemTint": (255, 255, 255), "wingletFill": None,
        "titleZh": None, "titleZhRgb": (5, 22, 77),
        "titleEn": "Lufthansa", "titleEnRgb": (5, 22, 77), "regPrefix": "D-A",
        "extraFleet": ["B748", "B789"], "flagship": "A359",
        "note": "仙鹤圆环垂尾全谱系欧洲巨头，同时涵盖 B748/744、A380、A350、A346、A333、A321/320/319、E190 与 CRJ9。"
    },
    {
        "iata": "BA", "icao": "BAW", "nameZh": "英国航空", "nameEn": "British Airways",
        "region": "欧洲", "alliance": "oneworld", "hub": "LHR / LGW",
        "primary": "#072962", "secondary": "#CE1126",
        "tailFill": (7, 41, 98), "tailEmblemTint": None, "wingletFill": (7, 41, 98),
        "titleZh": None, "titleZhRgb": (7, 41, 98),
        "titleEn": "BRITISH AIRWAYS", "titleEnRgb": (7, 41, 98), "regPrefix": "G-X",
        "extraFleet": ["A35K"], "flagship": "A388",
        "note": "查塔姆船厂米字旗飘带垂尾全系原厂真机 UV（A380、B77W、B789/788、B744、B763、A321/320/319、E190 及 A35K）。"
    },
    {
        "iata": "AF", "icao": "AFR", "nameZh": "法国航空", "nameEn": "Air France",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "CDG / ORY",
        "primary": "#051039", "secondary": "#E11927",
        "tailFill": None, "tailEmblemTint": "af_stripes", "wingletFill": (225, 25, 39),
        "titleZh": None, "titleZhRgb": (5, 16, 57),
        "titleEn": "AIR FRANCE", "titleEnRgb": (5, 16, 57), "regPrefix": "F-H",
        "extraFleet": ["A359", "B789", "A223"], "flagship": "B77W",
        "note": "法式三色斜纹垂尾，涵盖 A380、B77W、A332、A321/320/319、E190 原厂真机 UV 及新一代 A350 与 A220。"
    },
    {
        "iata": "KL", "icao": "KLM", "nameZh": "荷兰皇家航空", "nameEn": "KLM Royal Dutch",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "AMS",
        "primary": "#00A1DE", "secondary": "#003168",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 161, 222),
        "titleZh": None, "titleZhRgb": (0, 122, 184),
        "titleEn": "KLM", "titleEnRgb": (0, 122, 184), "regPrefix": "PH-B",
        "extraFleet": [], "flagship": "B77W",
        "note": "阿姆斯特丹天蓝上机身与皇冠尾翼全系原厂真机 UV（B77W、B789/78X、B744、A333、A332、B738、E190）。"
    },
    {
        "iata": "LX", "icao": "SWR", "nameZh": "瑞士国际航空", "nameEn": "SWISS",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "ZRH / GVA",
        "primary": "#D81E05", "secondary": "#FFFFFF",
        "tailFill": (216, 30, 5), "tailEmblemTint": "swiss_cross", "wingletFill": (216, 30, 5),
        "titleZh": None, "titleZhRgb": (40, 44, 48),
        "titleEn": "SWISS", "titleEnRgb": (40, 44, 48), "regPrefix": "HB-J",
        "extraFleet": [], "flagship": "B77W",
        "note": "瑞士十字红尾翼全系原厂手绘真机 UV（B777-300ER、A333、A321、A320、A319 与全球首发 A220-300）。"
    },
    {
        "iata": "OS", "icao": "AUA", "nameZh": "奥地利航空", "nameEn": "Austrian Airlines",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "VIE",
        "primary": "#D81E28", "secondary": "#FFFFFF",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (216, 30, 40),
        "titleZh": None, "titleZhRgb": (216, 30, 40),
        "titleEn": "Austrian", "titleEnRgb": (216, 30, 40), "regPrefix": "OE-L",
        "extraFleet": [], "flagship": "B77W",
        "note": "维也纳红白箭头垂尾原厂手绘真机 UV（B777-300ER、B767-300ER、A321、A320、A319）。"
    },
    {
        "iata": "SN", "icao": "BEL", "nameZh": "布鲁塞尔航空", "nameEn": "Brussels Airlines",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "BRU",
        "primary": "#0C2340", "secondary": "#E4002B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (12, 35, 64),
        "titleZh": None, "titleZhRgb": (12, 35, 64),
        "titleEn": "brussels airlines", "titleEnRgb": (12, 35, 64), "regPrefix": "OO-S",
        "extraFleet": [], "flagship": "A333",
        "note": "比利时载旗航司，红点矩阵「b」字深蓝垂尾原厂手绘 A333、A332、A320 与 A319 真机 UV。"
    },
    {
        "iata": "EW", "icao": "EWG", "nameZh": "欧洲之翼", "nameEn": "Eurowings",
        "region": "欧洲", "alliance": "Independent", "hub": "DUS / CGN / HAM",
        "primary": "#8A1551", "secondary": "#0085AD",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (138, 21, 81),
        "titleZh": None, "titleZhRgb": (138, 21, 81),
        "titleEn": "Eurowings", "titleEnRgb": (138, 21, 81), "regPrefix": "D-AE",
        "extraFleet": [], "flagship": "A333",
        "note": "汉莎集团休闲与干线航司，勃艮第酒红与天蓝飞翼垂尾原厂手绘 A333、A320、A319 真机 UV。"
    },
    {
        "iata": "AY", "icao": "FIN", "nameZh": "芬兰航空", "nameEn": "Finnair",
        "region": "欧洲", "alliance": "oneworld", "hub": "HEL",
        "primary": "#0B1560", "secondary": "#FFFFFF",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (11, 21, 96),
        "titleZh": None, "titleZhRgb": (11, 21, 96),
        "titleEn": "FINNAIR", "titleEnRgb": (11, 21, 96), "regPrefix": "OH-L",
        "extraFleet": [], "flagship": "A359",
        "note": "北欧极简纯白与深海靛蓝「F」尾翼全系原厂手绘真机 UV（A350-900、A333、A321、A320、A319、E190）。"
    },
    {
        "iata": "SK", "icao": "SAS", "nameZh": "北欧航空", "nameEn": "SAS Scandinavian",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "CPH / ARN / OSL",
        "primary": "#000099", "secondary": "#C5B9AC",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 0, 153),
        "titleZh": None, "titleZhRgb": (0, 0, 153),
        "titleEn": "Scandinavian", "titleEnRgb": (0, 0, 153), "regPrefix": "SE-R",
        "extraFleet": [], "flagship": "A359",
        "note": "斯堪的纳维亚三国联合载旗航司，全系原厂真机 UV（A350、A333、A321/320/319、B738、CRJ9、ATR 72）。"
    },
    {
        "iata": "IB", "icao": "IBE", "nameZh": "伊比利亚航空", "nameEn": "Iberia",
        "region": "欧洲", "alliance": "oneworld", "hub": "MAD",
        "primary": "#D7192D", "secondary": "#F2A900",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (215, 25, 45),
        "titleZh": None, "titleZhRgb": (215, 25, 45),
        "titleEn": "IBERIA", "titleEnRgb": (215, 25, 45), "regPrefix": "EC-M",
        "extraFleet": ["A359"], "flagship": "A346",
        "note": "西班牙红黄皇冠飘带垂尾全系原厂手绘真机 UV（A340-600、A333、A332、A321/320/319、CRJ9 及 A350）。"
    },
    {
        "iata": "UX", "icao": "AEA", "nameZh": "欧罗巴航空", "nameEn": "Air Europa",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "MAD",
        "primary": "#0072CE", "secondary": "#1A2436",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 114, 206),
        "titleZh": None, "titleZhRgb": (0, 114, 206),
        "titleEn": "AirEuropa", "titleEnRgb": (0, 114, 206), "regPrefix": "EC-M",
        "extraFleet": [], "flagship": "B788",
        "note": "西班牙天合联盟成员，收录原厂手绘蓝色手写体「æ」垂尾 B787-8、A333、A332 与 B738 真机 UV。"
    },
    {
        "iata": "VY", "icao": "VLG", "nameZh": "伏林航空", "nameEn": "Vueling",
        "region": "欧洲", "alliance": "Independent", "hub": "BCN",
        "primary": "#FFCC00", "secondary": "#3A3C3F",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (255, 204, 0),
        "titleZh": None, "titleZhRgb": (58, 60, 63),
        "titleEn": "vueling", "titleEnRgb": (58, 60, 63), "regPrefix": "EC-N",
        "extraFleet": [], "flagship": "A320",
        "note": "巴塞罗那主基地航司，明黄灰色圆点涂装原厂手绘 A321、A320 与 A319 真机 UV。"
    },
    {
        "iata": "TP", "icao": "TAP", "nameZh": "葡萄牙航空", "nameEn": "TAP Air Portugal",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "LIS",
        "primary": "#D81E24", "secondary": "#6BB72E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (216, 30, 36),
        "titleZh": None, "titleZhRgb": (216, 30, 36),
        "titleEn": "TAP PORTUGAL", "titleEnRgb": (48, 52, 56), "regPrefix": "CS-T",
        "extraFleet": [], "flagship": "A339",
        "note": "A330-900neo 全球启动运营航司，全系原厂真机 UV（A339、A333、A332、A321/320/319、E190、ATR 72）。"
    },
    {
        "iata": "AZ", "icao": "ITY", "nameZh": "意大利航空", "nameEn": "Alitalia / ITA",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "FCO / LIN",
        "primary": "#006643", "secondary": "#CE2B37",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 102, 67),
        "titleZh": None, "titleZhRgb": (0, 102, 67),
        "titleEn": "Alitalia", "titleEnRgb": (0, 102, 67), "regPrefix": "EI-E",
        "extraFleet": [], "flagship": "B77W",
        "note": "经典意大利绿白红三色「A」字垂尾全系原厂手绘真机 UV（B77W、A332、A321、A320、A319、E190）。"
    },
    {
        "iata": "VS", "icao": "VIR", "nameZh": "维珍大西洋航空", "nameEn": "Virgin Atlantic",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "LHR / MAN",
        "primary": "#C8102E", "secondary": "#5E1650",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (200, 16, 46),
        "titleZh": None, "titleZhRgb": (200, 16, 46),
        "titleEn": "virgin atlantic", "titleEnRgb": (94, 22, 80), "regPrefix": "G-V",
        "extraFleet": ["A35K"], "flagship": "B789",
        "note": "金属绯红垂尾「Flying Lady」原厂手绘真机 UV（B787-9、B747-400、A340-600、A330-300 及 A350-1000）。"
    },
    {
        "iata": "EI", "icao": "EIN", "nameZh": "爱尔兰航空", "nameEn": "Aer Lingus",
        "region": "欧洲", "alliance": "Independent", "hub": "DUB",
        "primary": "#006272", "secondary": "#64A70B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 98, 114),
        "titleZh": None, "titleZhRgb": (0, 98, 114),
        "titleEn": "Aer Lingus", "titleEnRgb": (0, 98, 114), "regPrefix": "EI-E",
        "extraFleet": [], "flagship": "A333",
        "note": "三叶草 Shamrock 翡翠绿垂尾全系原厂手绘真机 UV（A333、A332、A321、A320、A319、ATR 72）。"
    },
    {
        "iata": "LO", "icao": "LOT", "nameZh": "波兰航空", "nameEn": "LOT Polish Airlines",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "WAW",
        "primary": "#142668", "secondary": "#C8102E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (20, 38, 104),
        "titleZh": None, "titleZhRgb": (20, 38, 104),
        "titleEn": "LOT", "titleEnRgb": (20, 38, 104), "regPrefix": "SP-L",
        "extraFleet": [], "flagship": "B788",
        "note": "深蓝仙鹤圆环垂尾原厂手绘真机 UV（B787 Dreamliner、B738、E190、CRJ-900）。"
    },
    {
        "iata": "A3", "icao": "AEE", "nameZh": "爱琴海航空", "nameEn": "Aegean Airlines",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "ATH / SKG",
        "primary": "#002F6C", "secondary": "#8C929A",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 47, 108),
        "titleZh": None, "titleZhRgb": (0, 47, 108),
        "titleEn": "AEGEAN", "titleEnRgb": (0, 47, 108), "regPrefix": "SX-D",
        "extraFleet": [], "flagship": "A321",
        "note": "希腊载旗航司，爱琴海双海鸥朝阳垂尾原厂手绘 A321、A320 与 A319 真机 UV。"
    },
    {
        "iata": "BT", "icao": "BTI", "nameZh": "波罗的海航空", "nameEn": "airBaltic",
        "region": "欧洲", "alliance": "Independent", "hub": "RIX",
        "primary": "#99CC00", "secondary": "#1A2E40",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (153, 204, 0),
        "titleZh": None, "titleZhRgb": (26, 46, 64),
        "titleEn": "airBaltic", "titleEnRgb": (26, 46, 64), "regPrefix": "YL-A",
        "extraFleet": [], "flagship": "A223",
        "note": "全球首家全 A220-300 统一机队航司，青柠绿垂尾原厂手绘 A220-300 真机 UV。"
    },
    {
        "iata": "FI", "icao": "ICE", "nameZh": "冰岛航空", "nameEn": "Icelandair",
        "region": "欧洲", "alliance": "Independent", "hub": "KEF",
        "primary": "#062A6E", "secondary": "#F2A900",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (6, 42, 110),
        "titleZh": None, "titleZhRgb": (6, 42, 110),
        "titleEn": "ICELANDAIR", "titleEnRgb": (6, 42, 110), "regPrefix": "TF-F",
        "extraFleet": [], "flagship": "B752",
        "note": "北大西洋极光中转枢纽航司，原厂手绘 B757-200、B767-300ER、B737 MAX/900 与 B738 真机 UV。"
    },
    {
        "iata": "TK", "icao": "THY", "nameZh": "土耳其航空", "nameEn": "Turkish Airlines",
        "region": "欧洲", "alliance": "Star Alliance", "hub": "IST",
        "primary": "#C8102E", "secondary": "#1E242B",
        "tailFill": (200, 16, 46), "tailEmblemTint": (255, 255, 255), "wingletFill": (200, 16, 46),
        "titleZh": None, "titleZhRgb": (30, 36, 43),
        "titleEn": "TURKISH AIRLINES", "titleEnRgb": (30, 36, 43), "regPrefix": "TC-J",
        "extraFleet": ["A359", "B789"], "flagship": "B77W",
        "note": "全球通航国家最多的航司，红底白雁圆环全系原厂真机 UV（B77W、A333/332、A321/320/319、B739/738 及 A350/789）。"
    },
    {
        "iata": "SU", "icao": "AFL", "nameZh": "俄罗斯航空", "nameEn": "Aeroflot",
        "region": "欧洲", "alliance": "SkyTeam", "hub": "SVO",
        "primary": "#003082", "secondary": "#E55312",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 48, 130),
        "titleZh": None, "titleZhRgb": (0, 48, 130),
        "titleEn": "AEROFLOT", "titleEnRgb": (0, 48, 130), "regPrefix": "RA-7",
        "extraFleet": [], "flagship": "B77W",
        "note": "银灰金属机身配深蓝橙带与三色旗垂尾全系原厂真机 UV（B77W、A333、A332、A321、A320、A319、B738）。"
    },
    {
        "iata": "FR", "icao": "RYR", "nameZh": "瑞安航空", "nameEn": "Ryanair",
        "region": "欧洲", "alliance": "Independent", "hub": "DUB / STN",
        "primary": "#073590", "secondary": "#F1C933",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (7, 53, 144),
        "titleZh": None, "titleZhRgb": (7, 53, 144),
        "titleEn": "RYANAIR", "titleEnRgb": (7, 53, 144), "regPrefix": "EI-D",
        "extraFleet": [], "flagship": "B738",
        "note": "欧洲客运量最大的超低成本航司，深蓝竖琴天使垂尾原厂手绘 B737-800 真机 UV。"
    },
    {
        "iata": "U2", "icao": "EZY", "nameZh": "易捷航空", "nameEn": "easyJet",
        "region": "欧洲", "alliance": "Independent", "hub": "LGW / LTN / GVA",
        "primary": "#FF6600", "secondary": "#FFFFFF",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (255, 102, 0),
        "titleZh": None, "titleZhRgb": (255, 102, 0),
        "titleEn": "easyJet", "titleEnRgb": (255, 102, 0), "regPrefix": "G-EZ",
        "extraFleet": [], "flagship": "A320",
        "note": "标志性活力亮橙斜切尾翼全系原厂手绘 A321、A320 与 A319 真机 UV。"
    },
    {
        "iata": "W6", "icao": "WZZ", "nameZh": "威兹航空", "nameEn": "Wizz Air",
        "region": "欧洲", "alliance": "Independent", "hub": "BUD / LTN",
        "primary": "#C6007E", "secondary": "#06038D",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (198, 0, 126),
        "titleZh": None, "titleZhRgb": (6, 3, 141),
        "titleEn": "WIZZ", "titleEnRgb": (198, 0, 126), "regPrefix": "HA-L",
        "extraFleet": [], "flagship": "A321",
        "note": "中东欧最大超低成本航司，紫红靛蓝撞色原厂手绘 A321 与 A320 真机 UV。"
    },
    {
        "iata": "DY", "icao": "NAX", "nameZh": "挪威穿梭航空", "nameEn": "Norwegian",
        "region": "欧洲", "alliance": "Independent", "hub": "OSL / CPH",
        "primary": "#D81939", "secondary": "#003057",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (216, 25, 57),
        "titleZh": None, "titleZhRgb": (0, 48, 87),
        "titleEn": "norwegian", "titleEnRgb": (216, 25, 57), "regPrefix": "LN-N",
        "extraFleet": [], "flagship": "B738",
        "note": "著名红机头「Red Nose」原厂手绘 B787 Dreamliner 与 B737-800 真机 UV。"
    },

    # ==================== 北美与拉美 (14 家) ====================
    {
        "iata": "DL", "icao": "DAL", "nameZh": "达美航空", "nameEn": "Delta Air Lines",
        "region": "北美与拉美", "alliance": "SkyTeam", "hub": "ATL / DTW / JFK",
        "primary": "#003366", "secondary": "#C8102E",
        "tailFill": (0, 42, 84), "tailEmblemTint": None, "wingletFill": (0, 42, 84),
        "titleZh": None, "titleZhRgb": (0, 42, 84),
        "titleEn": "DELTA", "titleEnRgb": (0, 42, 84), "regPrefix": "N5",
        "extraFleet": [], "flagship": "A359",
        "note": "立体红色 Widget 垂尾全系 15 款原厂手绘真机 UV（A350、A339/333/332、B77W、B763、B752、B744、A223、A321/320/319、B739/738、CRJ9）。"
    },
    {
        "iata": "UA", "icao": "UAL", "nameZh": "美国联合航空", "nameEn": "United Airlines",
        "region": "北美与拉美", "alliance": "Star Alliance", "hub": "ORD / EWR / SFO",
        "primary": "#005DAA", "secondary": "#1D2B53",
        "tailFill": (0, 75, 141), "tailEmblemTint": None, "wingletFill": (0, 93, 170),
        "titleZh": None, "titleZhRgb": (0, 75, 141),
        "titleEn": "UNITED", "titleEnRgb": (0, 75, 141), "regPrefix": "N2",
        "extraFleet": [], "flagship": "B77W",
        "note": "经纬地球垂尾全系原厂手绘真机 UV（B77W、B789/788/78X、B763、B752、B744、A320/319、B739/738）。"
    },
    {
        "iata": "AA", "icao": "AAL", "nameZh": "美国航空", "nameEn": "American Airlines",
        "region": "北美与拉美", "alliance": "oneworld", "hub": "DFW / CLT / MIA",
        "primary": "#0078D2", "secondary": "#C8102E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (188, 194, 202),
        "titleZh": None, "titleZhRgb": (34, 40, 48),
        "titleEn": "American", "titleEnRgb": (34, 40, 48), "regPrefix": "N8",
        "extraFleet": [], "flagship": "B77W",
        "note": "全球机队规模最大的航司，银云灰机身配星条鹰翼垂尾全系 12 款原厂手绘真机 UV。"
    },
    {
        "iata": "AS", "icao": "ASA", "nameZh": "阿拉斯加航空", "nameEn": "Alaska Airlines",
        "region": "北美与拉美", "alliance": "oneworld", "hub": "SEA / PDX",
        "primary": "#01426A", "secondary": "#4CBB17",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (1, 66, 106),
        "titleZh": None, "titleZhRgb": (1, 66, 106),
        "titleEn": "Alaska", "titleEnRgb": (1, 66, 106), "regPrefix": "N4",
        "extraFleet": [], "flagship": "B739",
        "note": "极光绿与深海蓝爱斯基摩人垂尾原厂手绘 B737-900ER Scimitar、B738、A321、A320 与 A319 真机 UV。"
    },
    {
        "iata": "B6", "icao": "JBU", "nameZh": "捷蓝航空", "nameEn": "JetBlue",
        "region": "北美与拉美", "alliance": "Independent", "hub": "JFK / BOS",
        "primary": "#003876", "secondary": "#00A1DE",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 56, 118),
        "titleZh": None, "titleZhRgb": (0, 56, 118),
        "titleEn": "jetBlue", "titleEnRgb": (0, 56, 118), "regPrefix": "N9",
        "extraFleet": ["A223"], "flagship": "A321",
        "note": "纽约精品干线航司，多彩几何图案垂尾原厂手绘 A321、A320、E190 及 A220 真机涂装。"
    },
    {
        "iata": "HA", "icao": "HAL", "nameZh": "夏威夷航空", "nameEn": "Hawaiian Airlines",
        "region": "北美与拉美", "alliance": "Independent", "hub": "HNL",
        "primary": "#4B1E78", "secondary": "#D41A69",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (75, 30, 120),
        "titleZh": None, "titleZhRgb": (75, 30, 120),
        "titleEn": "HAWAIIAN", "titleEnRgb": (75, 30, 120), "regPrefix": "N3",
        "extraFleet": ["B789"], "flagship": "A332",
        "note": "夏威夷花环少女 Pualani 紫红垂尾原厂手绘 A330-200、A321 与 B767-300ER 真机 UV。"
    },
    {
        "iata": "WN", "icao": "SWA", "nameZh": "美国西南航空", "nameEn": "Southwest Airlines",
        "region": "北美与拉美", "alliance": "Independent", "hub": "DAL / DEN / LAS",
        "primary": "#304CB2", "secondary": "#E51D23",
        "tailFill": (48, 76, 178), "tailEmblemTint": None, "wingletFill": (48, 76, 178),
        "titleZh": None, "titleZhRgb": (255, 255, 255),
        "titleEn": "Southwest", "titleEnRgb": (48, 76, 178), "regPrefix": "N8",
        "extraFleet": ["B738"], "flagship": "B738",
        "note": "全球最大波音 737 单一机型运营商，「Heart One」蓝红黄三色流线涂装。"
    },
    {
        "iata": "AC", "icao": "ACA", "nameZh": "加拿大航空", "nameEn": "Air Canada",
        "region": "北美与拉美", "alliance": "Star Alliance", "hub": "YYZ / YVR / YUL",
        "primary": "#141619", "secondary": "#D81E28",
        "tailFill": (22, 24, 28), "tailEmblemTint": None, "wingletFill": (22, 24, 28),
        "titleZh": None, "titleZhRgb": (22, 24, 28),
        "titleEn": "AIR CANADA", "titleEnRgb": (22, 24, 28), "regPrefix": "C-F",
        "extraFleet": ["A223"], "flagship": "B77W",
        "note": "曜石黑风挡与红枫叶圆环全系 10 款原厂手绘真机 UV（B77W、B789/788、A333、B763、A321/320/319、E190、CRJ9）。"
    },
    {
        "iata": "WS", "icao": "WJA", "nameZh": "西捷航空", "nameEn": "WestJet",
        "region": "北美与拉美", "alliance": "Independent", "hub": "YYC / YYZ",
        "primary": "#00838A", "secondary": "#003B5C",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 131, 138),
        "titleZh": None, "titleZhRgb": (0, 59, 92),
        "titleEn": "WESTJET", "titleEnRgb": (0, 59, 92), "regPrefix": "C-G",
        "extraFleet": [], "flagship": "B789",
        "note": "绿松石枫叶垂尾原厂手绘 B787-9 Dreamliner、B767-300ER 与 B737-800 真机 UV。"
    },
    {
        "iata": "AM", "icao": "AMX", "nameZh": "墨西哥国际航空", "nameEn": "Aeromexico",
        "region": "北美与拉美", "alliance": "SkyTeam", "hub": "MEX",
        "primary": "#0B2343", "secondary": "#C8102E",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (11, 35, 67),
        "titleZh": None, "titleZhRgb": (11, 35, 67),
        "titleEn": "AEROMEXICO", "titleEnRgb": (11, 35, 67), "regPrefix": "XA-A",
        "extraFleet": [], "flagship": "B788",
        "note": "阿兹特克雄鹰武士垂尾原厂手绘 B787 Dreamliner、B737-800 与 E190 真机 UV。"
    },
    {
        "iata": "CM", "icao": "CMP", "nameZh": "巴拿马航空", "nameEn": "Copa Airlines",
        "region": "北美与拉美", "alliance": "Star Alliance", "hub": "PTY",
        "primary": "#00529B", "secondary": "#B4975A",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 82, 155),
        "titleZh": None, "titleZhRgb": (0, 82, 155),
        "titleEn": "Copa Airlines", "titleEnRgb": (0, 82, 155), "regPrefix": "HP-1",
        "extraFleet": [], "flagship": "B739",
        "note": "美洲枢纽之翼，地球经纬线深蓝垂尾原厂手绘 B737-900ER Scimitar 与 B737-800 真机 UV。"
    },
    {
        "iata": "LA", "icao": "LAN", "nameZh": "南美航空", "nameEn": "LATAM Airlines",
        "region": "北美与拉美", "alliance": "Independent", "hub": "SCL / GRU / LIM",
        "primary": "#1B0088", "secondary": "#E8114B",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (27, 0, 136),
        "titleZh": None, "titleZhRgb": (27, 0, 136),
        "titleEn": "LATAM", "titleEnRgb": (27, 0, 136), "regPrefix": "CC-B",
        "extraFleet": [], "flagship": "B789",
        "note": "南美洲最大航空集团，珊瑚红与靛蓝南美大陆条纹垂尾全系原厂真机 UV（B77W、B789、B763、A321/320/319）。"
    },
    {
        "iata": "AV", "icao": "AVA", "nameZh": "哥伦比亚航空", "nameEn": "Avianca",
        "region": "北美与拉美", "alliance": "Star Alliance", "hub": "BOG",
        "primary": "#DA001A", "secondary": "#8A0010",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (218, 0, 26),
        "titleZh": None, "titleZhRgb": (218, 0, 26),
        "titleEn": "Avianca", "titleEnRgb": (218, 0, 26), "regPrefix": "N7",
        "extraFleet": [], "flagship": "B788",
        "note": "全球历史第二悠久的连续运营航司，安第斯神鹰红垂尾全系原厂真机 UV（B788、A332、A321/320/319、ATR 72）。"
    },
    {
        "iata": "AD", "icao": "AZU", "nameZh": "蓝色巴西航空", "nameEn": "Azul Brazilian",
        "region": "北美与拉美", "alliance": "Independent", "hub": "VCP / CNF",
        "primary": "#0033A0", "secondary": "#00A3E0",
        "tailFill": None, "tailEmblemTint": None, "wingletFill": (0, 51, 160),
        "titleZh": None, "titleZhRgb": (0, 51, 160),
        "titleEn": "Azul", "titleEnRgb": (0, 51, 160), "regPrefix": "PR-A",
        "extraFleet": ["E190"], "flagship": "A339",
        "note": "巴西彩色地图几何垂尾，收录开源原厂手绘空客 A330-900neo 真机 UV 与 E190 机队。"
    },
]

# ---------------------------------------------------------------------------
# Upstream FlightGear Texture Folder Name -> Canonical IATA Mapping
# ---------------------------------------------------------------------------
FG_SUBFOLDER_TO_IATA = {
    # Mainland China & HK/TW
    "AirChina": "CA",
    "ChinaEastern": "MU",
    "ChinaSouthern": "CZ",
    "Hainan": "HU",
    "ChinaExpress": "G5",
    "Cathay": "CX", "CathayPacific": "CX",
    "Dragonair": "KA",
    "ChinaAirlines": "CI",
    "EvaAir": "BR",
    "UNIAir": "B7",

    # Asia-Pacific
    "ANA": "NH",
    "JAL": "JL",
    "Peach": "MM",
    "Korean": "KE", "KoreanAir": "KE",
    "Asiana": "OZ",
    "Singapore": "SQ", "SingaporeAirlines": "SQ",
    "Scoot": "TR",
    "Malaysia": "MH", "MalaysiaAirlines": "MH",
    "AirAsia": "AK", "AirAsiaX": "AK",
    "Thai": "TG",
    "VietnamAirlines": "VN",
    "Garuda": "GA", "GarudaIndonesia": "GA",
    "Philippines": "PR",
    "Cebu": "5J",
    "AirIndia": "AI",
    "Qantas": "QF",
    "VirginAustralia": "VA",
    "AirNewZealand": "NZ",
    "FijiAirways": "FJ",
    "AirAstana": "KC",
    "Srilankan": "UL",

    # Middle East & Africa
    "Emirates": "EK",
    "Etihad": "EY", "EtihadAirways": "EY",
    "Qatar": "QR", "QatarAirways": "QR",
    "Saudia": "SV",
    "FlyDubai": "FZ",
    "OmanAir": "WY",
    "GulfAir": "GF",
    "RoyalJordanian": "RJ",
    "ELAL": "LY",
    "Ethiopian": "ET",
    "EgyptAir": "MS",
    "RoyalAirMaroc": "AT",
    "KenyaAirways": "KQ",
    "SouthAfrican": "SA", "SouthAfricanAirways": "SA",

    # Europe
    "Lufthansa": "LH", "LufthansaCityline": "LH",
    "BritishAirways": "BA",
    "AirFrance": "AF", "Hop": "AF",
    "KLM": "KL",
    "Swiss": "LX", "SwissAir": "LX",
    "AustrianAirlines": "OS",
    "Brussels": "SN",
    "Eurowings": "EW",
    "Finnair": "AY",
    "SAS": "SK", "Scandinavian": "SK", "ScandinavianAirlines": "SK",
    "Iberia": "IB", "IberiaRegional": "IB",
    "AirEuropa": "UX",
    "Vueling": "VY",
    "TAP": "TP",
    "Alitalia": "AZ",
    "VirginAtlantic": "VS",
    "AerLingus": "EI",
    "LOT": "LO", "LOT-Nordica": "LO",
    "Aegean": "A3",
    "AirBaltic": "BT",
    "Icelandair": "FI", "IcelandAir": "FI",
    "Turkish": "TK", "TurkishAirlines": "TK",
    "Aeroflot": "SU",
    "Ryanair": "FR",
    "EasyJet": "U2",
    "Wizz": "W6", "WizzAir": "W6",
    "Norwegian": "DY",

    # Americas
    "Delta": "DL", "DeltaConnection": "DL",
    "United": "UA", "UnitedAirlines": "UA",
    "American": "AA", "AmericanAirlines": "AA", "AmericanEagle": "AA",
    "AlaskaAirlines": "AS",
    "JetBlue": "B6",
    "Hawaiian": "HA",
    "AirCanada": "AC", "AirCanadaExpress": "AC",
    "Westjet": "WS",
    "AeroMexico": "AM", "Aeromexico": "AM", "AeroMexicoConnect": "AM",
    "CopaAirlines": "CM",
    "LATAM": "LA",
    "Avianca": "AV",
    "AzulBrazilianAirlines": "AD",
}


def package_all_airline_logos():
    """
    Packages verified square emblem icons (`assets/logos/icons/<IATA>.png`/`.svg`)
    and vector brand wordmarks (`assets/logos/wordmarks/<IATA>.<ext>`) for all 103 airlines!
    """
    flg_index_path = os.path.join(FLG_LIBRARY_DIR, "index.json")
    flg_by_iata = {}
    if os.path.exists(flg_index_path):
        with open(flg_index_path, encoding="utf-8") as f:
            for e in json.load(f).get("entries", []):
                if e.get("iata"):
                    flg_by_iata[e["iata"]] = e

    # Only clear output logo dirs when upstream local sibling sources are present;
    # otherwise preserve already-committed logos in assets/logos/ for standalone checkouts!
    has_local_sources = os.path.isdir(WINGLET_IOS_LOGOS) or os.path.isdir(FLG_LIBRARY_DIR)
    if has_local_sources:
        for d in [ICON_OUT_DIR, WORDMARK_OUT_DIR]:
            for fn in os.listdir(d):
                fp = os.path.join(d, fn)
                if os.path.isfile(fp):
                    os.remove(fp)

    results = {}
    for al in AIRLINES:
        iata = al["iata"]
        icao = al["icao"]

        existing_icon = os.path.join(ICON_OUT_DIR, f"{iata}.png")
        existing_wm_candidates = [
            os.path.join(WORDMARK_OUT_DIR, f"{iata}{ext}")
            for ext in (".svg", ".png", ".jpg")
            if os.path.exists(os.path.join(WORDMARK_OUT_DIR, f"{iata}{ext}"))
        ]
        if not has_local_sources and os.path.exists(existing_icon):
            ic_rel = f"assets/logos/icons/{iata}.png"
            wm_rel = (
                f"assets/logos/wordmarks/{os.path.basename(existing_wm_candidates[0])}"
                if existing_wm_candidates
                else ic_rel
            )
            results[iata] = {"logoPath": ic_rel, "wordmarkPath": wm_rel}
            continue

        # 1. Wordmark (from flight-log-generator curated 180-logo SVG/PNG library)
        wordmark_rel = None
        if iata in flg_by_iata:
            entry = flg_by_iata[iata]
            rel_src = entry["iataPath"].lstrip("/")  # e.g. airline-logos/library/by-iata/MU.svg
            src_full = os.path.join(FLG_PUBLIC_DIR, rel_src)
            if os.path.exists(src_full):
                ext = os.path.splitext(src_full)[1].lower()
                dst_wm = os.path.join(WORDMARK_OUT_DIR, f"{iata}{ext}")
                shutil.copy2(src_full, dst_wm)
                wordmark_rel = f"assets/logos/wordmarks/{iata}{ext}"

        # 2. Square Emblem Icon (for Left Sidebar Airline List, Chips & Tail Synthesis!)
        # Custom high-craft vector emblem synthesis for HB (Greater Bay 3-wave arcs) & IT (Tigerair stripes)
        FLIGHTAWARE_FIRST = {"CQN", "HBH", "CBG", "OTC", "QDA", "KNA", "CGH", "YZR", "CJX", "CCD", "JOY", "TBA", "CUH"}
        ios_png = os.path.join(WINGLET_IOS_LOGOS, f"{icao}.imageset", f"{icao}.png")
        icon_rel = None
        if iata == "HB":
            im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            for idx_arc, (col, off_x, off_y) in enumerate([((12, 60, 120, 255), 16, 26), ((16, 124, 168, 255), 34, 42), ((22, 185, 178, 255), 52, 58)]):
                d.arc([off_x, off_y, 146 - idx_arc*6, 136], start=195, end=355, fill=col, width=16)
            dst_ic = os.path.join(ICON_OUT_DIR, "HB.png")
            im.save(dst_ic)
            icon_rel = "assets/logos/icons/HB.png"
        elif iata == "IT":
            im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([14, 14, 146, 146], radius=34, fill=(246, 162, 0, 255))
            d.polygon([(78, 20), (146, 36), (146, 56), (62, 34)], fill=(26, 28, 32, 255))
            d.polygon([(46, 68), (146, 86), (146, 108), (36, 84)], fill=(26, 28, 32, 255))
            d.polygon([(66, 118), (142, 126), (132, 144), (56, 132)], fill=(26, 28, 32, 255))
            dst_ic = os.path.join(ICON_OUT_DIR, "IT.png")
            im.save(dst_ic)
            icon_rel = "assets/logos/icons/IT.png"
        elif os.path.exists(ios_png) and os.path.getsize(ios_png) > 300:
            dst_ic = os.path.join(ICON_OUT_DIR, f"{iata}.png")
            shutil.copy2(ios_png, dst_ic)
            icon_rel = f"assets/logos/icons/{iata}.png"
        else:
            repo_order = ("flightaware_logos", "radarbox_logos") if icao in FLIGHTAWARE_FIRST else ("radarbox_logos", "flightaware_logos")
            cached = os.path.join(RAW_LOGO_CACHE, f"{repo_order[0]}_{icao}.png")
            if not (os.path.exists(cached) and os.path.getsize(cached) > 400):
                for repo_dir in repo_order:
                    cand_cache = os.path.join(RAW_LOGO_CACHE, f"{repo_dir}_{icao}.png")
                    url = f"https://raw.githubusercontent.com/Jxck-S/airline-logos/main/{repo_dir}/{icao}.png"
                    subprocess.run(["curl", "-sfL", "--retry", "2", url, "-o", cand_cache], check=False)
                    if os.path.exists(cand_cache) and os.path.getsize(cand_cache) > 400:
                        try:
                            Image.open(cand_cache).verify()
                            cached = cand_cache
                            break
                        except Exception:
                            os.remove(cand_cache)
                    elif os.path.exists(cand_cache):
                        os.remove(cand_cache)

            if os.path.exists(cached) and os.path.getsize(cached) > 400:
                dst_ic = os.path.join(ICON_OUT_DIR, f"{iata}.png")
                shutil.copy2(cached, dst_ic)
                icon_rel = f"assets/logos/icons/{iata}.png"
            elif wordmark_rel:
                # Priority C: Use the curated SVG/PNG from flight-log-generator
                src_wm = os.path.join(ROOT_DIR, wordmark_rel)
                ext = os.path.splitext(src_wm)[1]
                dst_ic = os.path.join(ICON_OUT_DIR, f"{iata}{ext}")
                shutil.copy2(src_wm, dst_ic)
                icon_rel = f"assets/logos/icons/{iata}{ext}"
            else:
                # Fallback clean monogram emblem PNG (should rarely/never trigger)
                im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                h = al["primary"].lstrip("#")
                rgb = tuple(int(h[k:k+2], 16) for k in (0, 2, 4))
                d.rounded_rectangle([8, 8, 120, 120], radius=28, fill=(*rgb, 255))
                f = ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", 44, index=1)
                bb = d.textbbox((0, 0), iata, font=f)
                d.text((64 - (bb[2]-bb[0])//2, 62 - (bb[3]-bb[1])//2), iata, fill=(255, 255, 255, 255), font=f)
                dst_ic = os.path.join(ICON_OUT_DIR, f"{iata}.png")
                im.save(dst_ic)
                icon_rel = f"assets/logos/icons/{iata}.png"

        results[iata] = {
            "logoPath": icon_rel,
            "wordmarkPath": wordmark_rel or icon_rel,
        }
    return results


if __name__ == "__main__":
    res = package_all_airline_logos()
    print(f"Packaged verified logos for {len(res)} airlines!")
