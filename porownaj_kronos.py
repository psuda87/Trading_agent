"""Kronos (Hugging Face) w tym samym tescie co agent.  Uzycie: python porownaj_kronos.py dane/wig20.csv [...]
UWAGA: Kronos byl uczony na historii wielu gield i mogl juz widziec te okresy, wiec wynik moze byc zawyzony."""
import sys, time
from pathlib import Path
import testuj as T                                    # blokuje tez siec
import numpy as np, pandas as pd, torch
sys.path.insert(0, str(T.KATALOG / "kronos"))
from model import Kronos, KronosTokenizer, KronosPredictor

KONTEKST, PROBKI, PACZKA = 256, 10, 5
BF16 = 'amx_bf16' in (Path('/proc/cpuinfo').read_text() if Path('/proc/cpuinfo').exists() else '')


def szybciej(f):
    """bfloat16 na procesorach, ktore to potrafia; poza tym bez zmian."""
    def g(*a, **k):
        with torch.autocast("cpu", dtype=torch.bfloat16, enabled=BF16):
            r = f(*a, **k)
        return tuple(x.float() for x in r) if isinstance(r, tuple) else r.float()
    return g


def prognozy(df, sejf=False):
    k = T.KATALOG / "kronos"
    p = KronosPredictor(Kronos.from_pretrained(str(k / "Kronos-small")).eval(),
                        KronosTokenizer.from_pretrained(str(k / "Kronos-Tokenizer-base")).eval(), max_context=512)
    p.model.decode_s1, p.model.decode_s2 = szybciej(p.model.decode_s1), szybciej(p.model.decode_s2)
    torch.manual_seed(0)
    kol = [x for x in ("open", "high", "low", "close", "volume") if x in df.columns]
    U, wynik = T.uciecia(df.index, sejf), []
    for i in range(0, len(U), PACZKA):
        H = [df[kol].iloc[t - KONTEKST + 1:t + 1] for t in U[i:i + PACZKA]]
        przyszle = [pd.Series(pd.bdate_range(h.index[-1], periods=T.HORYZONT + 1)[1:]) for h in H]
        r = p.predict_batch(H, [pd.Series(h.index) for h in H], przyszle, T.HORYZONT, top_p=0.9, sample_count=PROBKI, verbose=False)
        wynik += [np.log(np.maximum(x["close"].to_numpy(), 1e-6) / h["close"].iloc[-1]) for x, h in zip(r, H)]
        print(f"\r{len(wynik)}/{len(U)}", end="", file=sys.stderr, flush=True)
    return np.array(wynik)


if __name__ == "__main__":
    for plik in map(Path, sys.argv[1:]):
        df = T.wczytaj(plik)
        w = T.testuj(df, dodatkowe={"Kronos": prognozy(df)})
        print(f"\n{plik.stem} ({len(w[1])} prob, wzrosty {w[2]:.1f}%)\n{w[0].round(2).to_string()}")
        print("Raport:", T.raport(plik.stem + "_kronos", df, w, False))
