import React, { useEffect, useState } from "react";
import {
  X,
  ShoppingCart,
  Trash2,
  Plus,
  Minus,
  Trophy,
  Truck,
  AlertCircle,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  MapPin,
} from "lucide-react";
import { REGIONS } from "../utils/shipping.js";

const STORE_BADGE_CLASS = {
  "Wah Nam Hong": "store-wnh",
  "Oriental Mart": "store-om",
  Waso: "store-waso",
  "Starry Mart": "store-sm",
  HiYou: "store-hiyou",
  "Fabulous Store": "store-fb",
  "Korea Foods": "store-kf",
};

export default function BasketDrawer({
  isOpen,
  onClose,
  basketEntries,
  evaluation,
  region,
  onRegionChange,
  onUpdateQty,
  onClearBasket,
}) {
  const [expandedStores, setExpandedStores] = useState({});

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const toggleExpand = (storeId) => {
    setExpandedStores((prev) => ({ ...prev, [storeId]: !prev[storeId] }));
  };

  const bestStore = evaluation.storeSummaries.find((s) => s.isBest);
  const split = evaluation.splitSummary;

  return (
    <div
      className="drawer-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="dialog"
      aria-modal="true"
      aria-label="一籃子格價及湊免運計算機"
    >
      <aside className="drawer-panel">
        <div className="drawer-header">
          <div className="drawer-title-wrap">
            <h2 className="drawer-title">
              <ShoppingCart size={20} /> 一籃子格價 · 湊免運計算機
            </h2>
            <p className="drawer-subtitle">
              比較邊間超市「單店買齊」連埋英國運費最抵買
            </p>
          </div>
          <div className="drawer-header-actions">
            {basketEntries.length > 0 && (
              <button
                type="button"
                className="drawer-clear-btn"
                onClick={onClearBasket}
                title="清空清單"
              >
                <Trash2 size={14} /> 清空
              </button>
            )}
            <button
              type="button"
              className="drawer-close-btn"
              onClick={onClose}
              aria-label="關閉"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="drawer-region-bar">
          <span className="region-label">
            <MapPin size={13} /> 送貨地區（影響 Waso 免運門檻）：
          </span>
          <div className="region-pills">
            {REGIONS.map((r) => (
              <button
                key={r.id}
                type="button"
                className={`region-pill ${region === r.id ? "active" : ""}`}
                onClick={() => onRegionChange(r.id)}
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>

        <div className="drawer-body">
          {basketEntries.length === 0 ? (
            <div className="drawer-empty">
              <ShoppingCart size={36} className="empty-icon" />
              <p>你嘅格價清單暫時係空嘅</p>
              <span>
                喺任何商品卡片按 <strong>「+ 加入清單」</strong>，就會自動幫你計晒
                7 間超市嘅貨價、運費同差幾多免運！
              </span>
            </div>
          ) : (
            <>
              {/* Section 1: 4 Store Comparison */}
              <section className="drawer-section">
                <div className="section-heading">
                  <span>七間店「單店買齊」連運費總計</span>
                  <span className="section-meta">
                    清單共 {evaluation.totalDistinct} 款（{evaluation.totalUnits} 件）
                  </span>
                </div>

                <div className="store-compare-list">
                  {evaluation.storeSummaries.map((st) => {
                    const isExpanded = !!expandedStores[st.storeId];
                    const badgeCls = STORE_BADGE_CLASS[st.storeId] || "";
                    const { shipping } = st;

                    return (
                      <div
                        key={st.storeId}
                        className={`store-compare-card ${st.isBest ? "is-best" : ""} ${
                          st.matchedCount === 0 ? "is-none" : ""
                        }`}
                      >
                        <div className="sc-top-row">
                          <div className="sc-store-info">
                            <span className={`store-pill ${badgeCls}`}>
                              {st.label}
                            </span>
                            {st.isBest && (
                              <span className="best-badge">
                                <Trophy size={11} /> 最抵推薦
                              </span>
                            )}
                            <span
                              className={`cov-pill ${
                                st.isFullCoverage ? "full" : "partial"
                              }`}
                            >
                              {st.isFullCoverage
                                ? `齊貨 ${st.matchedCount}/${st.totalCount}`
                                : `有貨 ${st.matchedCount}/${st.totalCount}`}
                            </span>
                          </div>

                          <div className="sc-total-block">
                            <span className="sc-grand-label">連運費估計</span>
                            <span className="sc-grand-total">
                              £{st.grandTotal.toFixed(2)}
                            </span>
                          </div>
                        </div>

                        <div className="sc-breakdown-row">
                          <span>貨品小計 £{st.subtotal.toFixed(2)}</span>
                          <span>·</span>
                          {st.matchedCount === 0 ? (
                            <span className="ship-muted">無對應有貨商品</span>
                          ) : shipping.underMin ? (
                            <span className="ship-warn">
                              <AlertCircle size={12} /> 未達最低消費 £
                              {shipping.threshold.toFixed(2)}
                            </span>
                          ) : shipping.isFree ? (
                            <span className="ship-free">
                              <Truck size={12} /> 免運費 £0.00
                            </span>
                          ) : (
                            <span className="ship-fee">
                              <Truck size={12} /> 運費約 £{shipping.fee.toFixed(2)}
                            </span>
                          )}
                        </div>

                        {/* Free shipping progress bar */}
                        {st.matchedCount > 0 && !shipping.noFreeThreshold && (
                          <div className="progress-wrap">
                            <div className="progress-track">
                              <div
                                className={`progress-fill ${
                                  shipping.isFree ? "is-free" : ""
                                }`}
                                style={{ width: `${shipping.progressPct}%` }}
                              />
                            </div>
                            <div className="progress-text">
                              {shipping.isFree ? (
                                <span className="text-free">
                                  已達 £{shipping.threshold.toFixed(2)} 免運門檻！
                                </span>
                              ) : shipping.underMin ? (
                                <span className="text-warn">
                                  再湊{" "}
                                  <strong>£{shipping.remaining.toFixed(2)}</strong>{" "}
                                  達最低消費（達標即免運）
                                </span>
                              ) : (
                                <span>
                                  再湊{" "}
                                  <strong>£{shipping.remaining.toFixed(2)}</strong>{" "}
                                  即可免運（門檻 £{shipping.threshold.toFixed(2)}）
                                </span>
                              )}
                            </div>
                          </div>
                        )}

                        <div className="sc-note">{shipping.note}</div>

                        {st.matchedCount > 0 && (
                          <>
                            <button
                              type="button"
                              className="sc-expand-btn"
                              onClick={() => toggleExpand(st.storeId)}
                            >
                              {isExpanded ? (
                                <>
                                  收起貨品明細 <ChevronUp size={14} />
                                </>
                              ) : (
                                <>
                                  查看有貨明細與購買連結（{st.availableLines.length}）{" "}
                                  <ChevronDown size={14} />
                                </>
                              )}
                            </button>

                            {isExpanded && (
                              <div className="sc-lines">
                                {st.availableLines.map(({ item, qty, offer, lineTotal }) => (
                                  <div key={item.id} className="sc-line-item">
                                    <div className="sc-line-name">
                                      <span className="sc-line-qty">{qty}×</span>
                                      <span title={offer.n}>{offer.n}</span>
                                    </div>
                                    <div className="sc-line-right">
                                      <span className="sc-line-price">
                                        £{lineTotal.toFixed(2)}
                                      </span>
                                      <a
                                        href={offer.u || "#"}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="sc-line-link"
                                      >
                                        購買 <ExternalLink size={11} />
                                      </a>
                                    </div>
                                  </div>
                                ))}

                                {(st.oosLines.length > 0 || st.missingLines.length > 0) && (
                                  <div className="sc-missing-box">
                                    未有貨 / 無此貨品：
                                    {[
                                      ...st.oosLines.map((x) => `${x.item.name}（缺貨）`),
                                      ...st.missingLines.map((x) => x.item.name),
                                    ].join("、")}
                                  </div>
                                )}
                              </div>
                            )}
                          </>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>

              {/* Section 2: Split order benchmark */}
              {split && split.storesUsed >= 2 && (
                <section className="split-box">
                  <div className="split-title">
                    💡 如果每件貨「各自揀最平舖」拆成 {split.storesUsed} 間店買：
                  </div>
                  <div className="split-numbers">
                    <span>貨品 £{split.itemsSubtotal.toFixed(2)}</span>
                    <span>+</span>
                    <span>各店運費合計 £{split.totalShipping.toFixed(2)}</span>
                    <span>=</span>
                    <strong>£{split.grandTotal.toFixed(2)}</strong>
                  </div>
                  {split.hasUnderMinStore && (
                    <div className="split-warn">
                      注意：拆單後有部分店舖未達最低消費（如 Waso），實際無法單獨結帳。
                    </div>
                  )}
                  {bestStore &&
                    bestStore.isFullCoverage &&
                    !bestStore.shipping.underMin &&
                    bestStore.grandTotal <= split.grandTotal && (
                      <div className="split-win">
                        ✅ 集中喺 <strong>{bestStore.label}</strong> 一次過買齊，連運費比拆單仲平{" "}
                        <strong>
                          £{(split.grandTotal - bestStore.grandTotal).toFixed(2)}
                        </strong>
                        ！
                      </div>
                    )}
                </section>
              )}

              {/* Section 3: Basket Items Editor */}
              <section className="drawer-section">
                <div className="section-heading">
                  <span>已選貨品明細</span>
                </div>
                <div className="basket-items-list">
                  {basketEntries.map(({ item, qty }) => (
                    <div key={item.id} className="basket-item-row">
                      <div className="bi-info">
                        <div className="bi-name" title={item.name}>
                          {item.name}
                        </div>
                        <div className="bi-meta">
                          {item.size && <span>{item.size} · </span>}
                          <span>
                            {item.offers.filter((o) => o.st).length} 間店有貨
                          </span>
                        </div>
                      </div>
                      <div className="bi-controls">
                        <button
                          type="button"
                          className="qty-btn"
                          onClick={() => onUpdateQty(item.id, qty - 1)}
                          aria-label="減少數量"
                        >
                          <Minus size={13} />
                        </button>
                        <span className="qty-val">{qty}</span>
                        <button
                          type="button"
                          className="qty-btn"
                          onClick={() => onUpdateQty(item.id, qty + 1)}
                          aria-label="增加數量"
                        >
                          <Plus size={13} />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}
        </div>

        <div className="drawer-footer">
          註：運費按英國本土（UK Mainland）常溫乾貨標準估算；急凍冷藏包裝費及超重附加費以各超市結帳頁為準。
        </div>
      </aside>
    </div>
  );
}
