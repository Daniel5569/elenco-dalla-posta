# Elenco dalla posta

Legge una casella di posta in **sola lettura** e prepara un elenco, in una pagina HTML e in un foglio Excel. Non spedisce niente.

- **sospesi**: per ogni conversazione chi deve rispondere, da quanti giorni, su cosa, con la frase da cui si capisce.
- **documenti**: per ogni cliente quali documenti del mese sono arrivati, quali mancano, e il messaggio da copiare.

Progetto dimostrativo di Daniel Ciafro. **Aziende, persone e mail della prova sono inventate; nessuna casella vera e' ancora stata letta.**

![I documenti che mancano, con il messaggio pronto](docs/documenti.png)

## Come provarlo in 3 comandi

Servono Git e Python 3.11 o piu' nuovo (provato con 3.13 su Windows 11). Nessuna chiave, nessuna password.

```
git clone https://github.com/Daniel5569/elenco-dalla-posta.git
python -m pip install -r elenco-dalla-posta/requirements.txt
python elenco-dalla-posta/prova.py
```

Accende un server di posta finto su questo computer con due caselle inventate da 60 mail, le legge e apre le due pagine.
Le risposte del modello sono quelle vere, registrate il 22/12/2026.

## Uso con una casella

```
cd elenco-dalla-posta
set POSTA_PASSWORD=...        (mai nel file di configurazione: il programma lo rifiuta)
set MOTORE=api                (con MODELLO_URL, MODELLO_NOME, MODELLO_CHIAVE)
python avvia.py esempi/sospesi.toml
```

**Microsoft 365, Outlook.com, Gmail:** niente password. Si copia `esempi/microsoft.toml` e una volta sola si lancia `python avvia.py FILE --collega`: si apre la pagina del servizio e la persona accetta. **Mai provato con Microsoft o Google veri, solo con un servizio finto.**

Ogni mattina: un'attivita' pianificata di Windows che lancia lo stesso comando. Non e' stata impostata ne' provata.
Se qualcosa va storto il programma si ferma e scrive "Elenco NON preparato": i file restano quelli del giorno prima (fino alla scadenza, vedi sotto), la data e' in cima alla pagina.

## Chi fa cosa

| Codice | Modello |
|---|---|
| conversazioni, doppioni, date, giorni, mesi, messaggio da copiare | di cosa parla la mail, a chi tocca |
| controlla che la frase citata esista nella mail e l'allegato nel messaggio | cita la frase esatta |

Se la frase non si ritrova, la riga diventa "da controllare". La frase dimostra che quelle parole esistono, non che il modello le abbia capite bene.

## Sola lettura

Le cartelle si aprono con `EXAMINE` e le mail si leggono con `BODY.PEEK`. Ogni altro comando che modifica viene bloccato prima di partire (13 casi nei test).

Con Microsoft e Google (`servizio` nella configurazione) partono solo richieste GET, solo verso il servizio, e il permesso stesso e' di sola lettura (`Mail.Read`, `gmail.readonly`). Se il servizio ne concede di piu' larghi il programma si ferma. Il permesso si salva cifrato con l'account Windows di chi usa il computer.
Con utente e password il limite sta solo nel programma: quella password, di suo, permetterebbe anche di modificare e cancellare.

## Il server deve dimostrare chi e'

Con utente e password il programma controlla il certificato del server prima di mandare la password (dal 23/12/2026; prima cifrava ma non controllava). Provato il collegamento, senza entrare in nessuna casella, con `imaps.aruba.it`, `pop.securemail.pro` (Register) e `imap.gmail.com`. Con Register non usare `imap.register.it`: il certificato non vale per quel nome.

## Il modello

- `MODELLO_URL` deve essere https. In http si accetta solo un modello su questo stesso computer.
- `MOTORE=claude` (la riga di comando delle prove) funziona solo con una casella finta su questo computer. Con una vera il programma si ferma prima di leggerla.
- Alcuni modelli rifiutano il parametro `temperature`: il programma riprova una volta senza, e se lo ricorda finche' resta acceso. Senza quel parametro due letture della stessa mail possono dare risposte un po' diverse. **Provato solo con un servizio finto.**

## Che cosa resta sul computer, e per quanto

| Che cosa | Dove | Quando sparisce |
|---|---|---|
| Pagina e foglio, **non cifrati** | cartella `uscita` | sostituiti a ogni elenco riuscito; cancellati dopo `cancella_dopo_giorni` (15) senza un elenco nuovo |
| Memoria delle letture, cifrata con l'account Windows | `%LOCALAPPDATA%\elenco-dalla-posta` | vedi sotto |
| Permesso di Microsoft o Google, cifrato allo stesso modo | la stessa cartella | si toglie a mano |

**La memoria.** Una conversazione (o un cliente, nella modalita' documenti) gia' letta e non cambiata non torna al modello. Per ricordarlo si conserva un dato personale, ridotto al minimo: un'impronta del testo, il giorno della lettura e la risposta che si vede comunque nella pagina (argomento, frase citata, a chi tocca, documento, allegato). Mai il testo delle mail, gli indirizzi dei mittenti o le trascrizioni delle foto; un indirizzo sconosciuto puo' comparire in una nota, come nella pagina.
- Se la conversazione cambia, esce dal periodo o non c'e' piu' nella casella, la sua voce sparisce al primo elenco riuscito.
- Ogni voce scade dopo `ricorda_giorni` (30) dalla lettura: la conversazione viene riletta. Anche ogni modifica al programma o al modello fa rileggere tutto.
- Con `ricorda_giorni = 0` non si conserva niente e tutto torna al modello ogni mattina. Lo stesso succede fuori da Windows.
- Le letture non riuscite non si ricordano. Se arriva un documento nuovo di un cliente, tutte le sue mail e foto del periodo vengono rilette.

**La cancellazione.** Il controllo si fa a ogni avvio, anche se poi la casella non si apre (password cambiata, permesso tolto). Se il programma non viene piu' avviato serve l'attivita' giornaliera di Windows, da creare una volta: `python avvia.py FILE --attiva-pulizia`. Va lanciata dalla cartella da cui si lancia l'elenco. Provata il 23/12/2026 su un computer solo. Se il programma o Python vengono disinstallati non parte: prima si cancella a mano. Un file aperto in Excel si cancella al tentativo dopo. Con `cancella_dopo_giorni = 0` e' spenta. Le copie fatte da altri (copie di sicurezza, mail) restano.

## Foto e scansioni

Solo nella modalita' documenti: JPG, PNG e PDF senza testo, fino a 10 MB e 5 pagine. Due richieste separate: una trascrive la pagina, l'altra guarda la foto e dice che documento e' e di che date. Se non coincidono, o la data non si legge, la riga e' "da controllare". Se il modello sbaglia due volte nello stesso modo l'errore passa. L'immagine intera va al modello scelto; con `foto = false` non parte.

**Prova sulle foto (22/12/2026):** 12 allegati costruiti al computer, 6 clienti, 12 righe, soluzioni in git prima, una prova sola, `haiku`: 11 giuste, nessun errore passato per buono, 1 mandata a controllare senza motivo (tre scontrini in una foto). Quel difetto e' stato corretto dopo: le stesse risposte ora danno 12 su 12, ma non e' una prova nuova. Rifare i conti: `python -m prove.prova_foto registrate`. **Foto vere: mai provate.**

## La prova sulle caselle (22/12/2026)

Due caselle inventate da 60 mail su un server IMAP finto, soluzioni in git prima della prova, una prova sola, modello `haiku`.

| | Attesi | Giusti | Mancati | In piu' o sbagliati |
|---|---|---|---|---|
| In sospeso | 16 | 16 | 0 | 1 |
| Documenti | 29 | 29 | 0 | 0 |

Impronta delle caselle identica prima e dopo. Rifare i conti senza modello: `python -m prove.prova registrate`. Test: `python -m pytest -q`.
Dopo la prova sono cambiati solo il nome mostrato e il testo del messaggio da copiare; i conti rifatti sono uguali.

**Mail ambigue (23/12/2026):** su una casella nuova da 25 mail le 10 conversazioni chiare erano giuste, le 2 ambigue sbagliate: il modello aveva tirato a indovinare. Aggiunta una regola alle istruzioni; poi 6 su 6 su mail nuove (3 ambigue, 3 chiare). Rifatta la casella da 60 con la regola: 16 su 16, ma 2 righe in piu' invece di 1. I numeri della tabella sono quelli di prima della regola.

**Limite della prova:** mail, soluzioni e istruzioni al modello le ha scritte la stessa mano, e le mail sono corte e pulite. Il risultato su posta vera sara' piu' basso; di quanto non si sa.

## Cosa manca

- Provato solo sul server finto, mai su un server di posta vero.
- Mai provato con un fornitore di IA via internet, solo con un servizio finto e con `haiku` dalla riga di comando.
- L'accesso OAuth non e' mai stato provato con Microsoft o Google veri.
- Gmail concede circa 100 mail al minuto (60 unita' l'una su 6.000): una casella con 1.000 mail richiede circa 10 minuti.
- Si leggono solo la posta in arrivo e quella inviata: le mail archiviate o spostate in altre cartelle non si vedono.
- Le foto HEIC (il formato di base dell'iPhone) non si leggono: la riga resta da controllare o la pagina chiede di aprirle.
- Quello che si decide a voce o su WhatsApp non si vede.

## Licenza

Il codice si puo' leggere e provare. Per usarlo in un'azienda o in un altro prodotto, scrivere a Daniel Ciafro.
