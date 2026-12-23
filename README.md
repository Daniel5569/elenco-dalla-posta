# Elenco dalla posta

Legge una casella di posta e prepara due elenchi: **chi aspetta ancora una risposta** e **quali documenti mancano a ogni cliente**. Legge soltanto: non spedisce, non sposta e non cancella niente.

*Progetto dimostrativo di Daniel Ciafro: aziende, persone e mail sono inventate. Nessuna casella vera è ancora stata letta.*

![I documenti che mancano, con il messaggio pronto da copiare](docs/documenti.png)

## Come funziona

1. **Apre la casella in sola lettura** e mette insieme le mail della stessa conversazione.
2. **Un modello di IA capisce** di cosa si parla e a chi tocca rispondere, e cita la frase da cui l'ha capito.
3. **Il codice controlla** che quella frase esista davvero nella mail. Se non c'è, la riga diventa "da controllare".
4. **Prepara una pagina e un foglio Excel**, con il messaggio per il cliente pronto da copiare.

## Come provarlo

Servono Git e Python 3.11 o più nuovo. Nessuna chiave, nessuna password.

```
git clone https://github.com/Daniel5569/elenco-dalla-posta.git
python -m pip install -r elenco-dalla-posta/requirements.txt
python elenco-dalla-posta/prova.py
```

Accende un server di posta finto sul computer, legge due caselle inventate da 60 mail e apre le due pagine. Le risposte del modello sono quelle vere, registrate il 22/12/2026.

## I numeri

| Prova su due caselle inventate da 60 mail | Attesi | Trovati | In più |
|---|---|---|---|
| Conversazioni in sospeso | 16 | **16** | 1 |
| Documenti del mese | 29 | **29** | 0 |

Su mail ambigue ha sbagliato 2 volte su 2, poi è stato corretto: [la storia completa](docs/DETTAGLI.md#la-prova-sulle-caselle-22122026). Test automatici: 103, tutti superati.

## Fatto con

Python, IMAP, Pydantic, Excel (openpyxl), pdfplumber.

## Cosa non è ancora provato

- Nessuna casella vera: solo un server finto, con mail corte e pulite. Su posta vera il risultato sarà più basso.
- L'accesso a Gmail e Microsoft 365 è scritto, ma provato solo con un servizio finto.
- Legge solo la posta in arrivo e quella inviata, non le altre cartelle.

## Per chi vuole i dettagli

[Dettagli tecnici, prove e limiti](docs/DETTAGLI.md): uso con una casella, sola lettura, cosa resta sul computer e per quanto, foto e scansioni.

## Licenza

Il codice si può leggere e provare. Per usarlo in un'azienda o in un altro prodotto, scrivere a Daniel Ciafro.
