# Automatyzacja obsługi leadów (n8n + LLM)

Workflow przyjmuje zapytanie z formularza reklamowego, ocenia je modelem językowym, zapisuje w rejestrze i wysyła powiadomienie ze szkicem odpowiedzi na Telegram lub e-mail. Decyzję o wysłaniu odpowiedzi podejmuje człowiek.

Projekt demonstracyjny. Firma "TermoDom Śląsk" i wszystkie zapytania są fikcyjne. Formularz zastępuje skrypt `wyslij_lead.py`, który wysyła dane na webhook.

## Jak działa

```mermaid
flowchart LR
    A[Formularz<br>webhook] --> B[Czyszczenie danych]
    B --> C[Ocena LLM<br>structured output]
    C --> D[Zapis w Google Sheets]
    D --> E{Lead z oferty?}
    E -- tak --> K{Wybrany kanał}
    K --> T[Telegram<br>ze szkicem]
    K --> F[E-mail ze szkicem<br>i przyciskami oceny]
    E -- nie --> G[Tylko rejestr]
    F --> H[Ocena i uwagi<br>drugi workflow]
    H --> D2[Aktualizacja wiersza]
```

Kanał wybiera się polem w węźle "Ustawienia": `email` (ustawiony w plikach) albo `telegram`. Główny workflow i workflow błędów mają osobne ustawienie.

Trzeci workflow wysyła alert na wybrany kanał, gdy którykolwiek z pozostałych zakończy się błędem.

## Wyniki testów

Zestaw 8 zapytań: dobre leady, usługi spoza oferty, zły region, brak telefonu, brak e-maila, spam.

| Test | Przed poprawką | Po poprawce |
|---|---|---|
| Zgodność oceny leada z oczekiwaną | 7 z 8 | 8 z 8 |
| Wiersze zapisane przy 8 równoległych zapytaniach | 6 z 8 | 8 z 8 |
| Ta sama pilność przy powtórzeniu jednego leada | raz "wysoka", raz "srednia" | 6 z 6 "wysoka" |

To mały zestaw testowy, więc wyniki pokazują działanie projektu, a nie jakość na dużej liczbie leadów.

## Najważniejsze decyzje

- **Zapis przed powiadomieniem.** Lead trafia do rejestru, nawet jeśli wysyłka powiadomienia się nie uda.
- **Dopisywanie wierszy po stronie Google** (opcja "Minimise API Calls"). Wcześniej równoległe wykonania nadpisywały sobie wiersze.
- **Pilność opisana regułami i dzisiejszą datą.** Bez nich model sam zgadywał granicę.
- **Awaria modelu nie gubi leada.** Lead jest zapisywany z oceną `brak_oceny`, a powiadomienie prosi o ręczną ocenę. Zabezpieczenie powstało po prawdziwej awarii: skończyły się środki na API i leady nie docierały do rejestru.
- **Telefon i e-mail nie trafiają do modelu.** Do oceny nie są potrzebne.
- **Szkic odpowiedzi blokowany warunkiem** dla spamu i leadów spoza oferty, a nie tylko poleceniem w prompcie.
- **Webhook wymaga klucza** w nagłówku.

## Uruchomienie

1. Uruchom n8n i zaimportuj pliki z folderu `workflows`.
2. Podłącz własne poświadczenia: Google Sheets, Gmail, Telegram, model językowy, Header Auth (nazwa nagłówka `X-Webhook-Key`).
3. Wskaż własny arkusz, adres odbiorcy i Chat ID w Telegramie. W plikach są wartości zastępcze.
4. W ustawieniach dwóch głównych workflow wybierz workflow błędów jako Error Workflow.
5. Zapisz klucz webhooka w pliku `klucz.txt` obok skryptu, opublikuj workflow i wyślij zapytania:

```
pip install requests
python wyslij_lead.py wszystkie prod
```

## Ograniczenia

- Ocena leada przyciskami działa tylko z e-maila.
- Projekt działa lokalnie, a przyciski w e-mailu prowadzą do `localhost`.
- Formularz Meta Lead Ads nie jest jeszcze podłączony.
- Przed użyciem z prawdziwymi danymi potrzebne są: serwer z HTTPS, umowy powierzenia danych i strona potwierdzenia oceny.

## Technologie

n8n, Docker, LLM API, Google Sheets API, Gmail API, Telegram Bot API, webhooki, OAuth 2.0, Python
