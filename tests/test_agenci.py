"""Uzycie: python tests/test_agenci.py   (dane sztuczne)"""
import json, sys, tempfile
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import ucz_sie as U
from test_p0 import kursy, swiat


def uzyte(g): return {*g["cechy"], *[x for w in g.get("wlasne", []) for x in w[1:]]}


def test_1_podzial_informacji():
    n = list(U.OPIS); t, f, w = (set(U.pula(k, n)) for k in ("techniczny", "fundamentalny", "wspolny")); o = {k for k in n if k.startswith("o_")}
    assert U.FUNDAMENTY <= set(n) and t & f == o and t | f | {"siec_wykres"} == w == set(n); print("   technicznych", len(t - o), "fundamentalnych", len(f - o), "rynkowych", len(o))


def test_2_historia_i_dziedziny():
    """Stara nauka zostaje w calosci, nowi agenci nie wychodza poza swoja dziedzine, a licznik sprawdzianow jest wspolny."""
    D = swiat(kursy(m=60)); g = dict(cechy=["rok", "miesiac", "rsi_14", "zysk_do_ceny", "t_ton", "dyw_do", "o_vix"], H=20, model="liniowy", lata=99, hamulec=.1, liscie=4, drzewa=20, bufor=0, wlasne=[["razy", "rok", "t_ton"], ["razy", "rok", "o_vix"]])
    stary = dict(runda=100, proby=700, sekundy=5., wersja=U.WERSJA, mistrz=dict(g=g, oceny=[.1] * 12, od=88, sprawdzony=False), historia=[[i, .1, 0] for i in range(1, 101)], sprawdziany=[dict(ktory=i + 1, zdany=False) for i in range(19)], ostatnie=[], cechy={"rok": [5, 1.]},
                 zdany=None, galeria=[dict(g=g, ocena=.4, prob=15, runda=50, wersja=U.WERSJA)])
    with tempfile.TemporaryDirectory() as k:
        k = Path(k); (k / "stan.json").write_text(json.dumps(stary)); S = U.Stan(k); d = S.d
        assert all(d[x] == stary[x] for x in ("runda", "proby", "historia", "sprawdziany", "galeria", "cechy")) and d["mistrz"]["obrony"] == 12 and json.loads((k / "stan_przed_trzema_agentami.json").read_text()) == stary
        los = U.losowy; U.losowy = lambda r, n: dict(los(r, n), model="liniowy", H=20)          # szybciej
        try:
            for _ in range(16): U.runda(D, S)
        finally: U.losowy = los
        assert d["runda"] == 116 and d["historia"][:100] == stary["historia"] and len(d["sprawdziany"]) == 19 and sum(x["rundy"] for x in d["licznik"].values()) == 116 and sum(x["proby"] for x in d["licznik"].values()) == d["proby"]
        for a in ("techniczny", "fundamentalny"):
            A, ok = d["agenci"][a], set(U.pula(a, D["nazwy"])); assert A["historia"], a
            for x in A["ostatnie"] + ([A["mistrz"]] if A["mistrz"] else []): assert uzyte(x["g"]) <= ok, (a, uzyte(x["g"]) - ok)
        S.zapisz(); assert U.Stan(k).d == json.loads(json.dumps(d)); print("   rundy", {a: x["rundy"] for a, x in d["licznik"].items()})


def test_3_egzamin_dopiero_po_30_obronach_agenta():
    """Rundy innych agentow nie licza sie jako obrony, a kazde podejscie dostaje kolejny wspolny numer."""
    D = swiat(kursy(m=40)); numery = []; o, s = U.ocen_wiele, U.sprawdzian; U.ocen_wiele = lambda D, zad: [dict(ocena=1. if g.get("znak") else 0., ic=0., przewaga=0.) for g, _ in zad]
    U.sprawdzian = lambda D, g, k: (numery.append(k), dict(ktory=k, zdany=False))[1]
    try:
        with tempfile.TemporaryDirectory() as k:
            S = U.Stan(Path(k)); c = S.d; c["sprawdziany"] = [dict(ktory=i + 1, zdany=False) for i in range(19)]
            for a in U.AGENCI: (c if a == "wspolny" else c["agenci"][a])["mistrz"] = dict(g=dict(U.losowy(U.np.random.default_rng(0), U.pula(a, D["nazwy"])), znak=1), oceny=[], od=0, obrony=0, sprawdzony=False)
            z = U.zmien; U.zmien = lambda g, r, n: {x: v for x, v in z(g, r, n).items() if x != "znak"}
            try:
                while len(numery) < 3:
                    U.runda(D, S); x = c["kto"]; c["licznik"][x]["czas"] = c["licznik"][x]["rundy"]
                    if len(c["sprawdziany"]) > 19 + len(numery) - 1 and numery and c["sprawdziany"][-1]["runda"] == c["runda"]: assert (c if x == "wspolny" else c["agenci"][x])["mistrz"]["obrony"] == 30
            finally: U.zmien = z
            assert numery == [20, 21, 22] and {w["agent"] for w in c["sprawdziany"][19:]} == set(U.AGENCI)
    finally: U.ocen_wiele, U.sprawdzian = o, s



def test_4_rownolegle_tak_samo_jak_po_kolei():
    D = swiat(kursy(m=60)); r = U.np.random.default_rng(4); zad = [(U.losowy(r, D["nazwy"]), i) for i in range(8)]; assert U.ocen_wiele(D, zad) == [U.ocen(D, g, i) for g, i in zad]


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("OK  ", n)
