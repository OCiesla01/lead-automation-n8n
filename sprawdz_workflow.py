"""Czyści eksporty workflow z n8n przed publikacją i pokazuje, co zostało do sprawdzenia.

Użycie:
    py sprawdz_workflow.py oryginaly
    py sprawdz_workflow.py oryginaly --zamien "StaraNazwa=NowaNazwa"

Czyta pliki .json z podanego folderu, niczego w nich nie zmienia,
a oczyszczone kopie zapisuje w folderze workflows. Nic nie wysyła do internetu.
"""
import json
import re
import sys
from pathlib import Path

WYNIK = Path("workflows")

# Pola całego pliku, które do importu nie są potrzebne
USUN_Z_PLIKU = ("pinData", "staticData", "meta", "id", "versionId", "activeVersionId",
                "activeVersion", "shared", "homeProject", "parentFolder", "tags",
                "createdAt", "updatedAt", "triggerCount", "versionCounter")

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ARKUSZ = re.compile(r"(docs\.google\.com/spreadsheets/d/)[A-Za-z0-9_-]+")

PODEJRZANE = (
    ("klucz API lub token", re.compile(
        r"sk-[A-Za-z0-9_-]{16,}|AIza[0-9A-Za-z_-]{30,}|gh[pousr]_[A-Za-z0-9]{20,}"
        r"|GOCSPX-[A-Za-z0-9_-]+|ya29\.[A-Za-z0-9_-]+|xox[baprs]-[A-Za-z0-9-]+"
        r"|\b\d{8,10}:[A-Za-z0-9_-]{35}\b|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]+")),
    ("nagłówek z hasłem", re.compile(r"\b(?:Bearer|Basic)\s+[A-Za-z0-9+/=._-]{12,}", re.I)),
    ("numer telefonu", re.compile(r"(?<![\w.-])(?:\+48[ -]?)?\d{3}[ -]?\d{3}[ -]?\d{3}(?![\w-])")),
    ("długi losowy ciąg", re.compile(r"(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[\w-]{28,}(?![\w-])")),
    ("adres inny niż localhost", re.compile(r"https?://(?!localhost)[^\s\"'<>{}]+")),
)
NAZWY_SEKRETOW = re.compile(r"(?:pass(?:word)?|secret|token|api[-_ ]?key|authorization|x-[\w-]*key)", re.I)


def wyczysc_tekst(tekst, zamiany):
    def email(m):
        return m.group() if m.group().lower().endswith("example.com") else "odbiorca@example.com"
    tekst = EMAIL.sub(email, tekst)
    tekst = ARKUSZ.sub(r"\1TWOJ_ARKUSZ_ID", tekst)
    for stare, nowe in zamiany:
        tekst = re.sub(re.escape(stare), lambda _: nowe, tekst, flags=re.I)
    return tekst


def wyczysc(wartosc, zamiany):
    """Przechodzi przez cały JSON i czyści teksty oraz wybrane zasoby."""
    if isinstance(wartosc, str):
        return wyczysc_tekst(wartosc, zamiany)
    if isinstance(wartosc, list):
        return [wyczysc(w, zamiany) for w in wartosc]
    if isinstance(wartosc, dict):
        if wartosc.get("__rl"):  # wybór dokumentu, arkusza itp. z listy
            nowy = {k: w for k, w in wartosc.items() if not k.startswith("cachedResult")}
            v = nowy.get("value")
            if isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]{25,}", v):
                nowy["value"] = "TWOJ_ARKUSZ_ID"
            return {k: wyczysc(w, zamiany) for k, w in nowy.items()}
        return {wyczysc_tekst(k, zamiany): "TWOJ_CHAT_ID" if k == "chatId" and w else wyczysc(w, zamiany)
                for k, w in wartosc.items()}
    return wartosc


def wyczysc_workflow(dane, zamiany):
    dane = {k: w for k, w in dane.items() if k not in USUN_Z_PLIKU}
    dane["active"] = False
    if isinstance(dane.get("settings"), dict):
        dane["settings"].pop("errorWorkflow", None)
    for wezel in dane.get("nodes", []):
        wezel.pop("credentials", None)
        wezel.pop("webhookId", None)
    return wyczysc(dane, zamiany)


def teksty(wartosc, sciezka=""):
    if isinstance(wartosc, dict):
        nazwa = wartosc.get("name")
        if isinstance(nazwa, str) and isinstance(wartosc.get("value"), str) \
                and NAZWY_SEKRETOW.search(nazwa) and wartosc["value"]:
            yield sciezka, "pole o nazwie jak hasło", f'{nazwa} = {wartosc["value"]}'
        for k, w in wartosc.items():
            if k == "nodes" and isinstance(w, list):
                for wezel in w:
                    yield from teksty(wezel, f'węzeł "{wezel.get("name", "?")}"')
            elif k == "id" and sciezka:
                continue  # losowe identyfikatory węzłów i pól
            elif isinstance(w, str) and NAZWY_SEKRETOW.fullmatch(k) and w:
                yield f"{sciezka} > {k}", "pole o nazwie jak hasło", w
            else:
                yield from teksty(w, f"{sciezka} > {k}" if sciezka else k)
    elif isinstance(wartosc, list):
        for w in wartosc:
            yield from teksty(w, sciezka)
    elif isinstance(wartosc, str):
        for opis, wzor in PODEJRZANE:
            for m in wzor.finditer(wartosc):
                if "TWOJ_ARKUSZ_ID" not in m.group():
                    yield sciezka, opis, m.group()


def skroc(tekst):
    """Nie pokazuje całej wartości, żeby sekret nie trafił na zrzut ekranu."""
    return tekst if len(tekst) <= 12 else f"{tekst[:8]}... ({len(tekst)} znaków)"


def main():
    argumenty = sys.argv[1:]
    zamiany = []
    while "--zamien" in argumenty:
        i = argumenty.index("--zamien")
        if i + 1 >= len(argumenty) or "=" not in argumenty[i + 1]:
            sys.exit('Po --zamien podaj parę, np. --zamien "StaraNazwa=NowaNazwa"')
        zamiany.append(tuple(argumenty[i + 1].split("=", 1)))
        del argumenty[i:i + 2]
    folder = Path(argumenty[0] if argumenty else "oryginaly")
    pliki = sorted(folder.glob("*.json"))
    if not pliki:
        sys.exit(f"Nie widzę plików .json w folderze: {folder}")
    if folder.resolve() == WYNIK.resolve():
        sys.exit("Folder z oryginałami musi być inny niż workflows.")

    WYNIK.mkdir(exist_ok=True)
    razem = 0
    for plik in pliki:
        dane = json.loads(plik.read_text(encoding="utf-8-sig"))
        if not isinstance(dane, dict) or "nodes" not in dane:
            print(f"\n{plik.name}: to nie jest eksport workflow, pomijam")
            continue
        czyste = wyczysc_workflow(dane, zamiany)
        nazwa = wyczysc_tekst(plik.name, zamiany)
        (WYNIK / nazwa).write_text(json.dumps(czyste, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        uwagi = list(dict.fromkeys(teksty(czyste)))
        razem += len(uwagi)
        print(f"\n{plik.name} -> {WYNIK / nazwa}")
        if not uwagi:
            print("   nic podejrzanego")
        for gdzie, opis, co in uwagi:
            print(f"   SPRAWDŹ: {opis}: {skroc(co)}   [{gdzie}]")
    print(f"\nDo ręcznego sprawdzenia: {razem}. Oryginały są bez zmian.")
    print("Skrypt nie wykryje wszystkiego. Przejrzyj pliki w folderze workflows przed publikacją.")


if __name__ == "__main__":
    main()
