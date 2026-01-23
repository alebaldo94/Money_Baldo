"""Script per importare movimenti da file Spotify Excel."""

import pandas as pd
from datetime import datetime
from bot.database import get_session
from bot.models import User, Transaction, TransactionTypeEnum, TransactionStatusEnum, RoleEnum

# Mappatura username Telegram per ogni utente
# telegram_id: usa ID reali per utenti conosciuti, ID negativi come placeholder per altri
UTENTI_CONFIG = {
    "Baldo": {"telegram_id": 349614447, "col_idx": 1},      # Master - Colonna B
    "Micci": {"telegram_id": -1, "col_idx": 3},              # Colonna D (placeholder)
    "Deidda": {"telegram_id": -2, "col_idx": 5},             # Colonna F (placeholder)
    "Bred": {"telegram_id": -3, "col_idx": 7},               # Colonna H (placeholder)
    "Checchi": {"telegram_id": -4, "col_idx": 9},            # Colonna J (placeholder)
    "Fox": {"telegram_id": -5, "col_idx": 11},               # Colonna L (placeholder)
}


def import_spotify_movements(file_path: str):
    """Importa i movimenti dal file Excel Spotify."""

    # Carica il file Excel senza header (la prima riga contiene già dati)
    df = pd.read_excel(file_path, header=0)

    session = get_session()

    try:
        print("=== Importazione Movimenti Spotify ===\n")

        # Per ogni utente
        for utente, config in UTENTI_CONFIG.items():
            col_idx = config["col_idx"]
            telegram_id = config["telegram_id"]
            print(f"Elaborazione utente: {utente}")

            # Cerca utente per username o telegram_id
            user = session.query(User).filter_by(username=utente).first()
            if not user:
                user = session.query(User).filter_by(telegram_id=telegram_id).first()

            if not user:
                # Crea nuovo utente
                role = RoleEnum.MASTER if utente == "Baldo" else RoleEnum.CLIENT
                user = User(
                    telegram_id=telegram_id,
                    username=utente,
                    role=role
                )
                session.add(user)
                session.commit()
                print(f"  Creato utente: {utente} (telegram_id: {telegram_id})")
            else:
                print(f"  Utente esistente: {user.username} (telegram_id: {user.telegram_id})")

            # Conta transazioni
            versamenti_count = 0
            addebiti_count = 0

            # Itera sulle righe
            for idx, row in df.iterrows():
                # Prendi la data dalla prima colonna
                data_col = df.columns[0]
                data_raw = row[data_col]

                # Salta righe senza data valida
                if pd.isna(data_raw):
                    continue

                # Converti data
                if isinstance(data_raw, str):
                    try:
                        data = datetime.strptime(data_raw, "%Y-%m-%d")
                    except:
                        continue
                elif isinstance(data_raw, datetime):
                    data = data_raw
                else:
                    continue

                # Prendi il valore versamento (colonna utente)
                col_versamento = df.columns[col_idx]
                versamento = row[col_versamento]

                # Prendi il valore saldo/variazione (colonna successiva)
                col_saldo = df.columns[col_idx + 1]
                variazione = row[col_saldo]

                # Se c'è un versamento (valore positivo significativo)
                if pd.notna(versamento) and isinstance(versamento, (int, float)) and versamento > 5:
                    # Controlla se transazione già esiste
                    existing = session.query(Transaction).filter(
                        Transaction.user_id == user.id,
                        Transaction.type == TransactionTypeEnum.PAYMENT,
                        Transaction.amount == float(versamento),
                        Transaction.description.like(f"%{data.strftime('%Y-%m-%d')}%")
                    ).first()

                    if not existing:
                        t = Transaction(
                            user_id=user.id,
                            type=TransactionTypeEnum.PAYMENT,
                            amount=float(versamento),
                            status=TransactionStatusEnum.APPROVED,
                            description=f"Versamento importato - {data.strftime('%Y-%m-%d')}",
                            created_at=data
                        )
                        session.add(t)
                        versamenti_count += 1

                # Se c'è un addebito (variazione negativa = -3 o -3.5)
                if pd.notna(variazione) and isinstance(variazione, (int, float)) and variazione < 0:
                    addebito = abs(variazione)

                    # Controlla se transazione già esiste
                    existing = session.query(Transaction).filter(
                        Transaction.user_id == user.id,
                        Transaction.type == TransactionTypeEnum.DEBIT,
                        Transaction.amount == float(addebito),
                        Transaction.description.like(f"%{data.strftime('%Y-%m-%d')}%")
                    ).first()

                    if not existing:
                        t = Transaction(
                            user_id=user.id,
                            type=TransactionTypeEnum.DEBIT,
                            amount=float(addebito),
                            status=TransactionStatusEnum.APPROVED,
                            description=f"Addebito Spotify mensile - {data.strftime('%Y-%m-%d')}",
                            created_at=data
                        )
                        session.add(t)
                        addebiti_count += 1

            session.commit()
            print(f"  Versamenti importati: {versamenti_count}")
            print(f"  Addebiti importati: {addebiti_count}")
            print()

        # Riepilogo finale
        print("=== Riepilogo ===")
        users = session.query(User).all()
        for u in users:
            trans = session.query(Transaction).filter_by(user_id=u.id).all()
            tot_versamenti = sum(t.amount for t in trans if t.type == TransactionTypeEnum.PAYMENT)
            tot_addebiti = sum(t.amount for t in trans if t.type == TransactionTypeEnum.DEBIT)
            saldo = tot_versamenti - tot_addebiti
            print(f"{u.username}: Versamenti €{tot_versamenti:.2f}, Addebiti €{tot_addebiti:.2f}, Saldo €{saldo:.2f}")

        print("\nImportazione completata!")

    except Exception as e:
        print(f"Errore durante importazione: {e}")
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python import_spotify.py <file_path>")
        print("Esempio: python import_spotify.py Spotify.xlsx")
    else:
        import_spotify_movements(sys.argv[1])
