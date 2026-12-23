import { useEffect, useState } from "react";

/** One ad, product or brand as the admin list returns it. */
interface MadeAd {
  id: number;
  product_name: string;
  headline: string | null;
  language: string;
  status: string;
  approved: boolean;
  has_picture: boolean;
  created_at?: string;
  updated_at: string;
}
interface MadeProduct {
  id: number;
  name: string;
  brand_name: string;
  is_archived: boolean;
  has_photo: boolean;
  created_at: string;
}
interface MadeBrand {
  id: number;
  name: string;
  is_archived: boolean;
  has_logo: boolean;
  created_at: string;
}
interface Made {
  ads: MadeAd[];
  products: MadeProduct[];
  brands: MadeBrand[];
  ad_total: number;
  product_total: number;
  brand_total: number;
}

type Tr = (key: string, vars?: Record<string, string>) => string;

interface Props {
  userId: number;
  /** The admin page's own request helper, so errors and sign-out handling stay in one place. */
  load: (path: string) => Promise<Made>;
  /** Base URL of the API, for the picture links. */
  apiBase: string;
  t: Tr;
  ago: (iso: string) => string;
  /** Full dates for the ad cards ("20 Dec 2026"). */
  fmtDate?: (iso: string) => string;
}

/** What a user has made, on the admin's user page: every ad as a picture card, then products and brands. */
export function AdminContent({ userId, load, apiBase, t, ago, fmtDate = (iso) => iso.slice(0, 10) }: Props) {
  const [made, setMade] = useState<Made | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    setMade(null);
    setFailed(false);
    load("/admin/users/" + userId + "/content")
      .then((m) => live && setMade(m))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
    // `load` is a new function on every render of the page; the user is what matters.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [userId]);

  const more = (shown: number, total: number) =>
    total > shown ? <p className="p-note">{t("p.more", { n: String(shown), total: String(total) })}</p> : null;

  return (
    <section className="made" aria-labelledby="pMade" data-testid="user-content">
      <h3 id="pMade">{t("p.made")}</h3>
      {failed && <p className="p-note">{t("p.madeFail")}</p>}
      {!failed && !made && <p className="p-note">{t("p.loading")}</p>}
      {made && (
        <>
          <h4>{t("p.ads", { n: String(made.ad_total) })}</h4>
          {!made.ads.length && <p className="p-note">{t("p.none")}</p>}
          <ul className="saved-grid" data-testid="user-ads">
            {made.ads.map((a) => {
              const pic = apiBase + "/admin/ads/" + a.id + "/image";
              const made_at = a.created_at || a.updated_at;
              return (
                <li key={a.id} className="saved-card">
                  {a.has_picture ? (
                    <a href={pic} target="_blank" rel="noopener" className="saved-pic">
                      <img src={pic} alt={t("p.adPic", { n: a.headline || a.product_name })} loading="lazy" />
                    </a>
                  ) : (
                    <span className="saved-pic none" aria-hidden="true">
                      {t("p.noPicture")}
                    </span>
                  )}
                  <div className="saved-body">
                    <div className="what">{a.headline || a.product_name}</div>
                    <div className="meta">{a.product_name}</div>
                    <div className="saved-tags">
                      <span className={"badge" + (a.approved ? " ok" : "")}>
                        {a.approved ? t("ad.approvedNow") : t("ad." + a.status)}
                      </span>
                      <span className="badge">{a.language.toUpperCase()}</span>
                    </div>
                    <div className="meta">
                      <time dateTime={made_at}>{t("p.madeOn", { d: fmtDate(made_at) })}</time>
                      {a.updated_at !== made_at ? " · " + t("p.changed", { a: ago(a.updated_at) }) : ""}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
          {more(made.ads.length, made.ad_total)}

          <div className="made-cols">
            <div>
              <h4>{t("p.products", { n: String(made.product_total) })}</h4>
              {!made.products.length && <p className="p-note">{t("p.none")}</p>}
              <ul className="made-list" data-testid="user-products">
                {made.products.map((p) => (
                  <li key={p.id}>
                    <span className="made-pic none" aria-hidden="true"></span>
                    <div>
                      <div className="what">{p.name}</div>
                      <div className="meta">
                        {p.brand_name}
                        {p.is_archived ? " · " + t("p.archived") : ""}
                        {p.has_photo ? "" : " · " + t("p.noPhoto")}
                      </div>
                    </div>
                    <time dateTime={p.created_at}>{ago(p.created_at)}</time>
                  </li>
                ))}
              </ul>
              {more(made.products.length, made.product_total)}
            </div>
            <div>
              <h4>{t("p.brands", { n: String(made.brand_total) })}</h4>
              {!made.brands.length && <p className="p-note">{t("p.none")}</p>}
              <ul className="made-list" data-testid="user-brands">
                {made.brands.map((b) => (
                  <li key={b.id}>
                    <span className="made-pic none" aria-hidden="true"></span>
                    <div>
                      <div className="what">{b.name}</div>
                      <div className="meta">
                        {b.is_archived ? t("p.archived") : t("p.active")}
                        {b.has_logo ? "" : " · " + t("p.noLogo")}
                      </div>
                    </div>
                    <time dateTime={b.created_at}>{ago(b.created_at)}</time>
                  </li>
                ))}
              </ul>
              {more(made.brands.length, made.brand_total)}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
