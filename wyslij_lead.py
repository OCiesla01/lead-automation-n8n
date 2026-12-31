"""Wysyła testowe zapytania (leady) do webhooka w n8n. Udaje formularz z reklamy.

Użycie:
    py wyslij_lead.py              wysyła pierwszy lead na adres TESTOWY
    py wyslij_lead.py 3            wysyła lead nr 3 (numery 1-8)
    py wyslij_lead.py wszystkie    wysyła wszystkie leady po kolei
    py wyslij_lead.py 3 prod       wysyła na adres PRODUKCYJNY (workflow musi być aktywny)
    py wyslij_lead.py 1 bezklucza  wysyła BEZ klucza (test, czy webhook odrzuca obcych)

Klucz do webhooka skrypt czyta z pliku klucz.txt, który leży w tym samym folderze.
W pliku ma być sama wartość klucza, w jednej linii.
"""
import json
import os
import sys
import time

import requests

TEST = "http://localhost:5678/webhook-test/lead"
PROD = "http://localhost:5678/webhook/lead"
NAGLOWEK = "X-Webhook-Key"
PLIK_KLUCZA = "klucz.txt"
SLOWA = ("prod", "bezklucza")


def wczytaj_klucz():
    if not os.path.exists(PLIK_KLUCZA):
        print(f"Uwaga: nie ma pliku {PLIK_KLUCZA}, wysyłam bez klucza.")
        return None
    with open(PLIK_KLUCZA, encoding="utf-8") as f:
        klucz = f.read().strip()
    if not klucz:
        print(f"Uwaga: plik {PLIK_KLUCZA} jest pusty, wysyłam bez klucza.")
        return None
    return klucz


def wyslij(lead, adres, klucz):
    naglowki = {NAGLOWEK: klucz} if klucz else {}
    try:
        r = requests.post(adres, json=lead, headers=naglowki, timeout=30)
    except requests.exceptions.ConnectionError:
        print("Brak połączenia. Czy n8n działa pod adresem http://localhost:5678 ?")
        return
    print(f"{lead['imie'].strip():22} -> kod {r.status_code}  {r.text[:120]}")


if __name__ == "__main__":
    with open("leady.json", encoding="utf-8") as f:
        leady = json.load(f)
    argumenty = sys.argv[1:]
    adres = PROD if "prod" in argumenty else TEST
    klucz = None if "bezklucza" in argumenty else wczytaj_klucz()
    numery = [a for a in argumenty if a not in SLOWA]
    co = numery[0] if numery else "1"
    if co == "wszystkie":
        for lead in leady:
            wyslij(lead, adres, klucz)
            time.sleep(1)
    else:
        wyslij(leady[int(co) - 1], adres, klucz)
