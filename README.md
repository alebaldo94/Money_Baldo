# Money_Baldo

Bot Telegram per la gestione dei debiti/crediti legati a un account Spotify condiviso.

Il bot consente agli **utenti Client** di verificare il proprio saldo (quanto devono o quanto hanno pagato) e caricare prove di pagamento, mentre l'**utente Master** (amministratore) ha visione completa di tutti i movimenti e può gestire gli utenti.

Il progetto è pensato per essere eseguito su **Raspberry Pi**, versionato su **GitHub** e sviluppato in modo modulare e sicuro.

---

## 👥 Tipologie di utenti

### 🔑 Master (Admin)

* Visualizza **tutti gli utenti**
* Visualizza **tutti i movimenti** (debiti/crediti)
* Conferma o rifiuta pagamenti caricati dai Client
* Imposta o modifica il costo mensile di Spotify
* Può correggere manualmente i saldi

### 👤 Client (Amici)

* Visualizza **solo il proprio saldo**
* Visualizza lo storico dei **propri movimenti**
* Carica:

  * importo del pagamento
  * screenshot / ricevuta
* Non vede dati di altri utenti

---

## ⚙️ Funzionalità principali

* Autenticazione utenti tramite Telegram ID
* Gestione ruoli (Master / Client)
* Calcolo automatico debito mensile Spotify
* Storico movimenti (addebiti e pagamenti)
* Upload immagini (screenshot pagamento)
* Notifiche al Master per nuovi pagamenti
* Persistenza dati locale (database)

---

## 🧱 Stack tecnologico consigliato

* **Linguaggio:** Python 3.11+
* **Bot framework:** python-telegram-bot
* **Database:** SQLite (con possibilità futura di PostgreSQL)
* **ORM:** SQLAlchemy
* **Hosting:** Raspberry Pi (Linux)
* **Versionamento:** GitHub
* **Gestione segreti:** variabili d'ambiente (.env)

---

## 📁 Struttura del progetto

```
spotify-telegram-bot/
│
├── bot/
│   ├── __init__.py
│   ├── main.py              # entrypoint
│   ├── config.py            # env, token, admin id
│   ├── database.py          # engine + session
│   ├── models.py            # User, Transaction
│   ├── handlers/
│   │   ├── start.py
│   │   ├── client.py
│   │   ├── master.py
│   │   └── payments.py
│   └── services/
│       ├── auth.py
│       ├── balance.py
│       └── notifications.py
│
├── data/
│   └── bot.db
│
├── .env.example
├── requirements.txt
├── README.md
└── LICENSE
```

---

## 🗄️ Modello dati (concettuale)

### User

* telegram_id (unique)
* username
* role (MASTER / CLIENT)
* created_at

### Transaction

* id
* user_id
* type (DEBIT / PAYMENT)
* amount
* description
* image_path (opzionale)
* status (PENDING / APPROVED / REJECTED)
* created_at

---

## 🤖 Comandi Telegram (bozza)

### Client

* `/start`
* `/saldo`
* `/movimenti`
* `/paga` → guida passo-passo (importo + immagine)

### Master

* `/utenti`
* `/movimenti_all`
* `/conferma <id>`
* `/rifiuta <id>`
* `/set_costo <importo>`

---

## 🔐 Sicurezza

* Controllo accessi basato su Telegram ID
* Ruoli gestiti a database
* Il Master ID è definito via variabile d'ambiente
* Upload file limitato a immagini

---

## 🚀 Deploy su Raspberry Pi

1. Clona il repository
2. Crea virtualenv Python
3. Configura `.env`
4. Installa dipendenze
5. Avvia il bot (consigliato via systemd)

---

## 📌 Roadmap futura

* Reminder automatici mensili
* Export CSV
* Dashboard web
* Multi-account Spotify

---

# 🧠 ISTRUZIONI PER CLAUDE CODE

Usa queste istruzioni come **prompt iniziale** per lo sviluppo del progetto.

---

## 🎯 Obiettivo

Sviluppare un bot Telegram in Python per la gestione di debiti/crediti legati a un account Spotify condiviso, con ruoli Master e Client, database persistente e deploy su Raspberry Pi.

---

## 📋 Requisiti funzionali

1. Autenticazione automatica tramite Telegram ID
2. Ruoli utente:

   * MASTER: accesso completo
   * CLIENT: accesso solo ai propri dati
3. Calcolo saldo:

   * addebiti mensili Spotify
   * pagamenti manuali
4. Upload immagini per pagamenti
5. Stato pagamento: pending / approved / rejected
6. Notifica al Master per ogni nuovo pagamento

---

## 🧱 Requisiti tecnici

* Python 3.11+
* python-telegram-bot (async)
* SQLite + SQLAlchemy
* Codice modulare e leggibile
* Nessuna dipendenza cloud
* Compatibile con Raspberry Pi OS

---

## 📁 Linee guida di sviluppo

* Separare handlers, servizi e modelli
* Evitare logica business nei command handler
* Usare type hints
* Commentare solo parti non ovvie
* Gestire errori e input errati

---

## 🔐 Configurazione

* Usare `.env` per:

  * TELEGRAM_BOT_TOKEN
  * MASTER_TELEGRAM_ID
* Non hardcodare segreti

---

## 🧪 Testing minimo richiesto

* Creazione utente automatica al /start
* Verifica accessi per ruolo
* Calcolo saldo corretto
* Upload e salvataggio immagine

---

## 📦 Output atteso

* Repository GitHub completo
* README aggiornato
* requirements.txt
* Bot avviabile con `python bot/main.py`

---

## ⚠️ Vincoli

* Niente framework web
* Niente frontend
* Solo Telegram Bot API

---

Se possibile, privilegia soluzioni semplici, robuste e facilmente estendibili.
