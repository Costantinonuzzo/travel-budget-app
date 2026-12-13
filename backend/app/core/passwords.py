"""Regole minime sulle password (v0.1).

Seguono le linee guida NIST SP 800-63B: lunghezza minima, nessun obbligo di simboli,
blocco delle password più comuni o legate all'email. Il controllo contro le password
trapelate (es. Have I Been Pwned) è previsto in una release successiva.
"""

MIN_LENGTH = 10
MAX_LENGTH = 128  # limite alto per evitare hash Argon2 su input enormi

# Password comuni di almeno 10 caratteri (quelle più corte sono già escluse dalla lunghezza)
COMMON_PASSWORDS = frozenset(
    {
        "0123456789",
        "1234567890",
        "12345678910",
        "1234567891",
        "123456789a",
        "123456789q",
        "1111111111",
        "0000000000",
        "1q2w3e4r5t",
        "1q2w3e4r5t6y",
        "q1w2e3r4t5",
        "1qaz2wsx3edc",
        "qwertyuiop",
        "qwertyuiop123",
        "qwerty1234",
        "qwerty12345",
        "qwerty123456",
        "asdfghjkl1",
        "asdfghjkl123",
        "zxcvbnm123",
        "abcdefghij",
        "abcd123456",
        "abc1234567",
        "password12",
        "password123",
        "password1234",
        "password12345",
        "passwordpassword",
        "password!",
        "password1!",
        "p@ssw0rd123",
        "passw0rd123",
        "administrator",
        "admin12345",
        "admin123456",
        "iloveyou123",
        "iloveyou12",
        "welcome123",
        "welcome1234",
        "letmein123",
        "sunshine123",
        "princess123",
        "football123",
        "baseball123",
        "superman123",
        "starwars123",
        "dragon1234",
        "monkey1234",
        "master1234",
        "trustno1234",
        "michael123",
        "charlie123",
        "computer123",
        "changeme123",
        "ciao123456",
        "ciaociao123",
        "passworditalia",
        "juventus123",
        "napoli1926",
        "forzainter",
        "forzamilan",
        "forzajuve",
        "forzanapoli",
        "forzaroma1",
        "travelbudget",
        "travelbudget1",
    }
)


def password_problems(password: str, email: str | None = None) -> list[str]:
    """Restituisce i motivi (in italiano) per cui la password non è accettabile."""
    problems: list[str] = []
    if len(password) < MIN_LENGTH:
        problems.append(f"La password deve avere almeno {MIN_LENGTH} caratteri.")
    if len(password) > MAX_LENGTH:
        problems.append(f"La password non può superare {MAX_LENGTH} caratteri.")

    lowered = password.strip().lower()
    if lowered in COMMON_PASSWORDS:
        problems.append("Questa password è tra le più usate: scegline una meno prevedibile.")
    if lowered and len(set(lowered)) == 1:
        problems.append("La password non può essere un solo carattere ripetuto.")
    if email:
        email_lower = email.strip().lower()
        local_part = email_lower.split("@", 1)[0]
        if lowered in {email_lower, local_part}:
            problems.append("La password non può coincidere con l'email.")
    return problems
