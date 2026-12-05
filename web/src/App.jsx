import React, { useEffect, useMemo, useState } from "react";
import {
  Search,
  X,
  Flame,
  Scale,
  Store,
  Clock,
  SlidersHorizontal,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  Package,
  Award,
  ShoppingCart,
  ArrowRight,
  Share2,
  Check,
  Tag,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import ProductCard from "./components/ProductCard.jsx";
import BasketDrawer from "./components/BasketDrawer.jsx";
import {
  parseSearchQuery,
  matchesQuery,
  scoreItemRelevance,
} from "./utils/search.js";
import { evaluateBasket } from "./utils/shipping.js";

const STORES = [
  { id: "Wah Nam Hong", label: "華南行" },
  { id: "Oriental Mart", label: "Oriental Mart" },
  { id: "Waso", label: "Waso" },
  { id: "Starry Mart", label: "Starry Mart" },
  { id: "HiYou", label: "HiYou" },
  { id: "Fabulous Store", label: "Fabulous Store" },
  { id: "Korea Foods", label: "Korea Foods" },
];

const CATEGORIES = [
  { id: "all", label: "全部精選" },
  { id: "packet_noodles", label: "袋裝麵・公仔麵" },
  { id: "cup_noodles", label: "杯麵・碗麵" },
  { id: "chips_snacks", label: "薯片・蝦條・脆片" },
  { id: "drinks", label: "飲品・維他・茶飲" },
  { id: "hotpot", label: "打邊爐湯底" },
  { id: "soup_dried", label: "煲湯乾料" },
  { id: "sauces", label: "調味料・豉油" },
];

const PACK_TYPES = [
  { id: "all", label: "全部包裝" },
  { id: "single", label: "單件 / 單包" },
  { id: "multi", label: "多包裝 (2-10入)" },
  { id: "case", label: "原箱批發 (10+入)" },
];

const BRANDS = [
  { id: "all", label: "全部品牌" },
  { id: "demae", label: "出前一丁" },
  { id: "samyang", label: "三養火雞麵" },
  { id: "nongshim", label: "農心辛拉麵" },
  { id: "indomie", label: "營多撈麵" },
  { id: "doll", label: "公仔麵" },
  { id: "cupnoodles", label: "合味道" },
  { id: "calbee", label: "卡樂B" },
  { id: "lays_pringles", label: "樂事 / Pringles" },
  { id: "vita", label: "維他" },
  { id: "tea_drinks", label: "道地 / 伊藤園 / Suntory" },
  { id: "leekumkee", label: "李錦記" },
  { id: "laoganma", label: "老乾媽" },
  { id: "haidilao", label: "海底撈" },
  { id: "kikkoman_soy", label: "龜甲萬 / 珠江橋 / 海天" },
];

const QUICK_SEARCHES = [
  "出前一丁",
  "三養火雞麵",
  "海底撈",
  "老乾媽",
  "李錦記",
  "紅棗",
  "桂圓",
  "卡樂B",
  "維他檸檬茶",
];

const PAGE_SIZE = 48;
const BASKET_STORAGE_KEY = "uk_supermarket_basket_v1";
const REGION_STORAGE_KEY = "uk_supermarket_region_v1";

function loadStoredJson(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

const ALL_STORE_IDS = STORES.map((s) => s.id);

function readInitialFiltersFromUrl() {
  try {
    const params = new URLSearchParams(window.location.search);
    const rawTab = params.get("tab");
    const tab = ["search", "sale", "clearance"].includes(rawTab) ? rawTab : "search";
    const q = params.get("q") || "";
    const item = params.get("item") || "";
    const cat = params.get("cat") || "all";
    const pack = params.get("pack") || "all";
    const brand = params.get("brand") || "all";
    const defaultSort = tab === "sale" || tab === "clearance" ? "discount_desc" : "default";
    const sort = params.get("sort") || defaultSort;
    const stock = params.get("stock") !== "0";
    const clr = params.get("clr") === "1";
    const noExp = params.get("no_exp") === "1";
    const matched = params.get("matched") === "1";
    const storeParam = params.get("store");
    let anchorStore = "all";
    if (storeParam && ALL_STORE_IDS.includes(storeParam)) {
      anchorStore = storeParam;
    } else {
      const storesParam = params.get("stores");
      if (storesParam) {
        const parsed = storesParam
          .split(",")
          .map((s) => s.trim())
          .filter((s) => ALL_STORE_IDS.includes(s));
        if (parsed.length === 1) anchorStore = parsed[0];
      }
    }
    const compareOutside = params.get("cmp") !== "0";
    return {
      tab,
      q,
      item,
      cat,
      pack,
      brand,
      sort,
      stock,
      clr,
      noExp,
      matched,
      anchorStore,
      compareOutside,
    };
  } catch {
    return {
      tab: "search",
      q: "",
      item: "",
      cat: "all",
      pack: "all",
      brand: "all",
      sort: "default",
      stock: true,
      clr: false,
      noExp: false,
      matched: false,
      anchorStore: "all",
      compareOutside: true,
    };
  }
}

export default function App() {
  const [initFilters] = useState(() => readInitialFiltersFromUrl());
  const [catalog, setCatalog] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [activeTab, setActiveTab] = useState(initFilters.tab);
  const [rawQuery, setRawQuery] = useState(initFilters.q);
  const [debouncedQuery, setDebouncedQuery] = useState(initFilters.q);
  const [focusedItemId, setFocusedItemId] = useState(initFilters.item);
  const [anchorStore, setAnchorStore] = useState(initFilters.anchorStore);
  const [compareOutside, setCompareOutside] = useState(initFilters.compareOutside);
  const [selectedCat, setSelectedCat] = useState(initFilters.cat);
  const [selectedPack, setSelectedPack] = useState(initFilters.pack);
  const [selectedBrand, setSelectedBrand] = useState(initFilters.brand);
  const [onlyInStock, setOnlyInStock] = useState(initFilters.stock);
  const [hideClearance, setHideClearance] = useState(initFilters.clr);
  const [hideExpiredOnly, setHideExpiredOnly] = useState(initFilters.noExp);
  const [onlyMatched, setOnlyMatched] = useState(initFilters.matched);
  const [sortBy, setSortBy] = useState(initFilters.sort);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const [copiedShare, setCopiedShare] = useState(false);
  const [basket, setBasket] = useState(() => loadStoredJson(BASKET_STORAGE_KEY, {}));
  const [region, setRegion] = useState(() => {
    try {
      return window.localStorage.getItem(REGION_STORAGE_KEY) || "uk";
    } catch {
      return "uk";
    }
  });
  const [basketOpen, setBasketOpen] = useState(false);
  const [showAdvancedFilters, setShowAdvancedFilters] = useState(false);

  useEffect(() => {
    try {
      window.localStorage.setItem(BASKET_STORAGE_KEY, JSON.stringify(basket));
    } catch {
      // ignore storage quota errors
    }
  }, [basket]);

  useEffect(() => {
    try {
      window.localStorage.setItem(REGION_STORAGE_KEY, region);
    } catch {
      // ignore
    }
  }, [region]);

  // Sync active filters to URL for easy sharing/bookmarking
  useEffect(() => {
    try {
      const params = new URLSearchParams();
      if (focusedItemId) params.set("item", focusedItemId);
      if (activeTab !== "search") params.set("tab", activeTab);
      if (debouncedQuery.trim()) params.set("q", debouncedQuery.trim());
      if (selectedCat !== "all") params.set("cat", selectedCat);
      if (selectedPack !== "all") params.set("pack", selectedPack);
      if (selectedBrand !== "all") params.set("brand", selectedBrand);
      const defaultSort =
        activeTab === "sale" || activeTab === "clearance" ? "discount_desc" : "default";
      if (sortBy !== defaultSort) params.set("sort", sortBy);
      if (!onlyInStock) params.set("stock", "0");
      if (hideClearance) params.set("clr", "1");
      if (hideExpiredOnly) params.set("no_exp", "1");
      if (onlyMatched) params.set("matched", "1");
      if (anchorStore !== "all") {
        params.set("store", anchorStore);
        if (!compareOutside) params.set("cmp", "0");
      }
      const qs = params.toString();
      const nextUrl = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
      window.history.replaceState(null, "", nextUrl);
    } catch {
      // ignore
    }
  }, [
    focusedItemId,
    activeTab,
    debouncedQuery,
    selectedCat,
    selectedPack,
    selectedBrand,
    sortBy,
    onlyInStock,
    hideClearance,
    hideExpiredOnly,
    onlyMatched,
    anchorStore,
    compareOutside,
  ]);

  useEffect(() => {
    let cancelled = false;
    fetch("./data/catalog.json")
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (!cancelled) {
          setCatalog(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(`無法載入商品資料：${err.message}`);
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(rawQuery);
      setVisibleCount(PAGE_SIZE);
    }, 150);
    return () => clearTimeout(timer);
  }, [rawQuery]);

  // Reset pagination when filters change
  useEffect(() => {
    setVisibleCount(PAGE_SIZE);
  }, [
    activeTab,
    anchorStore,
    compareOutside,
    selectedCat,
    selectedPack,
    selectedBrand,
    onlyInStock,
    hideClearance,
    hideExpiredOnly,
    onlyMatched,
    sortBy,
  ]);

  const handleTabChange = (tab) => {
    setActiveTab(tab);
    if ((tab === "sale" || tab === "clearance") && sortBy === "default") {
      setSortBy("discount_desc");
    } else if (tab === "search" && sortBy === "discount_desc" && !debouncedQuery) {
      setSortBy("default");
    }
  };

  const handleSelectStore = (storeId) => {
    if (storeId === "all") {
      setAnchorStore("all");
      return;
    }
    setAnchorStore((prev) => (prev === storeId ? "all" : storeId));
  };

  const parsedGroups = useMemo(
    () => parseSearchQuery(debouncedQuery),
    [debouncedQuery]
  );

  // Filter items and narrow down visible offers per item
  const filteredResults = useMemo(() => {
    if (!catalog?.items) return [];

    const out = [];
    const items = catalog.items;

    for (let i = 0; i < items.length; i++) {
      const item = items[i];

      if (selectedCat !== "all" && !item.cats.includes(selectedCat)) {
        continue;
      }

      if (selectedPack !== "all" && item.pt !== selectedPack) {
        continue;
      }

      if (selectedBrand !== "all" && item.brand !== selectedBrand) {
        continue;
      }

      if (parsedGroups.length && !matchesQuery(item, parsedGroups)) {
        continue;
      }

      // Filter individual offers: Store-first mode keeps anchor store + competing outside offers
      const validOffers = [];
      let hasAnchorOffer = anchorStore === "all";
      for (let j = 0; j < item.offers.length; j++) {
        const o = item.offers[j];
        const isAnchor = anchorStore !== "all" && o.s === anchorStore;
        if (anchorStore !== "all" && !compareOutside && !isAnchor) continue;
        if (onlyInStock && !o.st) continue;

        if (anchorStore === "all" || isAnchor) {
          if (activeTab === "clearance") {
            if (!o.clr) continue;
            if (hideExpiredOnly && o.exp) continue;
          } else {
            if (hideClearance && o.clr) continue;
            if (activeTab === "sale" && !o.sale) continue;
          }
        } else {
          // Outside offers in anchor mode: respect stock & clearance visibility so you see true competing prices
          if (activeTab === "clearance") {
            if (hideExpiredOnly && o.exp) continue;
          } else if (hideClearance && o.clr) {
            continue;
          }
        }

        if (isAnchor) hasAnchorOffer = true;
        validOffers.push(o);
      }

      if (!hasAnchorOffer || validOffers.length === 0) continue;
      if (onlyMatched && validOffers.length < 2) continue;

      // Compute sorting metrics
      let minPrice = Infinity;
      let minUnitPrice = Infinity;
      let maxPrice = -Infinity;
      let maxPct = 0;
      let maxSavings = 0;
      for (let j = 0; j < validOffers.length; j++) {
        const o = validOffers[j];
        const unitP = o.up || o.p;
        if (o.p < minPrice) minPrice = o.p;
        if (unitP < minUnitPrice) minUnitPrice = unitP;
        if (o.p > maxPrice) maxPrice = o.p;
        if (o.sale && o.pct > maxPct) maxPct = o.pct;
        if (o.sale && o.sav > maxSavings) maxSavings = o.sav;
      }

      const spread = validOffers.length >= 2 ? maxPrice - minPrice : 0;

      out.push({
        item,
        validOffers,
        minPrice,
        minUnitPrice,
        maxPrice,
        spread,
        maxPct,
        maxSavings,
        relScore: scoreItemRelevance(item, debouncedQuery, parsedGroups),
      });
    }

    // Sort results
    out.sort((a, b) => {
      if (sortBy === "spread_desc") {
        return b.spread - a.spread || b.validOffers.length - a.validOffers.length || a.minPrice - b.minPrice;
      }
      if (sortBy === "price_asc") {
        return a.minPrice - b.minPrice;
      }
      if (sortBy === "unit_price_asc") {
        return a.minUnitPrice - b.minUnitPrice || a.minPrice - b.minPrice;
      }
      if (sortBy === "price_desc") {
        return b.minPrice - a.minPrice;
      }
      if (sortBy === "discount_desc") {
        return b.maxPct - a.maxPct || b.maxSavings - a.maxSavings || a.minPrice - b.minPrice;
      }
      if (sortBy === "savings_desc") {
        return b.maxSavings - a.maxSavings || b.maxPct - a.maxPct || a.minPrice - b.minPrice;
      }
      // Default sort: prioritize multi-store matches and query relevance
      return b.relScore - a.relScore || a.minPrice - b.minPrice;
    });

    return out;
  }, [
    catalog,
    selectedCat,
    selectedPack,
    selectedBrand,
    parsedGroups,
    debouncedQuery,
    anchorStore,
    compareOutside,
    onlyInStock,
    hideClearance,
    hideExpiredOnly,
    activeTab,
    onlyMatched,
    sortBy,
  ]);

  const visibleSlice = filteredResults.slice(0, visibleCount);
  const remaining = Math.max(0, filteredResults.length - visibleSlice.length);
  const matchedInResults = useMemo(
    () => filteredResults.filter((r) => r.validOffers.length >= 2).length,
    [filteredResults]
  );

  // Basket resolution & shipping calculation
  const itemById = useMemo(() => {
    const map = new Map();
    if (catalog?.items) {
      for (const it of catalog.items) {
        map.set(String(it.id), it);
      }
    }
    return map;
  }, [catalog]);

  const focusedItem = useMemo(() => {
    if (!focusedItemId || !catalog?.items) return null;
    const direct = itemById.get(String(focusedItemId));
    if (direct) return direct;
    return (
      catalog.items.find((it) =>
        it.offers.some((o) => o.ok === focusedItemId)
      ) || null
    );
  }, [focusedItemId, catalog, itemById]);

  const basketEntries = useMemo(() => {
    const list = [];
    for (const [idStr, qty] of Object.entries(basket)) {
      const item = itemById.get(idStr);
      if (item && qty > 0) {
        list.push({ item, qty });
      }
    }
    return list;
  }, [basket, itemById]);

  const basketEvaluation = useMemo(
    () => evaluateBasket(basketEntries, region),
    [basketEntries, region]
  );

  const totalBasketQty = basketEvaluation.totalUnits;
  const bestStoreSummary = basketEvaluation.storeSummaries.find((s) => s.isBest);

  const handleAddToBasket = (itemId) => {
    const key = String(itemId);
    setBasket((prev) => ({ ...prev, [key]: (prev[key] || 0) + 1 }));
  };

  const handleUpdateBasketQty = (itemId, nextQty) => {
    const key = String(itemId);
    setBasket((prev) => {
      const next = { ...prev };
      if (nextQty <= 0) {
        delete next[key];
      } else {
        next[key] = Math.min(99, nextQty);
      }
      return next;
    });
  };

  const handleClearBasket = () => setBasket({});

  const handleResetFilters = () => {
    setRawQuery("");
    setDebouncedQuery("");
    setSelectedCat("all");
    setSelectedPack("all");
    setSelectedBrand("all");
    setOnlyMatched(false);
    setHideClearance(false);
    setHideExpiredOnly(false);
    setAnchorStore("all");
    setCompareOutside(true);
    setOnlyInStock(true);
  };

  return (
    <div className="app-shell">
      <header className="top-header">
        <div className="container header-inner">
          <div className="brand-row">
            <div>
              <h1 className="app-title">
                🇬🇧 英國亞超格價網
                <span className="title-tag">BETA</span>
              </h1>
              <p className="app-subtitle">
                即食麵 · 薯片飲品 · 打邊爐湯底 · 煲湯乾料 · 豉油調味 · 臨期清貨（華南行 · Oriental Mart · Waso · Starry Mart · HiYou · Fabulous Store · Korea Foods）
              </p>
            </div>
            <div className="meta-badges">
              {catalog?.meta && (
                <>
                  <span className="meta-pill">
                    <Scale size={14} /> 跨店配對 {catalog.meta.matched_groups.toLocaleString()} 組
                  </span>
                  <span className="meta-pill">
                    <Clock size={14} /> 更新：{catalog.meta.generated_at}
                  </span>
                </>
              )}
              <button
                type="button"
                className={`header-basket-btn ${totalBasketQty > 0 ? "has-items" : ""}`}
                onClick={() => setBasketOpen(true)}
              >
                <ShoppingCart size={15} />
                <span>格價清單</span>
                <span className="basket-count-pill">{totalBasketQty}</span>
              </button>
            </div>
          </div>

          <div className="tabs-row">
            <button
              type="button"
              className={`tab-btn ${activeTab === "search" ? "active" : ""}`}
              onClick={() => handleTabChange("search")}
            >
              <Search size={16} />
              全網格價搜尋
              {catalog?.meta && (
                <span className="tab-count">
                  {catalog.meta.total_entries.toLocaleString()}
                </span>
              )}
            </button>
            <button
              type="button"
              className={`tab-btn tab-sale ${activeTab === "sale" ? "active" : ""}`}
              onClick={() => handleTabChange("sale")}
            >
              <Flame size={16} />
              今日全網減價特賣榜（On Sale）
              {activeTab === "sale" && !loading && (
                <span className="tab-count">
                  {filteredResults.length.toLocaleString()}
                </span>
              )}
            </button>
            <button
              type="button"
              className={`tab-btn tab-clearance ${
                activeTab === "clearance" ? "active" : ""
              }`}
              onClick={() => handleTabChange("clearance")}
            >
              <Tag size={16} />
              臨期 / 清貨尋寶榜
              {catalog?.meta?.clearance_in_stock !== undefined && (
                <span className="tab-count">
                  {activeTab === "clearance" && !loading
                    ? filteredResults.length.toLocaleString()
                    : catalog.meta.clearance_in_stock.toLocaleString()}
                </span>
              )}
            </button>
          </div>
        </div>
      </header>

      <main className="container main-content">
        {focusedItemId && !loading && (
          <section className="spotlight-section">
            <div className="spotlight-header">
              <span className="spotlight-title">
                🔗 指定分享商品 · 跨店比價焦點
              </span>
              <button
                type="button"
                className="spotlight-close-btn"
                onClick={() => setFocusedItemId("")}
              >
                <X size={14} /> 關閉焦點（瀏覽全部商品）
              </button>
            </div>
            {focusedItem ? (
              <ProductCard
                item={focusedItem}
                visibleOffers={focusedItem.offers}
                basketQty={basket[String(focusedItem.id)] || 0}
                onAddToBasket={handleAddToBasket}
                onUpdateBasketQty={handleUpdateBasketQty}
                anchorStore={anchorStore}
                isSpotlight
              />
            ) : (
              <div className="state-box">
                此分享商品已下架或暫時找不到，你可以喺下面直接搜尋同類商品。
              </div>
            )}
          </section>
        )}

        {/* Search Bar */}
        <section className="search-panel">
          <div className="search-input-wrap">
            <Search className="search-icon" size={20} />
            <input
              type="text"
              className="search-input"
              value={rawQuery}
              onChange={(e) => setRawQuery(e.target.value)}
              placeholder="輸入中文或英文搜尋（例如：出前一丁、海底撈湯底、紅棗桂圓、李錦記豉油、維他檸檬茶）..."
              aria-label="中英文商品搜尋"
            />
            {rawQuery && (
              <button
                type="button"
                className="clear-btn"
                onClick={() => setRawQuery("")}
                aria-label="清除搜尋"
              >
                <X size={18} />
              </button>
            )}
          </div>

          {!rawQuery && (
            <div className="quick-searches">
              <span className="quick-label">
                <Sparkles size={13} /> 熱門搜尋：
              </span>
              {QUICK_SEARCHES.map((kw) => (
                <button
                  key={kw}
                  type="button"
                  className="quick-chip"
                  onClick={() => setRawQuery(kw)}
                >
                  {kw}
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Filters */}
        <section className="filters-panel">
          <div className="filter-group">
            <span className="filter-label">
              <Store size={14} /> 以舖頭出發：
            </span>
            <div className="pill-list">
              <button
                type="button"
                className={`filter-pill ${anchorStore === "all" ? "active" : ""}`}
                onClick={() => handleSelectStore("all")}
              >
                全部 7 間店
              </button>
              {STORES.map((s) => {
                const active = anchorStore === s.id;
                const count = catalog?.meta?.stores?.[s.id]?.total;
                return (
                  <button
                    key={s.id}
                    type="button"
                    className={`filter-pill ${active ? "active" : ""}`}
                    onClick={() => handleSelectStore(s.id)}
                  >
                    {s.label}
                    {count !== undefined && (
                      <span className="pill-sub">{count.toLocaleString()}</span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {anchorStore !== "all" && (
            <div className="anchor-compare-bar">
              <span className="anchor-status-text">
                🏬 正在以{" "}
                <strong>
                  {STORES.find((s) => s.id === anchorStore)?.label || anchorStore}
                </strong>{" "}
                為主店睇貨
              </span>
              <div className="anchor-actions">
                <label className={`toggle-chip ${compareOutside ? "on-accent" : ""}`}>
                  <input
                    type="checkbox"
                    checked={compareOutside}
                    onChange={(e) => setCompareOutside(e.target.checked)}
                  />
                  <Scale size={13} /> 同時顯示其餘 6 間店同款價錢
                </label>
                <button
                  type="button"
                  className="anchor-reset-btn"
                  onClick={() => setAnchorStore("all")}
                >
                  睇返全部店舖
                </button>
              </div>
            </div>
          )}

          <div className="filter-group">
            <span className="filter-label">
              <SlidersHorizontal size={14} /> 精選分類：
            </span>
            <div className="pill-list pill-list-scroll">
              {CATEGORIES.map((c) => {
                const count =
                  c.id === "all"
                    ? catalog?.meta?.total_entries
                    : catalog?.meta?.cat_counts?.[c.id];
                return (
                  <button
                    key={c.id}
                    type="button"
                    className={`filter-pill ${selectedCat === c.id ? "active" : ""}`}
                    onClick={() => setSelectedCat(c.id)}
                  >
                    {c.label}
                    {count !== undefined && (
                      <span className="pill-sub">{count.toLocaleString()}</span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="button"
            className={`mobile-adv-toggle ${showAdvancedFilters ? "is-open" : ""}`}
            onClick={() => setShowAdvancedFilters((v) => !v)}
          >
            <span>
              <SlidersHorizontal size={13} /> 進階篩選（包裝・品牌）
              {(selectedPack !== "all" || selectedBrand !== "all") && (
                <span className="adv-active-dot">已套用</span>
              )}
            </span>
            {showAdvancedFilters ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          <div className={`advanced-filters ${showAdvancedFilters ? "is-open" : ""}`}>
            <div className="filter-group">
              <span className="filter-label">
                <Package size={14} /> 包裝形態：
              </span>
              <div className="pill-list">
                {PACK_TYPES.map((pt) => (
                  <button
                    key={pt.id}
                    type="button"
                    className={`filter-pill ${selectedPack === pt.id ? "active" : ""}`}
                    onClick={() => setSelectedPack(pt.id)}
                  >
                    {pt.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="filter-group">
              <span className="filter-label">
                <Award size={14} /> 熱門品牌：
              </span>
              <div className="pill-list pill-list-scroll">
                {BRANDS.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    className={`filter-pill ${selectedBrand === b.id ? "active" : ""}`}
                    onClick={() => setSelectedBrand(b.id)}
                  >
                    {b.label}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="toggles-sort-row">
            <div className="toggle-list">
              <label className={`toggle-chip ${onlyInStock ? "on" : ""}`}>
                <input
                  type="checkbox"
                  checked={onlyInStock}
                  onChange={(e) => setOnlyInStock(e.target.checked)}
                />
                <CheckCircle2 size={14} /> 只顯示有貨
              </label>

              <label className={`toggle-chip ${onlyMatched ? "on-accent" : ""}`}>
                <input
                  type="checkbox"
                  checked={onlyMatched}
                  onChange={(e) => setOnlyMatched(e.target.checked)}
                />
                <Scale size={14} /> 只睇跨店同款比價
              </label>

              {activeTab === "clearance" ? (
                <label className={`toggle-chip ${hideExpiredOnly ? "on-warn" : ""}`}>
                  <input
                    type="checkbox"
                    checked={hideExpiredOnly}
                    onChange={(e) => setHideExpiredOnly(e.target.checked)}
                  />
                  <AlertTriangle size={14} /> 只睇未過期臨期貨（隱藏已過最佳食用期）
                </label>
              ) : (
                <label className={`toggle-chip ${hideClearance ? "on-warn" : ""}`}>
                  <input
                    type="checkbox"
                    checked={hideClearance}
                    onChange={(e) => setHideClearance(e.target.checked)}
                  />
                  <AlertTriangle size={14} /> 隱藏臨期 / 已過最佳食用日期
                </label>
              )}
            </div>

            <div className="sort-wrap">
              <label htmlFor="sort-select" className="sort-label">
                排序：
              </label>
              <select
                id="sort-select"
                className="sort-select"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
              >
                <option value="default">預設（跨店優先 / 相關度）</option>
                <option value="spread_desc">跨店價差王（差價最大優先）</option>
                <option value="unit_price_asc">均價：每件最平優先</option>
                <option value="price_asc">總價：由平到貴</option>
                <option value="price_desc">總價：由貴到平</option>
                <option value="discount_desc">折扣最大 (%)</option>
                <option value="savings_desc">減價慳最多 (£)</option>
              </select>
            </div>
          </div>
        </section>

        {/* Clearance Banner */}
        {activeTab === "clearance" && !loading && (
          <div className="clearance-banner">
            <div>
              <strong>🏷️ 臨期 / 清貨尋寶專區：</strong>
              集合七間超市所有標示 <code>Best Before</code>、臨期或已過最佳食用日期嘅特價減價貨（含全店各類食品）。落單前請留意每行標示嘅 BBE 日期！
            </div>
          </div>
        )}

        {/* Results Status */}
        {!loading && !error && (
          <div className="results-summary">
            <span>
              {activeTab === "sale"
                ? "🔥 特賣榜共有 "
                : activeTab === "clearance"
                  ? "🏷️ 清貨尋寶區共有 "
                  : "共搵到 "}
              <strong>{filteredResults.length.toLocaleString()}</strong> 件商品
              {matchedInResults > 0 && (
                <>
                  （當中 <strong>{matchedInResults.toLocaleString()}</strong>{" "}
                  組有跨店同款比價）
                </>
              )}
            </span>
            <div className="summary-actions">
              {onlyInStock && <span className="summary-hint">已隱藏缺貨商品</span>}
              <button
                type="button"
                className={`share-btn ${copiedShare ? "copied" : ""}`}
                onClick={() => {
                  const url = window.location.href;
                  if (navigator.clipboard?.writeText) {
                    navigator.clipboard.writeText(url).catch(() => {});
                  }
                  setCopiedShare(true);
                  setTimeout(() => setCopiedShare(false), 2000);
                }}
              >
                {copiedShare ? <Check size={13} /> : <Share2 size={13} />}
                <span>{copiedShare ? "已複製分享連結" : "複製分享連結"}</span>
              </button>
            </div>
          </div>
        )}

        {/* Loading / Error / Empty / Grid */}
        {loading ? (
          <div className="state-box">正在載入七間英國亞超商品資料庫...</div>
        ) : error ? (
          <div className="state-box error">{error}</div>
        ) : filteredResults.length === 0 ? (
          <div className="state-box">
            <p>找不到符合條件的商品。你可以試下放寬搜尋字眼、切換「只顯示有貨」，或重設店舖與分類篩選。</p>
            <button
              type="button"
              className="reset-filters-btn"
              onClick={handleResetFilters}
            >
              一鍵重設所有篩選
            </button>
          </div>
        ) : (
          <>
            <div className="product-grid">
              {visibleSlice.map((entry) => (
                <ProductCard
                  key={entry.item.id}
                  item={entry.item}
                  visibleOffers={entry.validOffers}
                  basketQty={basket[String(entry.item.id)] || 0}
                  onAddToBasket={handleAddToBasket}
                  onUpdateBasketQty={handleUpdateBasketQty}
                  anchorStore={anchorStore}
                />
              ))}
            </div>

            {remaining > 0 && (
              <div className="load-more-wrap">
                <button
                  type="button"
                  className="load-more-btn"
                  onClick={() => setVisibleCount((c) => c + PAGE_SIZE)}
                >
                  載入更多商品（尚餘 {remaining.toLocaleString()} 件）
                </button>
              </div>
            )}
          </>
        )}
      </main>

      {totalBasketQty > 0 && (
        <div className="floating-basket-bar">
          <div className="container floating-bar-inner">
            <div className="floating-bar-info">
              <ShoppingCart size={18} />
              <span>
                已加入 <strong>{basketEvaluation.totalDistinct}</strong> 款（共{" "}
                <strong>{totalBasketQty}</strong> 件）
              </span>
              {bestStoreSummary && (
                <span className="floating-best-hint">
                  · 目前「{bestStoreSummary.label}」估計連運費 £
                  {bestStoreSummary.grandTotal.toFixed(2)}
                </span>
              )}
            </div>
            <button
              type="button"
              className="floating-open-btn"
              onClick={() => setBasketOpen(true)}
            >
              <span>比對 7 間店連運費總計</span>
              <ArrowRight size={15} />
            </button>
          </div>
        </div>
      )}

      <BasketDrawer
        isOpen={basketOpen}
        onClose={() => setBasketOpen(false)}
        basketEntries={basketEntries}
        evaluation={basketEvaluation}
        region={region}
        onRegionChange={setRegion}
        onUpdateQty={handleUpdateBasketQty}
        onClearBasket={handleClearBasket}
      />

      <footer className="app-footer">
        <div className="container">
          英國亞超格價網 · 資料僅供參考，實際價錢與庫存請以各超市結帳頁面為準
        </div>
      </footer>
    </div>
  );
}
