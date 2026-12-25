"""Test agenta na ukrytej przyszlosci.  Uzycie: python testuj.py [plik.csv ...] [--sejf]"""
import argparse, base64, datetime, io, socket, sys
from pathlib import Path

def _brak_sieci(*a, **k):
    raise RuntimeError("Agent dziala offline: polaczenia sieciowe sa zablokowane.")
socket.socket.connect = _brak_sieci
socket.create_connection = _brak_sieci

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from agent import prognozuj, HORYZONT, MIN_HISTORIA

PROBY = 150
SEJF, SEJF_OD = 500, pd.Timestamp("2024-12-27")      # stala data; gdy dane koncza sie wczesniej, ostatnie 500 sesji
PROG_BLEDU = 5.0           # % poprawy wobec "bez zmian"
PROG_KIERUNKU = 55.0       # % trafionych kierunkow
GLOWNA = "Agent (razem)"
KATALOG = Path(__file__).parent


def wczytaj(plik):
    df = pd.read_csv(plik)
    df.columns = [k.strip().lower() for k in df.columns]
    df = df.rename(columns={"data": "date", "zamkniecie": "close", "zamknięcie": "close", "otwarcie": "open",
                            "najwyzszy": "high", "najnizszy": "low", "wolumen": "volume"})
    if not {"date", "close"} <= set(df.columns):
        raise ValueError(f"{plik}: brak kolumn Data i Zamkniecie (lub Date i Close)")
    df["date"] = pd.to_datetime(df["date"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["date", "close"]).drop_duplicates("date").sort_values("date")
    if (df["close"] <= 0).any():
        raise ValueError(f"{plik}: kurs musi byc dodatni")
    df = df.set_index("date")
    raporty = [k for k in df.columns if k.startswith("f_")]
    if df[raporty].isna().any().any():
        raise ValueError(f"{plik}: braki w danych z raportow")
    return df[[k for k in ("open", "high", "low", "close", "volume") if k in df.columns] + raporty]


def uciecia(dni, sejf):
    n = len(dni); s = min(n - SEJF, int(pd.DatetimeIndex(dni).searchsorted(SEJF_OD)))
    if sejf:
        pierwszy, ostatni = s - 1, n - 1 - HORYZONT
    else:
        pierwszy, ostatni = MIN_HISTORIA - 1, s - 1 - HORYZONT
    if pierwszy < MIN_HISTORIA - 1 or ostatni < pierwszy:
        raise ValueError(f"Za malo danych: {n} sesji, potrzeba ponad {MIN_HISTORIA + SEJF + HORYZONT}.")
    ile = min(PROBY, (ostatni - pierwszy) // HORYZONT + 1)   # okresy prognoz nie nachodza na siebie
    return np.linspace(pierwszy, ostatni, ile).astype(int)


def testuj(df, sejf=False, dodatkowe=None):
    """dodatkowe: {nazwa: tablica [proba, sesja]} z prognozami innych modeli dla tych samych uciec."""
    lc = np.log(df["close"].to_numpy())
    proby = []
    for i, T in enumerate(uciecia(df.index, sejf)):
        prog = prognozuj(df.iloc[:T + 1].copy())          # agent widzi tylko to
        for m, p in (dodatkowe or {}).items():
            prog[m] = (p[i], np.full(HORYZONT, np.nan), np.full(HORYZONT, np.nan))
        proby.append((T, prog, lc[T + 1:T + 1 + HORYZONT] - lc[T]))
    prawda = np.array([p[2] for p in proby])
    E = {m: np.abs(np.array([p[1][m][0] for p in proby]) - prawda).mean(1) * 100 for m in proby[0][1]}
    baza = E["Bez zmian"]
    rng = np.random.default_rng(0)
    los = rng.integers(0, len(proby), (4000, len(proby)))
    wiersze = []
    for m, e in E.items():
        srodek = np.array([p[1][m][0] for p in proby])
        dol, gora = (np.array([p[1][m][i] for p in proby]) for i in (1, 2))
        boot = 100 * (1 - e[los].mean(1) / baza[los].mean(1))
        wiersze.append(dict(metoda=m, blad=e.mean(), poprawa=100 * (1 - e.mean() / baza.mean()),
            od=np.quantile(boot, .025), do=np.quantile(boot, .975),
            kierunek=np.nan if m == "Bez zmian" else 100 * (np.sign(srodek[:, -1]) == np.sign(prawda[:, -1])).mean(),
            zakres=np.nan if np.isnan(dol).all() else 100 * ((prawda >= dol) & (prawda <= gora)).mean()))
    t = pd.DataFrame(wiersze).set_index("metoda")
    g = t.loc[GLOWNA]
    wzrosty = 100 * (prawda[:, -1] > 0).mean()
    zaliczone = bool(g.poprawa >= PROG_BLEDU and g.od > 0 and g.kierunek >= PROG_KIERUNKU
                     and g.kierunek > max(wzrosty, 100 - wzrosty))
    return t, proby, wzrosty, zaliczone


def rysunek(df, proby):
    # Losowe proby ze stalym ziarnem, a nie najladniejsze.
    nr = np.sort(np.random.default_rng(1).choice(len(proby), min(9, len(proby)), replace=False))
    fig, osie = plt.subplots(3, 3, figsize=(14, 10.5))
    for ax in osie.flat[len(nr):]:
        ax.axis("off")
    c, x = df["close"].to_numpy(), np.arange(HORYZONT + 1)
    for ax, i in zip(osie.flat, nr):
        T, prog, _ = proby[i]
        sr, dol, gora = (c[T] * np.exp(np.r_[0, a]) for a in prog[GLOWNA])
        ax.plot(np.arange(-60, 1), c[T - 60:T + 1], color="#555", lw=1.4, label="Historia (agent widzi)")
        ax.fill_between(x, dol, gora, color="#2563eb", alpha=.15, lw=0, label="Zakres 80%")
        ax.plot(x, sr, color="#2563eb", lw=2.2, label="Prognoza agenta")
        ax.plot(x, c[T:T + HORYZONT + 1], color="#ea580c", lw=1.8, label="Rzeczywistość")
        ax.axvline(0, color="#999", lw=.8, ls=":")
        ax.set_title(f"Ucięcie: {df.index[T]:%d.%m.%Y}", fontsize=11)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=.2)
    u, n = osie.flat[0].get_legend_handles_labels()
    fig.legend(u, n, loc="upper center", ncol=4, frameon=False, fontsize=12)
    fig.supxlabel("Sesje od momentu ucięcia")
    fig.tight_layout(rect=(0, 0, 1, .96))
    b = io.BytesIO(); fig.savefig(b, dpi=110); plt.close(fig)
    return b.getvalue()


def raport(nazwa, df, wynik, sejf):
    t, proby, wzrosty, ok = wynik
    def pl(x, z="", k=1): return "–" if pd.isna(x) else f"{x:.{k}f}{z}".replace(".", ",")
    w = "".join(f"<tr><td>{m}<td>{pl(r.blad,'%',2)}<td>{pl(r.poprawa,'%')}<td>{pl(r.od)} do {pl(r['do'])}%"
                f"<td>{pl(r.kierunek,'%')}<td>{pl(r.zakres,'%')}</tr>" for m, r in t.iterrows())
    img = base64.b64encode(rysunek(df, proby)).decode()
    html = f"""<!DOCTYPE html><html lang=pl><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>{nazwa}: test agenta</title><style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#222;background:#fff}}
div{{overflow-x:auto}}table{{border-collapse:collapse}}td,th{{padding:8px 14px;border-bottom:1px solid #ddd;text-align:right;white-space:nowrap}}
td:first-child,th:first-child{{text-align:left}}img{{width:100%}}</style>
<h1>{nazwa}: {'zaliczone' if ok else 'niezaliczone'}</h1>
<p>{len(proby)} prób, prognoza na {HORYZONT} sesji{', dane z sejfu' if sejf else ''}. Dane od {df.index[0]:%d.%m.%Y} do {df.index[-1]:%d.%m.%Y}.</p>
<p>Próg: błąd mniejszy o co najmniej {PROG_BLEDU:.0f}% niż „Bez zmian”, cały przedział 95% powyżej zera, kierunek trafiony w co najmniej {PROG_KIERUNKU:.0f}% prób
i częściej niż przy stałym obstawianiu jednej strony (wzrosty były w {pl(wzrosty)}% prób).</p>
<div><table><tr><th>Metoda<th>Średni błąd<th>Poprawa<th>Przedział 95%<th>Trafiony kierunek<th>Kurs w zakresie 80%</tr>{w}</table></div>
<h2>Losowo wybrane próby</h2><img src="data:image/png;base64,{img}" alt="Prognozy i rzeczywistość"></html>"""
    p = KATALOG / "raporty"; p.mkdir(exist_ok=True)
    p = p / f"{nazwa}{'_sejf' if sejf else ''}.html"
    p.write_text(html, encoding="utf-8")
    return p


def main():
    a = argparse.ArgumentParser()
    a.add_argument("pliki", nargs="*"); a.add_argument("--sejf", action="store_true")
    a = a.parse_args()
    pliki = [Path(p) for p in a.pliki] or sorted((KATALOG / "dane").glob("*.csv"))
    if not pliki:
        sys.exit("Brak plikow CSV w katalogu dane.")
    ile = ok = 0
    for plik in pliki:
        try:
            df = wczytaj(plik); wynik = testuj(df, a.sejf)
        except (ValueError, OSError) as e:
            print(f"POMINIETO {plik.name}: {e}"); continue
        if a.sejf:
            with open(KATALOG / "sejf_uzycia.txt", "a", encoding="utf-8") as f:
                f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} {plik.name}\n")
        ile += 1; ok += wynik[3]
        print(f"\n{plik.stem}: {'ZALICZONE' if wynik[3] else 'NIEZALICZONE'} ({len(wynik[1])} prob, wzrosty {wynik[2]:.1f}%)")
        print(wynik[0].round(2).to_string()); print("Raport:", raport(plik.stem, df, wynik, a.sejf))
    print(f"\nZaliczone wykresy: {ok} z {ile}")

if __name__ == "__main__":
    main()
