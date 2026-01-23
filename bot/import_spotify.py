"""Script per importare movimenti da file Spotify (CSV/XLSX)."""

import pandas as pd
from sqlalchemy.orm import sessionmaker
from bot.database import get_engine, get_session
from bot.models import User, Transaction, TransactionTypeEnum, TransactionStatusEnum
from bot.config import SPOTIFY_MONTHLY_COST

def import_spotify_movements(file_path: str):
    # Carica il file (CSV o XLSX)
    if file_path.endswith('.csv'):
        df = pd.read_csv(file_path)
    else:
        df = pd.read_excel(file_path)

    session = get_session()
    try:
        # Supponiamo che la prima riga abbia i nomi utenti e saldo, le righe successive i movimenti
        utenti = [col for col in df.columns if col not in ("Saldo", "Spotify", "Link", "Master", "Baldo")]
        for utente in utenti:
            user = session.query(User).filter_by(username=utente).first()
            if not user:
                user = User(username=utente)
                session.add(user)
                session.commit()
            # Versamenti (sotto il nome)
            versamenti = df[utente].dropna().tolist()
            for v in versamenti:
                if isinstance(v, (int, float)) and v > 0:
                    t = Transaction(user_id=user.id, type=TransactionTypeEnum.PAYMENT, amount=v, status=TransactionStatusEnum.APPROVED, description="Importato da file Spotify")
                    session.add(t)
            # Addebiti (sotto saldo)
            if "Saldo" in df.columns:
                addebiti = df["Saldo"].dropna().tolist()
                for a in addebiti:
                    if isinstance(a, (int, float)) and a < 0:
                        t = Transaction(user_id=user.id, type=TransactionTypeEnum.DEBIT, amount=abs(a), status=TransactionStatusEnum.APPROVED, description="Addebito Spotify importato")
                        session.add(t)
        session.commit()
        print("Importazione completata.")
    finally:
        session.close()

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python import_spotify.py <file_path>")
    else:
        import_spotify_movements(sys.argv[1])
