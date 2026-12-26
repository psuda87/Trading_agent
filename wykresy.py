"""Agent wykresowy: siec neuronowa na karcie graficznej, ktora oglada swiece i obroty i ocenia, ktore spolki wypadna lepiej od reszty.
Uzycie: python wykresy.py [--rundy N] [--cpu]      Pracuje obok ucz_sie.py, w osobnym programie i osobnym pliku nauka/wykresy.json.

Zasady te same co u pozostalych agentow: cwiczenia na polowie spolek 2013-2019, rozliczenie i koszty z ucz_sie.py, sprawdzian na obcych spolkach
bez nazw, wspolny licznik podejsc, sejf odciety na starcie. Siec widzi tylko dane do dnia decyzji i uczy sie na wynikach juz wtedy znanych.
Gdy znajdzie pomysl, ktory sie broni, zapisuje swoje oceny do nauka/siec_cecha.npz i agent wspolny moze z nich korzystac."""
import argparse, concurrent.futures, datetime, hashlib, json, os, subprocess, threading, time
import numpy as np
import pandas as pd
import torch
from torch import nn
import torch.nn.functional as F
import ucz_sie as U

N, WERSJA = U.N, 1
NARAZ = 2                                                     # tyle pomyslow liczy naraz karta 12 GB
PULA, ZAMEK = concurrent.futures.ThreadPoolExecutor(4), threading.Lock(); KANALY_ZAMEK = threading.Lock()
DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
KANALY = ("zwrot", "wzgledem rynku", "szczyt", "dolek", "otwarcie", "obrot", "rynek", "jest")
torch.backends.cudnn.benchmark = True


class Stop(Exception): pass


def print(*a, _druk=print, **k):
    """Na ekran i do nauka/wykresy_log.txt (najwyzej ok. 1 MB)."""
    _druk(*a, **k); p = N / "wykresy_log.txt"
    if p.exists() and p.stat().st_size > 1e6: os.replace(p, N / "wykresy_log_stary.txt")
    with open(p, "a", encoding="utf-8") as f: f.write(f"{datetime.datetime.now():%H:%M:%S} " + " ".join(map(str, a)) + "\n")


def kanaly(P):
    """Tablica [spolka, kanal, dzien]. Wszystko wzgledne, wiec poziom kursu i nazwa nie maja znaczenia; dzien t uzywa danych do t."""
    a, v = P["adj"], P["volume"]; c = np.log(a); r = c.diff(); m = r.mean(axis=1); zm = r.rolling(60, min_periods=30).std().clip(lower=.002); lv = np.log(v.where(v > 0)); zmr = m.rolling(60, min_periods=30).std().clip(lower=.001)
    w = [r / zm, r.sub(m, axis=0) / zm, np.log(P["s_h"]) / zm, np.log(P["s_l"]) / zm, np.log(P["s_o"] * a / a.shift(1)) / zm, (lv - lv.rolling(60, min_periods=30).mean()) / lv.rolling(60, min_periods=30).std().clip(lower=.05),
         pd.DataFrame(np.repeat((m / zmr).to_numpy()[:, None], a.shape[1], 1), index=a.index, columns=a.columns)]
    w = [np.nan_to_num(x.replace([np.inf, -np.inf], np.nan).clip(-6, 6).to_numpy(np.float32)) for x in w] + [P["close"].notna().to_numpy(np.float32)]
    return torch.from_numpy(np.stack(w).transpose(2, 0, 1).copy()).to(DEV)


def zuzycie(okres=3):
    """Srednie obciazenie karty wedlug nvidia-smi, mierzone w tle."""
    w = []
    def petla():
        while True:
            try: w.append(int(subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.split()[0]))
            except Exception: pass
            time.sleep(okres)
    threading.Thread(target=petla, daemon=True).start(); return w


def ocen_wiele(D, zadania):
    """Kilka pomyslow naraz, zeby karta nie czekala. Bledy i prosba o zatrzymanie przechodza do glownej petli."""
    if NARAZ == 1 or DEV.type == "cpu": return [U.ocen(D, g, z) for g, z in zadania]
    w = [None] * len(zadania); kolejka = iter(enumerate(zadania)); blad = []
    def pracuj():
        while not blad:
            with ZAMEK: x = next(kolejka, None)
            if x is None: return
            try: w[x[0]] = U.ocen(D, *x[1])
            except BaseException as e: blad.append(e)
    for f in [PULA.submit(pracuj) for _ in range(NARAZ)]: f.result()
    if blad: raise blad[0]
    return w


class Blok(nn.Module):
    def __init__(s, w, krok, rzut):
        super().__init__(); s.pad = 2 * krok; s.a = nn.Conv1d(w, w, 3, dilation=krok); s.n = nn.GroupNorm(4, w); s.b = nn.Conv1d(w, w, 1); s.d = nn.Dropout(rzut)
    def forward(s, x): return x + s.d(s.b(F.gelu(s.n(s.a(F.pad(x, (s.pad, 0)))))))


class Splot(nn.Module):
    """Sploty o rosnacym zasiegu: najpierw pojedyncze swiece, potem formacje, na koncu cale trendy."""
    def __init__(s, g):
        super().__init__(); w = g["szerokosc"]; s.we = nn.Conv1d(len(KANALY), w, 1); s.b = nn.Sequential(*[Blok(w, 2 ** i, g["rzut"]) for i in range(g["warstwy"])]); s.wy = nn.Sequential(nn.LayerNorm(2 * w), nn.Dropout(g["rzut"]), nn.Linear(2 * w, 1))
    def forward(s, x): x = s.b(s.we(x)); return s.wy(torch.cat([x[..., -1], x.mean(-1)], 1)).squeeze(1)


class Pamiec(nn.Module):
    """Siec rekurencyjna: czyta wykres dzien po dniu od lewej do prawej."""
    def __init__(s, g):
        super().__init__(); w = g["szerokosc"]; n = min(3, max(1, g["warstwy"] // 2)); s.r = nn.GRU(len(KANALY), w, n, batch_first=True, dropout=g["rzut"] if n > 1 else 0.); s.wy = nn.Sequential(nn.LayerNorm(w), nn.Dropout(g["rzut"]), nn.Linear(w, 1))
    def forward(s, x): return s.wy(s.r(x.transpose(1, 2))[0][:, -1]).squeeze(1)


class Uwaga(nn.Module):
    """Transformer na kawalkach po 5 sesji: porownuje ze soba odlegle fragmenty wykresu."""
    def __init__(s, g):
        super().__init__(); w = g["szerokosc"]; s.we = nn.Conv1d(len(KANALY), w, 5, stride=5); s.p = nn.Parameter(torch.randn(1, 60, w) * .02)
        s.t = nn.TransformerEncoder(nn.TransformerEncoderLayer(w, 4, 2 * w, g["rzut"], F.gelu, batch_first=True, norm_first=True), min(4, g["warstwy"]), enable_nested_tensor=False); s.wy = nn.Sequential(nn.LayerNorm(w), nn.Linear(w, 1))
    def forward(s, x): x = s.we(x).transpose(1, 2); return s.wy(s.t(x + s.p[:, -x.shape[1]:]).mean(1)).squeeze(1)


RODZAJE = {"splot": (Splot, "sieć splotowa"), "pamiec": (Pamiec, "sieć rekurencyjna"), "uwaga": (Uwaga, "transformer")}


def okna(K, t, s, dl):
    """Fragmenty wykresow: dl sesji konczacych sie w dniu t (wlacznie). Dane sa juz na karcie, wiec wycinanie jest szybkie."""
    j = t[:, None] - torch.arange(dl - 1, -1, -1, device=K.device); return K[s[:, None], :, j].transpose(1, 2)


def zatrzymaj():
    if any((N / x).exists() for x in ("stop.txt", "restart_wykresy.txt")): raise Stop


def ucz(K, Y, t, sp, g, ziarno):
    """Uczy siec ukladac spolki w kolejnosci. Strata: 1 - korelacja z prawdziwa kolejnoscia, liczona osobno dla kazdego dnia."""
    rng = np.random.default_rng(ziarno)
    with ZAMEK: torch.manual_seed(ziarno); siec = RODZAJE[g["rodzaj"]][0](g).to(DEV)      # start sieci zalezy od ziarna; samo liczenie na karcie nie jest co do cyfry powtarzalne
    opt = torch.optim.AdamW(siec.parameters(), lr=g["krok"], weight_decay=g["kara"], fused=DEV.type == "cuda")
    t = np.asarray([x for x in t if x >= g["okno"] - 1]); dni = 8; ile = max(1, len(t) // dni); harm = torch.optim.lr_scheduler.OneCycleLR(opt, g["krok"], total_steps=max(10, ile * g["epoki"]), pct_start=.2)
    y = torch.from_numpy(U.ranga(Y[np.ix_(t, sp)]).copy()).to(DEV); ma = torch.isfinite(y); y = torch.nan_to_num(y); S = torch.as_tensor(sp, device=DEV); Tt = torch.as_tensor(t, device=DEV); siec.train()
    for _ in range(g["epoki"]):
        zatrzymaj(); kol = torch.as_tensor(rng.permutation(len(t))[:ile * dni].reshape(ile, dni) if len(t) >= dni else np.arange(len(t))[None], device=DEV)
        for q in kol:
            n = len(q); x = okna(K, Tt[q].repeat_interleave(len(S)), S.repeat(n), g["okno"])
            with torch.autocast(DEV.type, dtype=torch.bfloat16 if DEV.type == "cpu" or torch.cuda.is_bf16_supported() else torch.float16, enabled=DEV.type == "cuda" and torch.cuda.is_bf16_supported()): p = siec(x)
            p, m, z = p.float().view(n, -1), ma[q].float(), y[q]; ns = m.sum(1, keepdim=True).clamp(min=1); p, z = (p - (p * m).sum(1, keepdim=True) / ns) * m, (z - (z * m).sum(1, keepdim=True) / ns) * m
            strata = 1 - ((p * z).sum(1) / ((p ** 2).sum(1) * (z ** 2).sum(1) + 1e-6).sqrt()).mean(); opt.zero_grad(set_to_none=True); strata.backward(); nn.utils.clip_grad_norm_(siec.parameters(), 1.); opt.step(); harm.step()
    return siec.eval()


@torch.no_grad()
def ocen_dni(siec, K, B, sp, g):
    t, s = (torch.as_tensor(np.asarray(x), device=DEV) for x in (np.repeat(B, len(sp)), np.tile(sp, len(B)))); w = [siec(okna(K, t[i:i + 4096], s[i:i + 4096], g["okno"])).float() for i in range(0, len(t), 4096)]
    return torch.cat(w).cpu().numpy().astype(float).reshape(len(B), len(sp))


def model_sieci(D, g, t, ucz_sp, T, B, test):
    """Wtyczka do ucz_sie.przebieg: srednia z kilku sieci uczonych od roznych poczatkow. Kazda siec to osobna ocena w tej samej skali."""
    for X in (D, T):
        if "kanaly" not in X:
            with KANALY_ZAMEK:
                if "kanaly" not in X: X["kanaly"] = kanaly(X["P"])
    z0 = int(hashlib.md5(json.dumps([g["rodzaj"], int(t[0]), int(t[-1]), len(ucz_sp), int(ucz_sp[0])]).encode()).hexdigest()[:7], 16); p = 0
    for i in range(g["kopie"]):
        q = ocen_dni(ucz(D["kanaly"], D["Y"][g["H"]], t, ucz_sp, g, z0 + i), T["kanaly"], B, test, g); p = p + (q - q.mean(1, keepdims=True)) / (q.std(1, keepdims=True) + 1e-9)
    return p


def opisz(g):
    g["opis"] = (f"{RODZAJE[g['rodzaj']][1]}, ogląda ostatnie {g['okno']} sesji, trzyma spółki {g['H']} sesji{', wymienia je ostrożnie' if g['bufor'] else ''}, uczy się na {'całej historii' if g['lata'] == 99 else str(g['lata']) + ' latach'}, "
                 f"szerokość {g['szerokosc']}, warstwy {g['warstwy']}, przejścia przez dane {g['epoki']}, kopie {g['kopie']}"); return g


WYBOR = dict(rodzaj=["splot", "splot", "pamiec", "uwaga"], okno=[20, 60, 120, 250], H=[5, 20, 60], lata=[5, 99], szerokosc=[32, 64, 128], warstwy=[2, 4, 6], rzut=[0., .1, .3, .5], krok=[3e-4, 1e-3, 3e-3], kara=[1e-4, 1e-2, .1], epoki=[2, 4, 8, 12], kopie=[1, 2, 4], bufor=[0, 1])


def koszt(g):
    """Przyblizony czas liczenia; 25 to kilka minut na RTX 3060. Ciezsze sieci pomijamy, bo zablokowalyby nauke."""
    siec = g["okno"] * g["warstwy"] / 360 if g["rodzaj"] == "splot" else g["okno"] * max(1, g["warstwy"] // 2) / 100 if g["rodzaj"] == "pamiec" else g["okno"] * min(4, g["warstwy"]) / 240
    return g["kopie"] * g["epoki"] * (1.7 if g["lata"] == 99 else 1) * siec * (1 + g["szerokosc"] / 64) / 1.5


def losowy(rng):
    while True:
        g = dict({k: v[int(rng.integers(len(v)))] for k, v in WYBOR.items()}, cechy=[], wlasne=[], model="siec")
        if koszt(g) <= 25: return opisz(g)


def zmien(g, rng):
    n = dict(g)
    while all(n[k] == g[k] for k in WYBOR) or koszt(n) > 25:
        n = dict(g)
        for k in rng.choice(list(WYBOR), int(rng.integers(1, 4)), replace=False): n[k] = WYBOR[k][int(rng.integers(len(WYBOR[k])))]
    return opisz(n)


def wczytaj_stan():
    p = N / "wykresy.json"; d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else dict(runda=0, proby=0, sekundy=0., mistrz=None, historia=[], sprawdziany=[], ostatnie=[], galeria=[], cecha=None)
    if d.get("wersja") != WERSJA:
        if p.exists(): (N / f"wykresy_wersja{d.get('wersja', 0)}.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        d["wersja"] = WERSJA
        if d["mistrz"]: d["mistrz"].update(oceny=[], od=d["runda"], obrony=0, sprawdzony=False)
    return d


def zapisz(d): p = N / "wykresy.json"; t = p.with_suffix(".tmp"); t.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8"); os.replace(t, p)


def zapamietaj(d, M):
    if not M or len(M["oceny"]) < 8: return
    G = [x for x in d["galeria"] if x["g"] != M["g"]] + [dict(g=M["g"], ocena=float(np.mean(M["oceny"])), prob=len(M["oceny"]), runda=M["od"], wersja=WERSJA)]; d["galeria"] = sorted(G, key=lambda x: (x["wersja"] != WERSJA, -x["ocena"]))[:20]


def runda(D, d):
    d["runda"] += 1; r = d["runda"]; rng = np.random.default_rng([23, r]); t0 = time.time()
    if d["mistrz"] is None: d["mistrz"] = dict(g=losowy(rng) if not d["galeria"] or rng.random() < .5 else zmien(d["galeria"][int(rng.integers(len(d["galeria"])))]["g"], rng), oceny=[], od=r, obrony=0, sprawdzony=False)
    else: d["mistrz"]["obrony"] += 1
    M = d["mistrz"]; nowe = [("poprawka", zmien(M["g"], rng)), ("nowy pomysł", losowy(rng))]; m, *wy = ocen_wiele(D, [(g, r) for g in (M["g"], *[g for _, g in nowe])]); M["oceny"].append(m["ocena"]); pr = []; print(f"  mistrz {m['ocena']:+.2f}: {M['g']['opis']}")
    for (rodzaj, g), w in zip(nowe, wy):
        d["proby"] += 1; pr.append((w["ocena"], g)); d["ostatnie"] = ([dict(runda=r, g=g, **w, rodzaj=rodzaj, lepszy=w["ocena"] > m["ocena"])] + d["ostatnie"])[:12]; print(f"  {rodzaj} {w['ocena']:+.2f}: {g['opis']}")
    naj = max(pr, key=lambda x: x[0]); zmiana = False
    if naj[0] > m["ocena"] + .05:                             # rewanz na trzech innych podzialach
        z = [2 * 10**6 + 3 * r + i for i in range(3)]; o = [w["ocena"] for w in ocen_wiele(D, [(g, i) for g in (naj[1], M["g"]) for i in z])]; a, b = o[:3], o[3:]
        if min(np.subtract(a, b)) > 0: zapamietaj(d, M); d["mistrz"] = M = dict(g=naj[1], oceny=a, od=r, obrony=0, sprawdzony=False); zmiana = True
    d["historia"].append([r, round(float(np.mean(M["oceny"])), 3), int(zmiana)])
    rekord = max([w["cwiczenia"] for w in d["sprawdziany"] if w.get("wersja") == WERSJA], default=U.PROG_DOPUSZCZENIA)      # te same warunki co u pozostalych agentow
    if not M["sprawdzony"] and M["obrony"] >= 30 and np.mean(M["oceny"]) > rekord + .05:
        inni = json.loads((N / "stan.json").read_text(encoding="utf-8"))["sprawdziany"] if (N / "stan.json").exists() else []
        w = U.sprawdzian(D, M["g"], U.nastepny_numer(N, len(inni) + len(d["sprawdziany"]))); M["sprawdzony"] = True
        d["sprawdziany"].append(dict(w, agent="wykresowy", runda=r, wersja=WERSJA, g=M["g"], kiedy=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), cwiczenia=float(np.mean(M["oceny"]))))
    if M["obrony"] >= 60 and (M["sprawdzony"] or np.mean(M["oceny"]) <= rekord + .05): zapamietaj(d, M); d["mistrz"] = None
    d["sekundy"] += time.time() - t0; return zmiana


def cecha(D, g):
    """Oceny dla wszystkich spolek co 5 sesji. Kazda spolke ocenia siec, ktora uczyla sie na innych spolkach i tylko na wynikach znanych przed dana data."""
    dni, H = D["dni"], g["H"]; n = len(dni); W = np.full((n, len(D["spolki"])), np.nan, np.float32); pierwszy = dni.searchsorted(U.R.START_NAUKI); kol = np.random.default_rng(0).permutation(D["cw"]); a, b = np.sort(kol[::2]), np.sort(kol[1::2])
    for od in range(max(pierwszy + 252, g["okno"]), n, 252):
        B = np.arange(od, min(od + 252, n), 5); t = np.arange(max(pierwszy, od - 252 * g["lata"]), od - H, 5)
        for u, test in ((a, b), (b, a), (D["cw"], D["spr"])): W[np.ix_(B, test)] = model_sieci(D, g, t, u, D, B, test)
    W[~D["jest"]] = np.nan; return W


def oddaj_ceche(D, d):
    """Najwyzej raz na 6 godzin i tylko gdy zapamietany pomysl jest dodatni i wyraznie lepszy niz poprzednio przekazany."""
    G = [x for x in d["galeria"] if x["wersja"] == WERSJA]; c = d.get("cecha") or dict(ocena=0., kiedy=0.)
    if not G or G[0]["ocena"] <= c["ocena"] + .05 or time.time() - c["kiedy"] < 6 * 3600: return
    W = cecha(D, G[0]["g"]); t = N / "siec_cecha.tmp.npz"; np.savez_compressed(t, ocena=W.astype(np.float16), dni=np.asarray(D["dni"], "datetime64[ns]"), spolki=D["spolki"].astype(str)); os.replace(t, N / "siec_cecha.npz")
    d["cecha"] = dict(ocena=G[0]["ocena"], kiedy=time.time(), g=G[0]["g"]); zapisz(d); (N / "restart.txt").write_text("nowa ocena wykresow"); print("Przekazalem oceny wykresow agentowi wspolnemu.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--rundy", type=int, default=0); a.add_argument("--cpu", action="store_true"); a.add_argument("--naraz", type=int, default=NARAZ); a = a.parse_args(); N.mkdir(exist_ok=True); NARAZ = a.naraz
    if a.cpu: DEV = torch.device("cpu")
    elif DEV.type != "cuda": raise SystemExit("PyTorch nie widzi karty NVIDIA.")
    print(f"PyTorch {torch.__version__}, " + (f"karta {torch.cuda.get_device_name()}, {torch.cuda.get_device_properties(0).total_memory / 2**30:.0f} GB" if DEV.type == "cuda" else "procesor"))
    if os.name == "nt": U.nie_usypiaj()                       # komputer nie usnie takze wtedy, gdy dziala tylko ten agent
    (N / "restart_wykresy.txt").unlink(missing_ok=True); D = U.przygotuj(); D["siec"] = model_sieci; d = wczytaj_stan(); print(f"Spolki: {len(D['spolki'])}, dane do {D['dni'][-1]:%Y-%m-%d}."); i = bledy = 0; obc = zuzycie() if DEV.type == "cuda" else []
    if DEV.type == "cuda": torch.cuda.set_per_process_memory_fraction(.8)      # reszta dla Windows; po przepelnieniu karta zwalnia kilkukrotnie
    while not a.rundy or i < a.rundy:
        kopia = json.dumps(d, ensure_ascii=False)
        try:
            zatrzymaj(); t0 = time.time(); obc.clear(); DEV.type == "cuda" and (torch.cuda.empty_cache(), torch.cuda.reset_peak_memory_stats()); zm = runda(D, d); zapisz(d); i += 1; bledy = 0; print(f"Runda {d['runda']}: pomyslow {d['proby']}, ocena mistrza {d['historia'][-1][1]:+.2f}{', NOWY MISTRZ' if zm else ''}, {time.time() - t0:.0f} s" + (f", pamiec karty {torch.cuda.max_memory_allocated() / 2**30:.1f} GB, obciazenie karty {np.mean(obc or [0]):.0f}%" if DEV.type == "cuda" else "")); oddaj_ceche(D, d)
        except Stop:
            if (N / "stop.txt").exists(): print("Zatrzymane na prosbe. Postep jest zapisany."); break
            (N / "restart_wykresy.txt").unlink(missing_ok=True); raise SystemExit(3)
        except KeyboardInterrupt: print("Zatrzymane. Postep jest zapisany."); break
        except Exception as e:                                # jedna nieudana runda nie konczy nauki
            r = d["runda"]; d = json.loads(kopia); d["runda"] = r; bledy += 1; print(f"Runda {r}: blad {type(e).__name__}: {e}")
            with open(N / "bledy_wykresy.txt", "a", encoding="utf-8") as f: f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M} runda {r}: {type(e).__name__}: {e}\n")
            if DEV.type == "cuda": torch.cuda.empty_cache()
            if bledy >= 5: raise
