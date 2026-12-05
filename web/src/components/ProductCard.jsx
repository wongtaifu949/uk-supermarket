import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import {
  ExternalLink,
  Scale,
  AlertTriangle,
  Tag,
  PackageCheck,
  PackageX,
  Plus,
  Minus,
  ShoppingCart,
  Share2,
  Check,
  ZoomIn,
  X,
} from "lucide-react";

const STORE_META = {
  "Wah Nam Hong": { label: "華南行", badgeClass: "store-wnh" },
  "Oriental Mart": { label: "Oriental Mart", badgeClass: "store-om" },
  Waso: { label: "Waso", badgeClass: "store-waso" },
  "Starry Mart": { label: "Starry Mart", badgeClass: "store-sm" },
  HiYou: { label: "HiYou", badgeClass: "store-hiyou" },
  "Fabulous Store": { label: "Fabulous Store", badgeClass: "store-fb" },
  "Korea Foods": { label: "Korea Foods", badgeClass: "store-kf" },
};

const CAT_META = {
  packet_noodles: { label: "袋裝麵", unit: "包" },
  cup_noodles: { label: "杯麵碗麵", unit: "杯" },
  chips_snacks: { label: "薯片零食", unit: "件" },
  drinks: { label: "飲品", unit: "支/盒" },
  hotpot: { label: "打邊爐湯底", unit: "包" },
  soup_dried: { label: "煲湯乾料", unit: "包" },
  sauces: { label: "調味料・豉油", unit: "支/罐" },
  clearance_other: { label: "清貨特價", unit: "件" },
};

const ORIGIN_META = {
  hk: { label: "🇭🇰 香港製", cls: "origin-hk" },
  jp: { label: "🇯🇵 日本製", cls: "origin-jp" },
  eu: { label: "🇪🇺 歐盟版", cls: "origin-eu" },
  tw: { label: "🇹🇼 台灣製", cls: "origin-tw" },
  kr: { label: "🇰🇷 韓國製", cls: "origin-kr" },
  id: { label: "🇮🇩 印尼原裝", cls: "origin-id" },
  cn: { label: "🇨🇳 中國製", cls: "origin-cn" },
};

export default function ProductCard({
  item,
  visibleOffers,
  basketQty = 0,
  onAddToBasket,
  onUpdateBasketQty,
  isSpotlight = false,
  anchorStore = "all",
}) {
  const [imgError, setImgError] = useState(false);
  const [copied, setCopied] = useState(false);
  const [zoomOpen, setZoomOpen] = useState(false);

  useEffect(() => {
    if (!zoomOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e) => {
      if (e.key === "Escape") setZoomOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [zoomOpen]);
  const offers = visibleOffers || item.offers;
  const isMulti = offers.length >= 2;
  const primaryCat = item.cats?.[0];
  const catInfo = CAT_META[primaryCat] || { label: "", unit: "件" };
  const pk = item.pk || 1;

  const inStockOffers = offers.filter((o) => o.st);
  const bestInStockPrice =
    inStockOffers.length > 0 ? Math.min(...inStockOffers.map((o) => o.p)) : null;

  const minPrice = offers.length > 0 ? Math.min(...offers.map((o) => o.p)) : null;
  const maxPrice = offers.length > 0 ? Math.max(...offers.map((o) => o.p)) : null;
  const crossStoreDiff =
    isMulti && minPrice !== null && maxPrice !== null && maxPrice > minPrice
      ? (maxPrice - minPrice).toFixed(2)
      : null;

  const maxPct = Math.max(0, ...offers.map((o) => (o.sale ? o.pct : 0)));

  let anchorComparison = null;
  if (anchorStore !== "all" && offers.length >= 2) {
    const anchorOffer =
      offers.find((o) => o.s === anchorStore && o.st) ||
      offers.find((o) => o.s === anchorStore);
    const outsideInStock = offers.filter((o) => o.s !== anchorStore && o.st);
    if (anchorOffer && anchorOffer.st && outsideInStock.length > 0) {
      const bestOutsideOffer = outsideInStock.reduce((best, cur) =>
        cur.p < best.p ? cur : best
      );
      const diff = bestOutsideOffer.p - anchorOffer.p;
      const anchorLabel = STORE_META[anchorStore]?.label || anchorStore;
      const outsideLabel =
        STORE_META[bestOutsideOffer.s]?.label || bestOutsideOffer.s;
      if (diff > 0.001) {
        anchorComparison = {
          cls: "badge-anchor-win",
          text: `✅ ${anchorLabel} 最平（平 £${diff.toFixed(2)}）`,
        };
      } else if (diff < -0.001) {
        anchorComparison = {
          cls: "badge-anchor-lose",
          text: `💡 ${outsideLabel} 平 £${Math.abs(diff).toFixed(2)}`,
        };
      } else {
        anchorComparison = {
          cls: "badge-anchor-tie",
          text: "⚖️ 與外面同價",
        };
      }
    }
  }

  const handleShareItem = () => {
    const shareUrl = `${window.location.origin}${window.location.pathname}?item=${encodeURIComponent(item.id)}`;
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(shareUrl).catch(() => {});
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <article
      className={`product-card ${isMulti ? "is-matched" : ""} ${
        isSpotlight ? "is-spotlight" : ""
      }`}
    >
      <div className="card-header">
        {item.img && !imgError ? (
          <button
            type="button"
            className="thumb-wrap is-zoomable"
            onClick={() => setZoomOpen(true)}
            title="點擊放大商品圖片"
            aria-label={`放大查看 ${item.name} 圖片`}
          >
            <img
              src={item.img}
              alt={item.name}
              loading="lazy"
              onError={() => setImgError(true)}
            />
            {maxPct > 0 && <span className="corner-sale-badge">-{maxPct}%</span>}
            <span className="thumb-zoom-hint">
              <ZoomIn size={13} />
            </span>
          </button>
        ) : (
          <div className="thumb-wrap">
            <div className="thumb-placeholder">亞超貨品</div>
            {maxPct > 0 && <span className="corner-sale-badge">-{maxPct}%</span>}
          </div>
        )}

        <div className="card-main-col">
          <div className="card-top-bar">
            <div className="card-top-tags">
              {catInfo.label && (
                <span className="badge badge-cat">{catInfo.label}</span>
              )}
              {item.orig && ORIGIN_META[item.orig] && (
                <span
                  className={`badge badge-origin ${ORIGIN_META[item.orig].cls}`}
                  title={
                    item.orig_img
                      ? "由 AI 識別商品包裝圖標示，實際產地請以店舖出貨為準"
                      : "商店商品名稱已明確標示產地"
                  }
                >
                  {ORIGIN_META[item.orig].label}
                  {item.orig_img ? "（依圖）" : ""}
                </span>
              )}
              {pk > 1 && (
                <span className="badge badge-pack">
                  {pk > 10 ? `${pk}入原箱` : `${pk}入多包裝`}
                </span>
              )}
              {item.size && !(pk > 1 && item.size === `${pk}入/裝`) && (
                <span className="badge badge-size">{item.size}</span>
              )}
            </div>

            <div className="card-action-row">
              <button
                type="button"
                className={`card-share-btn ${copied ? "copied" : ""}`}
                onClick={handleShareItem}
                title="複製此商品直達分享連結"
                aria-label="分享此商品"
              >
                {copied ? <Check size={13} /> : <Share2 size={13} />}
              </button>
              {basketQty === 0 ? (
                <button
                  type="button"
                  className="add-basket-btn"
                  onClick={() => onAddToBasket?.(item.id)}
                  title="加入格價清單以計算連運費總計"
                >
                  <Plus size={13} />
                  <span>加入清單</span>
                </button>
              ) : (
                <div className="inline-stepper" title="已加入格價清單">
                  <button
                    type="button"
                    className="step-btn"
                    onClick={() => onUpdateBasketQty?.(item.id, basketQty - 1)}
                    aria-label="減少數量"
                  >
                    <Minus size={12} />
                  </button>
                  <span className="step-qty">
                    <ShoppingCart size={11} /> {basketQty}
                  </span>
                  <button
                    type="button"
                    className="step-btn"
                    onClick={() => onUpdateBasketQty?.(item.id, basketQty + 1)}
                    aria-label="增加數量"
                  >
                    <Plus size={12} />
                  </button>
                </div>
              )}
            </div>
          </div>

          <h3 className="product-title" title={item.name}>
            {item.name}
          </h3>
          {item.name_en && (
            <p className="product-subtitle" title={item.name_en}>
              {item.name_en}
            </p>
          )}

          {(isMulti || crossStoreDiff || anchorComparison || offers.some((o) => o.clr)) && (
            <div className="card-badges">
              {anchorComparison && (
                <span className={`badge ${anchorComparison.cls}`}>
                  {anchorComparison.text}
                </span>
              )}
              {isMulti && (
                <span className="badge badge-matched">
                  <Scale size={12} /> 跨店比價 · {offers.length} 間店
                </span>
              )}
              {crossStoreDiff && !anchorComparison && (
                <span className="badge badge-save">差價高達 £{crossStoreDiff}</span>
              )}
              {offers.some((o) => o.clr) && (
                <span className="badge badge-clearance">
                  <AlertTriangle size={12} /> 臨期/過期清貨
                </span>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="offers-list">
        {offers.map((offer, idx) => {
          const meta = STORE_META[offer.s] || {
            label: offer.s,
            badgeClass: "store-default",
          };
          const isCheapest =
            isMulti &&
            offer.st &&
            bestInStockPrice !== null &&
            Math.abs(offer.p - bestInStockPrice) < 0.001;

          const isAnchorRow = anchorStore !== "all" && offer.s === anchorStore;

          return (
            <div
              key={`${offer.s}-${idx}`}
              className={`offer-row ${!offer.st ? "is-oos" : ""} ${
                isCheapest ? "is-cheapest" : ""
              } ${isAnchorRow ? "is-anchor-store" : ""}`}
            >
              <div className="offer-left">
                <div className="offer-store-line">
                  <span className={`store-pill ${meta.badgeClass}`}>
                    {meta.label}
                  </span>
                  {isAnchorRow && <span className="anchor-tag">主店</span>}
                  {offer.orig && ORIGIN_META[offer.orig] && (
                    <span
                      className={`mini-origin-tag ${ORIGIN_META[offer.orig].cls}`}
                      title={
                        offer.orig_img
                          ? "由 AI 識別商品包裝圖標示，實際產地請以店舖出貨為準"
                          : "商店商品名稱已明確標示產地"
                      }
                    >
                      {ORIGIN_META[offer.orig].label}
                      {offer.orig_img ? "（依圖）" : ""}
                    </span>
                  )}
                  {isCheapest && <span className="cheapest-tag">最平</span>}
                  {offer.low30 && (
                    <span className="low30-tag" title="過去 30 日追蹤最低價">
                      🔥 30日新低
                    </span>
                  )}
                  {offer.drop > 0 && (
                    <span className="drop-tag" title="較上次追蹤價錢下調">
                      降 £{offer.drop.toFixed(2)}
                    </span>
                  )}
                  {offer.clr && (
                    offer.exp ? (
                      <span
                        className="mini-exp-tag"
                        title="此店標示為已過最佳食用日期（Best Before）"
                      >
                        ⚠️ 已過最佳食用期
                      </span>
                    ) : offer.bbe ? (
                      <span
                        className="mini-bbe-tag"
                        title={`最佳食用日期：${offer.bbe}`}
                      >
                        ⏳ BBE: {offer.bbe}
                      </span>
                    ) : (
                      <span className="mini-clr-tag" title="此店標示為臨期/清貨特價">
                        🏷️ 清貨特價
                      </span>
                    )
                  )}
                </div>
                {isMulti && offer.n && offer.n !== item.name && (
                  <div className="offer-store-name" title={offer.n}>
                    {offer.n}
                  </div>
                )}
              </div>

              <div className="offer-right">
                <div className="price-col">
                  <div className="price-main-row">
                    <span className={`price-now ${offer.sale ? "on-sale" : ""}`}>
                      £{offer.p.toFixed(2)}
                    </span>
                    {offer.sale && (
                      <span className="sale-pct-pill">
                        <Tag size={10} /> -{offer.pct}%
                      </span>
                    )}
                  </div>
                  {offer.sale && offer.rp > offer.p && (
                    <span className="price-was">原價 £{offer.rp.toFixed(2)}</span>
                  )}
                  {(offer.pk || 1) > 1 && offer.up !== undefined && (
                    <span className="price-unit">
                      平均 £{offer.up.toFixed(2)} / {catInfo.unit}
                    </span>
                  )}
                </div>

                <div className="stock-col">
                  {offer.st ? (
                    <span className="stock-pill in-stock">
                      <PackageCheck size={12} /> 有貨
                    </span>
                  ) : (
                    <span className="stock-pill out-stock">
                      <PackageX size={12} /> 缺貨
                    </span>
                  )}
                </div>

                <a
                  href={offer.u || "#"}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="buy-btn"
                  title={`前往 ${meta.label} 購買`}
                >
                  去購買 <ExternalLink size={12} />
                </a>
              </div>
            </div>
          );
        })}
      </div>

      {zoomOpen &&
        item.img &&
        !imgError &&
        createPortal(
          <div
            className="lightbox-backdrop"
            onClick={() => setZoomOpen(false)}
            role="dialog"
            aria-modal="true"
            aria-label={item.name}
          >
            <div
              className="lightbox-content"
              onClick={(e) => e.stopPropagation()}
            >
              <button
                type="button"
                className="lightbox-close"
                onClick={() => setZoomOpen(false)}
                aria-label="關閉放大圖片"
              >
                <X size={20} />
              </button>
              <img
                src={item.img}
                alt={item.name}
                className="lightbox-img"
                onClick={() => setZoomOpen(false)}
                title="點擊圖片或背景關閉"
              />
              <div className="lightbox-caption">
                <div className="lightbox-title">{item.name}</div>
                {item.name_en && (
                  <div className="lightbox-subtitle">{item.name_en}</div>
                )}
              </div>
              <button
                type="button"
                className="lightbox-close-bar"
                onClick={() => setZoomOpen(false)}
              >
                關閉圖片
              </button>
            </div>
          </div>,
          document.body
        )}
    </article>
  );
}
