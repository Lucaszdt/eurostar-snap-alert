import os
import time
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

# Colle ici ton URL qui fonctionne en remplaçant 2026-12-10 par {date}
BASE_URL = "https://snap.eurostar.com/uk-en/search?adult=1&origin=7015400&destination=8727100&outbound={date}"
DATES = ["2026-12-10", "2026-12-11", "2026-12-12"]

EMAIL_SENDER = os.environ["EMAIL_SENDER"]
EMAIL_APP_PASSWORD = os.environ["EMAIL_APP_PASSWORD"]
EMAIL_RECEIVER = os.environ["EMAIL_RECEIVER"]


def send_email(subject: str, body: str):
    msg = EmailMessage()
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(EMAIL_SENDER, EMAIL_APP_PASSWORD)
        smtp.send_message(msg)
    print("E-mail d'alerte envoyé avec succès !")


def check_dates() -> list[tuple[str, str]]:
    available = []

    sold_out_indicators = [
        "no snap tickets are available",
        "sold out",
        "no trains available",
        "no tickets available",
        "complet",
        "aucun train",
        "sorry, there are no"
    ]
    available_indicators = ["£", "€", "morning", "afternoon", "select"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            locale="en-GB"
        )
        page = context.new_page()

        try:
            for i, date in enumerate(DATES):
                url = BASE_URL.format(date=date)
                print(f"\n--- Vérification du {date} ---")
                page.goto(url, wait_until="networkidle", timeout=45000)
                time.sleep(3)

                # Ferme la bannière de cookies uniquement au premier chargement
                if i == 0:
                    for btn_text in ["Allow all cookies", "Accept all", "Accept All", "Tout accepter"]:
                        try:
                            btn = page.get_by_role("button", name=btn_text, exact=False)
                            if btn.is_visible(timeout=2000):
                                btn.click()
                                time.sleep(3)
                                break
                        except Exception:
                            pass

                content = page.inner_text("body").lower()
                print("Extrait :", content[:250].replace("\n", " "))

                is_sold_out = any(word in content for word in sold_out_indicators)
                has_price_or_slot = any(word in content for word in available_indicators)

                if has_price_or_slot and not is_sold_out:
                    print(f"-> BILLETS DÉTECTÉS pour le {date} !")
                    available.append((date, url))
                else:
                    print(f"-> Rien pour le {date}.")

        except Exception as e:
            print(f"Erreur lors du chargement : {e}")
        finally:
            browser.close()

    return available


if __name__ == "__main__":
    print("Vérification Eurostar Snap (Londres -> Paris, 10-12 déc. 2026)...")
    dispo = check_dates()
    if dispo:
        dates_str = ", ".join(d for d, _ in dispo)
        links = "\n".join(f"- {d} : {u}" for d, u in dispo)
        send_email(
            subject=f"🚆 Eurostar Snap dispo : Londres -> Paris ({dates_str})",
            body=f"Des billets sont disponibles sur Eurostar Snap !\n\nRéserve vite ici :\n{links}"
        )
    else:
        print("\nAucun billet disponible sur les 3 dates pour le moment.")
