## Aplikacja webowa do obsługi zleceń wypału ceramiki

### Problem biznesowy i zakres:

Mała pracownia ceramiczna świadcząca usługę wypału przyjmuje zlecenia od wielu klientów. Przy obsłudze przez telefon, e-mail, wiadomości i arkusz trudno szybko ustalić, jakie zlecenia należą do konkretnego klienta, które są w realizacji, ile kosztują i czy są już gotowe do odbioru.

### Cel produktu:

Stworzyć aplikację webową, w której klient zakłada konto, loguje się, tworzy zlecenia wypału i śledzi ich status, a pracownik pracowni obsługuje te zlecenia w jednym panelu.

### MVP

- Klient rejestruje konto i loguje się do aplikacji.

- Zalogowany klient tworzy zlecenie wypału.

- Klient ma panel „Moje zlecenia” i widzi tylko własne zlecenia.

- Pracownik loguje się do panelu pracowni i widzi wszystkie zlecenia.

- Pracownik otwiera zlecenie, uzupełnia wagę i cenę oraz zmienia status.

- Klient widzi aktualny status, wagę i cenę w szczegółach swojego zlecenia.

### Nasze DoD:

Story jest Done dopiero wtedy, gdy spełnia kryteria akceptacji, działa w aplikacji, ma adekwatne testy, kod jest w repozytorium, Pull Request został przejrzany i scalony do main, zadanie jest zamknięte w Jirze i funkcję da się pokazać na Sprint Review.

### Zespół i role:

- Product Owner - Krystian Rucki

- Scrum Master - Seweryn Satro

- Developer - Szymon Ptasznik

### Running locally

Requirements: Python 3.12+ and Git.

```bash
git clone https://github.com/KrystianRucki/RentOven.git
cd RentOven
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The app is available at http://127.0.0.1:8000/. The database is a local SQLite file (`db.sqlite3`, not committed).

Optional sample data for development (one customer with orders in every status):

```bash
python manage.py seed_demo
```

Sign in as `user@example.com` with the password `Password123!`. Running the command again resets this customer's orders. It works only with `DJANGO_DEBUG` on.

Run tests (they also need the test-only packages):

```bash
pip install -r requirements-dev.txt
python manage.py test
```

Optional environment variables: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (`1`/`0`), `DJANGO_ALLOWED_HOSTS` (comma separated), `RENTOVEN_WORKSHOP_EMAIL`, `RENTOVEN_WORKSHOP_PHONE`.

### Dependencies and licences

| Component | Used for | Licence |
|---|---|---|
| [Django](https://www.djangoproject.com/) | web framework | BSD-3-Clause |
| [reportlab](https://www.reportlab.com/opensource/) | building the A6 package label PDF and its Code128 barcode | BSD |
| [pypdf](https://pypi.org/project/pypdf/) | tests only: reading text back from generated labels (`requirements-dev.txt`) | BSD-3-Clause |
| [DejaVu Sans](https://dejavu-fonts.github.io/) 2.37, regular and bold (`orders/fonts/`) | label font with Polish letters | Bitstream Vera / DejaVu licence, free to use and redistribute (`orders/fonts/DejaVu-LICENSE.txt`) |
