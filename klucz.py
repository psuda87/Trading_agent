"""Szuka powiazan: ksztalt wykresu + stan wskaznikow -> co dzialo sie z kursem przez kolejne sesje.
Uzycie: python klucz.py    Wynik: raporty/klucz.html    (offline, kilka-kilkanascie minut)
Szuka na jednej grupie spolek do 2019 r. Znalezione zasady sprawdza na innych spolkach i na pozniejszych latach.
Nie korzysta z danych sprawdzianu (obce spolki od 2020 r.) ani z sejfu."""
import base64, html, io, sys
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans
import ucz_sie as U

OKNO, KSZTALTOW, ILE, LOSOWAN = 60, 20, 300, 10


def stany(D, km=None):
    """Kazdy wskaznik zamieniamy na 'nisko' i 'wysoko' (skrajne 1/3), a wykres z 60 sesji na jeden z 20 ksztaltow."""
    X, N = D["X"], D["nazwy"]
    B, op = [], []
    for k, n in enumerate(N):
        if n.startswith("ksztalt_"): continue
        for z, t in ((-1, "nisko"), (1, "wysoko")):
            B.append(np.nan_to_num(z * X[:, :, k], nan=-1) > 1 / 6); op.append((n, t))
    c = np.log(D["P"]["adj"].to_numpy()); W = np.full((*c.shape, OKNO), np.nan, np.float32)
    W[OKNO - 1:] = np.lib.stride_tricks.sliding_window_view(c, OKNO, axis=0)
    W -= W.mean(-1, keepdims=True); W /= W.std(-1, keepdims=True) + 1e-9
    ok = np.isfinite(W).all(-1)
    if km is None:
        a, b = D["dni"].searchsorted(U.R.START_NAUKI), D["dni"].searchsorted(U.CW_DO)
        t = np.arange(a, b, 10); w = W[np.ix_(t, D["cw"])]; km = KMeans(KSZTALTOW, n_init=4, random_state=0).fit(w[ok[np.ix_(t, D["cw"])]])
    kl = np.full(ok.shape, -1); kl[ok] = np.concatenate([km.predict(x) for x in np.array_split(W[ok].astype(np.float32), 20)])
    for j in range(KSZTALTOW): B.append(kl == j); op.append((f"wykres_{j + 1}", ""))
    return np.stack(B, -1), op, km.cluster_centers_


def zbior(D, B, H, sp, od, do, los=None):
    """Lista dni co H sesji: (stany spolek, zwrot wzgledem sredniej tego dnia)."""
    a, b = D["dni"].searchsorted(od), min(D["dni"].searchsorted(do), len(D["dni"])) - H - 2; w = []
    for t in range(a, b + 1, H):
        y = D["Y"][H][t, sp]; ok = np.isfinite(y)
        if ok.sum() < 50: continue
        y = np.clip(y[ok], -.4, .4); y = y - y.mean()
        w.append((B[t][sp[ok]].astype(np.float32), los.permutation(y) if los is not None else y))
    return w


def tstat(S, S2, n, dni):
    m = np.divide(S, n, out=np.zeros_like(S), where=n > 0); v = np.divide(S2, n, out=np.zeros_like(S), where=n > 0) - m ** 2
    with np.errstate(all="ignore"): t = m / np.sqrt(np.maximum(v, 1e-12) / np.maximum(n - 1, 1))
    t[n < dni] = 0
    return t, m


def szukaj(Z, op, ile=ILE):
    """Wszystkie dwojki i trojki stanow naraz. Miara: czy srednia przewaga powtarza sie z okresu na okres."""
    s = len(op); prog = max(20, len(Z) // 3); grupa = np.unique([o[0].split("_")[0] if o[0].startswith("wykres") else o[0] for o in op], return_inverse=True)[1]
    wyn, prob = [], 0
    for c in range(-1, s):                                    # c = -1: dwojki
        S = np.zeros((s, s)); S2 = S.copy(); n = S.copy()
        for x, y in Z:
            if c >= 0:
                k = x[:, c] > 0
                if k.sum() < 5: continue
                x, y = x[k], y[k]
            L = x.T @ x; M = np.divide(x.T @ (x * y[:, None]), L, out=np.zeros_like(L), where=L >= 5); j = L >= 5
            S += M; S2 += M * M; n += j
        t, m = tstat(S, S2, n, prog)
        i, j = np.triu_indices(s, 1); k = (grupa[i] != grupa[j]) & ((c < 0) | ((grupa[i] != grupa[c]) & (grupa[j] != grupa[c]) & (i > c)))
        i, j = i[k], j[k]; tt = t[i, j]; prob += int((tt != 0).sum())
        for q in np.argsort(-np.abs(tt))[:200]: wyn.append((abs(tt[q]), tuple(x for x in (c, i[q], j[q]) if x >= 0), float(tt[q]), float(m[i[q], j[q]])))
    wyn.sort(reverse=True); wyb = []
    for _, r, t, m in wyn:                                    # bez prawie identycznych zasad
        if sum(len(set(r) & set(q)) >= 2 for q, _, _ in wyb) < 2: wyb.append((r, t, m))
        if len(wyb) >= ile: break
    return wyb, prob


def sprawdz(Z, r):
    m = [y[k].mean() for x, y in Z if (k := x[:, list(r)].all(1)).sum() >= 5]
    if len(m) < 10: return 0., 0., len(m)
    m = np.array(m); return float(m.mean()), float(m.mean() / (m.std(ddof=1) / len(m) ** .5 + 1e-12)), len(m)


def przebieg(D, B, op, H, los=None):
    p19, p20 = U.CW_DO, pd.Timestamp("2020-01-01"); od = U.R.START_NAUKI; konc = D["dni"][-1]
    zas, prob = szukaj(zbior(D, B, H, D["cw"], od, p19, los), op)
    A, L = zbior(D, B, H, D["spr"], od, p19, los), zbior(D, B, H, D["cw"], p20, konc, los); w = []
    for r, t, m in zas:
        a, l = sprawdz(A, r), sprawdz(L, r); z = np.sign(m)
        w.append(dict(r=r, H=H, t=t, szuk=m, inne=a[0], t_inne=a[1], pozne=l[0], t_pozne=l[1], okr=l[2], ok=bool(z * a[1] > 1.645 and z * l[1] > 1.645)))
    return w, prob


def main():
    print("Wczytuje dane...", flush=True); D = U.przygotuj(); B, op, sr = stany(D); W, info = [], []
    for H in (5, 20, 60):
        w, prob = przebieg(D, B, op, H); los = [sum(x["ok"] for x in przebieg(D, B, op, H, np.random.default_rng(i))[0]) for i in range(LOSOWAN)]
        W += w; info.append((H, prob, len(w), sum(x["ok"] for x in w), float(np.mean(los))))
        print(f"H={H}: polaczen {prob}, najlepszych {len(w)}, potwierdzonych {info[-1][3]}, z przypadku {np.mean(los):.1f}", flush=True)
        x = pd.DataFrame(w); z = np.sign(x["szuk"]); print("   sredni efekt %:", *(round(100 * float((z * x[k]).mean()), 3) for k in ("szuk", "inne", "pozne")), flush=True)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    def rys(j):
        f, a = plt.subplots(figsize=(1.5, .75)); a.plot(sr[j], color="#2a78d6", lw=2); a.axis("off"); b = io.BytesIO(); f.savefig(b, dpi=90, transparent=True); plt.close(f)
        return f'<img alt="kształt {j + 1}" src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}">'
    obraz = {}
    def nazwa(r):
        t, o = [], ""
        for i in r:
            n, s = op[i]
            if n.startswith("wykres_"): j = int(n[7:]) - 1; obraz.setdefault(j, rys(j)); t.append(f"wykres o kształcie {j + 1}"); o = obraz[j]
            else: t.append(f"{U.OPIS[n]}: {s}")
        return html.escape(" + ".join(t)) + (" " + o if o else "")
    pl = lambda v, k=2: f"{100 * v:+.{k}f}%".replace(".", ",").replace("-", "−")
    P = sorted([x for x in W if x["ok"]], key=lambda x: -min(abs(x["t_inne"]), abs(x["t_pozne"])))
    wi = "".join(f"<tr><td>{nazwa(x['r'])}<td>{x['H']} sesji<td>{pl(x['szuk'])}<td>{pl(x['inne'])}<td>{pl(x['pozne'])}</tr>" for x in P[:60])
    ii = "".join(f"<tr><td>{H} sesji<td>{p:,}<td>{n}<td><b>{k}</b><td>{str(round(l, 1)).replace('.', ',')}</tr>".replace(",", " ", str(f'{p:,}').count(",")) for H, p, n, k, l in info)
    (U.K / "raporty").mkdir(exist_ok=True); q = U.K / "raporty" / "klucz.html"
    q.write_text(f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Szukanie klucza</title>
<style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}td,th{{padding:8px 14px 8px 0;border-bottom:1px solid #ddd;text-align:left;vertical-align:middle}}
td:not(:first-child),th{{white-space:nowrap}}td:first-child{{min-width:260px}}img{{vertical-align:middle;height:44px}}</style></head><body><h1>Szukanie klucza</h1>
<p>Program patrzy na fragment wykresu (60 sesji) i stan wskaźników, a potem sprawdza, jak spółka wypadła względem innych. Najlepsze połączenia sprawdza na innych spółkach i na późniejszych latach.</p>
<div><table><tr><th>Co było potem przez<th>Sprawdzone połączenia<th>Najlepsze wzięte do kontroli<th>Potwierdzone w obu kontrolach<th>Tyle samo dałby przypadek</tr>{ii}</table></div>
<p>Porównaj dwie ostatnie kolumny. Przypadek policzono tak samo, ale z losowo pomieszanymi wynikami spółek. Zasady są do siebie podobne, więc nadwyżka może oznaczać jedno powiązanie widziane na wiele sposobów.</p>
<h2>Potwierdzone połączenia ({len(P)})</h2><p>Przewaga względem średniej w podanym czasie. Kupno i sprzedaż kosztują razem ok. 0,4%, więc mniejsze przewagi znikają w kosztach. Minus oznacza spółki gorsze od średniej.</p>
{f'<div><table><tr><th>Połączenie<th>Czas<th>Przy szukaniu<th>Inne spółki<th>Późniejsze lata</tr>{wi}</table></div>' if P else '<p>Brak.</p>'}
<p>To opis przeszłości, nie porada inwestycyjna. Brakuje spółek przejętych i zbankrutowanych.</p></body></html>""", encoding="utf-8")
    print("Raport:", q); pd.DataFrame([{**x, "r": " + ".join(f"{op[i][0]}:{op[i][1]}" for i in x["r"])} for x in W]).to_csv(U.K / "raporty" / "klucz.csv", index=False)
    if "--otworz" in sys.argv:
        import webbrowser; webbrowser.open(q.as_uri())


if __name__ == "__main__":
    main()
