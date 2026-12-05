export const STORE_IDS = [
  "Wah Nam Hong",
  "Oriental Mart",
  "Waso",
  "Starry Mart",
  "HiYou",
  "Fabulous Store",
  "Korea Foods",
];

export const STORE_LABELS = {
  "Wah Nam Hong": "華南行",
  "Oriental Mart": "Oriental Mart",
  Waso: "Waso",
  "Starry Mart": "Starry Mart",
  HiYou: "HiYou",
  "Fabulous Store": "Fabulous Store",
  "Korea Foods": "Korea Foods",
};

export const REGIONS = [
  { id: "uk", label: "全英 UK-wide" },
  { id: "greater_london", label: "Greater London" },
  { id: "central_london", label: "Central London" },
];

export const SHIPPING_RULES = {
  "Wah Nam Hong": {
    threshold: 50,
    isHardMinimum: false,
    note: "£50 免運；£30.01-£49.99 運費 £3.29；£20-£30 為 £4.95；未滿 £20 為 £9.95",
  },
  "Oriental Mart": {
    threshold: 55,
    isHardMinimum: false,
    note: "£55 免運（28kg 內）；未滿 £55 標準乾貨約 £3.99 起",
  },
  Waso: {
    thresholdsByRegion: {
      uk: 49.95,
      greater_london: 39.95,
      central_london: 29.95,
    },
    isHardMinimum: true,
    note: "達地區最低消費即免費送貨（全英 £49.95 / 大倫敦 £39.95 / 倫敦市中心 £29.95）",
  },
  "Starry Mart": {
    threshold: 55,
    isHardMinimum: false,
    note: "£55 免運（25kg 內）；未滿 £55 標準運費 £3.99（<6kg）至 £5.99",
  },
  HiYou: {
    threshold: null,
    isHardMinimum: false,
    noFreeThreshold: true,
    note: "全英乾貨 DPD 標準速遞劃一 £6.50（26kg 內，無免運門檻）",
  },
  "Fabulous Store": {
    threshold: 50,
    isHardMinimum: false,
    note: "全英滿 £50 免運（北愛爾蘭 £100）；未滿 £50 估算標準乾貨運費約 £5.99，實際以結帳頁為準",
  },
  "Korea Foods": {
    threshold: 55,
    isHardMinimum: false,
    note: "Zone A（英國本土乾貨 27kg 內）滿 £55 免運；未滿 £55 標準運費 £7.99",
  },
};

function round2(n) {
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

/**
 * Calculate estimated UK Mainland dry-goods delivery fee & free-shipping progress for a store.
 */
export function calculateStoreShipping(storeId, subtotal, region = "uk") {
  const rule = SHIPPING_RULES[storeId];
  const cleanSubtotal = Math.max(0, round2(subtotal || 0));

  if (!rule) {
    return {
      threshold: 50,
      fee: 0,
      isFree: cleanSubtotal > 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining: 0,
      progressPct: 100,
      note: "",
    };
  }

  const threshold = rule.thresholdsByRegion
    ? rule.thresholdsByRegion[region] ?? rule.thresholdsByRegion.uk
    : rule.threshold;

  if (cleanSubtotal <= 0) {
    return {
      threshold,
      fee: 0,
      isFree: false,
      underMin: rule.isHardMinimum,
      isHardMinimum: rule.isHardMinimum,
      noFreeThreshold: Boolean(rule.noFreeThreshold),
      remaining: threshold || 0,
      progressPct: 0,
      note: rule.note,
    };
  }

  if (storeId === "HiYou") {
    return {
      threshold: null,
      fee: 6.5,
      isFree: false,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: true,
      remaining: 0,
      progressPct: 0,
      note: rule.note,
    };
  }

  const remaining = Math.max(0, round2(threshold - cleanSubtotal));
  const progressPct = Math.min(100, Math.round((cleanSubtotal / threshold) * 100));

  if (storeId === "Wah Nam Hong") {
    let fee = 0;
    if (cleanSubtotal >= 50) fee = 0;
    else if (cleanSubtotal > 30) fee = 3.29;
    else if (cleanSubtotal >= 20) fee = 4.95;
    else fee = 9.95;

    return {
      threshold,
      fee,
      isFree: fee === 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  if (storeId === "Oriental Mart") {
    const fee = cleanSubtotal >= 55 ? 0 : 3.99;
    return {
      threshold,
      fee,
      isFree: fee === 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  if (storeId === "Waso") {
    const underMin = cleanSubtotal < threshold;
    return {
      threshold,
      fee: 0,
      isFree: !underMin,
      underMin,
      isHardMinimum: true,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  if (storeId === "Starry Mart") {
    let fee = 0;
    if (cleanSubtotal >= 55) fee = 0;
    else if (cleanSubtotal < 25) fee = 3.99;
    else fee = 5.99;

    return {
      threshold,
      fee,
      isFree: fee === 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  if (storeId === "Fabulous Store") {
    const fee = cleanSubtotal >= 50 ? 0 : 5.99;
    return {
      threshold,
      fee,
      isFree: fee === 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  if (storeId === "Korea Foods") {
    const fee = cleanSubtotal >= 55 ? 0 : 7.99;
    return {
      threshold,
      fee,
      isFree: fee === 0,
      underMin: false,
      isHardMinimum: false,
      noFreeThreshold: false,
      remaining,
      progressPct,
      note: rule.note,
    };
  }

  return {
    threshold,
    fee: 0,
    isFree: true,
    underMin: false,
    isHardMinimum: false,
    noFreeThreshold: false,
    remaining: 0,
    progressPct: 100,
    note: rule.note,
  };
}

/**
 * Evaluate a basket of [{ item, qty }] across all stores (single-store vs split-order).
 */
export function evaluateBasket(basketEntries, region = "uk") {
  const totalDistinct = basketEntries.length;
  const totalUnits = basketEntries.reduce((acc, e) => acc + e.qty, 0);

  if (totalDistinct === 0) {
    return {
      totalDistinct: 0,
      totalUnits: 0,
      storeSummaries: [],
      bestStoreId: null,
      splitSummary: null,
    };
  }

  const storeSummaries = STORE_IDS.map((storeId) => {
    const availableLines = [];
    const oosLines = [];
    const missingLines = [];
    let subtotal = 0;

    for (const { item, qty } of basketEntries) {
      const storeOffers = item.offers.filter((o) => o.s === storeId);
      const inStockOffer = storeOffers.find((o) => o.st);
      if (inStockOffer) {
        const lineTotal = round2(inStockOffer.p * qty);
        subtotal = round2(subtotal + lineTotal);
        availableLines.push({
          item,
          qty,
          offer: inStockOffer,
          lineTotal,
        });
      } else if (storeOffers.length > 0) {
        oosLines.push({ item, qty, offer: storeOffers[0] });
      } else {
        missingLines.push({ item, qty });
      }
    }

    const matchedCount = availableLines.length;
    const shipping = calculateStoreShipping(storeId, subtotal, region);
    const grandTotal = round2(subtotal + shipping.fee);

    return {
      storeId,
      label: STORE_LABELS[storeId] || storeId,
      matchedCount,
      totalCount: totalDistinct,
      isFullCoverage: matchedCount === totalDistinct,
      subtotal,
      shipping,
      grandTotal,
      availableLines,
      oosLines,
      missingLines,
      isBest: false,
    };
  });

  // Rank stores: full coverage first -> meets hard minimum -> most items in stock -> lowest grandTotal
  storeSummaries.sort((a, b) => {
    if (a.isFullCoverage !== b.isFullCoverage) return a.isFullCoverage ? -1 : 1;
    const aHasItems = a.matchedCount > 0;
    const bHasItems = b.matchedCount > 0;
    if (aHasItems !== bHasItems) return aHasItems ? -1 : 1;
    if (a.matchedCount !== b.matchedCount) return b.matchedCount - a.matchedCount;
    if (a.shipping.underMin !== b.shipping.underMin) return a.shipping.underMin ? 1 : -1;
    return a.grandTotal - b.grandTotal;
  });

  const bestCandidate = storeSummaries.find((s) => s.matchedCount > 0);
  if (bestCandidate) {
    bestCandidate.isBest = true;
  }

  // Split-order benchmark: pick the cheapest in-stock store per item
  const splitByStore = new Map();
  const splitUnavail = [];
  let splitItemsSubtotal = 0;

  for (const { item, qty } of basketEntries) {
    const inStockOffers = item.offers.filter((o) => o.st);
    if (inStockOffers.length === 0) {
      splitUnavail.push({ item, qty });
      continue;
    }
    const cheapest = inStockOffers.reduce((best, cur) =>
      cur.p < best.p ? cur : best
    );
    const lineTotal = round2(cheapest.p * qty);
    splitItemsSubtotal = round2(splitItemsSubtotal + lineTotal);

    if (!splitByStore.has(cheapest.s)) {
      splitByStore.set(cheapest.s, { storeId: cheapest.s, subtotal: 0, lines: [] });
    }
    const bucket = splitByStore.get(cheapest.s);
    bucket.subtotal = round2(bucket.subtotal + lineTotal);
    bucket.lines.push({ item, qty, offer: cheapest, lineTotal });
  }

  const perStoreBreakdown = [];
  let splitTotalShipping = 0;
  let hasUnderMinStore = false;

  for (const bucket of splitByStore.values()) {
    const shipping = calculateStoreShipping(bucket.storeId, bucket.subtotal, region);
    splitTotalShipping = round2(splitTotalShipping + shipping.fee);
    if (shipping.underMin) hasUnderMinStore = true;
    perStoreBreakdown.push({
      storeId: bucket.storeId,
      label: STORE_LABELS[bucket.storeId] || bucket.storeId,
      subtotal: bucket.subtotal,
      shipping,
      lineCount: bucket.lines.length,
    });
  }

  const splitSummary = {
    storesUsed: perStoreBreakdown.length,
    itemsSubtotal: splitItemsSubtotal,
    totalShipping: splitTotalShipping,
    grandTotal: round2(splitItemsSubtotal + splitTotalShipping),
    hasUnderMinStore,
    unavailCount: splitUnavail.length,
    perStoreBreakdown,
  };

  return {
    totalDistinct,
    totalUnits,
    storeSummaries,
    bestStoreId: bestCandidate ? bestCandidate.storeId : null,
    splitSummary,
  };
}
