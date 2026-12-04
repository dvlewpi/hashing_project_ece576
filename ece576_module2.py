import hashlib
import hmac
import os
import random
import sys
import time

# Fix Windows terminal crashes caused by emojis and special characters
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ======================================================================
#  MODULE 2: PASSWORD-HASHING MISUSE (Diagnosis Follow-ups)
#
#  Five short cases. For each one the student:
#    1. Identifies the flaw           (multiple choice)
#    2. Names the Module 1 property   (multiple choice, shared list)
#    3. Picks the fix                 (multiple choice)
#    4. Writes the fix in own words   (free text, checked for key ideas)
#  Each case also has a small 'demo' that shows the flaw live, and a
#  'hint' command that is only shown on request (per Module 1 feedback).
# ======================================================================

def clear_screen():
    print("\n" + "=" * 60 + "\n")


# ----------------------------------------------------------------------
#  Shared vocabulary (Module 1 feedback: "we never learned what a salt is")
# ----------------------------------------------------------------------
GLOSSARY = {
    "hash": "A one-way function: easy to compute hash(password), infeasible to reverse.\n"
            "    The same input always gives the same output.",
    "salt": "A random value generated PER USER and stored next to that user's hash.\n"
            "    The server computes hash(salt + password). Salts are not secret; their job\n"
            "    is to make each user's hash unique, so identical passwords don't match and\n"
            "    one precomputed table can't cover everyone.",
    "pepper": "A secret value mixed into every password hash (often via HMAC). Unlike a salt,\n"
              "    it must be kept SECRET and stored somewhere other than the database\n"
              "    (an app config secret, a key vault, an HSM).",
    "work factor": "A tunable cost (iterations, rounds, memory) that makes each hash slow on\n"
                   "    purpose. Slow for one login = fine. Slow for billions of guesses = expensive.",
    "kdf": "Key Derivation Function. Password KDFs (bcrypt, scrypt, Argon2id, PBKDF2) are\n"
           "    built to be slow and/or memory-hard, unlike MD5/SHA-1/SHA-256.",
    "leak": "The 'stolen credentials' from Module 1: a copy of the user table (usernames,\n"
            "    stored hashes, salts) that an attacker walked away with. Everything in the\n"
            "    database should be assumed public after a breach.",
    "constant-time": "A comparison that takes the same time no matter where two values differ,\n"
                     "    and compares them as exact byte strings (e.g., hmac.compare_digest,\n"
                     "    PHP hash_equals / password_verify).",
}

# Properties from Module 1 that a misuse can break (shared answer list for Q2)
PROPERTIES = [
    "Whole-input binding: the hash must depend on EVERY byte of the password",
    "Exact comparison: a login succeeds only if the stored hash matches byte-for-byte",
    "Per-user uniqueness: each user needs their OWN salt so equal passwords look different",
    "Cost / slowness: hashing must be deliberately expensive to slow down guessing",
    "Secrecy of the extra secret: a pepper only helps if the attacker doesn't have it",
]


# ----------------------------------------------------------------------
#  Small helpers used by the live demos
# ----------------------------------------------------------------------
def simulated_bcrypt(data: bytes) -> str:
    """Stand-in for bcrypt's input handling: only the first 72 bytes count.
    (Real bcrypt is not in the standard library; this models the truncation only.)"""
    return hashlib.sha256(data[:72]).hexdigest()[:32]


def php_loose_equals(a: str, b: str) -> bool:
    """Models PHP's == on two numeric-looking strings: compared as numbers."""
    def as_number(s):
        try:
            return float(s)
        except ValueError:
            return None
    na, nb = as_number(a), as_number(b)
    if na is not None and nb is not None:
        return na == nb
    return a == b


def rand_hex(n):
    return "".join(random.choices("0123456789abcdef", k=n))


# ----------------------------------------------------------------------
#  Case builders. Each returns a dict. Details are randomized per run so
#  answers can't simply be copied between students / pasted from a chatbot.
# ----------------------------------------------------------------------
def build_case_truncation():
    uname_len = random.choice([53, 56, 60, 64])
    username = ("svc-" + "x" * 200)[:uname_len - len("@corp.example")] + "@corp.example"
    return {
        "key": "truncation",
        "title": "Case A - The Password That Didn't Matter",
        "kind": "Incident summary + code",
        "story": [
            "An identity provider cached successful logins so repeat sign-ins were faster.",
            "The cache key was built by bcrypt-ing user_id + username + password together.",
            "Later, someone logged in with the WRONG password and was let in from the cache.",
            "(This is modeled on Okta's real October 2024 advisory.)",
        ],
        "code": [
            "def cache_key(user_id, username, password):",
            "    material = user_id + username + password      # concatenate everything",
            "    return bcrypt.hashpw(material.encode(), CACHE_SALT)",
            "",
            f"# user_id  = 'u-00000000000000000'  (19 bytes)",
            f"# username = '{username}'  ({len(username)} bytes)",
        ],
        "flaw_q": "What actually went wrong?",
        "flaw_opts": [
            ("bcrypt only reads the first 72 bytes; the long prefix pushed the password past that limit, so it was ignored", True),
            ("bcrypt has a collision attack, so two different inputs produce the same output", False),
            ("The cache salt was too short, so the key could be brute-forced", False),
            ("Caching logins is always insecure; the hash function choice is irrelevant", False),
        ],
        "prop": 0,
        "fix_opts": [
            ("Never put attacker-influenced or long data in front of the password in bcrypt input. Hash only the password (or pre-hash all the material with SHA-256/HMAC to a fixed size first), and reject >72-byte inputs instead of silently truncating", True),
            ("Switch the cache key to MD5 so there is no length limit", False),
            ("Increase bcrypt's cost factor from 10 to 14", False),
            ("Limit usernames to 72 characters", False),
        ],
        "keywords": [["72", "truncat", "length", "long"], ["only the password", "pre-hash", "prehash", "hmac", "sha-256", "sha256", "reject", "limit", "argon2", "fixed"]],
        "hints": [
            "Count the bytes in user_id + username before the password even starts.",
            "Look up bcrypt's maximum input length. What happens to byte 73 and beyond?",
        ],
        "demo": demo_truncation,
        "demo_args": {"username": username},
        "takeaway": "A password hash is only useful if every byte of the password affects it. "
                    "bcrypt silently drops input past 72 bytes, so the password was never checked.",
    }


def demo_truncation(username):
    user_id = "u-00000000000000000"
    prefix = (user_id + username).encode()
    print(f"\n  Prefix (user_id + username) is {len(prefix)} bytes. bcrypt reads 72.")
    print(f"  Bytes left for the password: {max(0, 72 - len(prefix))}\n")
    for pw in ["CorrectHorse!42", "totally-wrong", "x"]:
        key = simulated_bcrypt(prefix + pw.encode())
        print(f"  password = {pw:<16} -> cache key {key}")
    print("\n  Every password gives the SAME key: only the first", 72 - len(prefix),
          "bytes of the password ever counted.")
    print("  (Demo uses a model of bcrypt's 72-byte cutoff, not real bcrypt.)")


def build_case_magic():
    stored = "0e" + "".join(random.choices("0123456789", k=30))
    computed = "0e" + "".join(random.choices("0123456789", k=30))
    return {
        "key": "magic",
        "title": "Case B - Two Different Hashes, One 'Match'",
        "kind": "Code snippet (PHP)",
        "story": [
            "A legacy PHP app stores MD5 password hashes. A tester typed a wrong password",
            "for one account and was logged in. The values from the log are shown below.",
        ],
        "code": [
            "$stored   = $row['pw_hash'];          // from the database",
            "$computed = md5($_POST['password']);",
            "if ($computed == $stored) {           // <-- login check",
            "    login_ok();",
            "}",
            "",
            f"// log: stored   = {stored}",
            f"//      computed = {computed}",
        ],
        "flaw_q": "Why did the wrong password log in?",
        "flaw_opts": [
            ("PHP's loose == sees both strings as numbers in scientific notation (0 x 10^N = 0), so 0 == 0 is true even though the hashes differ", True),
            ("MD5 produced a real collision, so both passwords have the same hash", False),
            ("The stored hash was truncated when saved to the database", False),
            ("The tester's browser cached an old session cookie", False),
        ],
        "prop": 1,
        "fix_opts": [
            ("Use password_hash()/password_verify() (or at least hash_equals() / ===) so hashes are compared as exact strings, and migrate off unsalted MD5", True),
            ("Cast both values to int before comparing", False),
            ("Switch from MD5 to SHA-1 so the digest is longer", False),
            ("Strip the leading '0e' from both values before comparing", False),
        ],
        "keywords": [["===", "hash_equals", "password_verify", "strict", "exact", "compare_digest", "constant"], []],
        "hints": [
            "Both values start with 0e and are followed only by digits. What does '1e5' mean as a number?",
            "PHP's == converts numeric-looking strings before comparing. What is 0 x 10^anything?",
        ],
        "demo": demo_magic,
        "demo_args": {"stored": stored, "computed": computed},
        "takeaway": "A hash check must be an exact byte comparison. Loose type juggling turned "
                    "'are these the same 32 characters?' into 'are these both zero?'.",
    }


def demo_magic(stored, computed):
    print(f"\n  stored   = {stored}")
    print(f"  computed = {computed}\n")
    print(f"  Exact string compare (===, hash_equals) : {stored == computed}")
    print(f"  PHP-style loose compare (==)            : {php_loose_equals(stored, computed)}")
    print(f"  ...because float('{stored[:6]}...') = {float(stored)} and float('{computed[:6]}...') = {float(computed)}")
    print("\n  (Values here are illustrative digests, not real password hashes.)")


def build_case_sitewide_salt():
    site_salt = rand_hex(8)
    users = [("ana", "summer2024"), ("ben", "dragon"), ("cho", "summer2024"),
             ("dev", "qwerty"), ("eli", "dragon"), ("fay", "summer2024")]
    rows = [(u, site_salt, hashlib.sha256((site_salt + p).encode()).hexdigest()) for u, p in users]
    return {
        "key": "sitewide",
        "title": "Case C - Everyone Gets the Same Salt",
        "kind": "Leaked table",
        "story": [
            "After reading about salts, a startup added one to its password table.",
            "Here is a slice of the leaked table. Look closely before answering.",
        ],
        "table": rows,
        "code": [
            f"SALT = '{site_salt}'                 # set once in config.py",
            "def store(user, pw):",
            "    db[user] = (SALT, sha256(SALT + pw))",
        ],
        "flaw_q": "What is wrong with this salting scheme?",
        "flaw_opts": [
            ("One salt is reused for every user, so equal passwords still give equal hashes and a single table built with that salt covers the whole database", True),
            ("The salt is stored in plaintext; salts must be encrypted", False),
            ("8 hex characters is too short; salts need to be 64 characters to work", False),
            ("Salt should be appended, not prepended, to the password", False),
        ],
        "prop": 2,
        "fix_opts": [
            ("Generate a fresh random salt (16+ bytes from a CSPRNG) for EACH user at registration and on each password change, and store it with that user's hash, ideally by using a password KDF that does this automatically", True),
            ("Rotate the site-wide salt once a year", False),
            ("Keep the single salt but move it out of the database", False),
            ("Use the username as the salt", False),
        ],
        "keywords": [["per-user", "per user", "each user", "unique", "every user", "random"], []],
        "hints": [
            "Sort the table by hash. Do any rows repeat?",
            "In Module 1 Level 3, what made Alice's and Grace's hashes different even with the same password?",
        ],
        "demo": demo_sitewide,
        "demo_args": {"rows": rows, "users": users},
        "takeaway": "A salt's job is to be different per user. One shared salt brings back the "
                    "equality leak from Level 2, and the attacker only has to do the work once.",
    }


def demo_sitewide(rows, users):
    groups = {}
    for u, _s, h in rows:
        groups.setdefault(h, []).append(u)
    print("\n  Users grouped by identical stored hash:")
    for h, us in groups.items():
        mark = "  <-- equality leak" if len(us) > 1 else ""
        print(f"    {h[:20]}...  {', '.join(us)}{mark}")
    print("\n  Now the same passwords with a random salt per user:")
    for u, pw in users:
        s = os.urandom(8).hex()
        print(f"    {u:<4} salt={s}  hash={hashlib.sha256((s + pw).encode()).hexdigest()[:20]}...")
    print("  (Every row differs, even where the passwords are the same.)")


def build_case_low_cost():
    iters = random.choice([1, 10, 100, 1000])
    return {
        "key": "lowcost",
        "title": "Case D - A Password KDF With No Brakes",
        "kind": "Code snippet (two services)",
        "story": [
            "Two internal services were audited. Both use 'real' crypto functions and",
            "per-user salts. The auditor still flagged both. Compare them.",
        ],
        "code": [
            "# Service 1",
            f"h = hashlib.pbkdf2_hmac('sha256', pw, salt, {iters})",
            "",
            "# Service 2",
            "h = hashlib.sha256(salt + pw).digest()",
        ],
        "flaw_q": "What do both services have in common?",
        "flaw_opts": [
            ("Each guess costs almost nothing to compute: PBKDF2 with a tiny iteration count, and a single fast SHA-256, both let an attacker test huge numbers of guesses per second", True),
            ("SHA-256 has been broken, so neither service is collision-resistant", False),
            ("They both forgot to salt the password", False),
            ("PBKDF2 and SHA-256 are reversible, so the hashes can be decrypted", False),
        ],
        "prop": 3,
        "fix_opts": [
            ("Use a slow, memory-hard password KDF (Argon2id preferred; or scrypt/bcrypt), or PBKDF2-HMAC-SHA256 at a current recommended count (OWASP: 600,000), and store the parameters so they can be raised later", True),
            ("Hash the password twice with SHA-256", False),
            ("Switch SHA-256 to SHA-512 because it has a longer output", False),
            ("Keep the settings but require longer passwords instead", False),
        ],
        "keywords": [["argon2", "scrypt", "bcrypt", "iteration", "work factor", "cost", "slow", "600"], []],
        "hints": [
            "Run 'demo' and compare the guesses-per-second numbers.",
            "Module 1 ended with 'slow / memory-hard' hashing. Which of these is slow?",
        ],
        "demo": demo_low_cost,
        "demo_args": {"iters": iters},
        "takeaway": "Salts stop precomputation, but only cost stops guessing. Without a real work "
                    "factor, every guess is cheap no matter how good the hash function is.",
    }


def _rate(fn, budget=0.4):
    n, t0 = 0, time.perf_counter()
    while time.perf_counter() - t0 < budget:
        fn()
        n += 1
    return n / (time.perf_counter() - t0)


def demo_low_cost(iters):
    salt, pw = os.urandom(16), b"guess"
    print("\n  Measuring guesses per second on THIS machine (single core, Python)...")
    r_sha = _rate(lambda: hashlib.sha256(salt + pw).digest())
    r_low = _rate(lambda: hashlib.pbkdf2_hmac("sha256", pw, salt, iters))
    r_good = _rate(lambda: hashlib.pbkdf2_hmac("sha256", pw, salt, 600_000), budget=1.5)
    print(f"    SHA-256 once           : {r_sha:>14,.0f} guesses/sec")
    print(f"    PBKDF2, {iters:>7,} iters  : {r_low:>14,.0f} guesses/sec")
    print(f"    PBKDF2, 600,000 iters  : {r_good:>14,.1f} guesses/sec")
    if r_good > 0:
        print(f"\n  The properly tuned setting is roughly {r_sha / r_good:,.0f}x slower to attack than plain SHA-256.")
    print("  A login only needs ONE hash, so users barely notice. An attacker needs billions.")


def build_case_pepper():
    pepper = rand_hex(32)
    return {
        "key": "pepper",
        "title": "Case E - The Secret Next Door",
        "kind": "Incident summary + leaked tables",
        "story": [
            "A company HMACs every password with a secret 'pepper' before hashing.",
            "The whole database was dumped in a breach. Their press release says:",
            "\"Passwords are protected by a secret key, so the leaked hashes are useless.\"",
            "These are two of the tables in the dump:",
        ],
        "code": [
            "TABLE users           (username, salt, pw_hash)",
            "TABLE app_settings    (name, value)",
            f"   ('session_timeout', '3600')",
            f"   ('password_pepper', '{pepper}')",
            "   ('theme',           'dark')",
        ],
        "flaw_q": "Is the press release right?",
        "flaw_opts": [
            ("No. The pepper sits in the same database that leaked, so the attacker has it and can compute HMAC(pepper, guess) like the server does; it adds no protection", True),
            ("Yes. HMAC can't be reversed, so the hashes are safe regardless of where the key is", False),
            ("Yes, as long as the pepper is at least 128 bits", False),
            ("No, because peppers are a myth; only salts help", False),
        ],
        "prop": 4,
        "fix_opts": [
            ("Keep the pepper outside the database (app secret / environment, key vault, or HSM), apply it with HMAC on top of a proper salted, slow hash, and plan for key rotation", True),
            ("Encrypt the app_settings table with a key stored in the users table", False),
            ("Replace the pepper with a longer one in the same table", False),
            ("Store the pepper in a different column of the users table", False),
        ],
        "keywords": [["separate", "outside", "vault", "hsm", "environment", "config", "not in the database", "different server", "kms"], []],
        "hints": [
            "Search the dump for the word 'pepper'.",
            "A pepper is a SECRET. What does an attacker who has the whole database also have?",
        ],
        "demo": demo_pepper,
        "demo_args": {"pepper": pepper},
        "takeaway": "A pepper is a key, and a key stored with the data it protects is not secret. "
                    "Its value comes entirely from living somewhere the database breach can't reach.",
    }


def demo_pepper(pepper):
    salt = rand_hex(8)
    pw = "letmein"
    stored = hashlib.sha256((salt + hmac.new(pepper.encode(), pw.encode(), "sha256").hexdigest()).encode()).hexdigest()
    print(f"\n  Server stores: salt={salt}  pw_hash={stored[:24]}...")
    print("\n  Attacker WITHOUT the pepper tries 'letmein':")
    wrong = hashlib.sha256((salt + hmac.new(b"unknown", pw.encode(), "sha256").hexdigest()).encode()).hexdigest()
    print(f"    {wrong[:24]}...  match={wrong == stored}")
    print("  Attacker WITH the pepper (copied from app_settings) tries 'letmein':")
    print(f"    {stored[:24]}...  match=True")
    print("\n  Same leak, opposite outcome. Only the pepper's location changed.")


CASE_BUILDERS = [build_case_truncation, build_case_magic, build_case_sitewide_salt,
                 build_case_low_cost, build_case_pepper]


# ----------------------------------------------------------------------
#  Display
# ----------------------------------------------------------------------
def print_case(case, idx, total):
    print("\n" + "=" * 85)
    print(f"  [{idx}/{total}] {case['title']}   ({case['kind']})")
    print("=" * 85)
    for line in case["story"]:
        print("  " + line)
    if case.get("table"):
        print("\n  " + f"{'USER':<6} | {'SALT':<10} | STORED HASH (SHA-256)")
        print("  " + "-" * 80)
        for u, s, h in case["table"]:
            print(f"  {u:<6} | {s:<10} | {h}")
    print("\n  " + "-" * 60)
    for line in case["code"]:
        print("  | " + line)
    print("  " + "-" * 60)


def print_instructions():
    print("\n" + "=" * 85)
    print("  HOW TO PLAY")
    print("=" * 85)
    print("  Module 1 showed how storage gets better. Module 2 shows how it goes wrong in")
    print("  practice even when people use the 'right' tools. Each case is a short code")
    print("  snippet or incident. For each one you will:")
    print("    1. FLAW      - pick what actually went wrong")
    print("    2. PROPERTY  - pick which Module 1 property it broke")
    print("    3. FIX       - pick the correct fix")
    print("    4. EXPLAIN   - write the fix in one sentence, in your own words")
    print("\n  Score: 3 points per correct pick, +1 for a written fix that hits the key idea.")
    print("  Each hint you open costs 1 point, so try first.")
    print("\n[Available Commands - type at any prompt]")
    print("  * a / b / c / d   -> Answer the current question (e also works on PROPERTY)")
    print("  * demo            -> Run a live demo of this case's flaw")
    print("  * hint            -> Show the next hint (-1 point)")
    print("  * case            -> Re-display the current case")
    print("  * define <term>   -> Glossary (try: define salt, define pepper, define work factor)")
    print("  * terms           -> List glossary terms")
    print("  * help            -> Re-display these instructions")
    print("  * quit            -> Exit the module")
    print("=" * 85)


def print_answer_key(cases):
    print("\n" + "=" * 95)
    print("  [DEBUG] INSTRUCTOR ANSWER SHEET (letters are for THIS run's shuffled options)")
    print("=" * 95)
    for c in cases:
        print(f"  {c['title']}")
        print(f"     flaw={c['flaw_letter']}  property={c['prop_letter']}  fix={c['fix_letter']}")
        print(f"     property: {PROPERTIES[c['prop']]}")
    print("-" * 95)
    print("  Tip: Type 'solve' at a prompt to auto-complete the module.")
    print("=" * 95)


def write_answer_key_file(cases):
    try:
        with open("answer_key_module2.txt", "w", encoding="utf-8") as f:
            f.write("=== MODULE 2 INSTRUCTOR ANSWER KEY (this run) ===\n\n")
            for c in cases:
                f.write(f"{c['title']}\n")
                f.write(f"  Flaw     ({c['flaw_letter']}): {c['flaw_correct']}\n")
                f.write(f"  Property ({c['prop_letter']}): {PROPERTIES[c['prop']]}\n")
                f.write(f"  Fix      ({c['fix_letter']}): {c['fix_correct']}\n")
                f.write(f"  Takeaway: {c['takeaway']}\n\n")
    except Exception as e:
        print(f"[!] Note: Could not save local answer key ({e})")


# ----------------------------------------------------------------------
#  Question flow
# ----------------------------------------------------------------------
LETTERS = "abcd"


def shuffle_options(opts):
    opts = opts[:]
    random.shuffle(opts)
    correct = next(i for i, (_t, ok) in enumerate(opts) if ok)
    return [t for t, _ok in opts], LETTERS[correct], opts[correct][0]


class SolveAll(Exception):
    pass


def ask(prompt, options, correct_letter, case, state, idx, total):
    """Ask one multiple-choice question; handles in-game commands. Returns True if right first try."""
    print(f"\n  {prompt}")
    for i, opt in enumerate(options):
        print(f"    {LETTERS[i]}) {opt}")
    first_try = True
    while True:
        raw = input(f"\n[Module 2] (Score {state['score']}) > ").strip()
        cmd = raw.lower()
        if cmd == "quit":
            sys.exit(0)
        if handle_common(cmd, raw, case, state, idx, total):
            if cmd == "case":
                print(f"\n  {prompt}")
                for i, opt in enumerate(options):
                    print(f"    {LETTERS[i]}) {opt}")
            continue
        if cmd in LETTERS[:len(options)] and cmd:
            if cmd == correct_letter:
                print("[+] Correct!")
                return first_try
            print("[X] Not quite. Re-read the case (or try 'demo' / 'hint') and answer again.")
            first_try = False
            continue
        print("[X] Answer with a letter, or type 'help' for commands.")


def handle_common(cmd, raw, case, state, idx, total):
    if cmd == "help":
        print_instructions()
    elif cmd == "case":
        print_case(case, idx, total)
    elif cmd == "demo":
        print("\n--- LIVE DEMO ---")
        case["demo"](**case["demo_args"])
        print("-" * 17)
    elif cmd == "hint":
        used = state["hints_used"].get(case["key"], 0)
        if used < len(case["hints"]):
            state["hints_used"][case["key"]] = used + 1
            state["score"] -= 1
            print(f"[?] Hint {used + 1}/{len(case['hints'])}: {case['hints'][used]}  (-1 point)")
        else:
            print("[!] No more hints for this case. Try 'demo'.")
    elif cmd == "terms":
        print("  Glossary terms: " + ", ".join(GLOSSARY))
    elif cmd.startswith("define"):
        term = raw[6:].strip().lower()
        if term in GLOSSARY:
            print(f"  {term.upper()}: {GLOSSARY[term]}")
        else:
            print("  Unknown term. Type 'terms' to see the list.")
    elif cmd in ["answers", "key", "debug"]:
        print_answer_key(state["cases"])
    elif cmd == "solve":
        raise SolveAll()
    else:
        return False
    return True


def ask_written_fix(case, state, idx, total):
    print("\n  4) In ONE sentence, write the fix you'd put in the code review.")
    while True:
        raw = input(f"\n[Module 2] (your fix) > ").strip()
        cmd = raw.lower()
        if cmd == "quit":
            sys.exit(0)
        if handle_common(cmd, raw, case, state, idx, total):
            continue
        if len(raw.split()) < 4:
            print("[X] Give it a full sentence (at least a few words).")
            continue
        groups = [g for g in case["keywords"] if g]
        hit = all(any(k in cmd for k in g) for g in groups)
        if hit:
            print("[+] Your fix names the key idea. +1")
            return True
        print("[~] Saved. Compare it with the model fix below; it may be missing the key idea.")
        return False


def run_module_2():
    print("=" * 60)
    print("  MODULE 2: PASSWORD-HASHING MISUSE")
    print("  Topic: Diagnosing real-world storage mistakes")
    print("=" * 60)
    print("\nYou are now the reviewer. Each case below uses a 'secure' building block")
    print("the wrong way. Find the flaw, name what it broke, and fix it.")

    cases = [b() for b in CASE_BUILDERS]
    for c in cases:
        c["flaw_shuffled"], c["flaw_letter"], c["flaw_correct"] = shuffle_options(c["flaw_opts"])
        c["fix_shuffled"], c["fix_letter"], c["fix_correct"] = shuffle_options(c["fix_opts"])
        c["prop_letter"] = None  # properties use a fixed 5-item list, lettered a-e
    write_answer_key_file_props(cases)

    state = {"score": 0, "hints_used": {}, "cases": cases, "results": []}
    print_instructions()
    total = len(cases)

    try:
        for idx, case in enumerate(cases, 1):
            input(f"\n  Press Enter for case {idx}/{total}...")
            print_case(case, idx, total)
            pts = 0
            if ask("1) FLAW: " + case["flaw_q"], case["flaw_shuffled"], case["flaw_letter"], case, state, idx, total):
                pts += 3
                state["score"] += 3
            if ask_property(case, state, idx, total):
                pts += 3
                state["score"] += 3
            if ask("3) FIX: Which change actually fixes it?", case["fix_shuffled"], case["fix_letter"], case, state, idx, total):
                pts += 3
                state["score"] += 3
            if ask_written_fix(case, state, idx, total):
                pts += 1
                state["score"] += 1
            state["score"] += pts
            state["results"].append((case["title"], pts))
            print("\n  MODEL FIX : " + case["fix_correct"])
            print("  TAKEAWAY  : " + case["takeaway"])
    except SolveAll:
        print("\n[*] [DEBUG] Auto-completing remaining cases...")

    print("\n" + "=" * 60)
    print("[+] MODULE 2 COMPLETE!")
    print(f"    Final score: {state['score']} / {10 * total}")
    for title, pts in state["results"]:
        print(f"    {title:<48} {pts}/10")
    print("\n  Summary - every misuse broke one Module 1 property:")
    for c in cases:
        print(f"    * {c['title'].split(' - ')[1]:<34} -> {PROPERTIES[c['prop']].split(':')[0]}")
    print("=" * 60 + "\n")


PROP_LETTERS = "abcde"


def ask_property(case, state, idx, total):
    prompt = "2) PROPERTY: Which Module 1 property did this break?"
    print(f"\n  {prompt}")
    for i, p_idx in enumerate(case["prop_order"]):
        print(f"    {PROP_LETTERS[i]}) {PROPERTIES[p_idx]}")
    correct = case["prop_letter"]
    first_try = True
    while True:
        raw = input(f"\n[Module 2] (Score {state['score']}) > ").strip()
        cmd = raw.lower()
        if cmd == "quit":
            sys.exit(0)
        if handle_common(cmd, raw, case, state, idx, total):
            continue
        if cmd and cmd in PROP_LETTERS:
            if cmd == correct:
                print("[+] Correct!")
                return first_try
            print("[X] Not quite. Which guarantee from Module 1 stopped holding here?")
            first_try = False
            continue
        print("[X] Answer with a letter a-e, or type 'help' for commands.")


def write_answer_key_file_props(cases):
    for c in cases:
        c["prop_order"] = random.sample(range(len(PROPERTIES)), len(PROPERTIES))
        c["prop_letter"] = PROP_LETTERS[c["prop_order"].index(c["prop"])]
    write_answer_key_file(cases)


if __name__ == "__main__":
    clear_screen()
    run_module_2()
