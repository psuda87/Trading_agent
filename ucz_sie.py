"""Agent uczy sie bez przerwy: eksperyment, sprawdzenie, poprawka, nastepny.  Uzycie: python ucz_sie.py [--rundy N]
Dziala offline na danych z dane_usa. Zatrzymanie: zamknij okno. Po ponownym starcie wraca do przerwanej nauki.

Jak unikamy oszukiwania samych siebie:
- CWICZENIA: polowa spolek, lata 2013-2019. Tu agent probuje, co chce. W kazdej rundzie inny losowy podzial spolek.
- SPRAWDZIAN: druga polowa spolek, od 2020 r., pod zmienionymi nazwami. Agent nie uzywa go do wyboru pomyslow. Kazde kolejne podejscie
  ma ostrzejszy prog, wiec szansa, ze przypadek kiedykolwiek zaliczy, wynosi najwyzej ok. 5%.
- SEJF: notowania od 27.12.2024. Ten program odcina je na samym starcie."""
import argparse, base64, concurrent.futures, datetime, hashlib, html, io, json, os, shutil, time
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
from scipy import stats
import ranking as R                                   # blokuje tez siec

K = Path(__file__).parent
N = K / "nauka"
CW_OD, CW_DO = pd.Timestamp("2013-01-01"), pd.Timestamp("2019-12-31")
WATKI = max(1, (os.cpu_count() or 4) // 2)
ROWNOLEGLE = max(1, (os.cpu_count() or 4) - 2)          # tyle prob naraz; dwa watki zostaja dla komputera
OPIS = {"miesiac": "ostatni miesiąc", "polrocze": "ostatnie pół roku", "rok": "trend roczny", "tydzien": "ostatni tydzień", "zmiennosc": "zmienność", "od_szczytu": "odległość od szczytu",
        "od_sredniej_200": "odległość od średniej 200", "obrot": "wzrost obrotów", "rsi_14": "RSI", "macd": "MACD", "bollinger": "wstęga Bollingera", "od_dolka": "odległość od dołka",
        "najlepszy_dzien": "największy skok w miesiącu", "beta": "wrażliwość na rynek", "wahania_teraz": "zmiana zmienności", "zysk_do_ceny": "zysk do ceny", "gotowka_do_ceny": "gotówka do ceny",
        "wzrost_przychodow": "wzrost przychodów", "wzrost_zysku": "wzrost zysku", "zmiana_marzy": "zmiana marży", "reakcja_na_raport": "reakcja na raport", "dni_od_raportu": "dni od raportu",
        "taniej_niz_zwykle": "taniej niż zwykle", "przyspieszenie_zysku": "przyspieszenie zysku", "przyspieszenie_przychodow": "przyspieszenie przychodów", "jakosc_zysku": "gotówka względem zysku",
        "wrazliwosc_vix": "wrażliwość na strach (VIX)", "wrazliwosc_stopy": "wrażliwość na stopy procentowe", "wrazliwosc_dolar": "wrażliwość na dolara",
        "o_vix": "poziom VIX", "o_vix_zmiana": "zmiana VIX", "o_stopy_zmiana": "zmiana stóp procentowych", "o_krzywa": "stopy długie minus krótkie", "o_dolar_zmiana": "zmiana kursu USD/PLN",
        "branza_trend": "trend całej branży", "wzgl_branzy_miesiac": "miesiąc na tle branży", "wzgl_branzy_rok": "rok na tle branży", "tani_w_branzy": "tani na tle branży",
        "plynnosc": "brak płynności", "obroty_usd": "obroty w dolarach", "wielkosc": "wielkość spółki", "wahania_wlasne": "wahania niezależne od rynku", "skosnosc": "skośność zwrotów",
        "odwrocenie_3lata": "trend sprzed 1-3 lat", "sezonowosc": "sezonowość", "ksiega_do_ceny": "wartość księgowa do ceny", "wzrost_aktywow": "wzrost aktywów", "zwrot_z_aktywow": "zwrot z aktywów",
        "marza_brutto": "zysk brutto do aktywów", "dlug": "zadłużenie", "skup_akcji": "skup akcji", "dywidenda": "dywidenda", "inwestycje": "nakłady inwestycyjne", "badania": "wydatki na badania",
        "zmiana_liczby_akcji": "emisja lub umorzenie akcji", "zaskoczenie_zysku": "zmiana zysku w kwartale", "wrazliwosc_ropa": "wrażliwość na ropę",
        "o_kredyt": "strach na rynku obligacji", "o_ropa_zmiana": "zmiana ceny ropy", "o_trend_rynku": "trend rynku", "o_szerokosc": "ile spółek jest w trendzie", "o_rozrzut": "rozrzut wyników spółek",
        "stochastyczny": "oscylator stochastyczny", "adx": "ADX (siła trendu)", "di_roznica": "kierunek trendu (+DI/−DI)", "atr": "ATR", "cci": "CCI", "mfi": "MFI", "obv": "OBV", "cmf": "Chaikin Money Flow",
        "aroon": "Aroon", "ichimoku": "położenie względem chmury Ichimoku", "zloty_krzyz": "średnia 50 względem 200", "srednie_20_50": "średnia 20 względem 50", "wybicie_55": "wybicie z kanału 55 sesji",
        "jakosc_trendu": "równość trendu", "ruch_nocny": "ruch między sesjami", "ruch_dzienny": "ruch w trakcie sesji", "cienie": "przewaga dolnych cieni świec", "formacje_swiec": "formacje świecowe",
        **{f"ksztalt_{k}": f"kształt wykresu, fala {k}" for k in range(1, 7)}, "ksztalt_obrotu": "kształt obrotów",
        "t_ton": "ton konferencji", "t_ton_zmiana": "zmiana tonu konferencji", "t_ton_pytan": "ton odpowiedzi względem prezentacji", "t_niepewnosc": "niepewność na konferencji", "t_niepewnosc_zmiana": "zmiana niepewności",
        "t_zapowiedzi": "podwyżki i obniżki prognoz zarządu", "t_podobienstwo": "czy zarząd mówi to samo co rok temu", "t_dlugosc_zmiana": "zmiana długości konferencji", "t_liczby": "ile liczb podaje zarząd",
        "dyw_do": "ile dni do spodziewanej dywidendy", "dyw_od": "ile dni od dywidendy", "dyw_wzrost": "wzrost dywidendy", "dyw_stopa": "wysokość najbliższej dywidendy", "siec_wykres": "ocena wykresu przez sieć neuronową"}
DZIALANIA = {"razy": "×", "minus": "−", "wieksze": "większe z", "mniejsze": "mniejsze z", "gdy_wysoko": "gdy wysoko", "gdy_nisko": "gdy nisko"}
PROG_DOPUSZCZENIA = .3
# Trzech agentow uczy sie na zmiane. Techniczny widzi kursy, obroty i swiece; fundamentalny raporty, wycene, dywidendy i konferencje; wspolny wszystko.
# Stan calego rynku (o_...) widza wszyscy, zeby porownanie bylo uczciwe.
AGENCI = {"wspolny": ("Wspólny", 2, "#2a78d6"), "techniczny": ("Techniczny", 1, "#eb6834"), "fundamentalny": ("Fundamentalny", 1, "#1baf7a")}        # nazwa, udzial w czasie, kolor
FUNDAMENTY = {"zysk_do_ceny", "gotowka_do_ceny", "wzrost_przychodow", "wzrost_zysku", "zmiana_marzy", "reakcja_na_raport", "dni_od_raportu", "taniej_niz_zwykle", "przyspieszenie_zysku", "przyspieszenie_przychodow",
              "jakosc_zysku", "tani_w_branzy", "wielkosc", "ksiega_do_ceny", "wzrost_aktywow", "zwrot_z_aktywow", "marza_brutto", "dlug", "skup_akcji", "dywidenda", "inwestycje", "badania", "zmiana_liczby_akcji",
              "zaskoczenie_zysku"} | {k for k in OPIS if k.startswith(("t_", "dyw_"))}


def pula(kto, nazwy):
    """Informacje, z ktorych wolno korzystac danemu agentowi."""
    return [k for k in nazwy if kto == "wspolny" or k != "siec_wykres" and (k.startswith("o_") or (k in FUNDAMENTY) == (kto == "fundamentalny"))]


def okroj(g, dozwolone):
    """Pomysl ograniczony do dozwolonych informacji: punkt startu nowego agenta z dotychczasowej nauki."""
    n = json.loads(json.dumps(g)); d = set(dozwolone); n["cechy"] = [c for c in n["cechy"] if c in d]; n["wlasne"] = [w for w in n.get("wlasne", []) if w[1] in d and w[2] in d]; return n


WERSJA = 8
SEJF_OD = pd.Timestamp("2024-12-27")                  # stala data: nowe notowania nie moga przesuwac sejfu do danych do nauki                                            # zmiana danych lub kosztow: mistrz musi obronic sie od nowa


def przygotuj(P=None):
    P = dolacz(P or R.wczytaj())
    return zbuduj({k: v if k == "branza" else v[v.index < SEJF_OD] for k, v in P.items()})        # sejf odcinamy, zanim policzymy cokolwiek


def dolacz(P):
    """Dodatkowe dane z raportow (widoczne od nastepnej sesji po publikacji) i branze."""
    for p in ("otoczenie.csv", "dane_dodatkowe.csv", "sektory.csv", "swiece.parquet", "tekst.csv", "dywidendy.csv"):
        if not (K / p).exists(): raise SystemExit(f"Brak {p}. Uruchom: python pobierz_otoczenie.py, pobierz_wiecej.py, pobierz_swiece.py, pobierz_tekst.py")
    dni, kol = P["close"].index, P["close"].columns
    d = pd.read_csv(K / "dane_dodatkowe.csv", parse_dates=["publikacja"]); P = dict(P)
    lewa = pd.DataFrame({"date": dni.astype("datetime64[ns]")}); d["publikacja"] = d["publikacja"].astype("datetime64[ns]"); w = {}
    for x, g in d.groupby("symbol"):
        w[x] = pd.merge_asof(lewa, g.drop(columns="symbol").sort_values("publikacja"), left_on="date", right_on="publikacja", allow_exact_matches=False)
    for k in d.columns[2:]:
        P[k] = pd.DataFrame({x: (w[x][k].to_numpy() if x in w else np.full(len(dni), np.nan)) for x in kol}, index=dni)
    tx = pd.read_csv(K / "tekst.csv", parse_dates=["publikacja"]); tx["publikacja"] = tx["publikacja"].astype("datetime64[ns]"); w = {}
    for x, g in tx.groupby("symbol"):                                 # wazne od nastepnej sesji, najwyzej przez 130 dni
        w[x] = pd.merge_asof(lewa, g.drop(columns="symbol").sort_values("publikacja"), left_on="date", right_on="publikacja", allow_exact_matches=False, tolerance=pd.Timedelta(days=130))
    for k in tx.columns[2:]:
        P["t_" + k] = pd.DataFrame({x: (w[x][k].to_numpy() if x in w else np.full(len(dni), np.nan)) for x in kol}, index=dni)
    # Dywidendy: spodziewany termin z dat sprzed roku, zeby nie zagladac w przyszlosc.
    dy = pd.read_csv(K / "dywidendy.csv", parse_dates=["date"]); dd = {k: {} for k in ("dyw_do", "dyw_od", "dyw_wzrost", "dyw_kwota_akcja")}; t = dni.to_numpy("datetime64[D]").astype(int)
    for x, g in dy.groupby("symbol"):
        if x not in kol: continue
        e, kw = g["date"].to_numpy("datetime64[D]").astype(int), g["kwota"].to_numpy(); n = len(e); i = np.searchsorted(e, t, side="right") - 1; ma = i >= 0
        od = np.where(ma, t - e[np.maximum(i, 0)], 9999); dd["dyw_od"][x] = np.where(od <= 400, od, np.nan).astype(float)
        j = np.searchsorted(e + 364, t + 1); do = np.where((j < n) & (j <= i), e[np.minimum(j, n - 1)] + 364 - t, 9999); dd["dyw_do"][x] = np.where((od <= 400) & (do <= 370), do, np.nan).astype(float)
        p = np.array([next((kw[q] for q in range(m - 1, -1, -1) if abs(e[m] - e[q] - 364) <= 45), np.nan) for m in range(n)]); dd["dyw_wzrost"][x] = np.where(od <= 400, np.log(kw / p)[np.maximum(i, 0)], np.nan)
        dd["dyw_kwota_akcja"][x] = np.where(od <= 400, kw[np.maximum(i, 0)], 0.)
    for k, v in dd.items(): P[k] = pd.DataFrame({x: v.get(x, np.full(len(dni), np.nan)) for x in kol}, index=dni)
    sw = pd.read_parquet(K / "swiece.parquet"); sw["date"] = pd.to_datetime(sw["date"])
    for k in "ohl": P["s_" + k] = sw.pivot(index="date", columns="symbol", values=k).reindex(index=dni, columns=kol).astype("float64")
    P["siec"] = pd.DataFrame(np.nan, index=dni, columns=kol)               # ocena agenta wykresowego, gdy juz istnieje (wykresy.py)
    if (N / "siec_cecha.npz").exists():
        with np.load(N / "siec_cecha.npz") as z: P["siec"] = pd.DataFrame(z["ocena"].astype(float), index=pd.DatetimeIndex(z["dni"].astype("datetime64[ns]")), columns=z["spolki"].astype(str)).reindex(index=dni, columns=kol).ffill(limit=6)
    sic = pd.read_csv(K / "sektory.csv").set_index("symbol")["sic"].reindex(kol).fillna(0).astype(int)
    g2 = sic // 100; g = g2.where(g2.map(g2.value_counts()) >= 5, 1000 + sic // 1000)          # male branze laczymy w wieksze dzialy
    P["branza"] = pd.DataFrame([g.to_numpy()], index=dni[:1], columns=kol)
    return P


def ukryj(P, rng):
    """Test na slepo: spolki w innej kolejnosci, pod numerami zamiast nazw, z kursem pomnozonym przez losowa liczbe."""
    n = P["close"].shape[1]; kol = rng.permutation(n); skala = np.exp(rng.uniform(-2, 2, n)); nowe = [f"Spolka {i + 1:03d}" for i in range(n)]
    Q = {}
    for k, v in P.items():
        v = v.iloc[:, kol]; v = v * skala if k in ("close", "adj") or k.endswith("_akcja") else v / skala if k in ("volume", "akcje") else v.copy(); v.columns = nowe; Q[k] = v
    return Q, np.argsort(kol)                                           # gdzie trafila spolka o dawnym numerze


def zbuduj(P):
    F = R.cechy(P)
    c = np.log(P["adj"]); r = c.diff(); rynek = r.mean(axis=1); jest = P["close"].notna()
    ep = P["zysk_akcja"] / P["close"]
    X = {"macd": (lambda m: (m - m.ewm(span=9).mean()) / r.rolling(60).std())(c.ewm(span=12).mean() - c.ewm(span=26).mean()),
         "bollinger": (c - c.rolling(20).mean()) / c.rolling(20).std(), "od_dolka": c - c.rolling(252).min(), "najlepszy_dzien": r.rolling(20).max(),
         "beta": r.rolling(120).cov(rynek).div(rynek.rolling(120).var(), axis=0), "wahania_teraz": r.rolling(20).std() / r.rolling(120).std(),
         "taniej_niz_zwykle": ep - ep.rolling(750, min_periods=250).mean(), "przyspieszenie_zysku": P["wzrost_zysku"] - P["wzrost_zysku"].shift(63),
         "przyspieszenie_przychodow": P["wzrost_przychodow"] - P["wzrost_przychodow"].shift(63), "jakosc_zysku": (P["gotowka_akcja"] - P["zysk_akcja"]) / P["close"]}
    F.update({k: v.round(10).where(jest).rank(axis=1, pct=True) - .5 for k, v in X.items()})
    dni = P["close"].index; kol0 = P["close"].columns
    rk = lambda v: v.replace([np.inf, -np.inf], np.nan).round(10).where(jest).rank(axis=1, pct=True).astype("float32") - .5
    # Dodatkowe dane z raportow i branze (dopisane do P w przygotuj, zeby dzialal test na slepo).
    cena, br = P["close"], P["branza"].iloc[0]
    sr = lambda v, f="mean": v.T.groupby(br).transform(f).T                       # srednia lub mediana branzy
    mc, p1, r1 = c - c.shift(20), c.shift(20) - c.shift(126), c.shift(20) - c.shift(252)
    usd = (cena * P["volume"]).rolling(60, min_periods=30).mean(); wl = r.sub(rynek, axis=0)
    F.update({k: rk(v) for k, v in {
        "branza_trend": sr(p1), "wzgl_branzy_miesiac": mc - sr(mc), "wzgl_branzy_rok": r1 - sr(r1), "tani_w_branzy": ep - sr(ep, "median"),
        "plynnosc": r.abs().rolling(60, min_periods=30).mean() / usd, "obroty_usd": usd, "wielkosc": cena * P["akcje"], "wahania_wlasne": wl.rolling(60).std(), "skosnosc": wl.rolling(120).skew(),
        "odwrocenie_3lata": c.shift(252) - c.shift(756), "sezonowosc": sum((wl.fillna(0).cumsum().shift(252 * j - 20) - wl.fillna(0).cumsum().shift(252 * j)) for j in (1, 2, 3)),
        "ksiega_do_ceny": P["ksiega_akcja"] / cena, "wzrost_aktywow": P["wzrost_aktywow"], "zwrot_z_aktywow": P["zwrot_z_aktywow"], "marza_brutto": P["marza_brutto"], "dlug": P["dlug"],
        "skup_akcji": P["skup_akcja"] / cena, "dywidenda": P["dywidenda_akcja"] / cena, "inwestycje": P["inwestycje"], "badania": P["badania_akcja"] / cena,
        "zmiana_liczby_akcji": P["zmiana_akcji"], "zaskoczenie_zysku": P["zaskoczenie_akcja"] / cena}.items()})
    # Wskazniki z pelnych swiec, na kursach skorygowanych o splity i dywidendy.
    a_, vo = P["adj"], P["volume"]; o_, h_, l_ = a_ * P["s_o"], a_ * P["s_h"], a_ * P["s_l"]; pop = a_.shift(1); W = lambda v: v.ewm(alpha=1 / 14, min_periods=14).mean()
    hh, ll = (lambda n: h_.rolling(n).max()), (lambda n: l_.rolling(n).min())
    tr = np.maximum(h_ - l_, np.maximum((h_ - pop).abs(), (l_ - pop).abs())); atr = W(tr); up, dn = (h_.diff() / a_).round(7) * a_, (-l_.diff() / a_).round(7) * a_
    dip, dim = W(up.where((up > dn) & (up > 0), 0.).where(up.notna())) / atr, W(dn.where((dn > up) & (dn > 0), 0.).where(dn.notna())) / atr
    typ = (h_ + l_ + a_) / 3; mf = typ * vo; dt = (typ.diff() / typ).round(7); plus, minus = mf.where(dt > 0, 0.).rolling(14).sum(), mf.where(dt < 0, 0.).rolling(14).sum()
    zakres = (h_ - l_).replace(0, np.nan); clv = ((2 * a_ - h_ - l_) / zakres).fillna(0); sma = lambda n: a_.rolling(n).mean()
    sA, sB = ((hh(9) + ll(9)) / 2 + (hh(26) + ll(26)) / 2).shift(26) / 2, ((hh(52) + ll(52)) / 2).shift(26)
    cz = pd.DataFrame(np.arange(len(c))[:, None].repeat(c.shape[1], 1), index=dni, columns=kol0).astype(float)
    kor = (((c * cz).rolling(60).mean() - c.rolling(60).mean() * cz.rolling(60).mean()) / (c.rolling(60).std(ddof=0) * cz.rolling(60).std(ddof=0)))
    kpr = ((a_ - o_) / a_).round(7); kp1 = kpr.shift(1); dol, gora = ((np.minimum(o_, a_) - l_) / a_).round(7), ((h_ - np.maximum(o_, a_)) / a_).round(7); kad = kpr.abs()
    otw, zam = (o_ / pop - 1).round(7), (a_ / o_.shift(1) - 1).round(7)
    obj = ((kpr > 0) & (kp1 < 0) & (otw <= 0) & (zam >= 0)).astype(float) - ((kpr < 0) & (kp1 > 0) & (otw >= 0) & (zam <= 0)).astype(float)      # objecie hossy / bessy
    mlot = ((dol > 2 * kad) & (gora < kad)).astype(float) - ((gora > 2 * kad) & (dol < kad)).astype(float)                                                         # mlot / spadajaca gwiazda
    pozycja = lambda n: h_.rolling(n).apply(np.argmax, raw=True) - l_.rolling(n).apply(np.argmin, raw=True)
    F.update({k: rk(v) for k, v in {
        "stochastyczny": (a_ - ll(14)) / (hh(14) - ll(14)), "adx": W((dip - dim).abs() / (dip + dim)), "di_roznica": dip - dim, "atr": atr / a_,
        "cci": (typ - typ.rolling(20).mean()) / typ.rolling(20).std(), "mfi": plus / (plus + minus), "obv": (np.sign(r.round(7)) * vo).rolling(20).sum() / vo.rolling(20).sum(),
        "cmf": (clv * vo).rolling(20).sum() / vo.rolling(20).sum(), "aroon": pozycja(25), "ichimoku": (a_ - np.maximum(sA, sB)) / atr, "zloty_krzyz": sma(50) / sma(200), "srednie_20_50": sma(20) / sma(50),
        "wybicie_55": (a_ - hh(55).shift(1)) / atr, "jakosc_trendu": kor, "ruch_nocny": np.log(o_ / pop).rolling(60, min_periods=40).sum(), "ruch_dzienny": np.log(a_ / o_).rolling(60, min_periods=40).sum(),
        "cienie": ((dol - gora) * a_ / zakres).fillna(0).rolling(10).mean(), "formacje_swiec": (obj + mlot).rolling(5).sum()}.items()})
    # Ksztalt ostatnich 60 sesji rozlozony na fale: 1 = ogolny kierunek, 2 = luk (dno lub szczyt), dalej coraz drobniejsze.
    fale = np.cos(np.pi * np.arange(1, 7)[:, None] * (np.arange(60) + .5) / 60)
    def fala(v, k):
        z = np.full(v.shape, np.nan); z[59:] = np.lib.stride_tricks.sliding_window_view(v.to_numpy(), 60, axis=0) @ fale[k - 1]
        return pd.DataFrame(z, index=dni, columns=kol0) / v.rolling(60).std()
    F.update({f"ksztalt_{k}": rk(fala(c, k)) for k in range(1, 7)}); F["ksztalt_obrotu"] = rk(fala(np.log(vo.where(vo > 0).ffill(limit=5)), 1))
    F.update({k: rk(P[k]) for k in OPIS if k.startswith(("t_", "dyw_")) and k != "dyw_stopa"}); F["siec_wykres"] = rk(P["siec"]); F["dyw_stopa"] = rk(P["dyw_kwota_akcja"] / cena.rolling(60, min_periods=30).mean())
    # Otoczenie rynku, opoznione o sesje, bo dane z danego dnia sa publikowane pozniej.
    E = pd.read_csv(K / "otoczenie.csv", parse_dates=["date"]).set_index("date").ffill(limit=7).reindex(dni.union(pd.date_range(dni[0], dni[-1]))).ffill(limit=7).reindex(dni).shift(1)
    lv, st, us, rp = np.log(E["vix"]), E["r10"], np.log(E["usdpln"]), np.log(E["ropa"].clip(lower=5))
    for k, z in (("wrazliwosc_vix", lv.diff()), ("wrazliwosc_stopy", st.diff()), ("wrazliwosc_dolar", us.diff()), ("wrazliwosc_ropa", rp.diff())):
        rr = r.shift(1); F[k] = rk(rr.rolling(250, min_periods=120).cov(z).div(z.rolling(250, min_periods=120).var(), axis=0))
    # Te wartosci sa jednakowe dla wszystkich spolek: mowia modelowi, jaki jest rynek, a nie ktora spolka lepsza.
    cr = rynek.fillna(0).cumsum()
    for k, z in (("o_vix", lv), ("o_vix_zmiana", lv - lv.shift(20)), ("o_stopy_zmiana", st - st.shift(60)), ("o_krzywa", E["r10"] - E["r2"]), ("o_dolar_zmiana", us - us.shift(60)),
                 ("o_kredyt", E["kredyt"]), ("o_ropa_zmiana", rp - rp.shift(60)), ("o_trend_rynku", cr - cr.shift(200)), ("o_szerokosc", (c > c.rolling(200).mean()).where(jest).mean(axis=1)),
                 ("o_rozrzut", mc.std(axis=1))):
        q = z.round(10).rolling(750, min_periods=250).rank(pct=True) - .5
        F[k] = pd.DataFrame(np.repeat(q.to_numpy()[:, None], c.shape[1], 1), index=dni, columns=kol0)
    koszt = (R.KOSZT * (E["vix"] / 20).clip(1, 3)).fillna(R.KOSZT).to_numpy()      # nerwowy rynek = szerszy spread i wiekszy poslizg
    nazwy = list(OPIS); X = np.empty((*c.shape, len(nazwy)), np.float16)       # miejsce w rankingu: polowa precyzji wystarcza, a pamieci idzie 4 razy mniej
    for i, k in enumerate(nazwy): X[..., i] = F.pop(k).to_numpy()
    sp = np.array(P["close"].columns)
    # Staly podzial spolek: raz przypisana nigdy nie zmienia grupy, nowe trafiaja do grup wedlug skrotu nazwy.
    stary = dict(pd.read_csv(K / "podzial.csv", keep_default_na=False).itertuples(index=False))
    cwicz = np.array([stary.get(x, "cwiczenia" if hashlib.md5(x.encode()).digest()[0] % 2 else "sprawdzian") == "cwiczenia" for x in sp])
    return dict(dni=P["close"].index, X=X, nazwy=nazwy, puste=() if P["siec"].notna().any(axis=None) else ("siec_wykres",), **wyniki(P),
                cw=np.flatnonzero(cwicz), spr=np.flatnonzero(~cwicz), spolki=sp, P=P, koszt=koszt)


def wyniki(P):
    """Zwrot od zamkniecia t+1 do zamkniecia t+H+1. Gdy notowania urywaja sie po zakupie, liczymy ostatni znany kurs
    (przejecie, wycofanie). Brak kursu wejscia = zlecenie niezrealizowane (NaN), a nie ciche zastapienie inna spolka."""
    a = P["adj"]; ost = a.ffill(); wej = a.shift(-1); Y = {}
    for h in (5, 20, 60): Y[h] = (ost.shift(-h - 1) / wej - 1).to_numpy()
    return dict(Y=Y, jest=P["close"].notna().to_numpy())


def ranga(y):
    """Miejsce wsrod spolek uzytych do nauki, osobno dla kazdego dnia: obce spolki nie wplywaja na cel."""
    return (pd.DataFrame(y).rank(axis=1, pct=True) - .5).to_numpy(np.float32)


def wzor(rng, nazwy):
    """Wlasny wskaznik agenta: dzialanie na dwoch informacjach, np. trend roczny x poziom VIX."""
    a, b = rng.choice(nazwy, 2, replace=False); return [str(rng.choice(list(DZIALANIA))), str(a), str(b)]


def kolumny(nazwy, X, g):
    """Wybrane informacje plus wskazniki wymyslone przez agenta. X: tablica [..., wszystkie informacje]."""
    nr = {n: i for i, n in enumerate(nazwy)}; w = [X[..., nr[c]].astype(np.float32) for c in g["cechy"]]
    for op, a, b in g.get("wlasne", []):
        x, y = X[..., nr[a]].astype(np.float32), X[..., nr[b]].astype(np.float32)
        w.append(4 * x * y if op == "razy" else x - y if op == "minus" else np.maximum(x, y) if op == "wieksze" else np.minimum(x, y) if op == "mniejsze"
                 else np.where(np.isnan(y), np.nan, x * (y > 0)) if op == "gdy_wysoko" else np.where(np.isnan(y), np.nan, x * (y < 0)))
    return np.stack(w, -1).astype(np.float32)


def losowy(rng, nazwy):
    return dict(cechy=sorted(rng.choice(nazwy, int(rng.integers(3, 17)), replace=False).tolist()), H=int(rng.choice([5, 20, 60])),
                model=str(rng.choice(["liniowy", "drzewa"])), lata=int(rng.choice([3, 5, 99])), hamulec=float(rng.choice([.01, .1, 1.])),
                liscie=int(rng.choice([4, 8, 16])), drzewa=int(rng.choice([60, 150, 300])), bufor=int(rng.integers(0, 2)), wlasne=[wzor(rng, nazwy) for _ in range(int(rng.integers(0, 5)))])


def zmien(g, rng, nazwy):
    """Poprawka mistrza: jedna lub dwie zmiany."""
    n = json.loads(json.dumps(g)); swiezy = losowy(rng, nazwy)
    for _ in range(int(rng.integers(1, 3))):
        co = rng.choice(["dodaj", "usun", "zamien", "param", "wzor"], p=[.2, .25, .15, .15, .25]); poza = [x for x in nazwy if x not in n["cechy"]]
        if co in ("usun", "zamien") and len(n["cechy"]) > 2: n["cechy"].remove(rng.choice(n["cechy"]))
        if co in ("dodaj", "zamien") and poza: n["cechy"].append(str(rng.choice(poza)))
        if co == "wzor":
            q = n.setdefault("wlasne", []); jak = rng.random()
            if q and jak < .4: q.pop(int(rng.integers(len(q))))
            elif q and jak < .7: q[int(rng.integers(len(q)))][int(rng.integers(1, 3))] = str(rng.choice(nazwy))
            elif len(q) < 8: q.append(wzor(rng, n["cechy"] if rng.random() < .3 and len(n["cechy"]) > 1 else nazwy))
        if co == "param":
            p = str(rng.choice(["H", "model", "lata", "hamulec", "bufor"] + (["liscie", "drzewa"] if n["model"] == "drzewa" else []))); n[p] = swiezy[p]
    n["cechy"] = sorted(n["cechy"])
    return n


def istotne(g):
    """Pomysl bez ustawien, ktorych dany model nie uzywa: liczba drzew nic nie zmienia w modelu liniowym."""
    x = {k: v for k, v in g.items() if g["model"] != "liniowy" or k not in ("liscie", "drzewa")}; x["wlasne"] = sorted(g.get("wlasne", [])); x["bufor"] = g.get("bufor", 0); return json.dumps(x, sort_keys=True)


def skrzyzuj(a, b, rng):
    """Laczy dwa zapamietane pomysly: czesc informacji z jednego, czesc z drugiego."""
    n = json.loads(json.dumps(a)); c = sorted({*a["cechy"], *b["cechy"]}); w = a.get("wlasne", []) + b.get("wlasne", [])
    ile = min(len(c), max(3, int(rng.integers(min(len(a["cechy"]), len(b["cechy"])), len(a["cechy"]) + len(b["cechy"]) + 1)), ), 17)
    n["cechy"] = sorted(rng.choice(c, ile, replace=False).tolist())
    n["wlasne"] = [w[i] for i in sorted(rng.choice(len(w), min(len(w), int(rng.integers(0, 7))), replace=False))] if w else []
    for p in ("H", "model", "lata", "hamulec", "liscie", "drzewa", "bufor"):
        if rng.random() < .5: n[p] = b.get(p, n.get(p))
    return n


def zapamietaj(d, M):
    """Galeria: 20 najlepszych pomyslow, ktore obronily sie co najmniej 8 razy."""
    if not M or len(M["oceny"]) < 8: return
    G = [x for x in d.setdefault("galeria", []) if x["g"] != M["g"]]
    G.append(dict(g=M["g"], ocena=float(np.mean(M["oceny"])), prob=len(M["oceny"]), runda=M["od"], wersja=WERSJA))
    d["galeria"] = sorted(G, key=lambda x: (x["wersja"] != WERSJA, -x["ocena"]))[:20]        # oceny ze starych wersji maja inna skale


def przebieg(D, g, ucz, test, od, do, T=None, zamroz=None, przesun=0, slad=None, watki=None):
    """T: osobne dane do sprawdzenia (np. z ukrytymi nazwami). zamroz: ucz tylko do tej daty, a potem niczego nie zmieniaj.
    Uczy na spolkach `ucz`, sprawdza na `test`; co rok nowy trening, tylko na znanej wtedy przeszlosci."""
    H, k = g["H"], len(g["cechy"]) + len(g.get("wlasne", []))
    uz = sorted({*g["cechy"], *[x for w in g.get("wlasne", []) for x in w[1:]]}); nr = [D["nazwy"].index(x) for x in uz]
    n = len(D["dni"]); a, b = D["dni"].searchsorted(od), D["dni"].searchsorted(do, side="right") - 1 - H - 1        # wyjscie z ostatniej pozycji musi zmiescic sie w okresie
    testy = np.arange(a + przesun, b + 1, H); T = T or D
    if not len(testy): return np.array([]), np.array([])
    pierwszy = D["dni"].searchsorted(R.START_NAUKI); ic, nad, poprz = [], [], {}
    blok = max(1, 252 // H)
    for i in range(0, len(testy), blok):
        t = np.arange(max(pierwszy, testy[i] - 252 * g["lata"]), testy[i] - H, 5)      # wynik kazdego przykladu juz znany
        if zamroz is not None: t = np.arange(max(pierwszy, zamroz - 252 * g["lata"]), zamroz - H, 5)
        B = testy[i:i + blok]
        if g["model"] != "siec":
            X, y = kolumny(uz, D["X"][np.ix_(t, ucz, nr)], g).reshape(-1, k), ranga(D["Y"][H][np.ix_(t, ucz)]).ravel()
            ok = np.isfinite(y); X, y = X[ok], y[ok]; Xt = kolumny(uz, T["X"][np.ix_(B, test, nr)], g).reshape(-1, k)
        if g["model"] == "siec": p = D["siec"](D, g, t, ucz, T, B, test)       # wykresy.py: uczy sie na dniach t, ocenia dni B
        elif g["model"] == "liniowy":
            X0 = np.nan_to_num(X); w = np.linalg.solve(X0.T @ X0 + g["hamulec"] * len(X0) * .083 * np.eye(k), X0.T @ y); p = np.nan_to_num(Xt) @ w
        else:
            m = lgb.LGBMRegressor(n_estimators=g["drzewa"], learning_rate=.03, num_leaves=g["liscie"], min_child_samples=300, subsample=.7, subsample_freq=1, colsample_bytree=.7,
                                  reg_lambda=100 * g["hamulec"], random_state=0, n_jobs=watki or WATKI, verbose=-1).fit(X, y); p = m.predict(Xt)
        for j, q in zip(B, p.reshape(len(B), -1)):
            s = np.flatnonzero(T["jest"][j, test]); z = T["Y"][H][j, test]      # kandydaci: tylko to, co wiadomo w dniu decyzji
            if len(s) < 10 or np.ptp(q[s]) == 0: ic.append(0.); nad.append(-2 * T["koszt"][j]); continue       # brak wskazania to nie wynik
            kolej = s[np.argsort(-q[s], kind="stable")]; ile = max(1, len(s) // 5); top = kolej[:ile]
            if g.get("bufor") and poprz:                     # nie sprzedawaj od razu: zostaw spolke, dopoki jest w lepszych 40%
                zost = [u for u in kolej[:2 * ile] if int(u) in poprz][:ile]; mam = set(zost); top = np.array(zost + [u for u in kolej if u not in mam][:ile - len(zost)])
            nowe = {int(u): 1 / len(top) for u in top}
            obrot = sum(abs(nowe.get(u, 0) - poprz.get(u, 0)) for u in {*nowe, *poprz}); poprz = nowe
            if slad is not None: slad[int(j)] = dict(sklad=top.copy(), koszyk=s.copy(), ocena=q.copy())
            # Dopiero teraz rozliczenie. Niezrealizowane zlecenie = gotowka, czyli zwrot 0.
            f = s[np.isfinite(z[s])]; z0 = np.nan_to_num(z)
            ic.append(np.corrcoef(stats.rankdata(q[f]), stats.rankdata(z[f]))[0, 1] if len(f) >= 10 and np.ptp(q[f]) > 0 and np.ptp(z[f]) > 0 else 0.)
            nad.append(z0[top].mean() - T["koszt"][j] * obrot - z0[s].mean())
    return np.array(ic), np.array(nad)


PULA = concurrent.futures.ThreadPoolExecutor(ROWNOLEGLE)


def ocen_wiele(D, zadania):
    """Kilka prob naraz, po jednym watku na kazda. Drzewa licza sie poza Pythonem, wiec zwykle watki wystarcza, a dane sa w pamieci raz.
    Wyniki sa takie same jak przy liczeniu po kolei."""
    return [zlicz(g, [f.result() for f in p]) for g, p in [(g, [PULA.submit(przebieg, D, g, u, t, CW_OD, CW_DO, przesun=s, watki=1) for u, t, s in polowki(D, g, ziarno)]) for g, ziarno in zadania]]


def polowki(D, g, ziarno):
    rng = np.random.default_rng(ziarno); kol = rng.permutation(D["cw"]); start = int(rng.integers(0, g["H"])); pol = len(kol) // 2
    return [(np.sort(kol[:pol]), np.sort(kol[pol:]), start), (np.sort(kol[pol:]), np.sort(kol[:pol]), start)]


def ocen(D, g, ziarno):
    """Cwiczenia na losowym podziale spolek i od losowego dnia startu, zeby nie dalo sie wykuc konkretnych dat.
    Ocena: srednia roczna przewaga po kosztach w stosunku do wahan, minus kara za nierowne lata."""
    return zlicz(g, [przebieg(D, g, u, t, CW_OD, CW_DO, przesun=s) for u, t, s in polowki(D, g, ziarno)])


def zlicz(g, wyniki):
    ic, nad = np.mean([a for a, _ in wyniki], 0), np.mean([b for _, b in wyniki], 0); rok = 252 / g["H"]
    lata = np.array([x.mean() for x in np.array_split(nad, 7)]) / (nad.std() + 1e-9) * rok ** .5
    return dict(ic=float(ic.mean()), przewaga=float(nad.mean() * rok * 100), ocena=float(lata.mean() - .5 * lata.std()))


def p_hac(x, opoznienia=3):
    """Jednostronny test sredniej > 0, gdy sasiednie okresy sa do siebie podobne (Newey-West). Liczba opoznien ustalona z gory."""
    x = np.asarray(x, float); n = len(x); e = x - x.mean(); v = e @ e / n + 2 * sum((1 - k / (opoznienia + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, opoznienia + 1))
    return float(stats.t.sf(x.mean() / np.sqrt(v / (n - 1)), n - 1)) if v > 0 else 1.


def nastepny_numer(kat, co_najmniej):
    """Kolejny numer podejscia do sprawdzianu, wspolny dla wszystkich agentow, takze gdy pracuja jednoczesnie w osobnych programach.
    Numer raz wydany nie wraca, nawet gdy sprawdzian sie nie dokonczy: to tylko zaostrza prog."""
    zamek, p = kat / "numer.lock", kat / "numery.json"
    for _ in range(600):
        try: os.close(os.open(zamek, os.O_CREAT | os.O_EXCL)); break
        except (FileExistsError, PermissionError):
            try:
                if time.time() - zamek.stat().st_mtime > 60: zamek.unlink(missing_ok=True)       # zostal po przerwanym programie
            except OSError: pass
            time.sleep(.1)
    else: raise RuntimeError("Nie moge nadac numeru sprawdzianu.")
    try:
        n = max(json.loads(p.read_text())["ostatni"] if p.exists() else 0, co_najmniej) + 1; t = p.with_suffix(".tmp"); t.write_text(json.dumps(dict(ostatni=n))); os.replace(t, p); return n
    finally: zamek.unlink(missing_ok=True)


def sprawdzian(D, g, ktory):
    """Obce spolki, pozniejsze lata, ukryte nazwy i przeskalowane kursy. Dla porownania: spolki i lata, na ktorych sie uczyl."""
    Q, gdzie = ukryj(D["P"], np.random.default_rng([11, ktory])); T = zbuduj(Q)
    ic, nad = przebieg(D, g, D["cw"], gdzie[D["spr"]], pd.Timestamp("2020-01-01"), D["dni"][-1], T=T)
    znane, _ = przebieg(D, g, D["cw"], D["cw"], CW_OD, CW_DO, zamroz=D["dni"].searchsorted(CW_DO))
    # Trafnosc ORAZ przewaga po kosztach, w obu testach: zwyklym i uwzgledniajacym podobienstwo sasiednich okresow. Moze byc tylko ostrzej.
    p = max(max(float(stats.ttest_1samp(x, 0, alternative="greater").pvalue), p_hac(x)) for x in (ic, nad))
    prog = .05 / (ktory * (ktory + 1))
    return dict(ktory=ktory, ic=float(ic.mean()), ic_znane=float(znane.mean()), przewaga=float(nad.mean() * 252 / g["H"] * 100), okresow=len(ic), p=p, prog=prog, zdany=bool(p < prog), test="t+hac3", serie=[np.round(ic, 4).tolist(), np.round(nad, 5).tolist()])


def nie_usypiaj():
    """Prosi Windows, zeby nie usypial komputera, dopoki ten program dziala. Ekran moze zgasnac, ustawienia sie nie zmieniaja."""
    if os.name != "nt": return
    import ctypes
    ok = ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000000 | 0x00000001))     # CONTINUOUS | SYSTEM_REQUIRED
    print("Komputer nie usnie, dopoki trwa nauka." if ok else "UWAGA: nie udalo sie zablokowac usypiania.", flush=True)
    (N / "nie_usypiaj.txt").write_text(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {'ok' if ok else 'blad'}")


class Stan:
    def __init__(s, kat):
        s.kat = kat; kat.mkdir(exist_ok=True); s.p = kat / "stan.json"
        s.d = json.loads(s.p.read_text(encoding="utf-8")) if s.p.exists() else dict(runda=0, proby=0, sekundy=0, mistrz=None, historia=[], sprawdziany=[], ostatnie=[], cechy={}, zdany=None)
        if s.d.get("wersja") != WERSJA:                       # inne warunki: historia i licznik sprawdzianow zostaja, zaliczenie trzeba zdobyc od nowa
            if s.p.exists(): shutil.copy(s.p, kat / f"stan_wersja{s.d.get('wersja', 0)}.json")
            if s.d.get("zdany"): s.d.setdefault("dawne_zaliczenia", []).append(s.d["zdany"])
            s.d.update(wersja=WERSJA, cechy={}, zdany=None)
            for A in (s.d, *s.d.get("agenci", {}).values()):
                A["cechy"] = {}
                if A["mistrz"]: A["mistrz"].update(oceny=[], od=s.d["runda"], obrony=0, sprawdzony=False)
        if "agenci" not in s.d:                               # dotychczasowa nauka zostaje w calosci u agenta wspolnego
            if s.p.exists(): shutil.copy(s.p, kat / "stan_przed_trzema_agentami.json")
            s.d["agenci"] = {k: dict(mistrz=None, historia=[], ostatnie=[], cechy={}, galeria=[]) for k in AGENCI if k != "wspolny"}
            s.d["licznik"] = {k: dict(rundy=s.d["runda"] * (k == "wspolny"), proby=s.d["proby"] * (k == "wspolny"), czas=0.) for k in AGENCI}
            if s.d["mistrz"]: s.d["mistrz"]["obrony"] = s.d["runda"] - s.d["mistrz"]["od"]
    def zapisz(s):
        t = s.p.with_suffix(".tmp"); t.write_text(json.dumps(s.d, ensure_ascii=False), encoding="utf-8"); os.replace(t, s.p)


def runda(D, S, ile=6):
    """Jedna runda jednego agenta. Kolejnosc wedlug zuzytego czasu, wiec udzialy z AGENCI dotycza czasu, a nie liczby rund."""
    c = S.d; L = c["licznik"]; kto = min(AGENCI, key=lambda k: L[k]["czas"] / AGENCI[k][1]); d = c if kto == "wspolny" else c["agenci"][kto]; nazwy = [k for k in pula(kto, D["nazwy"]) if k not in D.get("puste", ())]
    c["runda"] += 1; r = c["runda"]; rng = np.random.default_rng([7, r]); t0 = time.time(); L[kto]["rundy"] += 1; c["kto"] = kto; p0 = c["proby"]
    G = [x for x in d.get("galeria", [])]
    if kto == "wspolny": G += [x for a in c["agenci"].values() for x in a["galeria"][:5] if x["wersja"] == WERSJA]        # wspolny uczy sie tez od dwoch pozostalych
    pamiec = G
    if d["mistrz"] is None:
        start = [okroj(x["g"], nazwy) for x in c.get("galeria", [])] if not d["historia"] else []; start = [g for g in start if len(g["cechy"]) >= 3]
        if start: g = start[0]
        elif len(G) >= 2 and rng.random() < .6: i, j = rng.choice(len(G), 2, replace=False); g = skrzyzuj(G[i]["g"], G[j]["g"], rng)       # nowy start z tego, co juz umie
        else: g = losowy(rng, nazwy)
        d["mistrz"] = dict(g=g, oceny=[], od=r, obrony=0, sprawdzony=False)
    else: d["mistrz"]["obrony"] += 1
    M = d["mistrz"]; pomysly, byly = [], {istotne(M["g"])}
    for i in range(ile):
        nowy = i >= ile - 2; G = [x["g"] for x in pamiec if x["g"] != M["g"]]; rodzaj = "nowy pomysł" if nowy else "poprawka"
        g = losowy(rng, nazwy) if nowy else zmien(M["g"], rng, nazwy)
        if G and i in (3, 4): g = skrzyzuj(M["g"], G[int(rng.integers(len(G)))], rng); rodzaj = "połączenie"
        if istotne(g) in byly: continue                       # to samo w innym zapisie: szkoda czasu
        byly.add(istotne(g))
        pomysly.append((g, rodzaj))
    m, *oceny = ocen_wiele(D, [(g, r) for g in [M["g"]] + [g for g, _ in pomysly]]); M["oceny"].append(m["ocena"]); pr = []        # mistrz broni tytulu na nowym podziale spolek
    for (g, rodzaj), w in zip(pomysly, oceny):
        c["proby"] += 1; pr.append((w["ocena"], g, w))
        for k in g["cechy"]:
            x = d["cechy"].setdefault(k, [0, 0.]); x[0] += 1; x[1] += w["ocena"]
        d["ostatnie"] = ([dict(runda=r, g=g, **w, rodzaj=rodzaj, lepszy=w["ocena"] > m["ocena"])] + d["ostatnie"])[:12]
    naj = max(pr, key=lambda x: x[0], default=None); zmiana = False
    if naj and naj[0] > m["ocena"] + .05:                    # rewanz na trzech innych podzialach, bo raz mogl miec szczescie
        z = [10**6 + 3 * r + i for i in range(3)]; o = [w["ocena"] for w in ocen_wiele(D, [(g, i) for g in (naj[1], M["g"]) for i in z])]; a, b = o[:3], o[3:]; c["proby"] += 1
        if min(np.subtract(a, b)) > 0:
            zapamietaj(d, M); d["mistrz"] = M = dict(g=naj[1], oceny=a, od=r, obrony=0, sprawdzony=False); zmiana = True
    d["historia"].append([r, round(float(np.mean(M["oceny"])), 3), int(zmiana)])
    # Do sprawdzianu idzie tylko mistrz, ktory obronil sie 30 razy, ma wyrazna przewage i jest lepszy od wszystkich,
    # ktorzy juz podchodzili: kazde podejscie zaostrza prog, wiec szkoda je marnowac.
    # Licznik podejsc jest wspolny dla wszystkich agentow, wiec trzech agentow nie zwieksza szansy na przypadkowe zaliczenie.
    rekord = max([w["cwiczenia"] for w in c["sprawdziany"] if w.get("wersja") == WERSJA and w.get("agent", "wspolny") == kto], default=PROG_DOPUSZCZENIA)
    if not M["sprawdzony"] and M["obrony"] >= 30 and np.mean(M["oceny"]) > rekord + .05:
        w = sprawdzian(D, M["g"], nastepny_numer(S.kat, len(c["sprawdziany"]))); M["sprawdzony"] = True
        c["sprawdziany"].append(dict(w, agent=kto, runda=r, wersja=WERSJA, g=M["g"], kiedy=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), cwiczenia=float(np.mean(M["oceny"]))))
        if w["zdany"] and not c["zdany"]: c["zdany"] = c["sprawdziany"][-1]
    # Po 60 rundach bez poprawy zaczynamy od zupelnie nowego pomyslu; stary zostaje w historii.
    if M["obrony"] >= 60 and (M["sprawdzony"] or np.mean(M["oceny"]) <= rekord + .05): zapamietaj(d, M); d["mistrz"] = None
    t = time.time() - t0; c["sekundy"] += t; L[kto]["czas"] += t; L[kto]["proby"] += c["proby"] - p0
    return m, zmiana


def NAZWA(k): return "Wykresowy" if k == "wykresowy" else AGENCI[k][0]


def slowa(g):
    if g["model"] == "siec": return g["opis"]
    m = "model liniowy" if g["model"] == "liniowy" else f"{g['drzewa']} drzew decyzyjnych"
    return f"{m}, trzyma spółki {g['H']} sesji{', wymienia je ostrożnie' if g.get('bufor') else ''}, uczy się na {'całej historii' if g['lata'] == 99 else str(g['lata']) + ' latach'}: " + ", ".join(OPIS[c] for c in g["cechy"]) + ("; własne wskaźniki: " + ", ".join(f"({OPIS[x]} {DZIALANIA[o]} {OPIS[y]})" if o in ("razy", "minus") else f"({DZIALANIA[o]}: {OPIS[x]}, {OPIS[y]})" if o in ("wieksze", "mniejsze") else f"({OPIS[x]}, {DZIALANIA[o]}: {OPIS[y]})" for o, x, y in g["wlasne"]) if g.get("wlasne") else "")


def strona(S, D, odswiez=True):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    d, e = S.d, html.escape; pl = lambda v, n=1: f"{v:+.{n}f}".replace(".", ",").replace("-", "−")
    kto = {k: d if k == "wspolny" else d["agenci"][k] for k in AGENCI}; fig, ax = plt.subplots(figsize=(11, 3.4))
    for k, A in kto.items():                                  # wygladzone: srednia z 5 ostatnich rund danego agenta
        h = np.array(A["historia"], float).reshape(-1, 3)[-1500:]
        if len(h): ax.step(h[:, 0], pd.Series(h[:, 1]).rolling(5, min_periods=1).mean(), where="post", color=AGENCI[k][2], lw=2, label=AGENCI[k][0])
    ax.legend(frameon=False, ncol=3, loc="lower left", bbox_to_anchor=(0, 1))
    ax.axhline(0, color="#777", lw=.8); ax.set_xlabel("Runda (ostatnie 1500 każdego agenta)"); ax.set_ylabel("Ocena mistrza"); ax.spines[["top", "right"]].set_visible(False); ax.grid(alpha=.2); fig.tight_layout()
    f = io.BytesIO(); fig.savefig(f, dpi=100); plt.close(fig)
    pw = N / "wykresy.json"; W = json.loads(pw.read_text(encoding="utf-8")) if S.kat == N and pw.exists() else None        # agent wykresowy pracuje osobno, na karcie
    sp = sorted(d["sprawdziany"] + (W["sprawdziany"] if W else []), key=lambda w: w["ktory"]); najl = lambda A: max([x for x in A.get("galeria", []) if x["wersja"] == WERSJA], key=lambda x: x["ocena"], default=None)
    zd = next((w for w in sp if w["zdany"]), None)
    if zd: st = f"<b>Agent zdał sprawdzian ({NAZWA(zd.get('agent', 'wspolny')).lower()}).</b> Następny krok to test na sejfie i prognozy na papierze, jeszcze nie prawdziwe pieniądze. Napisz do Claude."
    elif sp: st = f"Podejścia do sprawdzianu: {len(sp)}, zdane: {sum(w['zdany'] for w in sp)} (w obecnej wersji {WERSJA}: {sum(w.get('wersja') == WERSJA for w in sp)} podejść). Agent szuka dalej."
    else: st = "Agent jeszcze nie podchodził do sprawdzianu. Najpierw musi mieć pomysł, który broni się w wielu próbach."
    wsp = "".join(f"<tr><td>{w['ktory']}<td>{NAZWA(w.get('agent', 'wspolny'))}<td>{w['kiedy']}<td>{pl(w['ic_znane'], 3)}<td>{pl(w['ic'], 3)}<td>{pl(w['przewaga'])}<td>{w['p']:.3f}<td>{w['prog']:.4f}<td>{'zdany' if w['zdany'] else 'niezdany'}<td class=u>{e(slowa(w['g']))}</tr>" for w in sp[::-1][:20]).replace("0.", "0,")
    wo = "".join(f"<tr><td>{w['runda']}<td>{AGENCI[k][0]}<td>{w['rodzaj']}<td>{pl(w['ocena'], 2)}<td>{pl(w['przewaga'])}<td>{'tak' if w['lepszy'] else 'nie'}<td class=u>{e(slowa(w['g']))}</tr>" for w, k in sorted(((w, k) for k, A in kto.items() for w in A["ostatnie"]), key=lambda x: -x[0]["runda"])[:18])
    gal = [(x, k) for k, A in kto.items() for x in A.get("galeria", [])[:6]]
    galeria = ("<div><table><tr><th>Agent<th>Ocena<th>Próby<th>Pomysł</tr>" + "".join(f"<tr><td>{AGENCI[k][0]}<td>{pl(x['ocena'], 2)}<td>{x['prob']}{'' if x['wersja'] == WERSJA else ' (stara skala)'}<td class=u>{e(slowa(x['g']))}</tr>" for x, k in gal) + "</table></div>") if gal else "<p>Jeszcze pusto.</p>"
    def wa(k, A):
        L, M, n = d["licznik"][k], A["mistrz"], najl(A); ile = sum(w.get("agent", "wspolny") == k for w in sp)
        return f"<tr><td><b style='color:{AGENCI[k][2]}'>●</b> {AGENCI[k][0]}<td>{L['rundy']}<td>{L['proby']}<td>{pl(n['ocena'], 2) + f' ({n["prob"]} prób)' if n else '–'}<td>{pl(np.mean(M['oceny']), 2) + f' (obrony: {M["obrony"]})' if M and M['oceny'] else 'szuka nowego'}<td>{ile}</tr>"
    tab = "".join(wa(k, A) for k, A in kto.items())
    if W:
        M, G = W["mistrz"], W["galeria"]; tab += f"<tr><td><b style='color:#8a5cd6'>●</b> Wykresowy (karta)<td>{W['runda']}<td>{W['proby']}<td>{pl(G[0]['ocena'], 2) + f' ({G[0]["prob"]} prób)' if G else '–'}<td>{pl(np.mean(M['oceny']), 2) + f' (obrony: {M["obrony"]})' if M and M['oceny'] else 'szuka nowego'}<td>{len(W['sprawdziany'])}</tr>"
    mist = "".join(f"<p><b>{AGENCI[k][0]}.</b> {e(slowa(A['mistrz']['g'])) if A['mistrz'] else 'Szuka nowego.'}</p>" for k, A in kto.items()) + (f"<p><b>Wykresowy.</b> {e(W['mistrz']['g']['opis'])}</p>" if W and W["mistrz"] else "")
    c = sorted(((s / n, n, k) for k, (n, s) in d["cechy"].items() if n >= 10), reverse=True)
    wc = "".join(f"<tr><td>{OPIS[k]}<td>{n}<td>{pl(s, 2)}</tr>" for s, n, k in c)
    (K / "raporty").mkdir(exist_ok=True); p = (K / "raporty" / "nauka.html") if S.kat == N else S.kat / "nauka.html"
    t = f"""<!DOCTYPE html><html lang=pl><head><meta charset=utf-8><meta name=viewport content="width=device-width">{'<meta http-equiv=refresh content=60>' if odswiez else ''}<title>Nauka agenta</title>
<style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}h2{{font-size:19px;margin-top:32px}}div{{overflow-x:auto}}table{{border-collapse:collapse;font-size:15px}}
td,th{{padding:7px 14px 7px 0;border-bottom:1px solid #ddd;text-align:left;vertical-align:top;white-space:nowrap}}.u{{white-space:normal;min-width:320px}}img{{width:100%}}.m{{color:#666;font-size:14px}}</style></head><body>
<h1>Nauka agenta</h1><p>{st}</p><p>Sprawdzone pomysły: <b>{d['proby']}</b>, rundy: <b>{d['runda']}</b>, czas nauki: <b>{d['sekundy'] / 3600:.1f} h</b>, spółki: {len(D['spolki'])}. <span class=m>Ostatnia zmiana {datetime.datetime.now():%d.%m.%Y %H:%M}, strona odświeża się co minutę.</span></p>
<h2>Agenci</h2><p>Techniczny widzi kursy, obroty i świece. Fundamentalny raporty, wycenę, dywidendy i konferencje. Wspólny widzi wszystko, uczy się też od dwóch pozostałych i ma połowę czasu. Stan całego rynku widzą ci trzej. Wykresowy to sieć neuronowa na karcie graficznej: ogląda same świece i obroty, pracuje osobno.</p>
<div><table><tr><th>Agent<th>Rundy<th>Pomysły<th>Najlepszy zapamiętany<th>Obecny mistrz<th>Sprawdziany</tr>{tab}</table></div>
<p class=m>Wspólny ma za sobą całą wcześniejszą naukę, a dwaj pozostali zaczęli 25.12.2026 od jego najlepszych pomysłów okrojonych do swojej dziedziny. Na porównanie trzeba poczekać.</p>
<img src="data:image/png;base64,{base64.b64encode(f.getvalue()).decode()}" alt="Ocena mistrzów w kolejnych rundach">
<p class=m>Ocena to przewaga nad średnią po kosztach, podzielona przez jej wahania, z karą za nierówne lata. Rosnąca linia w ćwiczeniach nie dowodzi jeszcze niczego: agent wybiera najlepsze z wielu prób. Liczy się sprawdzian.</p>
<h2>Obecni mistrzowie</h2>{mist}
<h2>Zapamiętane pomysły</h2><p>Najlepsze, które obroniły się co najmniej 8 razy. Agent łączy je ze sobą w nowe.</p>{galeria}
<h2>Sprawdziany</h2><p>Test na ślepo: agent dostaje obce spółki i późniejsze lata, z ukrytymi nazwami i zmienionym poziomem kursów. Jeśli na znanych danych trafia, a na obcych nie, to tylko zapamiętał historię. Zdany, gdy „przypadek” jest mniejszy niż próg, a próg z każdym podejściem maleje. Licznik podejść jest wspólny dla wszystkich agentów.</p>{f'<div><table><tr><th>Nr<th>Agent<th>Kiedy<th>Dopasowanie do historii, na której się uczył<th>Trafność: obce, bez nazw<th>Przewaga na obcych, pkt proc. rocznie<th>Przypadek<th>Próg<th>Wynik<th>Pomysł</tr>{wsp}</table></div>' if sp else '<p>Brak.</p>'}
<h2>Ostatnie eksperymenty</h2><div><table><tr><th>Runda<th>Agent<th>Rodzaj<th>Ocena<th>Przewaga rocznie, pkt proc.<th>Lepszy od mistrza<th>Pomysł</tr>{wo}</table></div>
<h2>Co dotąd pomagało</h2><p>Średnia ocena eksperymentów, w których agent wspólny użył danej informacji.</p><div><table><tr><th>Informacja<th>Eksperymenty<th>Średnia ocena</tr>{wc}</table></div>
<p class=m>Na liście brakuje spółek przejętych i zbankrutowanych. Notowania od 27.12.2024 są odłożone i nie biorą udziału w nauce. To eksperyment, nie porada inwestycyjna.</p></body></html>"""
    q = p.with_suffix(".tmp"); q.write_text(t, encoding="utf-8"); os.replace(q, p); return p


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--rundy", type=int, default=0); a.add_argument("--otworz", action="store_true"); a = a.parse_args()
    print("Wczytuje dane...", flush=True); D, S = przygotuj(), Stan(N)
    nie_usypiaj()
    print(f"Spolki: {len(D['spolki'])}, dane do nauki do {D['dni'][-1]:%Y-%m-%d}. Zatrzymanie: zamknij okno albo Ctrl+C.", flush=True)
    i = bledy = 0
    try:
        while not a.rundy or i < a.rundy:
            if (N / "restart.txt").exists():                 # sygnal: wgrano nowa wersje programu albo danych
                (N / "restart.txt").replace(N / "restart_ostatni.txt"); raise SystemExit(3)
            if (N / "stop.txt").exists(): print("Zatrzymane na prosbe. Postep jest zapisany.", flush=True); break
            kopia = json.dumps(S.d, ensure_ascii=False)
            try:
                m, zm = runda(D, S); bledy = 0
            except Exception as e:                            # jedna nieudana runda nie konczy nauki
                r = S.d["runda"]; S.d = json.loads(kopia); S.d["runda"] = r; bledy += 1
                print(f"Runda {r}: blad {type(e).__name__}: {e}", flush=True)
                with open(N / "bledy.txt", "a", encoding="utf-8") as f: f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} runda {r}: {type(e).__name__}: {e}\n")
                if bledy >= 5: raise
                continue
            S.zapisz(); i += 1; d = S.d; p = strona(S, D); A = d if d["kto"] == "wspolny" else d["agenci"][d["kto"]]
            print(f"Runda {d['runda']} ({d['kto']}): pomyslow {d['proby']}, ocena mistrza {A['historia'][-1][1]:+.2f}{', NOWY MISTRZ' if zm else ''}, sprawdziany {len(d['sprawdziany'])}{', ZDANY!' if d['zdany'] else ''}", flush=True)
            if i == 1 and a.otworz:
                import webbrowser; webbrowser.open(p.as_uri())
    except KeyboardInterrupt:
        print("Zatrzymane. Postep jest zapisany.")
