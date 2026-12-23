"""Il modello non viene creduto sulla parola: la frase che cita deve esistere davvero nella mail."""
import re

_UGUALI = str.maketrans({"’": "'", "‘": "'", "`": "'", "“": '"', "”": '"', "«": '"', "»": '"', "–": "-", "—": "-", "…": "..."})


def normale(testo: str) -> str:
    return re.sub(r"\s+", " ", (testo or "").translate(_UGUALI)).strip().lower()


def contiene(testo: str, frase: str, minimo=6) -> bool:
    f = normale(frase).strip(" .\"'")
    return len(f) >= minimo and f in normale(testo)


def trova(frase: str, testi: list[str], indicato) -> int | None:
    """Indice del messaggio che contiene la frase. Se il numero dato dal modello e' sbagliato vale il testo,
    purche' la frase sia in un messaggio solo."""
    dove = [i for i, t in enumerate(testi) if contiene(t, frase)]
    if indicato is not None and indicato - 1 in dove:
        return indicato - 1
    return dove[0] if len(dove) == 1 else None


def numeri_inventati(frase: str, fonte: str) -> bool:
    return any(n not in re.findall(r"\d+", fonte) for n in re.findall(r"\d+", frase or ""))
